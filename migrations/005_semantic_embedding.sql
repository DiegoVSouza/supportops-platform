-- Real embeddings live beside the deterministic test vector. Exact scan is enough at this corpus size.
ALTER TABLE knowledge_chunks
  ADD COLUMN IF NOT EXISTS semantic_embedding vector(768),
  ADD COLUMN IF NOT EXISTS embedding_model text;
