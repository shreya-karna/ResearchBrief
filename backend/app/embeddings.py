import importlib.util
import os

_model = None


def available() -> bool:
    return os.getenv("RB_EMBEDDINGS", "1") == "1" and importlib.util.find_spec("sentence_transformers") is not None


def embed(texts: list[str]):
    global _model
    import numpy as np
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(os.getenv("RB_EMBED_MODEL", "all-MiniLM-L6-v2"))
    return np.asarray(_model.encode(texts, normalize_embeddings=True), dtype="float32")
