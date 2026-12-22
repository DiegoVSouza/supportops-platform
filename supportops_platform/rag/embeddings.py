"""Optional real embeddings, computed on this machine. The default stays the deterministic fake."""

import math
import os
import threading

from supportops_platform.contracts import ContractError

MODEL = "paraphrase-multilingual-mpnet-base-v2-int8"
REPOSITORY = "Xenova/paraphrase-multilingual-mpnet-base-v2"
MODEL_FILE = "onnx/model_quantized.onnx"
DIMENSIONS = 768


def vector_literal(vector) -> str:
    values = [float(value) for value in vector]
    if len(values) != DIMENSIONS or not all(math.isfinite(value) for value in values):
        raise ContractError(f"embedding must contain {DIMENSIONS} finite dimensions")
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"


def _load(name: str):
    """The int8 file keeps retrieval quality at about a third of the memory of the full model."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    if not any(item["model"] == name for item in TextEmbedding.list_supported_models()):
        TextEmbedding.add_custom_model(
            model=name, pooling=PoolingType.MEAN, normalization=True,
            sources=ModelSource(hf=REPOSITORY), dim=DIMENSIONS, model_file=MODEL_FILE,
        )
    return TextEmbedding(name)


class LocalEmbedder:
    """Loads the model once, on first use. Text never leaves the process."""

    model = MODEL

    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[str]:
        with self._lock:
            if self._engine is None:
                self._engine = _load(self.model)
            return [vector_literal(vector) for vector in self._engine.embed(texts)]


def configured_embedder():
    mode = os.getenv("P05_EMBEDDINGS", "fake").strip().lower()
    if mode == "fake":
        return None
    if mode == "local":
        return LocalEmbedder()
    raise ValueError("P05_EMBEDDINGS must be fake or local")
