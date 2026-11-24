from __future__ import annotations

from citeweave import queries


def test_search_returns_relevant_paper(ingested):
    results = queries.search(ingested, "graph neural networks link prediction", limit=3)
    assert results
    assert results[0]["key"] == "W1"
    assert results[0]["scores"]["fused"] > 0
    assert results[0]["authors"]


def test_search_empty_query(ingested):
    assert queries.search(ingested, "   ") == []


def test_search_no_match_still_returns_candidates(ingested):
    results = queries.search(ingested, "zzzzzzzz", limit=2)
    assert isinstance(results, list)


def test_paper_details(ingested):
    paper = queries.paper(ingested, "W1")
    assert paper is not None
    assert paper["title"] == "Graph Neural Networks for Link Prediction"
    assert [author["key"] for author in paper["authors"]] == ["A1", "A2"]
    assert [topic["key"] for topic in paper["topics"]] == ["T1"]
    assert paper["venue"]["key"] == "V1"
    assert {row["key"] for row in paper["references"]} == {"W2", "W3"}
    assert {row["key"] for row in paper["cited_by"]} == {"W4", "W5"}


def test_missing_paper(ingested):
    assert queries.paper(ingested, "missing") is None


def test_citation_neighborhood_depth_one(ingested):
    result = queries.citation_neighborhood(ingested, "W1", depth=1)
    assert {node["key"] for node in result["nodes"]} == {"W1", "W2", "W3", "W4", "W5"}
    assert len(result["edges"]) == 4


def test_citation_neighborhood_refs_only(ingested):
    result = queries.citation_neighborhood(ingested, "W1", depth=1, direction="refs")
    assert {node["key"] for node in result["nodes"]} == {"W1", "W2", "W3"}


def test_citation_neighborhood_depth_two(ingested):
    result = queries.citation_neighborhood(ingested, "W3", depth=2, direction="cites")
    assert "W5" in {node["key"] for node in result["nodes"]}


def test_bridges(ingested):
    results = queries.bridges(ingested, "Graph Learning", "Topic Modeling")
    keys = {paper["key"] for paper in results}
    assert {"W1", "W2", "W4", "W5"} <= keys
    assert all(paper["cross"] >= 1 for paper in results)


def test_bridges_unknown_topic(ingested):
    assert queries.bridges(ingested, "nope", "Topic Modeling") == []


def test_collaborators(ingested):
    results = queries.collaborators(ingested, "Ada Lovelace")
    names = {row["name"] for row in results}
    assert names == {"Grace Hopper", "Katherine Johnson"}
    assert all(row["shared"] == 1 for row in results)


def test_top_authors(ingested):
    results = queries.top_authors(ingested, limit=2)
    assert results[0]["name"] == "Ada Lovelace"
    assert results[0]["papers"] == 3


def test_topics(ingested):
    results = queries.topics(ingested)
    assert results[0]["key"] == "T1"
    assert results[0]["papers"] == 3


def test_timeline(ingested):
    rows = queries.timeline(ingested)
    assert len(rows) == 5
    assert sum(row["papers"] for row in rows) == 5


def test_subgraph_has_authors_and_topics(ingested):
    result = queries.subgraph(ingested, "W1", depth=1)
    assert result["authors"]
    assert result["topics"]
    assert "W1" in {row["paper"] for row in result["topics"]}


def test_export_graph(ingested):
    result = queries.export_graph(ingested)
    assert len(result["nodes"]) == 14
    assert len(result["relationships"]) == 29


def test_smoothed_search_returns_smoothed_scores(ingested):
    results = queries.search(
        ingested, "link prediction", limit=3, smooth=0.8
    )
    assert results
    assert all(paper["scores"]["smoothed"] is not None for paper in results)


def test_communities_partition_the_graph(ingested):
    communities = queries.communities(
        ingested, max_communities=3, min_size=2, top=2
    )
    assert communities
    keys = [key for community in communities for key in community["keys"]]
    assert sorted(keys) == ["W1", "W2", "W3", "W4", "W5"]
    assert sum(community["size"] for community in communities) == 5
    assert all(community["papers"] for community in communities)


def test_simplify_keeps_the_center(ingested):
    result = queries.simplify(ingested, "W1", depth=1, size=3)
    assert result["center"] == "W1"
    assert 1 <= result["size"] <= 3
    assert result["nodes"][0]["key"] == "W1"
    assert result["core"][0]["center"] is True
    assert result["authors"]
    assert result["topics"]


def test_citation_path(ingested):
    result = queries.citation_path(ingested, "W1", "W3")
    assert result is not None
    assert result["path"] == ["W1", "W3"]
    assert result["length"] == 1
    reverse = queries.citation_path(ingested, "W2", "W4")
    assert reverse is not None
    assert reverse["path"] == ["W2", "W1", "W4"]
    assert queries.citation_path(ingested, "W1", "missing") is None


def test_closeness(ingested):
    results = queries.closeness(ingested, limit=3)
    assert len(results) == 3
    assert all(paper["closeness"] > 0 for paper in results)
    inside = queries.closeness(ingested, limit=1, key="W1", depth=1)
    assert inside[0]["key"] == "W1"
