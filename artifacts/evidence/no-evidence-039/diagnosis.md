# Diagnosis: console ticket analysis fails with `invalid_input` (2026-12-18)

Owner report: ticket `e5f9cd71-8778-486e-a036-40dbb08b53ad` in the Fly console; task `fceb9e25-87c1-4ded-9cf1-1560597f3c1c` returned `{"status": "failed", "attempts": 1, "error": "invalid_input"}`.

- Web proxy log 13:26:52Z: `POST /v1/tasks` 202, then `GET /v1/tasks/fceb9e25...` 200. The task goes to P05, not P04.
- P05 log: no worker line names the cause. By design (phases 022/023) the worker never logs or persists exception text, so every `ValueError` becomes `invalid_input`.
- `AccountedDenied` (every demo-live denial: budget, provider, contract, retrieval) subclasses `ValueError`, so all of them read as `invalid_input`.
- Read-only query of the demo ledger (`llm_ledger`, via `fly ssh console`, `SET TRANSACTION READ ONLY`): for both attempts today (13:25:42Z and 13:26:52Z) the `classifier` call settled (504 in / 154 out tokens), the `kb_researcher` call settled (491 in / 38 and 47 out tokens), and no `billing_agent` call followed. The provider answered and was paid; the run stopped while validating the researcher's output.
- Ticket text (read-only, the owner's own E2E ticket): subject "E2E manual 1795977724288", body "Customer asked for a goodwill credit."
- The system prompt says "Refuse unsupported claims". A 38-token researcher reply fits `{"context": ""}`: the knowledge base has nothing on goodwill credits. The contract rejects an empty string (`worker_contract`), which became `invalid_input`.
- The model output itself is not stored (privacy rule), so the empty context is inferred from the token count and the stop point, not read.
- Last successful public run: 2026-11-20 (`GET /v1/demo/runs`). The ceiling is not the cause: committed 7,493 of 10,000,000 micro-USD.
