"""Spectral graph methods for the citation graph.

This module is the scientific contribution of CiteWeave. It reuses the ideas of
the author's knowledge-graph exploration work (spectral filtering, heat flow,
Fiedler vectors, community detection and graph distances) and applies them to a
citation graph in a way that changes the product, not just the demo:

* **Heat-kernel retrieval.** The hybrid relevance scores are diffused over the
  citation graph with the heat kernel ``exp(-t L)`` of the normalized Laplacian.
  The result is a graph-aware ranking that rewards papers connected to relevant
  papers, not only papers whose text matches.
* **Fiedler communities.** The second eigenvector of the normalized Laplacian
  splits the graph into coherent research communities.
* **Fiedler core.** The same eigenvector selects the papers that define the
  principal split of a citation neighbourhood, which is how a dense
  neighbourhood is simplified without losing its structure.
* **Graph distances.** BFS shortest paths, closeness centrality and a citation
  path between two papers. For unweighted citation graphs, BFS is the unweighted
  Johnson special case.

Everything is deterministic and runs in-process with numpy. No network, no model,
no external service.
"""

from __future__ import annotations

import math

import numpy as np


def _keys(papers: list[dict]) -> list[str]:
    return [paper["key"] for paper in papers]


def _index(papers: list[dict]) -> dict[str, int]:
    return {paper["key"]: index for index, paper in enumerate(papers)}


def adjacency(papers: list[dict], citations: list[dict]) -> dict[str, set[str]]:
    """Undirected citation adjacency, self-loops excluded."""

    graph = {paper["key"]: set() for paper in papers}
    for citation in citations:
        citing = citation.get("citing")
        cited = citation.get("cited")
        if citing not in graph or cited not in graph or citing == cited:
            continue
        graph[citing].add(cited)
        graph[cited].add(citing)
    return graph


def adjacency_matrix(papers: list[dict], citations: list[dict]) -> tuple[np.ndarray, dict[str, int]]:
    index = _index(papers)
    size = len(papers)
    matrix = np.zeros((size, size), dtype=np.float64)
    for citation in citations:
        citing = index.get(citation.get("citing"))
        cited = index.get(citation.get("cited"))
        if citing is None or cited is None or citing == cited:
            continue
        matrix[citing, cited] += 1.0
        matrix[cited, citing] += 1.0
    return matrix, index


def normalized_laplacian(
    papers: list[dict], citations: list[dict]
) -> tuple[np.ndarray, dict[str, int], np.ndarray]:
    matrix, index = adjacency_matrix(papers, citations)
    degrees = matrix.sum(axis=1)
    inverse = np.zeros_like(degrees)
    positive = degrees > 0
    inverse[positive] = 1.0 / np.sqrt(degrees[positive])
    laplacian = np.eye(len(papers)) - (inverse[:, None] * matrix * inverse[None, :])
    return laplacian, index, degrees


def heat_kernel(
    papers: list[dict], citations: list[dict], t: float = 1.0
) -> tuple[np.ndarray, dict[str, int]]:
    """The heat kernel ``exp(-t L)`` of the normalized Laplacian."""

    laplacian, index, _ = normalized_laplacian(papers, citations)
    if not len(papers):
        return np.zeros((0, 0)), index
    eigenvalues, eigenvectors = np.linalg.eigh(laplacian)
    kernel = eigenvectors @ np.diag(np.exp(-t * eigenvalues)) @ eigenvectors.T
    return kernel, index


