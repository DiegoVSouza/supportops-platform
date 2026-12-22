# Verify

Status: COMPLETE for local retrieval. Not enabled in the container images or on Fly.

| Check | Result | Evidence |
|---|---|---|
| Offline gate layers | PASS, all seven expected exit codes; overall exit 2 because services ran separately | `artifacts/evidence/semantic-retrieval-046/check-full-offline.txt` |
| Services gate (fake embeddings, migration 005 applied) | PASS, exit 0; stack removed | `check-services.txt`, `service-summary.json` |
| Development set, 40 questions | expected document in top 3: hashed 7, keywords 4, MiniLM hybrid 25 | `dev-minilm.json` |
| Model comparison on the development set, vectors only | top 3: MiniLM 25, mpnet 34, e5-large 33 | `dev-model-comparison.jsonl` |
| Fresh set, 40 questions, one run | top 3: hashed 14, Portuguese keywords 31, semantic hybrid 38; top 1: 8, 23, 30; foreign-tenant results 0 | `confirm-v2.json` |

Limits: fictitious documents and questions written by the assistant; the fresh questions reuse the development documents. This is retrieval only, not answer quality. The live model campaigns used the earlier retriever and were not rerun. The local model was not exercised inside the service containers.
