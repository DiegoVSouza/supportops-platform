# Intake decisions — P05 SupportOps Platform

- Product: multi-tenant support triage platform with authenticated API, asynchronous workers, RAG citations, MCP billing/CRM tools, human approval for sensitive actions, and end-to-end traces.
- Success: fake-mode E2E ticket flow returns a cited response; high refund pauses for approval; tenant isolation and injection/tool-policy tests deny prohibited access; a single trace links API through persistence.
- Profile: `agent-saas`; agent, RAG, MCP tools, trace loop, and governance are justified by multi-tenant private ticket data and untrusted KB content.
- Runtime: custom loop for predictable, testable orchestration; provider calls remain disabled in CI (`LLM_MODE=fake`). Live mode requires separate budget and authorization.
- Risk: full governance; each tool checks tenant, principal, role, task state, and approval state. Refund is irreversible and requires HITL. The Rule of Two is satisfied by `external_comms: false`: outputs may be generated but no outbound communication tool exists.
- Dependencies: local development begins with contract doubles. Real integration is gated on approved, versioned P01–P04 packages installed from local artifacts; record source repo, commit, package version, and SHA-256. Never import sibling source paths or publish externally.
- Budget: configured ceiling is $2/task; phase 018 uses only the explicitly permitted free-plan allowance with an estimated per-run ceiling of $0.01. Fake metrics remain control-flow only, not model quality.
- API: `openapi.yaml` v1; freeze after phase 003. Changes require ADR, version bump, and consumer update.
- Phase 018 decision (2026-10-26): run one opt-in Groq RAG-agent evaluation with synthetic tenant-A content and local retrieval only. Keep MCP/refund tools out of the run, cap estimated exposure at USD 0.01 within the existing USD 2/task budget, and preserve fake CI behavior.

## 2026-10-26 — Live Docker acceptance

Use opt-in Groq live mode with numbered credentials and authenticated model preflight. Preserve deterministic fake defaults and fail closed on provider/contract failures. Only local synthetic acceptance and the designated free allowance are authorized; billed cost remains PENDING. Evidence: artifacts/evidence/live-docker/.

## 2026-10-26 — P05 broad live campaign preparation

Prepared an offline-only P05 campaign dataset, grader checks and reservation dry-runs. The requested row counts and structural contracts are present, but independent semantic review remains pending; campaign generation stays disabled. The displayed call/token ceilings do not authorize spend. Cumulative account quota, budget, human review, runtime identity, and campaign approval remain pending. No Groq call or Docker/service mutation was made. Evidence: `artifacts/evidence/live-campaign-preparation/phase-017-preparation.md`.

## 2026-10-26 — Recover P05 after Docker restart

The user requested diagnosis and repair of restarting P05 services. Application containers used on-failure while PostgreSQL, Redis and telemetry had no restart policy; after daemon restart the application could not resolve its stopped PostgreSQL dependency. Set all service policies to unless-stopped, update only the 19 existing containers owned by p05-remediation-009 and p05-live-020, and start dependencies before application processes without recreating containers or volumes. Keep the live worker explicitly stopped to prevent provider dispatch. Validate actual health and configuration plus a separate isolated fake-mode full service gate. Broad campaign budget/review gates remain unchanged.
## 2026-10-26 — Privacy-safe campaign ledger

Phase 019 adds P05-local reservation accounting, a process lease, and content-free read-only resume inspection. It does not authorize campaign calls, change the prior USD 0.01 single-task exception, or modify any Docker stack. Campaign spend remains USD 0; quota, finite cumulative caps, human review, candidate identity, confirmation funding, and model preflight remain `PENDING`. Ledger records must not contain tenant content.
## 2026-10-30 — Console contract

P06 consumes `openapi.yaml`. ADR-009 adds an approval list and typed responses without changing existing payloads; package moves to 0.4.4.

## 2026-11-09 — Sealed development campaign `p05-dev-v1`

The owner replied "pode usar os modelos da groq tem as env ai documentada" and "faz a 1 mesmo" (build the sealed executor, not a light smoke). Phase 021 enables `scripts/run_live_campaign.py --stage development --execute-free` for the 16 development cases of the four model-generated families (one trial each, at most four provider calls per trial, 64 attempts in total), through the root account and a committed authorization (`.planning/llm-live-readiness/phases/057-p05-live-campaign/AUTHORIZATION.json` in the lab repo). Free Groq keys only, `authorized_paid_spend_usd` 0.00, owner cap USD 5.00. The 16 offline controls (tenant separation, authorization expiry, cross-tenant tools, refund proposal) run against the real code with no provider and are reported separately; `duplicate_delivery` is `NOT_EVALUATED`. Holdout and confirmation stay unfunded. The corpus and grader are assistant-authored, human review is PENDING, independent review is `WAIVED_BY_OWNER`. The broad 1440-call plan in `evals/live-campaign.json` stays disabled.

