# Plan

1. Add the embedder, migration 005 and the hybrid query; cover them with offline tests.
2. Author and commit the retrieval set, then run it once on a disposable pgvector container.
3. Run the fast and full gates; record evidence, ADR-011, architecture and progress.

allowed_write_paths: `.planning/phases/046-semantic-retrieval/**`, `supportops_platform/rag/**`, `supportops_platform/{persistence,service_runtime}.py`, `migrations/**`, `scripts/{seed_demo_knowledge,eval_semantic_retrieval}.py`, `tests/test_semantic_rag.py`, `evals/retrieval/**`, `artifacts/evidence/semantic-retrieval-046/**`, `pyproject.toml`, `uv.lock`, `docs/**`, `README*.md`.

forbidden_changes: live campaign datasets and reports, the fake retriever's behaviour, Fly, running demo containers.
