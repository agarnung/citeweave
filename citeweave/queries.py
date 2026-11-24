"""Graph queries that power the CLI, the web UI and the tests."""

from __future__ import annotations

import re

from . import spectral
from .embed import embed_query

RRF_CONSTANT = 60


def _clean_fulltext(query: str) -> str:
    return re.sub(r"[^\w\s-]", " ", query).strip() or "graph"


def _paper_graph(store) -> tuple[list[dict], list[dict]]:
    papers = [
        dict(row)
        for row in store.conn.execute(
            "MATCH (p:Paper) RETURN p.key AS key, p.title AS title, "
            "p.year AS year, p.cited_by_count AS cited_by_count ORDER BY p.key"
        ).fetchall()
    ]
    citations = [
        dict(row)
        for row in store.conn.execute(
            "MATCH (a:Paper)-[:CITES]->(b:Paper) "
            "RETURN a.key AS citing, b.key AS cited ORDER BY citing, cited"
        ).fetchall()
    ]
    return papers, citations


def paper_summaries(store, keys: list[str]) -> list[dict]:
    if not keys:
        return []
    rows = store.conn.execute(
        "UNWIND $keys AS key MATCH (p:Paper {key: key}) "
        "RETURN p.key AS key, p.title AS title, p.year AS year, "
        "p.abstract AS abstract, p.doi AS doi, p.type AS type, "
        "p.language AS language, p.cited_by_count AS cited_by_count",
        {"keys": keys},
    ).fetchall()
    by_key = {row["key"]: row for row in rows}
    papers = []
    for key in keys:
        row = by_key.get(key)
        if not row:
            continue
        paper = dict(row)
        paper["authors"] = [
            author["name"]
            for author in store.conn.execute(
                "MATCH (a:Author)-[:AUTHORED]->(p:Paper {key: $key}) "
                "RETURN a.name AS name ORDER BY a.name",
                {"key": key},
            ).fetchall()
        ]
        paper["topics"] = [
            topic["name"]
            for topic in store.conn.execute(
                "MATCH (p:Paper {key: $key})-[:ABOUT]->(t:Topic) "
                "RETURN t.name AS name ORDER BY t.name",
                {"key": key},
            ).fetchall()
        ]
        venue = store.conn.execute(
            "MATCH (p:Paper {key: $key})-[:PUBLISHED_IN]->(v:Venue) "
            "RETURN v.name AS name",
            {"key": key},
        ).fetchone()
        paper["venue"] = venue["name"] if venue else None
        papers.append(paper)
    return papers


def search(
    store, query: str, limit: int = 10, smooth: float = 0.0
) -> list[dict]:
    query = query.strip()
    if not query:
        return []
    candidates = max(limit * 3, 20)
    vector = embed_query(query)
    vector_rows = store.conn.execute(
        "MATCH (p:Paper) SEARCH p IN "
        "(VECTOR INDEX paper_embed FOR $vector LIMIT $k) "
        "SCORE AS score RETURN p.key AS key, score ORDER BY score DESC",
        {"vector": [float(x) for x in vector], "k": candidates},
    ).fetchall()
    text_rows = store.conn.execute(
        "MATCH (p:Paper) SEARCH p IN "
        "(FULLTEXT INDEX paper_text FOR $query LIMIT $k) "
        "SCORE AS score RETURN p.key AS key, score ORDER BY score DESC",
        {"query": _clean_fulltext(query), "k": candidates},
    ).fetchall()

    fused: dict[str, float] = {}
    vector_score: dict[str, float] = {}
    text_score: dict[str, float] = {}
    for rank, row in enumerate(vector_rows):
        fused[row["key"]] = fused.get(row["key"], 0.0) + 1.0 / (
            RRF_CONSTANT + rank + 1
        )
        vector_score[row["key"]] = row["score"]
    for rank, row in enumerate(text_rows):
        fused[row["key"]] = fused.get(row["key"], 0.0) + 1.0 / (
            RRF_CONSTANT + rank + 1
        )
        text_score[row["key"]] = row["score"]

    smoothed: dict[str, float] = {}
    if smooth > 0:
        papers, citations = _paper_graph(store)
        smoothed = spectral.smooth_scores(papers, citations, fused, t=smooth)
        keys = sorted(
            smoothed,
            key=lambda key: (-smoothed[key], -fused.get(key, 0.0), key),
        )[:limit]
    else:
        keys = sorted(fused, key=lambda key: (-fused[key], key))[:limit]

    papers = paper_summaries(store, keys)
    for paper in papers:
        key = paper["key"]
        paper["scores"] = {
            "fused": round(fused.get(key, 0.0), 6),
            "vector": round(vector_score.get(key, 0.0), 6),
            "text": round(text_score.get(key, 0.0), 6),
            "smoothed": round(smoothed.get(key, 0.0), 6) if smooth > 0 else None,
        }
        paper["matched_by"] = [
            name
            for name, present in (
                ("vector", key in vector_score),
                ("text", key in text_score),
            )
            if present
        ]
    return papers


