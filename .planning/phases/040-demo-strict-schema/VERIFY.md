# Verify

Status: PASS (2026-12-18). Deployed to Fly; 3 of 3 live reruns finished.

| Check | Result | Evidence |
|---|---|---|
| Strict schema on every demo call | PASS | `tests/test_demo_live.py::test_every_call_asks_the_provider_for_the_strict_worker_schema` |
| Demo and retry-policy tests | exit 0 | `artifacts/evidence/strict-schema-040/pytest.txt` |
| check_fast | exit 0 | `artifacts/evidence/strict-schema-040/check-fast.txt` |
| Root cause | inferred from the ledger (model output is never stored) | 17:50Z run: classifier and kb_researcher settled, no third call |
| Fly rerun of ticket e5f9cd71 | 3 of 3 succeeded (handed to a support agent) | `artifacts/evidence/strict-schema-040/live-fly-rerun.txt` |
