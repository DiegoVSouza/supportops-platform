from datetime import timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient

from supportops_platform.auth.jwt import issue_demo_token
from supportops_platform.api.app import create_app

TEST_SECRET = "p05-test-signing-secret-with-32-bytes-minimum"
IDENTITIES = {
    "tenant-a-agent": ("agent-a", "tenant-a", ["agent"], ["ticket:read", "ticket:write", "refund:request", "task:read", "task:write", "feedback:write", "triage:run"]),
    "tenant-a-approver": ("approver-a", "tenant-a", ["approver"], ["ticket:read", "approval:decide", "task:read"]),
    "tenant-a-reader": ("reader-a", "tenant-a", ["viewer"], ["ticket:read"]),
    "tenant-a-dual": ("agent-a", "tenant-a", ["agent", "approver"], ["ticket:read", "ticket:write", "refund:request", "approval:decide"]),
    "tenant-b-agent": ("agent-b", "tenant-b", ["agent"], ["ticket:read", "ticket:write", "task:read", "task:write"]),
    "demo-visitor": ("demo", "tenant-demo", ["agent", "approver", "demo-visitor"], ["ticket:read", "ticket:write", "refund:request", "approval:decide"]),
    "demo-without-role": ("demo", "tenant-demo", ["agent", "approver"], ["approval:decide"]),
    "demo-without-scope": ("demo", "tenant-demo", ["agent", "approver", "demo-visitor"], []),
    "ordinary-with-demo-role": ("agent-a", "tenant-a", ["agent", "approver", "demo-visitor"], ["approval:decide"]),
}


def auth_headers(identity: str) -> dict[str, str]:
    subject, tenant, roles, scopes = IDENTITIES[identity]
    token = issue_demo_token(subject, tenant, roles, scopes, secret=TEST_SECRET)
    return {"Authorization": f"Bearer {token}"}


def client() -> TestClient:
    return TestClient(create_app(token_secret=TEST_SECRET))