def smooth_scores(
    papers: list[dict],
    citations: list[dict],
    scores: dict[str, float],
    t: float = 1.0,
) -> dict[str, float]:
    """Diffuse relevance scores over the citation graph with the heat kernel.

    ``t`` is the diffusion time: 0 returns the original scores, larger values
    reward papers that are connected to relevant papers. The output is min-max
    normalized to ``[0, 1]`` so it can be shown next to the hybrid scores.
    """

    if not papers:
        return {}
    if t <= 0:
        return {paper["key"]: float(scores.get(paper["key"], 0.0)) for paper in papers}
    kernel, index = heat_kernel(papers, citations, t=t)
    vector = np.zeros(len(papers), dtype=np.float64)
    for key, value in scores.items():
        position = index.get(key)
        if position is not None:
            vector[position] = float(value)
    smoothed = kernel @ vector
    low = float(smoothed.min())
    high = float(smoothed.max())
    if high > low:
        smoothed = (smoothed - low) / (high - low)
    else:
        smoothed = np.zeros_like(smoothed)
    return {
        paper["key"]: float(smoothed[index[paper["key"]]]) for paper in papers
    }


def fiedler_vector(
    papers: list[dict], citations: list[dict]
) -> dict[str, float]:
    """The second eigenvector of the normalized Laplacian, by ``eigh``."""

    if len(papers) < 2:
        return {paper["key"]: 0.0 for paper in papers}
    laplacian, index, _ = normalized_laplacian(papers, citations)
    _, eigenvectors = np.linalg.eigh(laplacian)
    return {
        paper["key"]: float(eigenvectors[index[paper["key"]], 1])
        for paper in papers
    }


def spectral_communities(
    papers: list[dict],
    citations: list[dict],
    max_communities: int = 6,
    min_size: int = 3,
) -> dict[str, int]:
    """Recursive Fiedler bisection of the normalized Laplacian.

    The largest community is split by the sign of its Fiedler vector until
    ``max_communities`` is reached or no split keeps both sides at ``min_size``.
    Deterministic: ties are broken by key.
    """

    keys = _keys(papers)
    if not keys:
        return {}
    matrix, _ = adjacency_matrix(papers, citations)
    degrees = matrix.sum(axis=1)
    inverse = np.zeros_like(degrees)
    positive = degrees > 0
    inverse[positive] = 1.0 / np.sqrt(degrees[positive])
    laplacian = np.eye(len(papers)) - (inverse[:, None] * matrix * inverse[None, :])

    communities: list[list[int]] = [list(range(len(papers)))]
    max_communities = max(1, int(max_communities))
    min_size = max(1, int(min_size))
    while len(communities) < max_communities:
        candidates = [
            (len(community), position)
            for position, community in enumerate(communities)
            if len(community) >= 2 * min_size
        ]
        if not candidates:
            break
        _, position = max(candidates, key=lambda item: (item[0], -item[1]))
        members = communities[position]
        local = laplacian[np.ix_(members, members)]
        _, eigenvectors = np.linalg.eigh(local)
        if eigenvectors.shape[1] < 2:
            break
        order = sorted(
            range(len(members)),
            key=lambda offset: (eigenvectors[offset, 1], keys[members[offset]]),
        )
        middle = len(members) // 2
        first = [members[offset] for offset in order[:middle]]
        second = [members[offset] for offset in order[middle:]]
        if len(first) < min_size or len(second) < min_size:
            break
        communities[position : position + 1] = [first, second]

    labels: dict[str, int] = {}
    for community_id, community in enumerate(communities):
        for offset in community:
            labels[keys[offset]] = community_id
    return labels


def _neighbourhood(
    papers: list[dict],
    citations: list[dict],
    center: str,
    depth: int,
) -> list[str]:
    graph = adjacency(papers, citations)
    if center not in graph:
        return []
    keys = _keys(papers)
    seen = {center}
    frontier = [center]
    for _ in range(max(0, int(depth))):
        following: list[str] = []
        for node in frontier:
            for neighbour in sorted(graph[node]):
                if neighbour not in seen:
                    seen.add(neighbour)
                    following.append(neighbour)
        frontier = following
        if not frontier:
            break
    return [key for key in keys if key in seen]


