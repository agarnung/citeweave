"""Dataset loading and normalization.

Two input formats are supported:

* CiteWeave JSON (``data/knowledge-graph.json``), the bundled snapshot.
* BibTeX (``data/demo.bib`` or any user file), with optional ``cites`` fields.

A raw OpenAlex works array is also accepted, so a fresh download can be ingested
without a conversion step.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .bibtex import parse_file as parse_bibtex_file


def short_id(url: str | None) -> str | None:
    if not url:
        return None
    return url.rstrip("/").split("/")[-1]


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def slug(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", text.lower().strip())
    return text.strip("-") or "unknown"


def reconstruct_abstract(index: dict[str, list[int]] | None) -> str:
    if not index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, places in index.items():
        for place in places:
            positions.append((place, word))
    positions.sort()
    return " ".join(word for _, word in positions)


@dataclass
class Dataset:
    papers: list[dict] = field(default_factory=list)
    authors: list[dict] = field(default_factory=list)
    topics: list[dict] = field(default_factory=list)
    fields: list[dict] = field(default_factory=list)
    venues: list[dict] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "meta": self.meta,
            "papers": self.papers,
            "authors": self.authors,
            "topics": self.topics,
            "fields": self.fields,
            "venues": self.venues,
            "citations": self.citations,
        }


def normalize_openalex(works: list[dict]) -> Dataset:
    papers: list[dict] = []
    authors: dict[str, dict] = {}
    topics: dict[str, dict] = {}
    fields: dict[str, dict] = {}
    venues: dict[str, dict] = {}
    citations: set[tuple[str, str]] = set()

    for work in works:
        key = short_id(work.get("id"))
        if not key:
            continue
        paper_authors: list[str] = []
        for authorship in work.get("authorships") or []:
            author = authorship.get("author") or {}
            author_key = short_id(author.get("id"))
            name = clean(author.get("display_name"))
            if not author_key or not name:
                continue
            authors[author_key] = {"key": author_key, "name": name}
            paper_authors.append(author_key)

        topic = work.get("primary_topic") or {}
        topic_key = short_id(topic.get("id"))
        topic_name = clean(topic.get("display_name"))
        field_data = topic.get("field") or {}
        field_key = short_id(field_data.get("id"))
        field_name = clean(field_data.get("display_name"))
        if topic_key and topic_name:
            topics[topic_key] = {"key": topic_key, "name": topic_name}
            if field_key and field_name:
                fields[field_key] = {"key": field_key, "name": field_name}
                topics[topic_key]["field"] = field_key

        location = work.get("primary_location") or {}
        source = location.get("source") or {}
        venue_name = clean(source.get("display_name"))
        venue_key = short_id(source.get("id")) or (venue_name and f"V:{slug(venue_name)}")
        if venue_key and venue_name:
            venues[venue_key] = {"key": venue_key, "name": venue_name}

        papers.append(
            {
                "key": key,
                "title": clean(work.get("title")) or "(untitled)",
                "year": work.get("publication_year"),
                "doi": work.get("doi"),
                "type": clean(work.get("type")),
                "language": clean(work.get("language")),
                "abstract": reconstruct_abstract(work.get("abstract_inverted_index")),
                "cited_by_count": work.get("cited_by_count") or 0,
                "authors": sorted(set(paper_authors)),
                "topic": topic_key if topic_key in topics else None,
                "venue": venue_key if venue_key in venues else None,
                "cites": sorted(
                    {
                        short_id(ref)
                        for ref in (work.get("referenced_works") or [])
                        if short_id(ref)
                    }
                ),
            }
        )

    known = {paper["key"] for paper in papers}
    for paper in papers:
        paper["cites"] = sorted(
            key for key in paper["cites"] if key in known and key != paper["key"]
        )
        for cited in paper["cites"]:
            citations.add((paper["key"], cited))

    return Dataset(
        papers=papers,
        authors=sorted(authors.values(), key=lambda item: item["name"]),
        topics=sorted(topics.values(), key=lambda item: item["name"]),
        fields=sorted(fields.values(), key=lambda item: item["name"]),
        venues=sorted(venues.values(), key=lambda item: item["name"]),
        citations=[
            {"citing": citing, "cited": cited}
            for citing, cited in sorted(citations)
        ],
        meta={
            "source": "OpenAlex",
            "query": "title.search:knowledge graph",
            "license": "CC0",
            "works": len(papers),
        },
    )


def normalize_bibtex(entries: list[dict]) -> Dataset:
    papers: list[dict] = []
    authors: dict[str, dict] = {}
    topics: dict[str, dict] = {}
    venues: dict[str, dict] = {}
    used: set[str] = set()
    citations: set[tuple[str, str]] = set()

    for entry in entries:
        key = entry["key"]
        if key in used:
            suffix = 2
            while f"{key}-{suffix}" in used:
                suffix += 1
            key = f"{key}-{suffix}"
        used.add(key)

        paper_authors: list[str] = []
        for name in entry.get("authors") or []:
            name = clean(name)
            if not name:
                continue
            author_key = f"A:{slug(name)}"
            authors[author_key] = {"key": author_key, "name": name}
            paper_authors.append(author_key)

        topic_key = None
        keywords = entry.get("keywords") or []
        if keywords:
            topic_name = clean(keywords[0])
            topic_key = f"T:{slug(topic_name)}"
            topics[topic_key] = {"key": topic_key, "name": topic_name}

        venue_key = None
        if entry.get("venue"):
            venue_name = clean(entry["venue"])
            venue_key = f"V:{slug(venue_name)}"
            venues[venue_key] = {"key": venue_key, "name": venue_name}

        papers.append(
            {
                "key": key,
                "title": clean(entry.get("title")) or "(untitled)",
                "year": entry.get("year"),
                "doi": entry.get("doi"),
                "type": clean(entry.get("type")),
                "language": "",
                "abstract": clean(entry.get("abstract")),
                "cited_by_count": 0,
                "authors": sorted(set(paper_authors)),
                "topic": topic_key,
                "venue": venue_key,
                "cites": sorted(set(entry.get("cites") or [])),
            }
        )

    known = {paper["key"] for paper in papers}
    for paper in papers:
        paper["cites"] = sorted(
            key for key in paper["cites"] if key in known and key != paper["key"]
        )
        for cited in paper["cites"]:
            citations.add((paper["key"], cited))

    return Dataset(
        papers=papers,
        authors=sorted(authors.values(), key=lambda item: item["name"]),
        topics=sorted(topics.values(), key=lambda item: item["name"]),
        fields=[],
        venues=sorted(venues.values(), key=lambda item: item["name"]),
        citations=[
            {"citing": citing, "cited": cited}
            for citing, cited in sorted(citations)
        ],
        meta={"source": "BibTeX", "works": len(papers)},
    )


def load_dataset(path: str | Path) -> Dataset:
    source = Path(path)
    if source.suffix.lower() == ".bib":
        return normalize_bibtex(parse_bibtex_file(source))
    data = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return normalize_openalex(data)
    if "papers" in data:
        return Dataset(
            papers=data.get("papers", []),
            authors=data.get("authors", []),
            topics=data.get("topics", []),
            fields=data.get("fields", []),
            venues=data.get("venues", []),
            citations=data.get("citations", []),
            meta=data.get("meta", {}),
        )
    if "results" in data:
        return normalize_openalex(data["results"])
    raise ValueError(f"unrecognized dataset format: {source}")
