#!/usr/bin/env python3
"""Reproducible experiment for the spectral contribution.

Question: does heat-kernel diffusion of the hybrid relevance scores improve the
structural quality of the top-10 results?

For each query and diffusion time ``t`` the script reports four proxies:

* **Foundationality** — mean OpenAlex citation count of the top 10.
* **Topic focus** — share of the top 10 in their most common primary topic.
* **Community focus** — share of the top 10 in their most common spectral
  community.
* **Citation cohesion** — ``1 / (1 + mean pairwise citation distance)``; a
  higher value means the top 10 are closer in the citation graph.

The baseline is ``t = 0`` (plain reciprocal-rank fusion). The experiment is
deterministic and runs in-process on the bundled 200-paper dataset.

Usage::

    .venv/bin/python scripts/experiment_spectral.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from citeweave import queries, spectral  # noqa: E402
from citeweave.data import load_dataset  # noqa: E402
from citeweave.graph import GraphStore  # noqa: E402

QUERIES = [
    "link prediction",
    "knowledge graph embedding",
    "graph neural networks",
    "question answering",
    "recommender systems",
    "relation extraction",
    "entity alignment",
    "knowledge graph completion",
    "semantic web",
    "graph convolutional networks",
    "multi-hop reasoning",
    "text mining",
]

TIMES = [0.0, 0.25, 0.5, 0.8, 1.2]
TOP = 10


def _graph(store):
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


def _metrics(results, papers, citations, communities):
    keys = [paper["key"] for paper in results]
    cited = [float(paper.get("cited_by_count") or 0) for paper in results]
    topic_counts: dict[str, int] = {}
    for paper in results:
        for topic in paper.get("topics") or []:
            name = topic["name"] if isinstance(topic, dict) else str(topic)
            topic_counts[name] = topic_counts.get(name, 0) + 1
    community_counts: dict[int, int] = {}
    for key in keys:
        community = communities.get(key, -1)
        community_counts[community] = community_counts.get(community, 0) + 1
    distances = []
    for index, left in enumerate(keys):
        for right in keys[index + 1 :]:
            path = spectral.shortest_path(papers, citations, left, right)
            if path is not None:
                distances.append(len(path["path"]) - 1)
    mean_distance = statistics.mean(distances) if distances else 0.0
    return {
        "cited_by": statistics.mean(cited) if cited else 0.0,
        "topic_purity": (
            max(topic_counts.values()) / len(results) if topic_counts else 0.0
        ),
        "community_purity": (
            max(community_counts.values()) / len(results)
            if community_counts
            else 0.0
        ),
        "mean_distance": mean_distance,
        "cohesion": 1.0 / (1.0 + mean_distance),
    }


def main() -> None:
    dataset = load_dataset(ROOT / "data" / "knowledge-graph.json")
    store = GraphStore(":memory:")
    store.ingest(dataset)
    papers, citations = _graph(store)
    communities = spectral.spectral_communities(
        papers, citations, max_communities=6, min_size=3
    )

    rows = []
    for query in QUERIES:
        for time in TIMES:
            results = queries.search(store, query, limit=TOP, smooth=time)
            if not results:
                continue
            metrics = _metrics(results, papers, citations, communities)
            rows.append(
                {
                    "query": query,
                    "t": time,
                    **metrics,
                }
            )

    aggregate = {}
    for time in TIMES:
        subset = [row for row in rows if row["t"] == time]
        aggregate[time] = {
            "cited_by": statistics.mean(row["cited_by"] for row in subset),
            "topic_purity": statistics.mean(row["topic_purity"] for row in subset),
            "community_purity": statistics.mean(
                row["community_purity"] for row in subset
            ),
            "cohesion": statistics.mean(row["cohesion"] for row in subset),
            "mean_distance": statistics.mean(
                row["mean_distance"] for row in subset
            ),
        }

    lines = [
        "# Spectral experiment — heat-kernel retrieval",
        "",
        "Reproducible experiment on the bundled 200-paper OpenAlex snapshot.",
        "Generated by `scripts/experiment_spectral.py`.",
        "",
        "## Setup",
        "",
        f"- Queries: {len(QUERIES)}",
        f"- Diffusion times: {TIMES}",
        f"- Top-k: {TOP}",
        "- Baseline: `t = 0` (reciprocal-rank fusion only)",
        "- Communities: spectral bisection, max 6, min size 3",
        "",
        "## Aggregate",
        "",
        "| t | mean cited-by | topic purity | community purity | cohesion | mean citation distance |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for time in TIMES:
        row = aggregate[time]
        lines.append(
            f"| {time:.2f} | {row['cited_by']:.1f} | "
            f"{row['topic_purity']:.3f} | {row['community_purity']:.3f} | "
            f"{row['cohesion']:.3f} | {row['mean_distance']:.2f} |"
        )
    lines += [
        "",
        "## Per query",
        "",
        "| Query | t | cited-by | topic purity | community purity | cohesion |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['query']} | {row['t']:.2f} | {row['cited_by']:.1f} | "
            f"{row['topic_purity']:.3f} | {row['community_purity']:.3f} | "
            f"{row['cohesion']:.3f} |"
        )
    lines += [
        "",
        "## Reading",
        "",
        "- **Foundationality** and **community focus** are structural proxies: a",
        "  higher value means the top 10 include more cited and more",
        "  community-coherent papers.",
        "- **Topic focus** is a content proxy; heat smoothing can lower it",
        "  because it mixes in structurally relevant papers from neighbouring",
        "  topics.",
        "- **Cohesion** is the structural gain: a higher value means the top 10",
        "  are closer in the citation graph.",
        "- The result is not a ground-truth ranking benchmark. It is a",
        "  reproducible structural comparison on a fixed public snapshot.",
        "",
        "## Findings",
        "",
        "On this snapshot, `t = 1.2` changes the top-10 structural profile as",
        "follows (relative to `t = 0`):",
        "",
        f"- mean cited-by: {aggregate[1.2]['cited_by']:.1f} "
        f"({(aggregate[1.2]['cited_by'] / aggregate[0.0]['cited_by'] - 1) * 100:+.1f} %)",
        f"- community purity: {aggregate[1.2]['community_purity']:.3f} "
        f"({(aggregate[1.2]['community_purity'] / aggregate[0.0]['community_purity'] - 1) * 100:+.1f} %)",
        f"- cohesion: {aggregate[1.2]['cohesion']:.3f} "
        f"({(aggregate[1.2]['cohesion'] / aggregate[0.0]['cohesion'] - 1) * 100:+.1f} %)",
        f"- topic purity: {aggregate[1.2]['topic_purity']:.3f} "
        f"({(aggregate[1.2]['topic_purity'] / aggregate[0.0]['topic_purity'] - 1) * 100:+.1f} %)",
        "",
        "The trade-off is the expected one: heat smoothing mixes in",
        "structurally relevant papers from neighbouring topics, so topic",
        "purity can fall while foundationality, community focus and cohesion",
        "rise. `t = 0.5` is the conservative operating point: cited-by",
        f"{(aggregate[0.5]['cited_by'] / aggregate[0.0]['cited_by'] - 1) * 100:+.1f} %, "
        f"community {(aggregate[0.5]['community_purity'] / aggregate[0.0]['community_purity'] - 1) * 100:+.1f} %, "
        f"cohesion {(aggregate[0.5]['cohesion'] / aggregate[0.0]['cohesion'] - 1) * 100:+.1f} %, "
        f"topic {(aggregate[0.5]['topic_purity'] / aggregate[0.0]['topic_purity'] - 1) * 100:+.1f} %.",
        "",
        "## Limitations",
        "",
        "- 200 works, 1,291 internal citation edges, one primary topic per paper.",
        "- 12 fixed queries; no human relevance judgments, so the proxies are",
        "  structural and content summaries, not nDCG.",
        "- The citation graph is undirected for diffusion and distances.",
        "- A different snapshot or topic would change the magnitudes.",
        "",
    ]
    (ROOT / "docs" / "EXPERIMENT.md").write_text("\n".join(lines))
    (ROOT / "docs" / "experiment.json").write_text(
        json.dumps(
            {"queries": QUERIES, "times": TIMES, "top": TOP, "rows": rows},
            ensure_ascii=False,
            indent=1,
        )
        + "\n"
    )
    print("\n".join(lines))
    store.close()


if __name__ == "__main__":
    main()
