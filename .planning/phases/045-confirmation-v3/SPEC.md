# 045 - confirmation v3: sessions under the provider's daily request limit

## Problem
`p05-confirm-v2` stopped with 0 provider calls on `free_request_day_checkpoint`. The provider's recorded free limit is 100 requests per rolling 24 hours; a full campaign needs 128. The earlier packages budgeted tokens and cost, not requests per day.

## Change
- `SPECS["p05-confirm-v3"]`: same split as v2 (`confirm-v2`, never sent), new id, own authorization path (lab phase 073).
- Resumable sessions: the runner already skips completed trials; each session is bounded by `--max-trials` (24 trials = 96 requests).
- `scripts/capacity_check.py`: read-only, reports whether N requests fit in the rolling 24 hours and when they will. Exit 0 ready, 3 not ready. It makes no provider call.
- Root guard admits v3 only through its own committed authorization (lab).

## Out of scope
No new cases, thresholds or gate; no code that waits hours inside one process (fragile, and a killed process would leave an uncertain trial).