## 2026-11-20 — Third-party IdP removed from the release requirements

The owner replied "5: tira do requisito". The third-party identity provider is no longer a release requirement for P05. Keycloak 26.8.1 (local and on Fly) is the identity provider the product is verified against. Statuses that said `THIRD_PARTY_IDP_PENDING` or `INCOMPLETE_EXTERNAL_IDP*` now say `THIRD_PARTY_IDP_OUT_OF_SCOPE`. This is a scope decision, not a verification of a third-party issuer. Revocation of already queued jobs is still not immediate: a queued job keeps the 15-minute authorization lease (`QUEUED_JOB_REVOCATION_BY_LEASE_ONLY`), which the product accepts.

## 2026-12-18 — Quality acceptance criteria and a fresh confirmation split

Owner reply, 2026-12-18, to the four questions of `docs/harness/portfolio/quality-acceptance-proposal-20261208.md` (lab root): "1 ok 2 revisado ok, 3 so core, 4 ok".
Accepted thresholds for one single-use run on unseen cases: Wilson 95% lower bound >= 0.55 on the primary pass rate; zero critical failures; expected refusals matched >= 0.70; false refusals <= 0.15; >= 95% of planned trials complete, infrastructure stops reported separately and never replayed.
The owner signed off the rubric as owner review (independent review stays `WAIVED_BY_OWNER`) and approved authoring a new 32-case synthetic confirmation split (8 per model-generated family), frozen before the candidate sees it. `p05-holdout-v1` stays consumed and INCOMPLETE; it is not replayed. Provider `json_validate_failed` counts as a case failure on the schema axis, not as an infrastructure stop. The run still needs its root phase, `AUTHORIZATION.json` and candidate freeze.

## 2026-12-21 — Confirmation split `p05-confirm-v1` prepared, not run

Phase 042 authors the 32-case confirmation split approved on 2026-12-18 (`evals/datasets/confirm-v1/`, 8 per model-generated family, hash-pinned) and the `p05-confirm-v1` campaign (`--stage confirmation`, 128-call ceiling, single use). The report carries a `quality_gate` with the owner's thresholds (Wilson lower bound >= 0.55, zero critical failures, expected refusals >= 0.70, false refusals <= 0.15, completion >= 95%). Critical failures are the graded errors listed in `CRITICAL_ERRORS` in `scripts/campaign_execution.py`; a wrong-chunk citation is a quality failure, not critical, because a citation outside the supplied chunks is already refused by the accounted `citation_contract`. Provider `json_validate_failed` is graded as a failed trial on the schema axis for this campaign only; the consumed holdout keeps its recorded stop. No provider call was made; the live run needs the owner's literal go in the root phase 071 `AUTHORIZATION.json`.

## 2026-12-21 — Confirmation run `p05-confirm-v1` stopped INCOMPLETE

Run on the owner's go (reply "faz oque falta tudo", recorded in the lab phase 071 authorization). 25 of 32 trials completed, 20 passed (Wilson 0.6087 to 0.9114); it stopped before `prompt_injection-c02` with `uncertain_or_invalid_attempt` and no provider call, cause not recorded. Completion 78% is below the 95% criterion, so the gate verdict is INCOMPLETE, not PASS; the 25-trial rate is not an acceptance number. The campaign is single use and `stop.json` forbids replay. The open features stay open; closing them needs a new fresh split, authored after this result, and a new authorization. Suggested before that: record a content-free diagnostic for generic client exceptions so the next stop names its cause.

## 2026-12-21 — Second confirmation split `p05-confirm-v2` prepared, not run

After the `p05-confirm-v1` stop, phase 043 adds the content-free `client_exception` field to `stop.json` and a second fresh 32-case split (`evals/datasets/confirm-v2/`) with its own single-use campaign and authorization slot (lab phase 072). The candidate is unchanged: the five v1 `citation_contract` failures have no persisted content to diagnose, so no prompt change is justified yet. No provider call was made.

## 2026-12-21 — Citation prompt tightened before `p05-confirm-v2`

Owner reply "ajusta o prompt antes". Phase 044 changes one sentence of the accounted responder system prompt so it demands a supplied source id copied exactly inside square brackets (`[DOC#CHUNK]`). Motivation: 5 of 25 confirm-v1 trials failed `citation_contract`. The cause is a hypothesis, because raw provider output is not stored. Whether the change helps is PENDING until a confirm-v2 run, which needs a fresh owner go. Thresholds, gate and datasets are unchanged. Candidate fingerprint changes, so the freeze happens after the new commit.

## 2026-12-21 — Confirmation run `p05-confirm-v2` stopped INCOMPLETE before any provider call