def create_ticket(api: TestClient, token: str = "tenant-a-agent") -> str:
    response = api.post(
        "/v1/tickets",
        headers=auth_headers(token),
        json={"customer_id": "c-1", "subject": "Invoice question", "body": "Need help"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_health_is_fake_by_default_and_openapi_is_versioned() -> None:
    api = client()
    assert api.get("/health").json()["llm_mode"] == "fake"
    assert api.get("/healthz").json()["status"] == "ok"
    schema = api.get("/openapi.json").json()
    assert schema["info"]["version"] == "0.4.5"
    assert "/healthz" in schema["paths"]
    assert "/health" not in schema["paths"]
    assert "/v1/tickets/{ticket_id}/refund-approvals" in schema["paths"]
    assert "HTTPBearer" in schema["components"]["securitySchemes"]
    assert "/v1/tickets/{ticket_id}/approve" in schema["paths"]
    assert "/v1/feedback" in schema["paths"]
    assert "/v1/tickets/{ticket_id}/feedback" in schema["paths"]
    assert "/v1/tasks/{task_id}" in schema["paths"]


def test_authentication_and_scope_fail_closed() -> None:
    api = client()
    assert api.get("/v1/tickets").status_code == 401
    assert api.get("/v1/tickets", headers={"Authorization": "Bearer unknown"}).status_code == 401
    assert api.post(
        "/v1/tickets",
        headers=auth_headers("tenant-b-agent"),
        json={"customer_id": "c", "subject": "s", "body": "b"},
    ).status_code == 201
    assert api.post(
        "/v1/tickets",
        headers=auth_headers("tenant-a-reader"),
        json={"customer_id": "c", "subject": "s", "body": "b"},
    ).status_code == 403


def test_invalid_signature_and_expired_jwt_are_rejected() -> None:
    api = client()
    expired = issue_demo_token(
        "agent-a", "tenant-a", ["agent"], ["ticket:read"],
        secret=TEST_SECRET, lifetime=timedelta(seconds=-1),
    )
    wrong_key = issue_demo_token(
        "agent-a", "tenant-a", ["agent"], ["ticket:read"],
        secret="another-test-signing-secret-at-least-32-bytes",
    )
    for token in (expired, wrong_key, "not-a-jwt"):
        response = api.get("/v1/tickets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_api_can_use_introspection_verified_principal() -> None:
    class Verifier:
        async def verify_token(self, token):
            if token == "inactive":
                return None
            scopes = ["ticket:read"] if token == "reader" else ["ticket:read", "ticket:write"]
            return SimpleNamespace(
                subject="issuer-agent",
                scopes=scopes,
                claims={"tenant_id": "tenant-a", "roles": ["agent"]},
            )

    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=Verifier()))
    assert api.get("/v1/tickets", headers={"Authorization": "Bearer active"}).status_code == 200
    assert api.get("/v1/tickets", headers={"Authorization": "Bearer inactive"}).status_code == 401
    assert api.post(
        "/v1/tickets",
        headers={"Authorization": "Bearer reader"},
        json={"customer_id": "c", "subject": "s", "body": "b"},
    ).status_code == 403


def test_tenant_cannot_read_another_tenant_ticket() -> None:
    api = client()
    ticket_id = create_ticket(api)
    response = api.get(
        f"/v1/tickets/{ticket_id}", headers=auth_headers("tenant-b-agent")
    )
    assert response.status_code == 404


def test_refund_pauses_for_approval_and_is_idempotent() -> None:
    api = client()
    ticket_id = create_ticket(api)
    headers = {**auth_headers("tenant-a-agent"), "Idempotency-Key": "refund-1"}
    payload = {"amount_cents": 2500}
    first = api.post(f"/v1/tickets/{ticket_id}/refund-approvals", headers=headers, json=payload)
    second = api.post(f"/v1/tickets/{ticket_id}/refund-approvals", headers=headers, json=payload)
    assert first.status_code == second.status_code == 202
    assert first.json()["state"] == "pending"
    assert first.json()["id"] == second.json()["id"]


def test_refund_boundary_and_reused_key_conflict() -> None:
    api = client()
    ticket_id = create_ticket(api)
    url = f"/v1/tickets/{ticket_id}/refund-approvals"
    headers = {**auth_headers("tenant-a-agent"), "Idempotency-Key": "key-1"}
    assert api.post(url, headers=headers, json={"amount_cents": 5001}).status_code == 422
    assert api.post(url, headers=headers, json={"amount_cents": 1000}).status_code == 202
    assert api.post(url, headers=headers, json={"amount_cents": 2000}).status_code == 422


def test_only_same_tenant_approver_can_decide_once() -> None:
    api = client()
    ticket_id = create_ticket(api)
    result = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**auth_headers("tenant-a-agent"), "Idempotency-Key": "key-2"},
        json={"amount_cents": 100},
    ).json()
    path = f"/v1/approvals/{result['id']}/decision"
    denied = api.post(
        path,
        headers=auth_headers("tenant-b-agent"),
        json={"decision": "approved"},
    )
    assert denied.status_code == 403
    approver_headers = auth_headers("tenant-a-approver")
    assert api.post(path, headers=approver_headers, json={"decision": "approved"}).status_code == 200
    assert api.post(path, headers=approver_headers, json={"decision": "approved"}).status_code == 409


def test_ticket_approval_compatibility_route_is_tenant_and_ticket_scoped() -> None:
    api = client()
    ticket_id = create_ticket(api)
    other_ticket_id = create_ticket(api)
    approval = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**auth_headers("tenant-a-agent"), "Idempotency-Key": "compat-approval"},
        json={"amount_cents": 250},
    ).json()
    route = f"/v1/tickets/{ticket_id}/approve"
    decision = {"approval_id": approval["id"], "decision": "approved"}
    assert api.post(route, headers=auth_headers("tenant-a-agent"), json=decision).status_code == 403
    assert api.post(
        f"/v1/tickets/{other_ticket_id}/approve",
        headers=auth_headers("tenant-a-approver"), json=decision,
    ).status_code == 403
    result = api.post(
        route, headers=auth_headers("tenant-a-approver"), json=decision
    )
    assert result.status_code == 200
    assert result.json() == {"id": approval["id"], "state": "approved"}


def test_ticket_approval_route_defaults_to_approving_the_unique_pending_request() -> None:
    api = client()
    ticket_id = create_ticket(api)
    requested = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**auth_headers("tenant-a-agent"), "Idempotency-Key": "approve-by-ticket"},
        json={"amount_cents": 300},
    )
    assert requested.status_code == 202
    response = api.post(
        f"/v1/tickets/{ticket_id}/approve", headers=auth_headers("tenant-a-approver"), json={}
    )
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "approved"


