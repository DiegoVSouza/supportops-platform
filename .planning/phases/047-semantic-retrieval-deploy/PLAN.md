# Plan

1. Switch the local embedder to the pinned int8 file; add the `INSTALL_RAG` build argument.
2. Test offline and inside the memory-limited image; run the fast and full gates.
3. Snapshot, deploy p05 only, ingest the demo documents, verify, let the stack stop at idle.

allowed_write_paths: `.planning/phases/047-semantic-retrieval-deploy/**`, `supportops_platform/rag/embeddings.py`, `Dockerfile`, `tests/test_semantic_rag.py`, `artifacts/evidence/semantic-retrieval-047/**`, `docs/**`; in the lab repo `fly/p05/fly.toml`, `docs/harness/lab-stack/fly-deployment.md`.

forbidden_changes: other Fly apps, secrets, existing volumes, live campaigns.
