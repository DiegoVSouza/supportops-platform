# Spec — demo-live asks for the strict worker schema

## Problem

After phase 039 the live console still failed some analyses of ticket e5f9cd71 with `model_contract`
(2026-12-18 17:50Z). The ledger shows classifier and kb_researcher settled and no billing_agent call, so the
researcher's reply broke the worker contract. The demo client sent `response_format: json_object`, which lets the
model return any JSON object; the campaign client already sends the native strict schema (`accounted.response_format`).

## Requirements

1. Every demo-live call sends `accounted.response_format(agent)`: strict json_schema, required keys equal to the
   worker contract, no additional properties, category enum for the classifier.
2. The local validators stay unchanged; an empty research context still becomes `no_evidence`.
3. No change to budget, model, prompts or the denial-code table.

## Addendum — escalation is an outcome (2026-12-18)

Live test of the "Não consigo entrar" example ended `execution_limit`: the ledger shows three settled calls, the
billing agent returned a non-empty `escalate`, the P01 core runner stopped as `escalated`, and `run_demo_triage`
counted the short run as `incomplete_workflow`.

4. A run the runner ends as `escalated`, with every call accounted, finishes: the task succeeds with
   `escalated: true` and a fixed hand-off response when the model wrote none. Any other short run stays a failure.

## Addendum — responder input bound (2026-12-18)

The "Não consigo entrar" example still ended `execution_limit` after the escalation fix: three settled calls and no
responder reservation. Measured in the Fly container, the responder request for the live example tickets is about
3.8 KB, above the demo's 4096 - 640 byte bound, so `input_bound` stopped it before any reservation.

5. `MAX_INPUT_BYTES` for demo-live becomes 8192. The USD 10 ceiling, output cap, model and per-run token limit stay.
   Worst-case reservation per call rises with it and is still released to the actual cost on settle.