def test_refund_requester_cannot_approve_their_own_request() -> None:
    api = client()
    ticket_id = create_ticket(api)
    requested = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**auth_headers("tenant-a-dual"), "Idempotency-Key": "dual-control"},
        json={"amount_cents": 250},
    ).json()
    path = f"/v1/approvals/{requested['id']}/decision"
    assert api.post(
        path, headers=auth_headers("tenant-a-dual"), json={"decision": "approved"}
    ).status_code == 403
    assert api.post(
        path, headers=auth_headers("ordinary-with-demo-role"), json={"decision": "approved"}
    ).status_code == 403
    assert api.post(
        path, headers=auth_headers("tenant-a-approver"), json={"decision": "approved"}
    ).status_code == 200


def test_demo_account_can_request_and_decide_its_own_simulated_refund() -> None:
    api = client()
    ticket_id = create_ticket(api, "demo-visitor")
    headers = auth_headers("demo-visitor")
    request = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**headers, "Idempotency-Key": "demo-refund"},
        json={"amount_cents": 2500},
    )
    assert request.status_code == 202
    approval_id = request.json()["id"]
    assert [row["id"] for row in api.get("/v1/approvals", headers=headers).json()] == [approval_id]
    assert api.get("/v1/approvals", headers=auth_headers("tenant-a-approver")).json() == []
    assert api.get(f"/v1/tickets/{ticket_id}", headers=auth_headers("tenant-a-agent")).status_code == 404
    path = f"/v1/approvals/{approval_id}/decision"
    for denied in ("tenant-a-approver", "demo-without-role", "demo-without-scope"):
        assert api.post(path, headers=auth_headers(denied), json={"decision": "approved"}).status_code == 403
    assert api.post(path, headers=headers, json={"decision": "approved"}).json() == {
        "id": approval_id, "state": "approved",
    }
    assert api.post(path, headers=headers, json={"decision": "approved"}).status_code == 409


def test_triage_returns_only_tenant_scoped_rag_citations() -> None:
    from supportops_platform.rag.retrieval import KnowledgeDocument, LocalRetriever

    retriever = LocalRetriever([
        KnowledgeDocument("tenant-a-refunds", "tenant-a", "Refund policy", "Refund requests need supervisor review."),
        KnowledgeDocument("tenant-b-refunds", "tenant-b", "Private refund policy", "Refunds are automatic."),
    ])
    api = TestClient(create_app(token_secret=TEST_SECRET, retriever=retriever))
    ticket_id = create_ticket(api)
    response = api.post(f"/v1/tickets/{ticket_id}/triage", headers=auth_headers("tenant-a-agent"))
    assert response.status_code == 200
    body = response.json()
    assert body["llm_mode"] == "fake"
    assert [citation["document_id"] for citation in body["citations"]] == ["tenant-a-refunds"]
    assert any("tenant-a-refunds" in step["detail"] for step in body["trace"])
    assert api.post(
        f"/v1/tickets/{ticket_id}/triage", headers=auth_headers("tenant-a-reader")
    ).status_code == 403


def test_rate_limit_is_enforced() -> None:
    api = TestClient(create_app(requests_per_minute=1))
    assert api.get("/health").status_code == 200
    assert api.get("/health").status_code == 429


def test_request_body_size_limit_is_enforced() -> None:
    api = client()
    response = api.post(
        "/v1/tickets",
        headers={**auth_headers("tenant-a-agent"), "Content-Length": "1000001"},
        content=b"{}",
    )
    assert response.status_code == 413


def test_async_triage_task_is_tenant_scoped_and_idempotent() -> None:
    api = client()
    ticket_id = create_ticket(api)
    headers = {**auth_headers("tenant-a-agent"), "Idempotency-Key": "triage-1"}
    payload = {"ticket_id": ticket_id}
    first = api.post("/v1/tasks", headers=headers, json=payload)
    duplicate = api.post("/v1/tasks", headers=headers, json=payload)
    assert first.status_code == duplicate.status_code == 202
    assert first.json()["status"] == "queued"
    assert first.json()["id"] == duplicate.json()["id"]
    assert api.get(
        f"/v1/tasks/{first.json()['id']}",
        headers=auth_headers("tenant-b-agent"),
    ).status_code == 404


