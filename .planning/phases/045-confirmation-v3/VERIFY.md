# 045 VERIFY
Evidence in `artifacts/evidence/confirmation-v3-045/`.
- Focused tests: exit 0 (`focused.txt`). `check_fast`: OK, exit 0 (`check_fast.txt`).
- Oracle fixture run of v3: 32/32, provenance `fixture`, exit 0 (`fixture-run.txt`). Not a live number.
- Two-session fixture test: 24 trials (96 calls) then 8 (32 calls), no `stop.json`, 128 calls total, no case repeated.
- Capacity at preparation (`capacity-at-preparation.txt`): 100 requests active, session 1 fits from 2026-12-22T19:27:12Z.
- Root guard tests: see `root-guard.txt`.
- Live effect of the prompt and the gate verdict: PENDING until the v3 sessions run and the owner authorizes.
- Docker service gate not run.

## Update 2026-12-22
The guard was corrected to count free daily requests per key (lab phase 074, `14a546b`), so `capacity_check.py` now computes per key and v3 fits one session. Re-verified: `tests/test_confirmation_split.py` (four capacity tests per key), root guard and transport tests 107 passed (`root-guard-per-key.txt`), per-key quota evidence in `per-key-quota.txt`, `capacity-per-key.txt`.