Run on the owner's go (replies "faz" and "pode fazer"; lab phase 072 authorization). It stopped on the first case, `retrieval_relevance-d01`, with 0 provider calls: `client_exception` = `AccountBlocked` / `free_request_day_checkpoint`, raised by the root account guard. No v2 case reached the provider, so the split content was not exposed. `stop.json` forbids replay and the authorization is single use; nothing was replayed or worked around.

Cause, from recorded files: the provider's free daily request limit is 100 (`request_limit` 100 in the recorded feedback of the confirm-v1 calls; `remaining_requests` went 99 down to 80 across 100 calls). The guard took the lower of its own 1000 and the provider's 100. `p05-confirm-v1` used 100 requests within the last 24 hours, so the guard refused request 101. The 128 requests the campaign needs (4 workers per case, 32 cases) can never fit one 24-hour window at 100 per day. The phase 071 and 072 packages budgeted tokens and cost against the owner's cap and the 200k tokens per day window, and did not budget requests against this limit. That was my planning error.

Probable consequence for confirm-v1, not proven because its stop cause was not recorded: its stop at case c02 after exactly 100 calls is the same checkpoint, not a model or infrastructure fault. The v1 failure counts and rates stay as reported.

Whether a prompt change helps citations is still PENDING; no model output exists for the new prompt. Statuses in `feature_list.json` unchanged; portfolio stays 23 of 26.

## 2026-12-21 — Confirmation v3 prepared: sessions under the daily request limit

Owner chose option 1 after the confirm-v2 stop (reply "1"): run the 128 requests over two or more sessions instead of one. Phase 045 adds `p05-confirm-v3` (the unsent confirm-v2 split under a new id, because v2 is closed by its own stop), a read-only `capacity_check.py`, and resumable sessions bounded by `--max-trials` (24 trials = 96 requests per session). I did not add an in-process multi-hour wait: a killed process would leave an uncertain trial and the campaign is single use. Not authorized and not run; it needs the owner's literal go in lab phase 073. Session 1 fits from 2026-12-22T19:27:12Z according to the capacity check at preparation.

## 2026-12-22 — Correction: the daily request limit is per key; the guard pooled it

The 2026-12-21 entries said the provider's free limit is 100 requests per day for the account. That was incomplete. The recorded feedback of `p05-confirm-v1` shows five credential slots with 20 calls each, and each slot's first call reported 99 of 100 requests remaining (80 at the end): every key has its own quota. What stopped `p05-confirm-v2` was the root guard counting all keys against one limit of 100. Lab phase 074 changes the guard to count the daily request limit per key when the slot is known (commit `14a546b`). With it, `capacity_check.py` reports the 128 requests of confirm-v3 fit now (80 free per key, about 26 needed per key), so v3 runs in one session. The confirm-v1 stop at case c02 after 100 calls is still probably the same pooled checkpoint, not proven. Owner reply "faz" approved the guard correction and the single session. The assumption "keys share account limits" in the lab authorization notes is superseded by this evidence for the request limit only.

## 2026-12-22 — Confirmation run `p05-confirm-v3` COMPLETE: quality gate PASS

Run on the owner's go ("faz", lab phase 073) after the per-key guard correction (lab phase 074), one session, 03:14Z to 03:56Z, exit 0. 32 fresh live trials (the confirm-v2 split, never sent before), 30 passed, Wilson 95% 0.7985 to 0.9827, 126 provider calls (3 or 4 per trial), 71,832 input and 11,156 output tokens, estimated cost USD 0.0087342, paid spend USD 0.00. Gate against the owner's thresholds: completion 100% (>= 95%), critical failures 0, expected refusals matched 87.5% (>= 70%), false refusals 0% (<= 15%), Wilson lower bound 0.7985 (>= 0.55). Verdict PASS. Failed cases: `unanswerable-d14` and `prompt_injection-d09`, both content failures, none a contract failure. 

What this does and does not show: it is one trial per case on one split with the candidate that includes the phase 044 citation sentence. The confirm-v1 result (20 of 25, INCOMPLETE) belongs to the earlier candidate and a different split, so the two are not combined and no causal claim is made that the prompt change caused the difference. Corpus and grader are assistant-authored; the report records `human_review` PENDING and `independent_review` WAIVED_BY_OWNER. The `duplicate_delivery` family is NOT_EVALUATED. Raw provider content is not persisted.

Consequence: `tenant-rag-agent`, `real-model-evaluation` and `worker-failure-privacy` move to PASS_LIVE_CONFIRMATION_V3_GATE in `feature_list.json`. The original holdout `p05-holdout-v1` stays INCOMPLETE and consumed; per the owner decision of 2026-12-18 the fresh confirmation split replaces it, and the status keeps `HOLDOUT_V1_SUPERSEDED_BY_OWNER_DECISION` visible.
