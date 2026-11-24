from __future__ import annotations

from pathlib import Path

from citeweave.bibtex import parse_bibtex, parse_file


def test_parse_minimal_entry():
    entries = parse_bibtex(
        "@article{smith2020,\n  title = {A Graph},\n  author = {A and B},\n  year = {2020}\n}"
    )
    assert len(entries) == 1
    entry = entries[0]
    assert entry["key"] == "smith2020"
    assert entry["type"] == "article"
    assert entry["title"] == "A Graph"
    assert entry["authors"] == ["A", "B"]
    assert entry["year"] == 2020


def test_parse_nested_braces_and_quotes():
    entries = parse_bibtex(
        '@inproceedings{k1, title = {A {Nested} Title}, note = "quoted", year = "2021"}'
    )
    assert entries[0]["title"] == "A {Nested} Title"
    assert entries[0]["year"] == 2021


def test_parse_concatenated_values():
    entries = parse_bibtex('@misc{k, title = "Part " # {Two}}')
    assert entries[0]["title"] == "Part Two"


def test_parse_keywords_and_cites():
    entries = parse_bibtex(
        "@article{k, keywords = {Graph Learning, Link Prediction}, cites = {a; b, c}}"
    )
    assert entries[0]["keywords"] == ["Graph Learning", "Link Prediction"]
    assert entries[0]["cites"] == ["a", "b", "c"]


def test_ignore_comment_and_string():
    entries = parse_bibtex(
        '@comment{ignore me}\n@string{x = "y"}\n@article{k, title = {Kept}}'
    )
    assert len(entries) == 1
    assert entries[0]["title"] == "Kept"


def test_year_with_month():
    entries = parse_bibtex("@article{k, year = {2020, March}}")
    assert entries[0]["year"] == 2020


def test_demo_bib_parses():
    root = Path(__file__).resolve().parent.parent
    entries = parse_file(root / "data" / "demo.bib")
    assert len(entries) == 50
    assert all(entry["title"] for entry in entries)
    assert any(entry["cites"] for entry in entries)
