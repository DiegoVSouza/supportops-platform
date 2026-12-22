-- Drops the real embeddings only; text and test vectors stay.
ALTER TABLE knowledge_chunks
  DROP COLUMN IF EXISTS semantic_embedding,
  DROP COLUMN IF EXISTS embedding_model;
