# ADR-011: Local multilingual embeddings behind an option

## Status

Accepted. Phase 047 replaced the full model with its int8 file and added it to images built with `INSTALL_RAG=true`.

## Context

PostgreSQL retrieval ranked with hashed-token vectors that carry no meaning. A customer who asks "o sistema caiu?" shares no word with "Indisponibilidade do serviço".

## Decision

- `P05_EMBEDDINGS=local` uses the int8 file of `paraphrase-multilingual-mpnet-base-v2` (768 dimensions, Apache-2.0) through FastEmbed, in process. No text leaves the machine. Install with `uv sync --extra rag`; the first use downloads about 280 MB. The image carries the file, checks its SHA-256 and runs offline. The default remains `fake`.
- Meaning and exact-word ranks are combined by reciprocal rank fusion. Each candidate query filters by tenant, and the code rejects a foreign row.
- Migration 005 stores the vector and the model name beside the test vector. Rows from another model are never compared.
- No vector index: exact search is enough for this corpus and returns every tenant row. Add HNSW with iterative scans when a measured corpus needs it.

## Consequences

Existing documents must be ingested again after switching to `local`; until then only exact words match them. Each process that searches needs about 0.7 GB, so an API and a worker on one machine need 2 GB.
