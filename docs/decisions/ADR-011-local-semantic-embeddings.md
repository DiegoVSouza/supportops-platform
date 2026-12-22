# ADR-011: Local multilingual embeddings behind an option

## Status

Accepted. Implemented and measured locally; not enabled in the container images or on Fly.

## Context

PostgreSQL retrieval ranked with hashed-token vectors that carry no meaning. A customer who asks "o sistema caiu?" shares no word with "Indisponibilidade do serviço".

## Decision

- `P05_EMBEDDINGS=local` uses `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (768 dimensions, Apache-2.0) through FastEmbed, in process. No text leaves the machine. Install with `uv sync --extra rag`; the model download is about 1 GB on first use. The default remains `fake`.
- Meaning and exact-word ranks are combined by reciprocal rank fusion. Each candidate query filters by tenant, and the code rejects a foreign row.
- Migration 005 stores the vector and the model name beside the test vector. Rows from another model are never compared.
- No vector index: exact search is enough for this corpus and returns every tenant row. Add HNSW with iterative scans when a measured corpus needs it.

## Consequences

Existing documents must be ingested again after switching to `local`; until then only exact words match them. Deploying needs the extra and the model in the image, plus memory sized for it.
