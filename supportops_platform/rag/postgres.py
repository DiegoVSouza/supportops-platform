"""Native asyncpg hybrid query and bounded PostgreSQL ingestion; no placeholder shim."""

import asyncio
import asyncpg
import psycopg
from supportops_obs.instrumentation import traced_operation

from .retrieval import (
    PgVectorHybridRetriever,
    PgVectorHybridSQL,
    SemanticHybridRetriever,
    chunk_document,
)


class PostgresRetriever:
    def __init__(self, dsn, embedder=None):
        self.dsn = dsn
        self.embedder = embedder

    @traced_operation("database", name="knowledge.ingest")
    def ingest(self, document):
        chunks = chunk_document(document)
        semantic = [None] * len(chunks)
        if self.embedder:
            semantic = self.embedder.embed([f"{chunk.title}. {chunk.text}" for chunk in chunks])
        model = self.embedder.model if self.embedder else None
        with psycopg.connect(self.dsn) as conn:
            conn.execute("DELETE FROM knowledge_chunks WHERE tenant_id=%s AND document_id=%s",
                         (document.tenant_id, document.document_id))
            for chunk, vector in zip(chunks, semantic, strict=True):
                conn.execute("INSERT INTO knowledge_chunks(tenant_id,document_id,title,chunk_id,text,embedding,"
                             "semantic_embedding,embedding_model) VALUES(%s,%s,%s,%s,%s,%s::vector,%s::vector,%s)",
                             (chunk.tenant_id, chunk.document_id, chunk.title, chunk.chunk_id,
                              chunk.text, PgVectorHybridSQL.vector_literal(chunk.embedding), vector, model))
        return len(chunks)

    @traced_operation("database", name="knowledge.hybrid_search")
    def search(self, tenant_id, query, top_k=3):
        async def retrieve():
            conn = await asyncpg.connect(self.dsn, timeout=5)
            try:
                retriever = (SemanticHybridRetriever(conn, self.embedder) if self.embedder
                             else PgVectorHybridRetriever(conn))
                return await retriever.search(tenant_id, query, top_k)
            finally: await conn.close()
        return asyncio.run(retrieve())
