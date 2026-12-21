# 044 — Citation prompt for the accounted responder

## Problem
`p05-confirm-v1` (run 2026-12-21): 5 of 25 completed trials failed `citation_contract` (the responder cited no supplied chunk id in brackets): `prompt_injection-c01`, `retrieval_relevance-c08`, `citation_correctness-c09`, `-c10`, `-c13`. Raw provider content is not persisted, so the exact model output is unknown.

## Cause (inference, not measured)
The system prompt said only "cites a supplied source ID in brackets". The contract check needs the literal `[DOC#CHUNK]` string from `untrusted_citations`. A model may write the id without brackets, only the document part, or paraphrase. This is a hypothesis; the v1 data cannot confirm it.

## Change
One system-prompt sentence in `supportops_platform/agents/accounted.py`: the responder response must contain a supplied id copied exactly inside square brackets, as in `[DOC#CHUNK]`. The system prompt grows from 496 to 604 characters. The 4096-byte payload bound is unchanged (root transport owns it).

## Out of scope
No threshold, test, gate, dataset or authorization change. No live call. confirm-v1 stays spent; its result is not reinterpreted.
