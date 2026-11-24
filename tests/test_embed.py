from __future__ import annotations

import numpy as np

from citeweave.embed import EMBED_DIM, embed_passages, embed_query, hash_embed


def test_hash_embed_dimension_and_norm():
    vector = hash_embed("graph neural networks")
    assert vector.shape == (EMBED_DIM,)
    assert abs(float(np.linalg.norm(vector)) - 1.0) < 1e-5


def test_hash_embed_is_deterministic():
    first = hash_embed("knowledge graph embedding")
    second = hash_embed("knowledge graph embedding")
    assert np.array_equal(first, second)


def test_hash_embed_distinguishes_texts():
    first = hash_embed("graph neural networks")
    second = hash_embed("topic models for text")
    similarity = float(np.dot(first, second))
    assert similarity < 0.99


def test_embed_passages_returns_one_vector_per_text():
    vectors = embed_passages(["first text", "second text", ""])
    assert len(vectors) == 3
    for vector in vectors:
        assert len(vector) == EMBED_DIM


def test_embed_query_matches_passage_shape():
    vector = embed_query("link prediction")
    assert len(vector) == EMBED_DIM