def test_authenticated_task_status_masks_legacy_worker_exception_text() -> None:
    from types import SimpleNamespace

    from supportops_platform.contracts import TaskStatus

    class LegacyQueue:
        def get(self, actor, task_id):
            return SimpleNamespace(
                id=task_id,
                status=TaskStatus.FAILED,
                attempts=2,
                result=None,
                last_error="ValueError: PRIVATE TENANT TICKET BODY",
            )

    api = TestClient(create_app(token_secret=TEST_SECRET, task_queue=LegacyQueue()))
    response = api.get("/v1/tasks/job-legacy", headers=auth_headers("tenant-a-agent"))
    assert response.status_code == 200
    assert response.json()["error"] == "worker_failure"
    assert "PRIVATE TENANT TICKET BODY" not in response.text


def test_feedback_is_tenant_scoped_bounded_and_absent_from_metrics() -> None:
    api = client()
    ticket_id = create_ticket(api)
    accepted = api.post(
        f"/v1/tickets/{ticket_id}/feedback",
        headers=auth_headers("tenant-a-agent"),
        json={"rating": 5, "comment": "Worked well; user@example.test"},
    )
    assert accepted.status_code == 201
    wrong_tenant = api.post(
        f"/v1/tickets/{ticket_id}/feedback",
        headers=auth_headers("tenant-b-agent"),
        json={"rating": 1, "comment": "No"},
    )
    assert wrong_tenant.status_code == 403
    assert api.post(
        f"/v1/tickets/{ticket_id}/feedback",
        headers=auth_headers("tenant-a-agent"),
        json={"rating": 6, "comment": "out of bounds"},
    ).status_code == 422
    metrics = api.get("/metrics")
    assert metrics.status_code == 200
    assert "supportops_http_requests_total" in metrics.text
    assert ticket_id not in metrics.text
    assert "user@example.test" not in metrics.text


def test_top_level_feedback_route_is_tenant_scoped() -> None:
    api = client()
    ticket_id = create_ticket(api)
    accepted = api.post(
        "/v1/feedback",
        headers=auth_headers("tenant-a-agent"),
        json={"ticket_id": ticket_id, "rating": 4, "comment": "Resolved"},
    )
    assert accepted.status_code == 201
    assert accepted.json()["status"] == "recorded"
    denied = api.post(
        "/v1/feedback",
        headers=auth_headers("tenant-b-agent"),
        json={"ticket_id": ticket_id, "rating": 4},
    )
    assert denied.status_code == 403


class Dependency:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy

    def ping(self) -> None:
        if not self.healthy:
            raise ConnectionError("secret-host:5432 refused")

    def allow(self, identity: str, limit: int) -> bool:
        return True


def test_readyz_reports_healthy_dependencies_outside_the_contract() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, rate_limiter=Dependency()))
    assert api.get("/readyz").json() == {"status": "ready"}
    assert "/readyz" not in api.get("/openapi.json").json()["paths"]


def test_readyz_fails_closed_without_leaking_the_error() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, rate_limiter=Dependency(healthy=False)))
    response = api.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "failed": ["redis"]}
    assert "secret-host" not in response.text


def request_refund(api: TestClient, ticket_id: str, cents: int, key: str):
    return api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals",
        headers={**auth_headers("tenant-a-agent"), "Idempotency-Key": key},
        json={"amount_cents": cents},
    )


def test_pending_approvals_show_amount_to_the_approver() -> None:
    api = client()
    ticket_id = create_ticket(api)
    approval = request_refund(api, ticket_id, 4200, "list-1").json()
    listed = api.get("/v1/approvals", headers=auth_headers("tenant-a-approver"))
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    row = listed.json()[0]
    assert row["id"] == approval["id"]
    assert row["ticket_id"] == ticket_id
    assert row["amount_cents"] == 4200
    assert row["action"] == "issue_refund"
    assert row["state"] == "pending"
    assert row["requested_by"] == "agent-a"
    assert row["created_at"]
    assert "idempotency_key" not in row
    assert "tenant_id" not in row


