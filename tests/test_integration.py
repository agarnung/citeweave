from __future__ import annotations

from pathlib import Path

from citeweave import queries
from citeweave.data import load_dataset
from citeweave.embed import hash_embed
from citeweave.graph import GraphStore

ROOT = Path(__file__).resolve().parent.parent


def test_demo_dataset_ingests_and_searches(tmp_path):
    dataset = load_dataset(ROOT / "data" / "demo.json")
    assert len(dataset.papers) == 50
    with GraphStore(tmp_path / "demo-store") as graph:
        counts = graph.ingest(dataset)
        assert counts["papers"] == 50
        assert counts["citations"] > 0
        results = queries.search(graph, "link prediction", limit=5)
        assert results
        assert results[0]["scores"]["fused"] > 0
        assert queries.timeline(graph)
        assert queries.bridges(
            graph, "Topic Modeling", "Advanced Graph Neural Networks", limit=3
        )


def test_demo_bib_loads_and_ingests(tmp_path, monkeypatch):
    dataset = load_dataset(ROOT / "data" / "demo.bib")
    assert len(dataset.papers) == 50
    assert dataset.citations
    monkeypatch.setattr(
        "citeweave.graph.embed_passages",
        lambda texts: [hash_embed(text) for text in texts],
    )
    with GraphStore(tmp_path / "bib-store") as graph:
        counts = graph.ingest(dataset)
        assert counts["papers"] == 50
        assert counts["citations"] > 0
        assert queries.paper(graph, dataset.papers[0]["key"]) is not None


def test_full_dataset_shape():
    dataset = load_dataset(ROOT / "data" / "knowledge-graph.json")
    assert len(dataset.papers) == 200
    assert len(dataset.authors) > 500
    assert len(dataset.topics) >= 20
    assert len(dataset.citations) > 1000
    assert all(len(paper["embedding"]) == 384 for paper in dataset.papers)
