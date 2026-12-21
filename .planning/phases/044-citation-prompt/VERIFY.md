# 044 VERIFY
- Focused tests (confirmation, campaign_execution, demo_live, corpus, specs): exit 0, `artifacts/evidence/prompt-044/focused.txt`.
- `check_fast.py`: OK, exit 0, `artifacts/evidence/prompt-044/check_fast.txt`.
- First prompt draft failed 7 tests with `input_bound`; cause fixed by shortening, tests untouched.
- Live effect on citations: PENDING. Only a `p05-confirm-v2` run can measure it, and it needs a fresh owner "go".
- Docker service gate not run.