def spectral_core(
    papers: list[dict],
    citations: list[dict],
    center: str,
    depth: int = 1,
    size: int = 12,
) -> list[dict]:
    """The Fiedler core of a citation neighbourhood.

    The neighbourhood of ``center`` is built by BFS up to ``depth``. Its Fiedler
    vector is computed, and each paper is scored by the absolute Fiedler value
    times ``1 + log(1 + cited_by_count)``. The center plus the highest-scoring
    papers form the core: the papers that most define the principal spectral
    split of the neighbourhood. This is how a dense citation neighbourhood is
    simplified without losing its two sides.
    """

    members = _neighbourhood(papers, citations, center, depth)
    if not members:
        return []
    member_set = set(members)
    subset = [paper for paper in papers if paper["key"] in member_set]
    sub_citations = [
        citation
        for citation in citations
        if citation.get("citing") in member_set
        and citation.get("cited") in member_set
    ]
    fiedler = fiedler_vector(subset, sub_citations)
    by_key = {paper["key"]: paper for paper in subset}
    scored = []
    for key in members:
        paper = by_key[key]
        cited_by = float(paper.get("cited_by_count") or 0)
        value = abs(fiedler.get(key, 0.0))
        score = value * (1.0 + math.log1p(max(0.0, cited_by)))
        scored.append(
            {
                "key": key,
                "title": paper.get("title", ""),
                "year": paper.get("year"),
                "cited_by_count": int(cited_by),
                "fiedler": round(float(fiedler.get(key, 0.0)), 6),
                "score": round(float(score), 6),
                "center": key == center,
            }
        )
    scored.sort(key=lambda row: (row["center"], row["score"], row["cited_by_count"], row["key"]), reverse=True)
    limit = max(1, int(size))
    core = scored[:limit]
    core.sort(key=lambda row: (not row["center"], -row["score"], row["key"]))
    return core


def shortest_path(
    papers: list[dict], citations: list[dict], source: str, target: str
) -> dict | None:
    """BFS shortest path in the undirected citation graph."""

    graph = adjacency(papers, citations)
    if source not in graph or target not in graph:
        return None
    if source == target:
        return {"path": [source], "edges": []}
    previous = {source: None}
    queue = [source]
    while queue:
        node = queue.pop(0)
        if node == target:
            break
        for neighbour in sorted(graph[node]):
            if neighbour not in previous:
                previous[neighbour] = node
                queue.append(neighbour)
    if target not in previous:
        return None
    path = []
    current = target
    while current is not None:
        path.append(current)
        current = previous[current]
    path.reverse()
    edges = []
    for left, right in zip(path, path[1:], strict=False):
        edges.append({"source": left, "target": right})
    return {"path": path, "edges": edges}


def closeness_centrality(
    papers: list[dict],
    citations: list[dict],
    key: str | None = None,
    depth: int | None = None,
) -> dict[str, float]:
    """Closeness centrality by BFS.

    With ``key`` it is computed inside the neighbourhood up to ``depth``; without
    it, over the whole graph. For an unweighted graph this is the same all-pairs
    BFS that Johnson's algorithm reduces to.
    """

    graph = adjacency(papers, citations)
    if not graph:
        return {}
    keys = _keys(papers)
    if key is not None:
        if key not in graph:
            return {}
        roots = [key]
        limit = max(0, int(depth)) if depth is not None else len(papers)
    else:
        roots = keys
        limit = len(papers)

    result: dict[str, float] = {}
    for root in roots:
        distance = {root: 0}
        queue = [root]
        while queue:
            node = queue.pop(0)
            if distance[node] >= limit:
                continue
            for neighbour in sorted(graph[node]):
                if neighbour not in distance:
                    distance[neighbour] = distance[node] + 1
                    queue.append(neighbour)
        reachable = len(distance)
        total = sum(distance.values())
        if reachable <= 1 or total <= 0:
            result[root] = 0.0
        else:
            result[root] = (reachable - 1) / total
    return result
