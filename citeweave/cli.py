"""Command-line interface for CiteWeave."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import queries
from .data import load_dataset
from .graph import GraphStore
from .web import serve

DEFAULT_STORE = Path(__file__).resolve().parent.parent / "store" / "citeweave"
if not DEFAULT_STORE.parent.is_dir():
    DEFAULT_STORE = Path.cwd() / "store" / "citeweave"


def _print_paper(paper: dict) -> None:
    authors_raw = paper.get("authors") or []
    authors = ", ".join(
        author["name"] if isinstance(author, dict) else str(author)
        for author in authors_raw
    ) or "unknown authors"
    print(f"{paper['key']}  {paper.get('year') or '----'}  {paper['title']}")
    print(f"  {authors}")
    venue = paper.get("venue")
    if isinstance(venue, dict):
        venue = venue.get("name")
    if venue:
        print(f"  venue: {venue}")
    topics_raw = paper.get("topics") or []
    topics = [
        topic["name"] if isinstance(topic, dict) else str(topic)
        for topic in topics_raw
    ]
    if topics:
        print(f"  topics: {', '.join(topics)}")
    if paper.get("doi"):
        print(f"  doi: {paper['doi']}")
    if paper.get("scores"):
        scores = paper["scores"]
        line = (
            f"  scores: fused={scores['fused']:.4f} "
            f"vector={scores['vector']:.4f} text={scores['text']:.4f}"
        )
        if scores.get("smoothed") is not None:
            line += f" smoothed={scores['smoothed']:.4f}"
        print(line)
    if paper.get("abstract"):
        abstract = paper["abstract"]
        print(f"  {abstract[:280]}{'...' if len(abstract) > 280 else ''}")
    print()


def _require_data(store: GraphStore) -> bool:
    if not store.has_data():
        print(
            "The store is empty. Run: citeweave ingest data/knowledge-graph.json",
            file=sys.stderr,
        )
        return False
    return True


def _cmd_ingest(args) -> int:
    dataset = load_dataset(args.path)
    store = GraphStore(args.store, reset=args.reset)
    try:
        counts = store.ingest(dataset)
    finally:
        store.close()
    print(f"Ingested {args.path} into {args.store}")
    for name, value in counts.items():
        print(f"  {name:16s} {value}")
    return 0


def _cmd_search(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.search(
            store, args.query, limit=args.limit, smooth=args.smooth
        )
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    if not results:
        print("No results.")
        return 0
    print(f"{len(results)} results for {args.query!r}\n")
    for paper in results:
        _print_paper(paper)
    return 0


def _cmd_paper(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        result = queries.paper(store, args.key)
    finally:
        store.close()
    if result is None:
        print(f"Paper {args.key!r} not found.", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return 0
    _print_paper(result)
    print(f"  references: {len(result['references'])}")
    for reference in result["references"][:10]:
        print(f"    <- {reference['key']}  {reference['title']}")
    print(f"  cited by: {len(result['cited_by'])}")
    for citation in result["cited_by"][:10]:
        print(f"    -> {citation['key']}  {citation['title']}")
    return 0


def _cmd_cite(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        result = queries.citation_neighborhood(
            store, args.key, depth=args.depth, direction=args.direction
        )
    finally:
        store.close()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return 0
    print(f"Citation neighbourhood of {args.key} (depth {args.depth})")
    for node in result["nodes"]:
        indent = "  " * node["depth"]
        print(f"{indent}{node['role']:10s} {node['key']}  {node['title']}")
    print(f"{len(result['nodes'])} nodes, {len(result['edges'])} edges")
    return 0


def _cmd_bridges(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.bridges(store, args.left, args.right, limit=args.limit)
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    if not results:
        print("No bridge papers found for those topics.")
        return 0
    print(f"Papers bridging {args.left!r} and {args.right!r}\n")
    for paper in results:
        print(f"{paper['cross']:3d} cross-citations  {paper['key']}  {paper['title']}")
    return 0


def _cmd_authors(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        if args.author:
            results = queries.collaborators(store, args.author, limit=args.limit)
        else:
            results = queries.top_authors(store, limit=args.limit)
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    if not results:
        print("No authors found.")
        return 0
    for author in results:
        count = author.get("shared", author.get("papers", 0))
        print(f"{count:3d}  {author['name']}  ({author['key']})")
    return 0


def _cmd_topics(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.topics(store, limit=args.limit)
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    for topic in results:
        print(f"{topic['papers']:3d}  {topic['name']}  ({topic['key']})")
    return 0


def _cmd_timeline(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.timeline(store)
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    for row in results:
        print(f"{row['year']}  {'#' * min(row['papers'], 60)} {row['papers']}")
    return 0


def _cmd_stats(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        counts = store.counts()
    finally:
        store.close()
    if args.json:
        print(json.dumps(counts, ensure_ascii=False, indent=1))
        return 0
    for name, value in counts.items():
        print(f"{name:16s} {value}")
    return 0


def _cmd_serve(args) -> int:
    store = GraphStore(args.store)
    if not _require_data(store):
        store.close()
        return 1
    try:
        serve(store, host=args.host, port=args.port)
    finally:
        store.close()
    return 0


def _cmd_export(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        data = queries.export_graph(store)
    finally:
        store.close()
    payload = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    if args.output:
        Path(args.output).write_text(payload + "\n")
        print(f"Wrote {args.output}")
    else:
        print(payload)
    return 0


def _cmd_verify(args) -> int:
    store = GraphStore(args.store)
    problems: list[str] = []
    try:
        counts = store.counts()
        if counts["papers"] == 0:
            problems.append("store has no papers")
        bad_embeddings = store.conn.execute(
            "MATCH (p:Paper) WHERE p.embedding IS NULL "
            "OR size(p.embedding) <> 384 RETURN count(p) AS n"
        ).fetchone()["n"]
        if bad_embeddings:
            problems.append(f"{bad_embeddings} papers without a 384-dim embedding")
        dangling = store.conn.execute(
            "MATCH (a:Paper)-[:CITES]->(b:Paper) WHERE a.key = b.key "
            "RETURN count(*) AS n"
        ).fetchone()["n"]
        if dangling:
            problems.append(f"{dangling} self-citations")
        indexes = store.conn.execute("SHOW INDEXES").fetchall()
        names = {row.get("name") for row in indexes}
        for required in ("paper_key", "paper_embed", "paper_text"):
            if required not in names:
                problems.append(f"missing index {required}")
    finally:
        store.close()
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, indent=1))
    elif problems:
        print("FAIL")
        for problem in problems:
            print(f"  - {problem}")
    else:
        print("OK: schema, embeddings and citations look consistent")
    return 0 if not problems else 1


def _cmd_communities(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.communities(
            store,
            max_communities=args.max,
            min_size=args.min_size,
            top=args.top,
        )
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    for community in results:
        print(
            f"community {community['id']}  {community['size']} papers"
        )
        for paper in community["papers"]:
            print(
                f"  {paper['key']}  {paper.get('year') or '----'}  "
                f"{paper['title']}"
            )
        print()
    return 0


def _cmd_simplify(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        result = queries.simplify(
            store, args.key, depth=args.depth, size=args.size
        )
    finally:
        store.close()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return 0
    if not result["nodes"]:
        print(f"Paper {args.key!r} has no spectral core.", file=sys.stderr)
        return 1
    print(
        f"Fiedler core of {args.key}  "
        f"({result['size']} papers, depth {args.depth})"
    )
    for node in result["nodes"]:
        marker = "*" if node["center"] else " "
        print(
            f" {marker} {node['key']}  {node.get('year') or '----'}  "
            f"{node['title']}  "
            f"[fiedler={node['fiedler']:.4f} score={node['score']:.4f}]"
        )
    return 0


def _cmd_path(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        result = queries.citation_path(store, args.source, args.target)
    finally:
        store.close()
    if result is None:
        print(
            f"No citation path between {args.source!r} and {args.target!r}.",
            file=sys.stderr,
        )
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return 0
    print(
        f"Citation path {args.source} -> {args.target} "
        f"({result['length']} hops)"
    )
    for node in result["nodes"]:
        print(f"  {node['key']}  {node.get('year') or '----'}  {node['title']}")
    return 0


def _cmd_closeness(args) -> int:
    store = GraphStore(args.store)
    try:
        if not _require_data(store):
            return 1
        results = queries.closeness(
            store,
            limit=args.limit,
            key=args.key,
            depth=args.depth,
        )
    finally:
        store.close()
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1, default=str))
        return 0
    for paper in results:
        print(
            f"{paper['closeness']:.6f}  {paper['key']}  "
            f"{paper.get('year') or '----'}  {paper['title']}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="citeweave",
        description="A local-first citation graph on Relate by Neo4j.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="ingest a JSON or BibTeX dataset")
    ingest.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    ingest.add_argument("path")
    ingest.add_argument("--reset", action="store_true", help="delete the store first")
    ingest.set_defaults(func=_cmd_ingest)

    search = sub.add_parser("search", help="hybrid vector + full-text search")
    search.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    search.add_argument(
        "--smooth",
        type=float,
        default=0.0,
        help="heat-kernel diffusion time over the citation graph (0 disables)",
    )
    search.add_argument("--json", action="store_true")
    search.set_defaults(func=_cmd_search)

    paper_cmd = sub.add_parser("paper", help="show one paper and its relationships")
    paper_cmd.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    paper_cmd.add_argument("key")
    paper_cmd.add_argument("--json", action="store_true")
    paper_cmd.set_defaults(func=_cmd_paper)

    cite = sub.add_parser("cite", help="walk the citation graph")
    cite.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    cite.add_argument("key")
    cite.add_argument("--depth", type=int, default=1)
    cite.add_argument(
        "--direction", choices=["refs", "cites", "both"], default="both"
    )
    cite.add_argument("--json", action="store_true")
    cite.set_defaults(func=_cmd_cite)

    bridges = sub.add_parser("bridges", help="papers that cite across two topics")
    bridges.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    bridges.add_argument("left")
    bridges.add_argument("right")
    bridges.add_argument("--limit", type=int, default=10)
    bridges.add_argument("--json", action="store_true")
    bridges.set_defaults(func=_cmd_bridges)

    authors = sub.add_parser("authors", help="top authors or one author's collaborators")
    authors.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    authors.add_argument("author", nargs="?", default=None)
    authors.add_argument("--limit", type=int, default=10)
    authors.add_argument("--json", action="store_true")
    authors.set_defaults(func=_cmd_authors)

    topics = sub.add_parser("topics", help="topics by paper count")
    topics.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    topics.add_argument("--limit", type=int, default=50)
    topics.add_argument("--json", action="store_true")
    topics.set_defaults(func=_cmd_topics)

    timeline_cmd = sub.add_parser("timeline", help="papers per year")
    timeline_cmd.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    timeline_cmd.add_argument("--json", action="store_true")
    timeline_cmd.set_defaults(func=_cmd_timeline)

    stats = sub.add_parser("stats", help="node and relationship counts")
    stats.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    stats.add_argument("--json", action="store_true")
    stats.set_defaults(func=_cmd_stats)

    serve_cmd = sub.add_parser("serve", help="serve the web UI")
    serve_cmd.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    serve_cmd.set_defaults(func=_cmd_serve)

    export_cmd = sub.add_parser("export", help="export the graph as JSON")
    export_cmd.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    export_cmd.add_argument("--output", default=None)
    export_cmd.set_defaults(func=_cmd_export)

    communities = sub.add_parser(
        "communities", help="spectral communities of the citation graph"
    )
    communities.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    communities.add_argument("--max", type=int, default=6)
    communities.add_argument("--min-size", type=int, default=3)
    communities.add_argument("--top", type=int, default=5)
    communities.add_argument("--json", action="store_true")
    communities.set_defaults(func=_cmd_communities)

    simplify = sub.add_parser(
        "simplify", help="Fiedler core of a citation neighbourhood"
    )
    simplify.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    simplify.add_argument("key")
    simplify.add_argument("--depth", type=int, default=1)
    simplify.add_argument("--size", type=int, default=12)
    simplify.add_argument("--json", action="store_true")
    simplify.set_defaults(func=_cmd_simplify)

    path = sub.add_parser("path", help="shortest citation path between two papers")
    path.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    path.add_argument("source")
    path.add_argument("target")
    path.add_argument("--json", action="store_true")
    path.set_defaults(func=_cmd_path)

    closeness = sub.add_parser(
        "closeness", help="closeness centrality of the citation graph"
    )
    closeness.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    closeness.add_argument("--limit", type=int, default=10)
    closeness.add_argument("--key", default=None)
    closeness.add_argument("--depth", type=int, default=None)
    closeness.add_argument("--json", action="store_true")
    closeness.set_defaults(func=_cmd_closeness)

    verify = sub.add_parser("verify", help="check schema, embeddings and citations")
    verify.add_argument("--store", default=str(DEFAULT_STORE), help="Relate store path")
    verify.add_argument("--json", action="store_true")
    verify.set_defaults(func=_cmd_verify)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
