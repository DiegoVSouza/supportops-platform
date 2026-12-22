import asyncio

import pytest

from supportops_platform.contracts import ContractError
from supportops_platform.rag.embeddings import DIMENSIONS, MODEL, configured_embedder, vector_literal
from supportops_platform.rag.retrieval import SemanticHybridRetriever


class StubEmbedder:
    model = MODEL

    def embed(self, texts):
        return [vector_literal([0.5] * DIMENSIONS) for _ in texts]


class Connection:
    def __init__(self, tenant):
        self.tenant = tenant
        self.calls = []

    async def fetch(self, *args):
        self.calls.append(args)
        return [{"tenant_id": self.tenant, "document_id": "policy", "title": "Policy",
                 "chunk_id": "policy:0", "text": "body", "score": 0.03}]


def test_embeddings_default_to_fake_and_reject_unknown_modes(monkeypatch):
    monkeypatch.delenv("P05_EMBEDDINGS", raising=False)
    assert configured_embedder() is None
    monkeypatch.setenv("P05_EMBEDDINGS", "local")
    assert configured_embedder().model == MODEL
    monkeypatch.setenv("P05_EMBEDDINGS", "cloud")
    with pytest.raises(ValueError, match="fake or local"):
        configured_embedder()


def test_semantic_query_filters_the_tenant_before_each_ranking_and_binds_the_model():
    connection = Connection("tenant-a")
    result = asyncio.run(SemanticHybridRetriever(connection, StubEmbedder()).search("tenant-a", "cobrança repetida", 2))
    sql, vector, text, tenant, top_k, model = connection.calls[0]
    assert sql.count("tenant_id = $3") == 3
    assert "embedding_model = $5" in sql
    assert vector.count(",") == DIMENSIONS - 1
    assert (text, tenant, top_k, model) == ("cobrança repetida", "tenant-a", 2, MODEL)
    assert result[0].chunk_id == "policy:0"


def test_semantic_search_rejects_a_foreign_row_even_if_the_database_returns_it():
    with pytest.raises(ContractError, match="cross-tenant"):
        asyncio.run(SemanticHybridRetriever(Connection("tenant-b"), StubEmbedder()).search("tenant-a", "reembolso"))


def test_vectors_with_the_wrong_size_or_non_finite_values_are_rejected():
    for bad in ([0.1] * (DIMENSIONS - 1), [float("nan")] * DIMENSIONS):
        with pytest.raises(ContractError, match="finite"):
            vector_literal(bad)
