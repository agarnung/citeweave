from __future__ import annotations

import json
from pathlib import Path

import pytest

from citeweave.data import Dataset
from citeweave.embed import hash_embed
from citeweave.graph import GraphStore

PAPERS = [
    {
        "key": "W1",
        "title": "Graph Neural Networks for Link Prediction",
        "year": 2020,
        "doi": "https://doi.org/10.1000/w1",
        "type": "conference-paper",
        "language": "en",
        "abstract": "Graph neural networks learn node representations for link prediction.",
        "cited_by_count": 40,
        "authors": ["A1", "A2"],
        "topic": "T1",
        "venue": "V1",
        "cites": ["W2", "W3"],
    },
    {
        "key": "W2",
        "title": "Knowledge Graph Embedding",
        "year": 2015,
        "doi": "https://doi.org/10.1000/w2",
        "type": "conference-paper",
        "language": "en",
        "abstract": "Knowledge graph embedding learns vectors for entities and relations.",
        "cited_by_count": 30,
        "authors": ["A2", "A3"],
        "topic": "T1",
        "venue": "V2",
        "cites": ["W3"],
    },
    {
        "key": "W3",
        "title": "Topic Models for Text",
        "year": 2012,
        "doi": None,
        "type": "article",
        "language": "en",
        "abstract": "Topic models discover latent themes in text collections.",
        "cited_by_count": 20,
        "authors": ["A3", "A4"],
        "topic": "T2",
        "venue": "V1",
        "cites": [],
    },
    {
        "key": "W4",
        "title": "Bridging Topic Models and Graphs",
        "year": 2021,
        "doi": None,
        "type": "article",
        "language": "en",
        "abstract": "A bridge between topic models and graph learning.",
        "cited_by_count": 5,
        "authors": ["A1", "A4"],
        "topic": "T2",
        "venue": "V2",
        "cites": ["W1", "W3"],
    },
    {
        "key": "W5",
        "title": "Survey of Graph Learning",
        "year": 2022,
        "doi": None,
        "type": "article",
        "language": "en",
        "abstract": "A survey of graph learning and link prediction.",
        "cited_by_count": 2,
        "authors": ["A1"],
        "topic": "T1",
        "venue": "V1",
        "cites": ["W1", "W2", "W4"],
    },
]

AUTHORS = [
    {"key": "A1", "name": "Ada Lovelace"},
    {"key": "A2", "name": "Grace Hopper"},
    {"key": "A3", "name": "Alan Turing"},
    {"key": "A4", "name": "Katherine Johnson"},
]

TOPICS = [
    {"key": "T1", "name": "Graph Learning", "field": "F1"},
    {"key": "T2", "name": "Topic Modeling", "field": "F1"},
]

FIELDS = [{"key": "F1", "name": "Computer Science"}]

VENUES = [
    {"key": "V1", "name": "Conference A"},
    {"key": "V2", "name": "Journal B"},
]

CITATIONS = [
    {"citing": "W1", "cited": "W2"},
    {"citing": "W1", "cited": "W3"},
    {"citing": "W2", "cited": "W3"},
    {"citing": "W4", "cited": "W1"},
    {"citing": "W4", "cited": "W3"},
    {"citing": "W5", "cited": "W1"},
    {"citing": "W5", "cited": "W2"},
    {"citing": "W5", "cited": "W4"},
]


def _with_embeddings(papers: list[dict]) -> list[dict]:
    result = []
    for paper in papers:
        item = dict(paper)
        text = f"{paper['title']}. {paper['abstract']}"
        item["embedding"] = [float(x) for x in hash_embed(text)]
        result.append(item)
    return result


@pytest.fixture()
def tiny_dataset() -> Dataset:
    return Dataset(
        papers=_with_embeddings(PAPERS),
        authors=[dict(author) for author in AUTHORS],
        topics=[dict(topic) for topic in TOPICS],
        fields=[dict(field) for field in FIELDS],
        venues=[dict(venue) for venue in VENUES],
        citations=[dict(citation) for citation in CITATIONS],
        meta={"source": "test", "works": len(PAPERS)},
    )


@pytest.fixture()
def store_path(tmp_path: Path) -> Path:
    return tmp_path / "store"


@pytest.fixture()
def store(store_path: Path):
    graph = GraphStore(store_path)
    yield graph
    graph.close()


@pytest.fixture()
def ingested(store: GraphStore, tiny_dataset: Dataset):
    store.ingest(tiny_dataset)
    return store


@pytest.fixture()
def tiny_json(tmp_path: Path, tiny_dataset: Dataset) -> Path:
    path = tmp_path / "tiny.json"
    path.write_text(json.dumps(tiny_dataset.to_dict(), ensure_ascii=False))
    return path


@pytest.fixture()
def tiny_bib(tmp_path: Path) -> Path:
    path = tmp_path / "tiny.bib"
    path.write_text(
        """@article{W1,
  title = {Graph Neural Networks for Link Prediction},
  author = {Ada Lovelace and Grace Hopper},
  year = {2020},
  doi = {https://doi.org/10.1000/w1},
  keywords = {Graph Learning},
  booktitle = {Conference A},
  abstract = {Graph neural networks learn node representations for link prediction.},
  cites = {W2, W3}
}

@article{W2,
  title = {Knowledge Graph Embedding},
  author = {Grace Hopper and Alan Turing},
  year = {2015},
  keywords = {Graph Learning},
  booktitle = {Journal B},
  abstract = {Knowledge graph embedding learns vectors for entities and relations.},
  cites = {W3}
}

@article{W3,
  title = {Topic Models for Text},
  author = {Alan Turing and Katherine Johnson},
  year = {2012},
  keywords = {Topic Modeling},
  booktitle = {Conference A},
  abstract = {Topic models discover latent themes in text.},
  cites = {}
}
"""
    )
    return path
