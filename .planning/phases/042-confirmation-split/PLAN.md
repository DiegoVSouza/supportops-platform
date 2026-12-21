# Plan

allowed_write_paths: evals/datasets/confirm-v1/**, scripts/author_confirmation_split.py, scripts/campaign_corpus.py, scripts/campaign_execution.py, scripts/run_live_campaign.py, tests/test_confirmation_split.py, docs/harness/decisions.md, docs/harness/progress.md, .planning/phases/042-confirmation-split/**, artifacts/evidence/confirmation-042/**; lab root (own phase): scripts/harness/live_free_account.py, scripts/harness/test_live_free_account.py, .planning/llm-live-readiness/phases/071-p05-confirmation-campaign/**

1. Tests first: dataset shape, no reuse of seen ids, inputs, source groups or derived corpora; oracle, null model, schema-refusal and other-refusal runs; gate arithmetic; CLI fixture run.
2. Generate the split; extend the corpus builder, the executor spec, the gate and the CLI stage.
3. Root guard branch and test for `p05-confirm-v1`.
4. Run P05 fast gate and the locked fake gate; save command, output and exit code under `artifacts/evidence/confirmation-042/`.
5. Prepare the authorization package (root phase 071). Stop before any provider call.
