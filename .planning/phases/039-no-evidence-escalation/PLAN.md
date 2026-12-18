# Plan

1. `agents/accounted.py`: `NoEvidence`, `DENIAL_CODES`, `denial_code`.
2. `agents/demo_live.py`: raise `NoEvidence` for an empty researcher context.
3. `service_runtime.py`: finish `NoEvidence` as escalated; map other denials through `denial_code`.
4. `async_tasks/failures.py`: add the five codes to the allowlist.
5. Tests in `tests/test_demo_live.py`, `tests/test_service_retry_policy.py`; evidence in `artifacts/evidence/no-evidence-039/`.
6. Owner go: `ops/fly/deploy.ps1 -Action Deploy -Only p05`; re-run the analysis on ticket e5f9cd71.

allowed_write_paths: the files above, `.planning/phases/039-no-evidence-escalation/**`, `artifacts/evidence/no-evidence-039/**`.
