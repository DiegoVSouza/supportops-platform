# Specification

Owner, 2026-12-18: the console's ticket analysis fails (`invalid_input`) on ticket e5f9cd71; read the logs to find why. Diagnosis: `artifacts/evidence/no-evidence-039/diagnosis.md`.

## Acceptance

1. A demo-live researcher reply with empty `context` raises `NoEvidence`, before any billing or responder call.
2. The service worker finishes such a task as `succeeded` with `escalated: true`, `stop_reason: "no_evidence"`, no citations and a fixed response that names no ticket content.
3. Any other `AccountedDenied` fails the task with a fixed code by reason (`model_contract`, `budget_unavailable`, `provider_unavailable`, `retrieval_refused`, `execution_limit`), on the API allowlist. Unknown reasons stay `invalid_input`.
4. The accounted campaign client (`accounted.py` `Client`) keeps its contract unchanged: the owner-approved campaigns count an empty field as a failure.
5. Tests for 1-3; `check_fast.py` passes. Deploy to Fly only on the owner's go.
