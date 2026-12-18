# Verification

Status: PASS in local fake mode.

- `python scripts/check_full.py` exited 0, including Docker service acceptance. The gate used `P05_COMPOSE_PROJECT=p05-guided-demo-041` and wrote to `artifacts/evidence/guided-demo-041/`.
- The API regression exercises the single demo requester and decider, missing demo role, missing approval scope, cross-tenant isolation, and the existing separate-reviewer rule. A repeated decision returns a conflict.
- The P06 local Keycloak journey completed a simulated refund against this worker with the demo identity.
