# 044 PLAN
allowed_write_paths: supportops_platform/agents/accounted.py, tests/test_confirmation_split.py, docs/harness/decisions.md, .planning/phases/044-citation-prompt/**, artifacts/evidence/prompt-044/**
1. Edit the system prompt sentence (first attempt exceeded the 4096-byte bound: `input_bound`; rewritten shorter).
2. Add a regression test: every request of confirm-v1 and confirm-v2 carries the exact-bracket instruction and fits the bound.
3. Run focused tests and `check_fast`; save output.
4. Local atomic commit. No push.
