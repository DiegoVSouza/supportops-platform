# Verify

Status: LOCAL PASS for the escalation addendum (2026-12-18); Fly rerun PENDING.

| Check | Result | Evidence |
|---|---|---|
| Strict schema on every demo call | PASS | `tests/test_demo_live.py::test_every_call_asks_the_provider_for_the_strict_worker_schema` |
| Demo and retry-policy tests | exit 0 | `artifacts/evidence/strict-schema-040/pytest.txt` |
| check_fast | exit 0 | `artifacts/evidence/strict-schema-040/check-fast.txt` |
| Root cause | inferred from the ledger (model output is never stored) | 17:50Z run: classifier and kb_researcher settled, no third call |
| Fly rerun of ticket e5f9cd71 | 3 of 3 succeeded (handed to a support agent) | `artifacts/evidence/strict-schema-040/live-fly-rerun.txt` |
| Escalation addendum: demo run ends early on escalate; service finishes it as handed to a person | PASS | `tests/test_demo_live.py::test_a_billing_escalation_finishes_the_run_early_instead_of_failing_it`, `tests/test_service_retry_policy.py::test_an_escalated_run_finishes_as_handed_to_a_person`, `artifacts/evidence/strict-schema-040/pytest-escalation.txt`, `check-fast-escalation.txt` |
| Input bound addendum: responder with full earlier outputs and three citations fits | red at 4096, PASS at 8192 | `artifacts/evidence/strict-schema-040/red-input-bound-4096.txt`, `pytest-input-bound.txt`, `check-fast-input-bound.txt` |
