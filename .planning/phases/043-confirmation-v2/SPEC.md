# Specification

`p05-confirm-v1` stopped INCOMPLETE (25 of 32 trials, 20 passed, stop before `prompt_injection-c02` with `uncertain_or_invalid_attempt` and no provider call, cause not recorded). It is spent and is not replayed. This phase prepares what the next attempt needs, without a provider call:

1. **Diagnostic.** A stop caused by a generic exception in the accounted client records `client_exception` in `stop.json`: the exception class name and, only if the text is a fixed lowercase reason word, that word. Never message text or provider content.
2. **Second fresh split.** `evals/datasets/confirm-v2/`: 32 new synthetic cases (8 per model-generated family, ids `-dNN`) sharing no id, source group, input or derived corpus (plan, unit, question) with live-v1 or confirm-v1. The generator takes `--version v2`; confirm-v1 files stay byte-identical (its hash is frozen in a recorded manifest).
3. **Campaign.** `p05-confirm-v2`, 128-call ceiling, single use, own authorization at lab `.planning/llm-live-readiness/phases/072-p05-confirmation-campaign-v2/AUTHORIZATION.json`, same gate and same schema-refusal grading as v1.

## Candidate

Unchanged. The v1 failures were five `citation_contract` stops (the model cited no supplied chunk); raw provider content is not persisted, so there is no evidence for a prompt change, and a guess would be untestable. If a change is wanted later it is a separate phase with regression tests, and v2 stays unseen until it is frozen.

## Out of scope

Any provider call, the authorization file, P01 and P02.
