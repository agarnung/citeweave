"""Local text embeddings.

CiteWeave computes embeddings locally: no API keys, no network at query time.
When ``fastembed`` is installed it uses the small BAAI/bge-small-en-v1.5 model
(384 dimensions); otherwise it falls back to a deterministic hashed bag-of-words
embedding so the demo still works offline. The fallback is lexical, not semantic,
and the README says so.
"""

from __future__ import annotations

import hashlib
import re

import numpy as np

EMBED_DIM = 384
MODEL_NAME = "BAAI/bge-small-en-v1.5"

_MODEL = None
_MODEL_FAILED = False


def _load_model():
    global _MODEL, _MODEL_FAILED
    if _MODEL is not None or _MODEL_FAILED:
        return _MODEL
    try:
        from fastembed import TextEmbedding

        _MODEL = TextEmbedding(model_name=MODEL_NAME)
    except Exception:
        _MODEL_FAILED = True
        _MODEL = None
    return _MODEL


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _hash_feature(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    return value % dim, (1.0 if value >> 63 else -1.0)


def hash_embed(text: str, dim: int = EMBED_DIM) -> np.ndarray:
    """Deterministic lexical embedding used when fastembed is unavailable."""

    vector = np.zeros(dim, dtype=np.float32)
    counts: dict[str, int] = {}
    for token in _tokens(text):
        counts["w:" + token] = counts.get("w:" + token, 0) + 1
        if len(token) >= 4:
            for i in range(len(token) - 3):
                gram = "c:" + token[i : i + 4]
                counts[gram] = counts.get(gram, 0) + 1
    for feature, count in counts.items():
        index, sign = _hash_feature(feature, dim)
        weight = 1.0 + np.log1p(count)
        vector[index] += sign * weight
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        vector[0] = 1.0
        norm = 1.0
    return vector / norm


def _normalize(vector) -> np.ndarray:
    array = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(array))
    if norm == 0.0:
        array = np.zeros(EMBED_DIM, dtype=np.float32)
        array[0] = 1.0
        return array
    return array / norm


def embed_passages(texts: list[str]) -> list[np.ndarray]:
    model = _load_model()
    if model is not None:
        try:
            return [_normalize(v) for v in model.embed(texts)]
        except Exception:
            pass
    return [hash_embed(text) for text in texts]


def embed_query(text: str) -> np.ndarray:
    model = _load_model()
    if model is not None:
        try:
            return _normalize(next(iter(model.query_embed([text]))))
        except Exception:
            pass
    return hash_embed(text)