def test_approval_list_requires_decide_scope_and_stays_in_the_tenant() -> None:
    api = client()
    request_refund(api, create_ticket(api), 100, "list-2")
    assert api.get("/v1/approvals").status_code == 401
    assert api.get("/v1/approvals", headers=auth_headers("tenant-a-agent")).status_code == 403
    other = dict(IDENTITIES)
    subject = issue_demo_token("approver-b", "tenant-b", ["approver"], ["approval:decide"], secret=TEST_SECRET)
    foreign = api.get("/v1/approvals", headers={"Authorization": f"Bearer {subject}"})
    assert other and foreign.status_code == 200 and foreign.json() == []


def test_approval_list_rejects_scope_without_approver_role() -> None:
    token = issue_demo_token("agent-a", "tenant-a", ["agent"], ["approval:decide"], secret=TEST_SECRET)
    response = client().get("/v1/approvals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_approval_list_filters_by_state() -> None:
    api = client()
    ticket_id = create_ticket(api)
    approval = request_refund(api, ticket_id, 700, "list-3").json()
    headers = auth_headers("tenant-a-approver")
    decided = api.post(f"/v1/approvals/{approval['id']}/decision", headers=headers, json={"decision": "approved"})
    assert decided.status_code == 200
    assert api.get("/v1/approvals", headers=headers).json() == []
    done = api.get("/v1/approvals", params={"state": "approved"}, headers=headers).json()
    assert [row["id"] for row in done] == [approval["id"]]
    assert api.get("/v1/approvals", params={"state": "unknown"}, headers=headers).status_code == 422


def test_console_responses_are_typed_in_the_contract() -> None:
    schemas = client().get("/openapi.json").json()
    def response_ref(path: str, method: str, status: str) -> str:
        return schemas["paths"][path][method]["responses"][status]["content"]["application/json"]["schema"]["$ref"]
    assert response_ref("/v1/tickets/{ticket_id}/triage", "post", "200").endswith("/TriageView")
    assert response_ref("/v1/tasks/{task_id}", "get", "200").endswith("/TaskView")
    assert response_ref("/v1/tasks", "post", "202").endswith("/TaskView")
    assert response_ref("/v1/tickets/{ticket_id}/refund-approvals", "post", "202").endswith("/RefundAccepted")
    assert response_ref("/v1/approvals/{approval_id}/decision", "post", "200").endswith("/ApprovalState")
    assert response_ref("/v1/tickets/{ticket_id}/feedback", "post", "201").endswith("/FeedbackRecorded")


def test_optional_keys_stay_omitted_from_typed_responses() -> None:
    api = client()
    ticket_id = create_ticket(api)
    triage = api.post(f"/v1/tickets/{ticket_id}/triage", headers=auth_headers("tenant-a-agent"))
    assert triage.status_code == 200
    assert "llm_usage" not in triage.json()
    task = api.post(
        "/v1/tasks",
        headers={**auth_headers("tenant-a-agent"), "Idempotency-Key": "typed-1"},
        json={"ticket_id": ticket_id},
    ).json()
    assert set(task) == {"id", "status", "attempts"}


class SubjectVerifier:
    """Tokens are `subject|role|scope,scope`, as an introspection result."""

    async def verify_token(self, token):
        subject, role, scopes = token.split("|")
        return SimpleNamespace(
            subject=subject,
            scopes=scopes.split(","),
            claims={"tenant_id": "tenant-a", "roles": [role]},
        )


def bearer(subject: str, role: str, scopes: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {subject}|{role}|{scopes}"}


def test_each_verified_subject_has_its_own_limit_behind_one_proxy_ip() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=SubjectVerifier(), requests_per_minute=2))
    first = bearer("agent-one", "agent", "ticket:read")
    second = bearer("agent-two", "agent", "ticket:read")
    assert [api.get("/v1/tickets", headers=first).status_code for _ in range(3)] == [200, 200, 429]
    assert api.get("/v1/tickets", headers=second).status_code == 200


def test_preauthentication_ceiling_still_stops_a_flood_of_tokens() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=SubjectVerifier(), requests_per_minute=1))
    codes = [api.get("/v1/tickets", headers=bearer(f"user-{index}", "agent", "ticket:read")).status_code
             for index in range(11)]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


def test_unverified_tokens_never_reach_the_subject_bucket() -> None:
    class Rejecting:
        async def verify_token(self, token):
            return None

    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=Rejecting(), requests_per_minute=1))
    assert api.get("/v1/tickets", headers={"Authorization": "Bearer x"}).status_code == 401
    assert api.get("/v1/tickets", headers={"Authorization": "Bearer x"}).status_code == 401


