# Verify

Status: COMPLETE. Deployed to Fly on 2026-12-22, p05 only.

| Check | Result | Evidence |
|---|---|---|
| Offline gate layers | PASS, all seven expected exit codes (exit 2: services ran separately) | `artifacts/evidence/semantic-retrieval-047/check-full-offline.txt` |
| Services gate | PASS, exit 0 | `check-services.txt` |
| Image at 2 GB, 1 CPU, no internet | exit 0; peak 683 MB in one process; `semantic-pt-v2` top 3: 38 of 40, top 1: 29; hashed 14, keywords 31; foreign-tenant results 0 | `container.txt`, `deployed-model-v2.json` |
| Fly deploy | release complete; `readyz` 200; database snapshot requested before it | lab `artifacts/evidence/fly/semantic-rag-20261222/` |
| Demo documents ingested again | the same 13 documents, all with the int8 model | `knowledge-before.txt`, `reindex-and-search.txt` |
| Live search | five probes, four expected documents found (three in Portuguese over English text), nothing from tenant B | `reindex-and-search.txt` |
| Published console, ticket to approved refund | 1 passed; worker peak 763 MB, about 1 GB available | `console-e2e.txt`, `memory-after-e2e.txt` |

Limits: this is the second run on `semantic-pt-v2`, a parity check. Answer quality with a model was not measured again. Traces from this deployment are not stored: autostart of the Jaeger app has been off since 2026-12-18, which this phase did not change.
