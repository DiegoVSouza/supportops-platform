"""Optional real embeddings, computed on this machine. The default stays the deterministic fake."""

import math
import os
import threading

from supportops_platform.contracts import ContractError

MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
DIMENSIONS = 768


def vector_literal(vector) -> str:
    values = [float(value) for value in vector]
    if len(values) != DIMENSIONS or not all(math.isfinite(value) for value in values):
        raise ContractError(f"embedding must contain {DIMENSIONS} finite dimensions")
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"


class LocalEmbedder:
    """Loads the model once, on first use. Text never leaves the process."""

    model = MODEL

    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[str]:
        with self._lock:
            if self._engine is None:
                from fastembed import TextEmbedding

                self._engine = TextEmbedding(self.model)
            return [vector_literal(vector) for vector in self._engine.embed(texts)]


def configured_embedder():
    mode = os.getenv("P05_EMBEDDINGS", "fake").strip().lower()
    if mode == "fake":
        return None
    if mode == "local":
        return LocalEmbedder()
    raise ValueError("P05_EMBEDDINGS must be fake or local")
