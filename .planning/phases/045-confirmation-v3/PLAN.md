# 045 PLAN
allowed_write_paths: scripts/campaign_execution.py, scripts/run_live_campaign.py, scripts/capacity_check.py, tests/test_confirmation_split.py, docs/harness/decisions.md, .planning/phases/045-confirmation-v3/**, artifacts/evidence/confirmation-v3-045/**
1. Add the v3 spec and the CLI help text.
2. Add `capacity_check.py` (pure arithmetic plus a read-only reader).
3. Tests: sealed spec, two sessions that resume, no repeated case, capacity arithmetic.
4. Root guard branch and test in the lab repository (phase 073).
5. Fixture run of v3, focused tests, check_fast, root guard tests. Evidence saved.
