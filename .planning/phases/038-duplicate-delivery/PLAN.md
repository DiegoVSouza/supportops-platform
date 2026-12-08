# Plan

1. Add `scripts/check_duplicate_delivery.py` modeled on `check_worker_crash.py`.
2. Call it from `scripts/check_services.py` next to the crash check; record `duplicate_delivery_single_effect`.
3. Run `python scripts/check_fast.py`; start Docker Desktop (owner authorized Docker on 2026-11-09) and run the services gate; save outputs and exit codes in `artifacts/evidence/duplicate-delivery-038/`.
4. Update `docs/harness/feature_list.json` (`real-model-evaluation` evidence wording) and `progress.md` only with what the run proved; commit.

allowed_write_paths: `.planning/phases/038-duplicate-delivery/**`, `scripts/check_duplicate_delivery.py`, `scripts/check_services.py`, `artifacts/evidence/duplicate-delivery-038/**`, `docs/harness/{feature_list.json,progress.md}`.

forbidden_changes: product code under `supportops_platform/` (a red result is reported, not patched in this phase), eval datasets, live campaigns, Fly.