def paper(store, key: str) -> dict | None:
    row = store.conn.execute(
        "MATCH (p:Paper {key: $key}) "
        "RETURN p.key AS key, p.title AS title, p.year AS year, "
        "p.abstract AS abstract, p.doi AS doi, p.type AS type, "
        "p.language AS language, p.cited_by_count AS cited_by_count",
        {"key": key},
    ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["authors"] = store.conn.execute(
        "MATCH (a:Author)-[:AUTHORED]->(p:Paper {key: $key}) "
        "RETURN a.key AS key, a.name AS name ORDER BY a.name",
        {"key": key},
    ).fetchall()
    result["topics"] = store.conn.execute(
        "MATCH (p:Paper {key: $key})-[:ABOUT]->(t:Topic) "
        "RETURN t.key AS key, t.name AS name ORDER BY t.name",
        {"key": key},
    ).fetchall()
    venue = store.conn.execute(
        "MATCH (p:Paper {key: $key})-[:PUBLISHED_IN]->(v:Venue) "
        "RETURN v.key AS key, v.name AS name",
        {"key": key},
    ).fetchone()
    result["venue"] = dict(venue) if venue else None
    result["references"] = store.conn.execute(
        "MATCH (p:Paper {key: $key})-[:CITES]->(r:Paper) "
        "RETURN r.key AS key, r.title AS title, r.year AS year "
        "ORDER BY r.year, r.title",
        {"key": key},
    ).fetchall()
    result["cited_by"] = store.conn.execute(
        "MATCH (c:Paper)-[:CITES]->(p:Paper {key: $key}) "
        "RETURN c.key AS key, c.title AS title, c.year AS year "
        "ORDER BY c.year, c.title",
        {"key": key},
    ).fetchall()
    return result


def citation_neighborhood(
    store, key: str, depth: int = 1, direction: str = "both"
) -> dict:
    center = paper(store, key)
    if center is None:
        return {"center": key, "nodes": [], "edges": []}
    depth = max(1, min(int(depth), 3))
    seen = {key}
    nodes = [
        {
            "key": key,
            "title": center["title"],
            "year": center["year"],
            "depth": 0,
            "role": "center",
        }
    ]
    edges: list[dict] = []
    edge_seen: set[tuple[str, str]] = set()
    frontier = [key]
    for level in range(1, depth + 1):
        next_frontier: list[str] = []
        for current in frontier:
            related: list[dict] = []
            if direction in {"refs", "both"}:
                related.extend(
                    dict(row, role="reference")
                    for row in store.conn.execute(
                        "MATCH (p:Paper {key: $key})-[:CITES]->(r:Paper) "
                        "RETURN r.key AS key, r.title AS title, r.year AS year",
                        {"key": current},
                    ).fetchall()
                )
            if direction in {"cites", "both"}:
                related.extend(
                    dict(row, role="citing")
                    for row in store.conn.execute(
                        "MATCH (c:Paper)-[:CITES]->(p:Paper {key: $key}) "
                        "RETURN c.key AS key, c.title AS title, c.year AS year",
                        {"key": current},
                    ).fetchall()
                )
            for row in related:
                source, target = (
                    (current, row["key"])
                    if row["role"] == "reference"
                    else (row["key"], current)
                )
                edge = (source, target)
                if edge not in edge_seen:
                    edge_seen.add(edge)
                    edges.append({"source": source, "target": target, "type": "CITES"})
                if row["key"] not in seen:
                    seen.add(row["key"])
                    nodes.append(
                        {
                            "key": row["key"],
                            "title": row["title"],
                            "year": row["year"],
                            "depth": level,
                            "role": row["role"],
                        }
                    )
                    next_frontier.append(row["key"])
        frontier = next_frontier
        if not frontier:
            break
    return {"center": key, "nodes": nodes, "edges": edges}


def resolve_topic(store, name: str) -> dict | None:
    row = store.conn.execute(
        "MATCH (t:Topic) WHERE toLower(t.name) = toLower($name) OR t.key = $name "
        "RETURN t.key AS key, t.name AS name LIMIT 1",
        {"name": name},
    ).fetchone()
    if row:
        return dict(row)
    row = store.conn.execute(
        "MATCH (t:Topic) WHERE toLower(t.name) CONTAINS toLower($name) "
        "RETURN t.key AS key, t.name AS name "
        "ORDER BY size(t.name) LIMIT 1",
        {"name": name},
    ).fetchone()
    return dict(row) if row else None


def bridges(store, topic_a: str, topic_b: str, limit: int = 10) -> list[dict]:
    left = resolve_topic(store, topic_a)
    right = resolve_topic(store, topic_b)
    if not left or not right:
        return []
    found: dict[str, dict] = {}
    queries = [
        "MATCH (a:Paper)-[:ABOUT]->(ta:Topic), (a)-[:CITES]->(b:Paper)-[:ABOUT]->(tb:Topic) "
        "WHERE ta.key = $left AND tb.key = $right "
        "RETURN a.key AS key, a.title AS title, a.year AS year, "
        "count(DISTINCT b) AS cross, collect(DISTINCT tb.name) AS other_topics",
        "MATCH (b:Paper)-[:ABOUT]->(tb:Topic), (b)-[:CITES]->(a:Paper)-[:ABOUT]->(ta:Topic) "
        "WHERE ta.key = $left AND tb.key = $right "
        "RETURN b.key AS key, b.title AS title, b.year AS year, "
        "count(DISTINCT a) AS cross, collect(DISTINCT ta.name) AS other_topics",
    ]
    for statement in queries:
        for row in store.conn.execute(
            statement, {"left": left["key"], "right": right["key"]}
        ).fetchall():
            current = found.get(row["key"])
            if current is None or row["cross"] > current["cross"]:
                found[row["key"]] = dict(row)
    results = sorted(
        found.values(), key=lambda item: (-item["cross"], item["title"])
    )[:limit]
    for result in results:
        result["bridge_topics"] = [left["name"], right["name"]]
    return results


def collaborators(store, author: str, limit: int = 10) -> list[dict]:
    rows = store.conn.execute(
        "MATCH (a:Author)-[:AUTHORED]->(p:Paper)<-[:AUTHORED]-(b:Author) "
        "WHERE a.key = $author OR toLower(a.name) = toLower($author) "
        "RETURN b.key AS key, b.name AS name, count(DISTINCT p) AS shared "
        "ORDER BY shared DESC, name LIMIT $limit",
        {"author": author, "limit": limit},
    ).fetchall()
    return [dict(row) for row in rows]


def top_authors(store, limit: int = 10) -> list[dict]:
    rows = store.conn.execute(
        "MATCH (a:Author)-[:AUTHORED]->(p:Paper) "
        "RETURN a.key AS key, a.name AS name, count(p) AS papers "
        "ORDER BY papers DESC, name LIMIT $limit",
        {"limit": limit},
    ).fetchall()
    return [dict(row) for row in rows]


def topics(store, limit: int = 50) -> list[dict]:
    rows = store.conn.execute(
        "MATCH (t:Topic)<-[:ABOUT]-(p:Paper) "
        "RETURN t.key AS key, t.name AS name, count(p) AS papers "
        "ORDER BY papers DESC, name LIMIT $limit",
        {"limit": limit},
    ).fetchall()
    return [dict(row) for row in rows]


def timeline(store) -> list[dict]:
    rows = store.conn.execute(
        "MATCH (p:Paper) WHERE p.year IS NOT NULL "
        "RETURN p.year AS year, count(p) AS papers ORDER BY year"
    ).fetchall()
    return [dict(row) for row in rows]


def subgraph(store, key: str, depth: int = 1) -> dict:
    neighborhood = citation_neighborhood(store, key, depth=depth)
    if not neighborhood["nodes"]:
        return neighborhood
    keys = [node["key"] for node in neighborhood["nodes"]]
    authors = store.conn.execute(
        "UNWIND $keys AS key MATCH (a:Author)-[:AUTHORED]->(p:Paper {key: key}) "
        "RETURN DISTINCT a.key AS key, a.name AS name, p.key AS paper",
        {"keys": keys},
    ).fetchall()
    topic_rows = store.conn.execute(
        "UNWIND $keys AS key MATCH (p:Paper {key: key})-[:ABOUT]->(t:Topic) "
        "RETURN DISTINCT t.key AS key, t.name AS name, p.key AS paper",
        {"keys": keys},
    ).fetchall()
    neighborhood["authors"] = [dict(row) for row in authors]
    neighborhood["topics"] = [dict(row) for row in topic_rows]
    return neighborhood


def communities(
    store, max_communities: int = 6, min_size: int = 3, top: int = 5
) -> list[dict]:
    papers, citations = _paper_graph(store)
    labels = spectral.spectral_communities(
        papers, citations,
        max_communities=max_communities,
        min_size=min_size,
    )
    groups: dict[int, list[dict]] = {}
    for paper in papers:
        groups.setdefault(labels.get(paper["key"], 0), []).append(paper)
    result = []
    for community_id, group in groups.items():
        group.sort(
            key=lambda paper: (
                -(paper.get("cited_by_count") or 0),
                paper["key"],
            )
        )
        top_keys = [paper["key"] for paper in group[:top]]
        result.append(
            {
                "id": community_id,
                "size": len(group),
                "papers": paper_summaries(store, top_keys),
                "keys": [paper["key"] for paper in group],
            }
        )
    result.sort(key=lambda item: (-item["size"], item["id"]))
    return result


def simplify(store, key: str, depth: int = 1, size: int = 12) -> dict:
    papers, citations = _paper_graph(store)
    core = spectral.spectral_core(
        papers, citations, key, depth=depth, size=size
    )
    if not core:
        return {
            "center": key,
            "size": 0,
            "nodes": [],
            "edges": [],
            "authors": [],
            "topics": [],
            "core": [],
        }
    core_keys = {row["key"] for row in core}
    graph = subgraph(store, key, depth=depth)
    scores = {row["key"]: row for row in core}
    nodes = []
    for node in graph["nodes"]:
        if node["key"] not in core_keys:
            continue
        item = dict(node)
        item["core_score"] = scores.get(node["key"], {}).get("score", 0.0)
        item["fiedler"] = scores.get(node["key"], {}).get("fiedler", 0.0)
        nodes.append(item)
    edges = [
        edge
        for edge in graph["edges"]
        if edge["source"] in core_keys and edge["target"] in core_keys
    ]
    authors = [
        row for row in graph["authors"] if row["paper"] in core_keys
    ]
    topics = [
        row for row in graph["topics"] if row["paper"] in core_keys
    ]
    return {
        "center": key,
        "size": len(core_keys),
        "nodes": nodes,
        "edges": edges,
        "authors": authors,
        "topics": topics,
        "core": core,
    }


def citation_path(store, source: str, target: str) -> dict | None:
    papers, citations = _paper_graph(store)
    result = spectral.shortest_path(papers, citations, source, target)
    if result is None:
        return None
    keys = result["path"]
    summaries = paper_summaries(store, keys)
    by_key = {paper["key"]: paper for paper in summaries}
    nodes = [by_key[key] for key in keys if key in by_key]
    edges = [
        {"source": edge["source"], "target": edge["target"], "type": "CITES"}
        for edge in result["edges"]
    ]
    return {
        "source": source,
        "target": target,
        "length": max(0, len(keys) - 1),
        "path": keys,
        "nodes": nodes,
        "edges": edges,
    }


def closeness(
    store, limit: int = 10, key: str | None = None, depth: int | None = None
) -> list[dict]:
    papers, citations = _paper_graph(store)
    scores = spectral.closeness_centrality(
        papers, citations, key=key, depth=depth
    )
    keys = sorted(scores, key=lambda item: (-scores[item], item))[:limit]
    summaries = paper_summaries(store, keys)
    for paper in summaries:
        paper["closeness"] = round(scores.get(paper["key"], 0.0), 6)
    return summaries


def export_graph(store) -> dict:
    nodes = []
    for row in store.conn.execute("MATCH (n) RETURN n").fetchall():
        node = row["n"]
        nodes.append(
            {
                "element_id": node.element_id,
                "labels": list(node.labels),
                "properties": dict(node.properties),
            }
        )
    relationships = []
    for row in store.conn.execute("MATCH ()-[r]->() RETURN r").fetchall():
        relationship = row["r"]
        relationships.append(
            {
                "element_id": relationship.element_id,
                "type": relationship.type,
                "properties": dict(relationship.properties),
                "start": relationship.start_node_element_id,
                "end": relationship.end_node_element_id,
            }
        )
    return {"nodes": nodes, "relationships": relationships}
