"""Run inside the worker container: deliver one durable refund message twice, then again after success."""

import os
from uuid import uuid4

import psycopg
from supportops_async.queue.contracts import BrokerMessage
from supportops_platform.contracts import Principal, Ticket
from supportops_platform.service_runtime import ServiceWorker, create_components


def effects(store, job_id):
    with psycopg.connect(store.dsn) as conn:
        return conn.execute("SELECT count(*) FROM platform_effects WHERE job_id=%s", (job_id,)).fetchone()[0]


def drain(worker, rounds=12):
    for _ in range(rounds):
        worker.run_once()


def main():
    os.environ["P05_QUEUE_NAME"] = "p05-duplicate-" + uuid4().hex
    store, retriever, queue, _ = create_components()
    actor = Principal("dup-agent", "tenant-a", frozenset({"agent"}),
                      frozenset({"triage:run", "task:write", "billing:read", "crm:read", "refund:request"}))
    reviewer = Principal("dup-reviewer", "tenant-a", frozenset({"approver"}), frozenset({"approval:decide"}))
    try:
        ticket = store.add_ticket(actor, Ticket("tenant-a", "customer-a", "Refund invoice", "Review invoice refund policy."))
        job = queue.enqueue(actor, "triage", {"ticket_id": ticket.id}, uuid4().hex)
        worker = ServiceWorker(store, retriever, queue)
        assert worker.run_once()
        paused = queue.get(actor, job.id)
        assert paused.status.value == "needs_approval", paused.status
        store.decide_approval(reviewer, paused.result["approval_id"], "approved")
        queue.resume(paused.result["approval_id"])

        assert queue.dispatch_pending() == 1
        backend_task = queue.job(job.id)["backend_task_id"]
        queue.broker.publish(BrokerMessage(backend_task))  # second delivery before any worker consumes the first
        drain(worker)
        done = queue.get(actor, job.id)
        assert done.status.value == "succeeded", done.status
        assert effects(store, job.id) == 1, effects(store, job.id)
        result_before = queue.job(job.id)["result"]

        queue.broker.publish(BrokerMessage(backend_task))  # late duplicate after success
        drain(worker)
        after = queue.get(actor, job.id)
        assert after.status.value == "succeeded", after.status
        assert queue.job(job.id)["result"] == result_before
        assert effects(store, job.id) == 1, effects(store, job.id)
        print(f"product-duplicate-delivery: PASS deliveries=3 status=succeeded effect_rows=1 backend_attempts={after.attempts}")
    finally:
        queue.broker.client.delete(queue.broker.queue_name, queue.broker.dlq_name,
                                   queue.broker.attempts_key, queue.broker.delayed_key)


if __name__ == "__main__":
    main()
