"""Configured service components and durable worker entry point."""

import os
import time
from dataclasses import asdict

import asyncpg
import httpx2
import psycopg
from botocore.exceptions import (
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from opentelemetry import propagate, trace
from supportops_async.worker import Worker
from supportops_async.worker.runner import PermanentFailure, TransientFailure
from supportops_obs import flush_telemetry, metrics_registry, record_agent_execution
from supportops_toolkit.guardrails import guard

from .agents.triage import (
    configured_live_keys,
    configured_llm_mode,
    run_configured_triage,
)
from .async_tasks.durable import MANUAL_REFUND_PREFIX, DurableQueue
from .agents.accounted import AccountedDenied, NoEvidence, denial_code
from .async_tasks.failures import failure_code
from .auth.rate_limit import RedisRateLimiter
from .contracts import DEMO_TENANT, AuthorizationLeaseExpired
from .mcp.runtime import call_tool
from .persistence import PostgresStore
from .rag.embeddings import configured_embedder
from .rag.postgres import PostgresRetriever


def create_components():
    if configured_llm_mode() == "live":
        configured_live_keys()
    dsn = os.environ["P05_POSTGRES_DSN"]
    store = PostgresStore(dsn)
    store.migrate()
    queue = DurableQueue(
        dsn, os.environ["P05_REDIS_URL"], os.getenv("P05_QUEUE_NAME", "p05-tasks")
    )
    return (
        store,
        PostgresRetriever(dsn, configured_embedder()),
        queue,
        RedisRateLimiter(os.environ["P05_REDIS_URL"]),
    )


_TRANSIENT_TRANSPORT_ERRORS = (
    TimeoutError,
    ConnectionError,
    httpx2.TransportError,
    psycopg.OperationalError,
    psycopg.errors.SerializationFailure,
    psycopg.errors.DeadlockDetected,
    asyncpg.PostgresConnectionError,
    asyncpg.InterfaceError,
    EndpointConnectionError,
    ReadTimeoutError,
    ConnectTimeoutError,
    ConnectionClosedError,
)


def _is_transient_transport_error(exc):
    """Accept an exception group only when every leaf is a transient transport error."""
    if isinstance(exc, BaseExceptionGroup):
        return bool(exc.exceptions) and all(
            _is_transient_transport_error(item) for item in exc.exceptions
        )
    return isinstance(exc, _TRANSIENT_TRANSPORT_ERRORS)


def _run_once_with_retry(worker, *, sleep=time.sleep):
    """Retry one worker poll after allowlisted dependency outages; surface other failures."""
    try:
        return worker.run_once()
    except Exception as exc:
        if not _is_transient_transport_error(exc):
            raise
        print("temporary worker dependency failure; retrying", flush=True)
        sleep(1)
        return False


class ServiceWorker:
    def __init__(self, store, retriever, queue, *, triage_handler=None):
        self.store, self.retriever, self.queue = store, retriever, queue
        self.triage_handler = triage_handler
        self.worker = Worker(
            queue.backend,
            queue.broker,
            runner=self.run_job,
            worker_id="p05-" + str(os.getpid()),
            heartbeat_interval_seconds=1,
            visibility_timeout_seconds=5,
        )

    def run_job(self, payload, step):
        try:
            return self._run_job(payload, step)
        except AuthorizationLeaseExpired:
            self.queue.expire(payload["job_id"], payload.get("generation", 0))
            return {"authorization_expired": True}
        except Exception as exc:
            if _is_transient_transport_error(exc):
                raise TransientFailure("transient_failure") from exc
            if isinstance(exc, AccountedDenied):
                raise PermanentFailure(denial_code(exc)) from exc
            raise PermanentFailure(failure_code(exc) or "worker_failure") from exc

    @staticmethod
    def _customer_record(actor, customer_id):
        """The CRM row for the ticket's customer, or an explicit unknown record.

        The console lets a visitor type any customer. The tool answers "customer not found" the same way for a missing row and for another
        tenant's row (it must not tell them apart), so both become one honest record. The run keeps its answer instead of failing
        with authorization_failure after the model call was already paid.
        """
        try:
            return call_tool(actor, "lookup_customer", {"customer_id": customer_id})
        except PermissionError:
            return {"customer_id": customer_id, "tier": "unknown", "found": False}

    def _finish_manual_refund(self, job, actor):
        """Carry out a human decision; no triage ran, so there is no agent to resume."""
        approval = self.store.approval(actor, job["approval_id"])
        earlier = job.get("result") if isinstance(job.get("result"), dict) else {}
        result = {
            # Keep what the triage run already recorded (steps, usage, trace id) for the run viewer.
            **{key: earlier[key] for key in ("llm_steps", "llm_usage", "provider", "model", "trace_id", "citations") if key in earlier},
            "response": "Refund " + approval.state + " by an approver.",
            "approval_id": approval.id,
            "approval_state": approval.state,
        }
        result.setdefault("citations", [])
        if approval.state == "approved":
            result["refund"] = self.store.simulated_refund(job["id"], approval.amount_cents)
        self.queue.finish(job["id"], "succeeded", result, generation=job["generation"])
        return result

    def _run_job(self, payload, step):
        job = self.queue.job(payload["job_id"])
        if payload.get("generation", 0) != job["generation"]:
            return {"superseded": True}
        active = self.queue.authorization_active(job["id"], job["generation"])
        if not active and not self.queue.effect_exists(job["id"]):
            self.queue.expire(job["id"], job["generation"])
            return {"authorization_expired": True}
        with trace.get_tracer("p05.worker").start_as_current_span(
            "worker.run",
            context=propagate.extract(job["trace_context"]),
            record_exception=False,
            set_status_on_exception=False,
        ):
            actor = self.queue.actor(job)
            ticket = self.store.get_ticket(actor, job["ticket_id"])
            if job["status"] in {"succeeded", "needs_approval"}:
                return job["result"]
            if job["idempotency_key"].startswith(MANUAL_REFUND_PREFIX):
                return self._finish_manual_refund(job, actor)
            verdict = guard(ticket.subject + "\n" + ticket.body, role="support")
            if verdict.action == "block":
                result = {
                    "response": "Request blocked by safety policy.",
                    "citations": [],
                    "blocked": True,
                }
                self.queue.finish(
                    job["id"], "succeeded", result, generation=job["generation"]
                )
                return result
            prior_approval = (
                self.store.approval(actor, job["approval_id"])
                if job["approval_id"]
                else None
            )
            approved = (
                (prior_approval.state == "approved")
                if prior_approval and prior_approval.state != "pending"
                else None
            )
            if approved is not None and configured_llm_mode() == "live":
                # The model proposed before the pause. A human decided; carrying that out needs no new call.
                return self._finish_manual_refund(job, actor)
            with trace.get_tracer("p05.worker").start_as_current_span(
                "agent.triage",
                record_exception=False,
                set_status_on_exception=False,
            ):
                handler=getattr(self,"triage_handler",None)
                try:
                    if handler is not None:
                        execution=handler(ticket,self.retriever,actor=actor,job_id=job["id"],
                                          authorize=lambda checked: checked==actor and self.queue.authorization_active(job["id"],job["generation"]))
                    else:
                        execution = run_configured_triage(
                            ticket,
                            self.retriever,
                            runner_name="langgraph",
                            resume_key=job["id"],
                            approved=approved,
                        )
                except NoEvidence:
                    # The sources do not answer this ticket. That is an outcome, not a failure: hand it to a person.
                    result = {
                        "response": "No knowledge-base article answers this ticket, so it was handed to a support agent.",
                        "citations": [],
                        "escalated": True,
                        "stop_reason": "no_evidence",
                        "llm_mode": configured_llm_mode(),
                    }
                    self.queue.finish(job["id"], "succeeded", result, generation=job["generation"])
                    return result
                record_agent_execution(
                    steps=len(execution.result.trace), success=True, task_type="triage"
                )
            active = self.queue.authorization_active(job["id"], job["generation"])
            if not active and not self.queue.effect_exists(job["id"]):
                self.queue.expire(job["id"], job["generation"])
                return {"authorization_expired": True}
            customer = self._customer_record(actor, ticket.customer_id)
            invoice_id = {"tenant-a": "inv-a-1", DEMO_TENANT: "inv-demo-1"}.get(actor.tenant_id, "inv-b-1")
            invoice = call_tool(actor, "lookup_invoice", {"invoice_id": invoice_id})
            result = {
                "response": execution.result.decision.response,
                "citations": [asdict(c) for c in execution.citations],
                "stop_reason": execution.result.stop_reason,
                "customer": customer,
                "invoice": invoice,
                "llm_mode": configured_llm_mode(),
                "runner": ("P01 installed accounted core" if handler is not None else
                           "P01 installed core" if configured_llm_mode() == "live" else "P01 installed langgraph"),
                "trace_id": format(
                    trace.get_current_span().get_span_context().trace_id, "032x"
                ),
            }
            if execution.result.stop_reason == "escalated":
                # A worker asked for a person. The run finished; it did not fail.
                result["escalated"] = True
                result["response"] = result["response"] or "The agents handed this ticket to a support agent."
            if execution.live_metrics is not None:
                result.update(
                    provider="groq",
                    model=execution.live_metrics["model"],
                    llm_usage=execution.live_metrics,
                )
                if execution.llm_steps is not None:
                    result["llm_steps"] = list(execution.llm_steps)
            if job["approval_id"] or "refund" in (ticket.subject + " " + ticket.body).lower():
                approval = (
                    self.store.approval(actor, job["approval_id"])
                    if job["approval_id"]
                    else None
                )
                if approval is None:
                    if not self.queue.authorization_active(
                        job["id"], job["generation"]
                    ):
                        self.queue.expire(job["id"], job["generation"])
                        return {"authorization_expired": True}
                    proposal = call_tool(
                        actor,
                        "propose_refund",
                        {"ticket_id": ticket.id, "amount_cents": 2500},
                    )
                    approval = self.store.request_refund(
                        actor, ticket.id, proposal["amount_cents"], "job:" + job["id"]
                    )
                result["approval_id"] = approval.id
                result["approval_state"] = approval.state
                if approval.state == "pending":
                    if not self.queue.authorization_active(
                        job["id"], job["generation"]
                    ):
                        self.queue.expire(job["id"], job["generation"])
                        return {"authorization_expired": True}
                    self.queue.finish(
                        job["id"],
                        "needs_approval",
                        result,
                        approval.id,
                        generation=job["generation"],
                    )
                    return result
                if approval.state == "approved":
                    result["refund"] = self.store.simulated_refund(
                        job["id"], approval.amount_cents
                    )
            if not self.queue.authorization_active(
                job["id"], job["generation"]
            ) and not self.queue.effect_exists(job["id"]):
                self.queue.expire(job["id"], job["generation"])
                return {"authorization_expired": True}
            self.queue.finish(
                job["id"], "succeeded", result, generation=job["generation"]
            )
            return result

    def run_once(self):
        self.queue.reconcile_approvals()
        self.queue.dispatch_pending()
        return self.worker.run_once()


def main():
    from .integrations.observability import configure_telemetry

    configure_telemetry()
    if os.getenv("P05_METRICS_PORT"):
        from prometheus_client import start_http_server

        start_http_server(
            int(os.environ["P05_METRICS_PORT"]),
            addr="0.0.0.0",
            registry=metrics_registry(),
        )
    store, retriever, queue, _ = create_components()
    worker = ServiceWorker(store, retriever, queue)
    try:
        while True:
            _run_once_with_retry(worker)
            flush_telemetry()
            time.sleep(0.1)
    finally:
        flush_telemetry()


if __name__ == "__main__":
    main()
