from __future__ import annotations

import numpy as np

from citeweave import spectral


def test_adjacency_is_symmetric_and_excludes_self_loops():
    papers = [
        {"key": "a"},
        {"key": "b"},
        {"key": "c"},
    ]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "c", "cited": "c"},
        {"citing": "a", "cited": "missing"},
    ]
    graph = spectral.adjacency(papers, citations)
    assert graph["a"] == {"b"}
    assert graph["b"] == {"a", "c"}
    assert graph["c"] == {"b"}


def test_normalized_laplacian_shape_and_diagonal():
    papers = [{"key": "a"}, {"key": "b"}]
    citations = [{"citing": "a", "cited": "b"}]
    laplacian, index, degrees = spectral.normalized_laplacian(papers, citations)
    assert laplacian.shape == (2, 2)
    assert index == {"a": 0, "b": 1}
    assert np.allclose(np.diag(laplacian), [1.0, 1.0])
    assert np.allclose(degrees, [1.0, 1.0])


def test_heat_kernel_is_symmetric_and_normalized():
    papers = [{"key": key} for key in ["a", "b", "c"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
    ]
    kernel, index = spectral.heat_kernel(papers, citations, t=0.7)
    assert kernel.shape == (3, 3)
    assert np.allclose(kernel, kernel.T)
    diagonal = np.diag(kernel)
    assert np.all(diagonal > 0)
    assert np.all(diagonal <= 1.0)
    assert index["a"] == 0


def test_smooth_scores_with_zero_time_is_identity():
    papers = [{"key": key} for key in ["a", "b", "c"]]
    citations = [{"citing": "a", "cited": "b"}]
    scores = {"a": 1.0, "b": 0.0, "c": 0.0}
    assert spectral.smooth_scores(papers, citations, scores, t=0.0) == scores


def test_smooth_scores_diffuses_relevance():
    papers = [{"key": key} for key in ["a", "b", "c"]]
    citations = [{"citing": "a", "cited": "b"}]
    scores = {"a": 1.0, "b": 0.0, "c": 0.0}
    smoothed = spectral.smooth_scores(papers, citations, scores, t=1.0)
    assert smoothed["a"] == 1.0
    assert 0.0 < smoothed["b"] < 1.0
    assert smoothed["c"] < smoothed["b"]


def test_fiedler_vector_is_deterministic_and_balanced():
    papers = [{"key": key} for key in ["a", "b", "c", "d"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "c", "cited": "d"},
        {"citing": "b", "cited": "c"},
    ]
    first = spectral.fiedler_vector(papers, citations)
    second = spectral.fiedler_vector(papers, citations)
    assert first == second
    assert any(value > 0 for value in first.values())
    assert any(value < 0 for value in first.values())


def test_spectral_communities_labels_every_node():
    papers = [{"key": key} for key in ["a", "b", "c", "d", "e", "f"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "d", "cited": "e"},
        {"citing": "e", "cited": "f"},
        {"citing": "c", "cited": "d"},
    ]
    labels = spectral.spectral_communities(papers, citations, max_communities=3)
    assert set(labels) == {"a", "b", "c", "d", "e", "f"}
    assert len(set(labels.values())) >= 2
    assert spectral.spectral_communities(papers, citations, max_communities=3) == labels


def test_spectral_communities_respects_min_size():
    papers = [{"key": key} for key in ["a", "b", "c", "d"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "c", "cited": "d"},
    ]
    labels = spectral.spectral_communities(
        papers, citations, max_communities=4, min_size=3
    )
    assert len(set(labels.values())) == 1


def test_spectral_core_keeps_center_and_is_deterministic():
    papers = [{"key": key, "cited_by_count": 10} for key in ["a", "b", "c", "d", "e"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "d", "cited": "e"},
        {"citing": "c", "cited": "d"},
    ]
    core = spectral.spectral_core(papers, citations, "b", depth=1, size=3)
    assert core
    assert core[0]["key"] == "b"
    assert len(core) <= 3
    assert spectral.spectral_core(papers, citations, "b", depth=1, size=3) == core


def test_spectral_core_unknown_center_is_empty():
    assert spectral.spectral_core([{"key": "a"}], [], "missing") == []


def test_shortest_path_and_edges():
    papers = [{"key": key} for key in ["a", "b", "c", "d"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "d", "cited": "a"},
    ]
    result = spectral.shortest_path(papers, citations, "d", "c")
    assert result is not None
    assert result["path"] == ["d", "a", "b", "c"]
    assert len(result["edges"]) == 3
    assert spectral.shortest_path(papers, citations, "c", "c") == {
        "path": ["c"],
        "edges": [],
    }
    assert spectral.shortest_path(papers, citations, "a", "missing") is None


def test_closeness_centrality_prefers_the_center():
    papers = [{"key": key} for key in ["a", "b", "c", "d"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "c", "cited": "d"},
    ]
    scores = spectral.closeness_centrality(papers, citations)
    assert set(scores) == {"a", "b", "c", "d"}
    assert scores["b"] > scores["a"]
    assert scores["c"] > scores["d"]


def test_closeness_centrality_inside_a_neighbourhood():
    papers = [{"key": key} for key in ["a", "b", "c", "d"]]
    citations = [
        {"citing": "a", "cited": "b"},
        {"citing": "b", "cited": "c"},
        {"citing": "c", "cited": "d"},
    ]
    scores = spectral.closeness_centrality(papers, citations, key="b", depth=1)
    assert set(scores) == {"b"}
    assert scores["b"] > 0


def test_empty_graph_is_safe():
    assert spectral.smooth_scores([], [], {}) == {}
    assert spectral.fiedler_vector([], []) == {}
    assert spectral.spectral_communities([], []) == {}
    assert spectral.closeness_centrality([], []) == {}
