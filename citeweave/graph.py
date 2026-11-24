"""Relate store: schema, ingestion and graph counts."""

from __future__ import annotations

import shutil
from pathlib import Path

import relate

from .data import Dataset
from .embed import EMBED_DIM, embed_passages

BATCH_SIZE = 100


def _batched(items: list, size: int = BATCH_SIZE):
    for start in range(0, len(items), size):
        yield items[start : start + size]


class GraphStore:
    """A thin, explicit wrapper around a Relate directory store."""

    def __init__(self, path: str | Path = ":memory:", reset: bool = False):
        self.path = str(path)
        self._conn = None
        if reset and self.path != ":memory:":
            shutil.rmtree(self.path, ignore_errors=True)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = relate.connect(self.path)
        self._create_schema()

    @property
    def conn(self):
        return self._conn

    def _create_schema(self) -> None:
        statements = [
            "CREATE CONSTRAINT paper_key IF NOT EXISTS FOR (p:Paper) REQUIRE p.key IS UNIQUE",
            "CREATE CONSTRAINT author_key IF NOT EXISTS FOR (a:Author) REQUIRE a.key IS UNIQUE",
            "CREATE CONSTRAINT topic_key IF NOT EXISTS FOR (t:Topic) REQUIRE t.key IS UNIQUE",
            "CREATE CONSTRAINT field_key IF NOT EXISTS FOR (f:Field) REQUIRE f.key IS UNIQUE",
            "CREATE CONSTRAINT venue_key IF NOT EXISTS FOR (v:Venue) REQUIRE v.key IS UNIQUE",
            "CREATE INDEX paper_year IF NOT EXISTS FOR (p:Paper) ON (p.year)",
            "CREATE INDEX author_name IF NOT EXISTS FOR (a:Author) ON (a.name)",
            "CREATE INDEX topic_name IF NOT EXISTS FOR (t:Topic) ON (t.name)",
            "CREATE FULLTEXT INDEX paper_text IF NOT EXISTS "
            "FOR (p:Paper) ON EACH [p.title, p.abstract]",
            "CREATE VECTOR INDEX paper_embed IF NOT EXISTS FOR (p:Paper) ON p.embedding "
            "OPTIONS {indexConfig: {'vector.dimensions': 384, "
            "'vector.similarity_function': 'cosine'}}",
        ]
        for statement in statements:
            self._conn.execute(statement)

    def has_data(self) -> bool:
        row = self._conn.execute("MATCH (p:Paper) RETURN count(p) AS n").fetchone()
        return bool(row and row["n"])

    def clear(self) -> None:
        self._conn.execute("MATCH (n) DETACH DELETE n")

    def ingest(self, dataset: Dataset) -> dict:
        papers = [paper for paper in dataset.papers if paper.get("key")]
        if not papers:
            raise ValueError("dataset has no papers")

        embeddings = []
        missing = []
        for paper in papers:
            vector = paper.get("embedding")
            if vector and len(vector) == EMBED_DIM:
                embeddings.append([float(x) for x in vector])
            else:
                missing.append(paper)
                embeddings.append(None)
        if missing:
            texts = [
                f"{paper['title']}. {paper['abstract']}"
                if paper.get("abstract")
                else paper["title"]
                for paper in missing
            ]
            computed = embed_passages(texts)
            iterator = iter(computed)
            for index, _ in enumerate(papers):
                if embeddings[index] is None:
                    embeddings[index] = [float(x) for x in next(iterator)]

        paper_keys = {paper["key"] for paper in papers}
        author_keys = {author["key"] for author in dataset.authors if author.get("key")}
        topic_keys = {topic["key"] for topic in dataset.topics if topic.get("key")}
        field_keys = {field["key"] for field in dataset.fields if field.get("key")}
        venue_keys = {venue["key"] for venue in dataset.venues if venue.get("key")}

        if dataset.authors:
            rows = [
                {"key": author["key"], "name": author.get("name", "")}
                for author in dataset.authors
                if author.get("key")
            ]
            for batch in _batched(rows):
                self._conn.execute(
                    "UNWIND $rows AS row MERGE (a:Author {key: row.key}) "
                    "SET a.name = row.name",
                    {"rows": batch},
                )

        if dataset.fields:
            rows = [
                {"key": field["key"], "name": field.get("name", "")}
                for field in dataset.fields
                if field.get("key")
            ]
            for batch in _batched(rows):
                self._conn.execute(
                    "UNWIND $rows AS row MERGE (f:Field {key: row.key}) "
                    "SET f.name = row.name",
                    {"rows": batch},
                )

        if dataset.topics:
            rows = [
                {"key": topic["key"], "name": topic.get("name", "")}
                for topic in dataset.topics
                if topic.get("key")
            ]
            for batch in _batched(rows):
                self._conn.execute(
                    "UNWIND $rows AS row MERGE (t:Topic {key: row.key}) "
                    "SET t.name = row.name",
                    {"rows": batch},
                )

        if dataset.venues:
            rows = [
                {"key": venue["key"], "name": venue.get("name", "")}
                for venue in dataset.venues
                if venue.get("key")
            ]
            for batch in _batched(rows):
                self._conn.execute(
                    "UNWIND $rows AS row MERGE (v:Venue {key: row.key}) "
                    "SET v.name = row.name",
                    {"rows": batch},
                )

        rows = []
        for paper, embedding in zip(papers, embeddings, strict=True):
            rows.append(
                {
                    "key": paper["key"],
                    "title": paper.get("title", ""),
                    "year": paper.get("year"),
                    "doi": paper.get("doi"),
                    "type": paper.get("type", ""),
                    "language": paper.get("language", ""),
                    "abstract": paper.get("abstract", ""),
                    "cited_by_count": paper.get("cited_by_count") or 0,
                    "embedding": embedding,
                }
            )
        for batch in _batched(rows):
            self._conn.execute(
                "UNWIND $rows AS row MERGE (p:Paper {key: row.key}) "
                "SET p.title = row.title, p.year = row.year, p.doi = row.doi, "
                "p.type = row.type, p.language = row.language, "
                "p.abstract = row.abstract, p.cited_by_count = row.cited_by_count, "
                "p.embedding = row.embedding",
                {"rows": batch},
            )

        authored = [
            {"author": author_key, "paper": paper["key"]}
            for paper in papers
            for author_key in paper.get("authors") or []
            if author_key in author_keys
        ]
        for batch in _batched(authored):
            self._conn.execute(
                "UNWIND $rows AS row MATCH (a:Author {key: row.author}), "
                "(p:Paper {key: row.paper}) MERGE (a)-[:AUTHORED]->(p)",
                {"rows": batch},
            )

        about = [
            {"paper": paper["key"], "topic": paper["topic"]}
            for paper in papers
            if paper.get("topic") in topic_keys
        ]
        for batch in _batched(about):
            self._conn.execute(
                "UNWIND $rows AS row MATCH (p:Paper {key: row.paper}), "
                "(t:Topic {key: row.topic}) MERGE (p)-[:ABOUT]->(t)",
                {"rows": batch},
            )

        in_field = [
            {"topic": topic["key"], "field": topic["field"]}
            for topic in dataset.topics
            if topic.get("key") in topic_keys and topic.get("field") in field_keys
        ]
        for batch in _batched(in_field):
            self._conn.execute(
                "UNWIND $rows AS row MATCH (t:Topic {key: row.topic}), "
                "(f:Field {key: row.field}) MERGE (t)-[:IN_FIELD]->(f)",
                {"rows": batch},
            )

        published = [
            {"paper": paper["key"], "venue": paper["venue"]}
            for paper in papers
            if paper.get("venue") in venue_keys
        ]
        for batch in _batched(published):
            self._conn.execute(
                "UNWIND $rows AS row MATCH (p:Paper {key: row.paper}), "
                "(v:Venue {key: row.venue}) MERGE (p)-[:PUBLISHED_IN]->(v)",
                {"rows": batch},
            )

        citations = [
            {"citing": citation["citing"], "cited": citation["cited"]}
            for citation in dataset.citations
            if citation.get("citing") in paper_keys
            and citation.get("cited") in paper_keys
            and citation["citing"] != citation["cited"]
        ]
        for batch in _batched(citations):
            self._conn.execute(
                "UNWIND $rows AS row MATCH (a:Paper {key: row.citing}), "
                "(b:Paper {key: row.cited}) MERGE (a)-[:CITES]->(b)",
                {"rows": batch},
            )

        self._conn.flush()
        return self.counts()

    def counts(self) -> dict:
        labels = ["Paper", "Author", "Topic", "Field", "Venue"]
        counts = {}
        for label in labels:
            row = self._conn.execute(
                f"MATCH (n:{label}) RETURN count(n) AS n"
            ).fetchone()
            counts[label.lower() + "s"] = row["n"] if row else 0
        relationships = {
            "CITES": "citations",
            "AUTHORED": "authorships",
            "ABOUT": "about",
            "IN_FIELD": "in_field",
            "PUBLISHED_IN": "published_in",
        }
        for rel, name in relationships.items():
            row = self._conn.execute(
                f"MATCH ()-[r:{rel}]->() RETURN count(r) AS n"
            ).fetchone()
            counts[name] = row["n"] if row else 0
        return counts

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> GraphStore:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
