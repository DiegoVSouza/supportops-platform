# Plan

allowed_write_paths: evals/datasets/confirm-v2/**, scripts/author_confirmation_split.py, scripts/campaign_execution.py, scripts/run_live_campaign.py, tests/test_confirmation_split.py, docs/harness/decisions.md, .planning/phases/043-confirmation-v2/**, artifacts/evidence/confirmation-v2-043/**; lab root: scripts/harness/live_free_account.py, scripts/harness/test_live_free_account.py, .planning/llm-live-readiness/phases/072-p05-confirmation-campaign-v2/**

1. Tests first: stop diagnostic (type only, no message), v2 freshness against live-v1 and confirm-v1, v2 spec, generator check for both versions.
2. Implement generator version, runner dataset selection, `exception_diagnostic`, v2 spec; root guard branch and test.
3. Save focused test, fast-gate and oracle-fixture evidence. Stop before any provider call.
