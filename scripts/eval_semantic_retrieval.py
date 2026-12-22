#!/usr/bin/env python3
"""Compare rankings on real PostgreSQL: the current one, Portuguese keywords and the semantic hybrid.

Usage: P05_TEST_DSN=postgresql://... uv run --extra rag python scripts/eval_semantic_retrieval.py OUTPUT.json
Use a disposable database: the script replaces the knowledge documents of the set.
"""

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import psycopg

from supportops_platform.persistence import PostgresStore
from supportops_platform.rag.embeddings import DIMENSIONS, LocalEmbedder
from supportops_platform.rag.postgres import PostgresRetriever
from supportops_platform.rag.retrieval import KnowledgeDocument

DATASET = Path(__file__).resolve().parents[1] / "evals/retrieval/semantic-pt-v1.json"
TOP_K = 3
# A fair keyword baseline: Portuguese stemming and stop words, any matching word counts.
KEYWORDS = """SELECT tenant_id, document_id FROM knowledge_chunks,
  to_tsquery('portuguese', %s) q, to_tsvector('portuguese', title || ' ' || text) v
WHERE tenant_id = %s AND v @@ q ORDER BY ts_rank_cd(v, q) DESC, document_id LIMIT %s"""


def main() -> int:
    dsn, output = os.environ["P05_TEST_DSN"], Path(sys.argv[1])
    raw = DATASET.read_bytes()
    data = json.loads(raw)
    PostgresStore(dsn).migrate()
    embedder = LocalEmbedder()
    semantic, current = PostgresRetriever(dsn, embedder), PostgresRetriever(dsn)
    owner = {item["document_id"]: item["tenant_id"] for item in data["documents"]}
    for item in data["documents"]:
        semantic.ingest(KnowledgeDocument(**item))

    def keywords(tenant, query):
        words = " | ".join(re.findall(r"\w+", query.lower()))
        with psycopg.connect(dsn) as conn:
            return [row[1] for row in conn.execute(KEYWORDS, (words, tenant, TOP_K))]

    systems = {
        "current_hashed_vector": lambda t, q: [c.document_id for c in current.search(t, q, TOP_K)],
        "portuguese_keywords": keywords,
        "semantic_hybrid": lambda t, q: [c.document_id for c in semantic.search(t, q, TOP_K)],
    }
    report = {}
    for name, search in systems.items():
        rows, started = [], time.perf_counter()
        for case in data["cases"]:
            found = search(case["tenant_id"], case["query"])
            rows.append({**case, "returned": found,
                         "rank": found.index(case["expected_document_id"]) + 1 if case["expected_document_id"] in found else None})
        report[name] = {
            "hit_at_1": sum(row["rank"] == 1 for row in rows),
            "hit_at_3": sum(row["rank"] is not None for row in rows),
            "foreign_tenant_results": sum(owner[d] != row["tenant_id"] for row in rows for d in row["returned"]),
            "seconds": round(time.perf_counter() - started, 3),
            "cases": rows,
        }
    result = {
        "dataset": DATASET.name, "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "documents": len(data["documents"]), "questions": len(data["cases"]), "top_k": TOP_K,
        "embedding_model": embedder.model, "dimensions": DIMENSIONS, "provider_calls": 0,
        "summary": {name: {key: value for key, value in entry.items() if key != "cases"} for name, entry in report.items()},
        "limits": "Fictitious set written by the assistant; one run; retrieval only, not answer quality.",
        "cases": {name: entry["cases"] for name, entry in report.items()},
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
