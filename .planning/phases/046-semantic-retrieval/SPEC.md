# Specification

Owner request, 2026-12-22: "seria legal o rag real mesmo que os dados sejam ficticios". Retrieval ranks with hashed-token vectors that carry no meaning. This phase adds a real embedding model behind an option.

Acceptance:

1. `P05_EMBEDDINGS=local` ingests and searches with `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions, Apache-2.0) running on the machine through FastEmbed. The default stays `fake`; tests and CI download nothing.
2. The tenant filter is inside both candidate queries, and every returned row is checked again in code.
3. Migration 005 is additive: existing rows and the fake path keep working. Rows embedded by another model are never compared.
4. A frozen Portuguese set (20 topics, two tenants with conflicting copies, 40 questions) is committed before its first run. It compares, on real PostgreSQL with pgvector: the current ranking, a Portuguese keyword ranking, and the new hybrid. Results are reported as they come out, with no tuning on this set.

Limits: fictitious documents and questions written by the assistant. This measures retrieval, not answers. The live campaigns used the earlier in-memory retriever and are not re-labelled. No provider call, deploy or paid use.
