from __future__ import annotations

import json

from citeweave.bibtex import parse_bibtex
from citeweave.data import (
    load_dataset,
    normalize_bibtex,
    normalize_openalex,
    reconstruct_abstract,
    slug,
)


def test_reconstruct_abstract():
    index = {"Graph": [0], "databases": [1], "are": [2], "graphs.": [3]}
    assert reconstruct_abstract(index) == "Graph databases are graphs."


def test_slug():
    assert slug("Graph Neural Networks!") == "graph-neural-networks"


def test_normalize_openalex_filters_external_citations():
    works = [
        {
            "id": "https://openalex.org/W1",
            "title": "One",
            "publication_year": 2020,
            "referenced_works": ["https://openalex.org/W2", "https://openalex.org/W9"],
            "authorships": [
                {"author": {"id": "https://openalex.org/A1", "display_name": "Ada"}}
            ],
            "primary_topic": {
                "id": "https://openalex.org/T1",
                "display_name": "Graphs",
                "field": {"id": "https://openalex.org/F1", "display_name": "CS"},
            },
            "primary_location": {"source": {"id": "https://openalex.org/S1", "display_name": "Venue"}},
        },
        {
            "id": "https://openalex.org/W2",
            "title": "Two",
            "publication_year": 2019,
            "referenced_works": [],
            "authorships": [],
            "primary_topic": None,
            "primary_location": None,
        },
    ]
    dataset = normalize_openalex(works)
    assert len(dataset.papers) == 2
    assert dataset.papers[0]["cites"] == ["W2"]
    assert dataset.citations == [{"citing": "W1", "cited": "W2"}]
    assert len(dataset.authors) == 1
    assert dataset.topics[0]["field"] == "F1"


def test_normalize_bibtex_links_known_keys_only():
    entries = parse_bibtex(
        "@article{a, title={A}, cites={b, missing}}\n@article{b, title={B}}"
    )
    dataset = normalize_bibtex(entries)
    assert dataset.papers[0]["cites"] == ["b"]
    assert dataset.citations == [{"citing": "a", "cited": "b"}]
    assert dataset.papers[0]["topic"] is None


def test_load_json_dataset(tiny_json):
    dataset = load_dataset(tiny_json)
    assert len(dataset.papers) == 5
    assert dataset.papers[0]["embedding"]


def test_load_bibtex_dataset(tiny_bib):
    dataset = load_dataset(tiny_bib)
    assert len(dataset.papers) == 3
    assert len(dataset.citations) == 3


def test_load_raw_openalex(tmp_path):
    raw = [
        {
            "id": "https://openalex.org/W1",
            "title": "Raw",
            "publication_year": 2020,
            "referenced_works": [],
            "authorships": [],
        }
    ]
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(raw))
    dataset = load_dataset(path)
    assert dataset.papers[0]["key"] == "W1"
