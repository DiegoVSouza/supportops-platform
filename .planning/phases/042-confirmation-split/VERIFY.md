# Verification

Status: PASS for the local preparation. Live run: NOT AUTHORIZED, no provider call made, so model quality stays PENDING.

- [x] `tests/test_confirmation_split.py` plus the campaign test files: exit 0 (`artifacts/evidence/confirmation-042/focused-tests.txt`).
- [x] `python scripts/check_fast.py`: exit 0 (`check-fast.txt`).
- [x] `check_full.py --skip-services`: 295 passed, 2 skipped; exit 2 = INCOMPLETE by design because Docker service integration was omitted (`check-full-skip-services.txt`). The service gate was not rerun; this phase touches only evaluation scripts and the dataset.
- [x] Oracle fixture run: 32/32, gate PASS, provenance `fixture` (`oracle-fixture-run.txt`, `oracle-fixture-report.json`). Fixture numbers never count as live. The null model fails the rate gate in `test_null_model_fails_the_rate_gate`.
- [x] Root guard `scripts/harness/test_live_free_account.py`: 78 passed (new test for `p05-confirm-v1`).
- [x] live-v1 dataset hash unchanged (test `test_live_v1_dataset_is_untouched`).
- [ ] Live confirmation run: PENDING owner authorization (lab root phase 071).