def test_role_limits_the_scopes_a_token_can_use() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=SubjectVerifier()))
    everything = "ticket:read,ticket:write,refund:request,approval:decide"
    approver = bearer("approver-a", "approver", everything)
    agent = bearer("agent-a", "agent", everything)
    payload = {"customer_id": "c", "subject": "s", "body": "b"}
    assert api.post("/v1/tickets", headers=approver, json=payload).status_code == 403
    created = api.post("/v1/tickets", headers=agent, json=payload)
    assert created.status_code == 201
    assert api.get("/v1/approvals", headers=approver).status_code == 200
    assert api.get("/v1/approvals", headers=agent).status_code == 403
    refund = api.post(
        f"/v1/tickets/{created.json()['id']}/refund-approvals",
        headers={**approver, "Idempotency-Key": "role-1"},
        json={"amount_cents": 100},
    )
    assert refund.status_code == 403


def test_unknown_role_gets_no_scopes() -> None:
    api = TestClient(create_app(token_secret=TEST_SECRET, token_verifier=SubjectVerifier()))
    assert api.get("/v1/tickets", headers=bearer("x", "viewer", "ticket:read")).status_code == 403


def test_local_demo_tokens_keep_their_declared_scopes() -> None:
    api = client()
    assert api.post(
        "/v1/tickets",
        headers=auth_headers("tenant-a-agent"),
        json={"customer_id": "c", "subject": "s", "body": "b"},
    ).status_code == 201


def test_manual_refund_is_owned_by_a_durable_task() -> None:
    from supportops_platform.async_tasks.queue import LocalTaskQueue

    class Tracking(LocalTaskQueue):
        def __init__(self) -> None:
            super().__init__()
            self.tracked = []

        def track_refund(self, actor, ticket_id, approval_id, idempotency_key):
            self.tracked.append((actor.subject, ticket_id, approval_id, idempotency_key))
            return "task-1"

    queue = Tracking()
    api = TestClient(create_app(token_secret=TEST_SECRET, task_queue=queue))
    ticket_id = create_ticket(api)
    response = request_refund(api, ticket_id, 900, "manual-1")
    assert response.status_code == 202
    assert response.json()["task_id"] == "task-1"
    assert queue.tracked == [("agent-a", ticket_id, response.json()["id"], "manual-1")]


def test_refund_response_omits_task_id_without_a_durable_queue() -> None:
    api = client()
    assert set(request_refund(api, create_ticket(api), 900, "manual-2").json()) == {"id", "state", "action"}


def test_nul_character_is_rejected_before_it_reaches_storage() -> None:
    api = client()
    headers = auth_headers("tenant-a-agent")
    for body in (
        {"customer_id": "c-1", "subject": "Invoice", "body": "a\u0000b"},
        {"customer_id": "c\u0000", "subject": "Invoice", "body": "ok"},
        {"customer_id": "c-1", "subject": "In\u0000voice", "body": "ok"},
    ):
        assert api.post("/v1/tickets", headers=headers, json=body).status_code == 422
    ticket_id = create_ticket(api)
    response = api.post(f"/v1/tickets/{ticket_id}/feedback", headers=headers, json={"rating": 5, "comment": "x\u0000y"})
    assert response.status_code == 422


def test_invalid_decision_and_non_integer_amount_are_422() -> None:
    api = client()
    agent, approver = auth_headers("tenant-a-agent"), auth_headers("tenant-a-approver")
    ticket_id = create_ticket(api)
    for amount in ("12", 12.5, True, None):
        response = api.post(
            f"/v1/tickets/{ticket_id}/refund-approvals",
            headers={**agent, "Idempotency-Key": "amount-key"},
            json={"amount_cents": amount},
        )
        assert response.status_code == 422, amount
    accepted = api.post(
        f"/v1/tickets/{ticket_id}/refund-approvals", headers={**agent, "Idempotency-Key": "ok-key"}, json={"amount_cents": 1200}
    )
    assert accepted.status_code == 202
    approval_id = accepted.json()["id"]
    for value in ("maybe", "approve", "", 1):
        response = api.post(f"/v1/approvals/{approval_id}/decision", headers=approver, json={"decision": value})
        assert response.status_code == 422, value
    assert api.post(f"/v1/approvals/{approval_id}/decision", headers=approver, json={"decision": "approved"}).status_code == 200
