# CiteWeave

> **GitHub topics (pendientes de añadir):** `relate`, `neo4j`, `graph-database`, `citation-network`, `spectral`, `python`

**A local-first citation graph: turn a BibTeX file into a queryable graph in Relate by Neo4j, with hybrid search and citation traversal, and no server to deploy.**

Built for the [Relate by Neo4j Hackathon](https://relate.devpost.com/) at NODES 2026.

![CiteWeave web UI](docs/screenshot.png)

## Use case

Researchers and students accumulate papers and BibTeX, but the relationships that
make the collection useful — who cites whom, who shares an author, which paper
bridges two research areas — stay buried in strings. A vector store keeps the text
and loses the relationships; a graph database keeps the relationships but usually
needs a server.

CiteWeave keeps both, locally: one directory is the database, one process answers
the questions.

- “What does this paper build on?” → walk `CITES` backwards.
- “Who cites this paper?” → walk `CITES` forwards.
- “Who works on this topic?” → traverse `ABOUT` and `AUTHORED`.
- “Which paper connects these two areas?” → find papers that cite across topics.
- “What is similar to this abstract?” → hybrid vector + full-text search.

## How it uses Relate

- **Mode: directory.** The store is `store/citeweave/`, committed in this
  repository. It is a Relate directory with a manifest, a write-ahead log and
  Parquet snapshots.
- **Why this mode:** judges can inspect the graph without running the app first,
  the data survives restarts, and the user owns one directory instead of a
  service. In-memory would disappear when the process stops.
- **What the graph models:**

| Node | Key | Properties |
|---|---|---|
| `Paper` | OpenAlex work id | title, year, abstract, doi, type, language, cited_by_count, embedding |
| `Author` | OpenAlex author id | name |
| `Topic` | OpenAlex topic id | name |
| `Field` | OpenAlex field id | name |
| `Venue` | OpenAlex source id | name |

| Relationship | Direction |
|---|---|
| `CITES` | `Paper → Paper` |
| `AUTHORED` | `Author → Paper` |
| `ABOUT` | `Paper → Topic` |
| `IN_FIELD` | `Topic → Field` |
| `PUBLISHED_IN` | `Paper → Venue` |

The graph has **200 papers, 768 authors, 25 topics, 8 fields, 62 venues and
1,291 citation edges**. The citation edges are the subset of OpenAlex
`referenced_works` that point inside the 200-work snapshot, so every edge is
verifiable.

Relate is used for more than storage:

- **Vector index** `paper_embed` on `Paper.embedding` (384 dimensions, cosine)
  and **full-text index** `paper_text` on `Paper.title` + `Paper.abstract`.
- `SEARCH … IN (VECTOR INDEX …)` and `SEARCH … IN (FULLTEXT INDEX …)` in the
  query layer.
- **Reciprocal rank fusion** of the two ranked lists in Python, so the UI can
  show vector, text and fused scores.
- **Graph traversal** for the citation neighbourhood, bridges and
  collaborators.
- **Spectral methods** (`citeweave/spectral.py`): heat-kernel diffusion of the
  hybrid scores, Fiedler communities, a Fiedler core for dense neighbourhoods,
  closeness centrality and BFS citation paths. This is the scientific
  contribution, not a skin: the graph changes the ranking and the views.

## Setup and run

Requires Python 3.10+.

```bash
python3 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .
```

The repository already contains the persistent store. Verify it and serve the UI:

```bash
.venv/bin/citeweave verify --store store/citeweave
.venv/bin/citeweave serve --store store/citeweave
# open http://127.0.0.1:8000/
```

Rebuild the store from the bundled dataset (idempotent, resets first):

```bash
.venv/bin/citeweave ingest data/knowledge-graph.json \
  --store store/citeweave --reset
```

Or use the Make targets:

```bash
make install   # virtualenv + dependencies + editable package
make verify    # schema, embeddings and citations
make serve     # web UI on http://127.0.0.1:8000/
make test      # 81 tests
```

### First result in the terminal

```bash
.venv/bin/citeweave search "link prediction" --limit 3
.venv/bin/citeweave paper W2971167006
.venv/bin/citeweave cite W2971167006 --depth 1
.venv/bin/citeweave bridges "Topic Modeling" "Advanced Graph Neural Networks"
.venv/bin/citeweave authors "Jure Leskovec"
```

## What it does

| Command | What it answers |
|---|---|
| `ingest` | Load an OpenAlex JSON snapshot or a BibTeX file into Relate |
| `search` | Hybrid vector + full-text search, with RRF scores; `--smooth T` diffuses them over the citation graph |
| `paper` | One paper, its authors, topics, venue, references and citing papers |
| `cite` | BFS over `CITES`, `--depth` 1–3 and `--direction refs/cites/both` |
| `bridges` | Papers that cite across two topics |
| `communities` | Spectral communities of the citation graph |
| `simplify` | Fiedler core of a citation neighbourhood |
| `path` | Shortest citation path between two papers |
| `closeness` | Closeness centrality of the citation graph |
| `authors` | Top authors, or one author's co-authors by shared papers |
| `topics` | Topics ranked by paper count |
| `timeline` | Papers per year |
| `stats` | Node and relationship counts |
| `serve` | Web UI and JSON API |
| `export` | Export the graph as JSON |
| `verify` | Check schema, embeddings and citations |

All commands accept `--store DIR` and `--json` where it makes sense.

## Scientific contribution

CiteWeave is also a reproducible experiment. The hybrid relevance scores are
diffused over the citation graph with the heat kernel `exp(-t L)` of the normalized
Laplacian, so the ranking rewards papers that are connected to relevant papers, not
only papers whose text matches. The same Laplacian gives Fiedler communities, a
Fiedler core for dense neighbourhoods, closeness centrality and citation paths.

On the bundled 200-paper snapshot, at `t = 1.2` relative to the `t = 0` baseline:

| Metric | Change |
|---|---:|
| mean OpenAlex citations of the top 10 | +33.6 % |
| spectral community purity | +19.6 % |
| citation cohesion | +9.2 % |
| topic purity | -3.2 % |

`t = 0.5` is the conservative operating point. The trade-off is the expected
one: diffusion mixes in structurally relevant papers from neighbouring topics, so
topic purity can fall while foundationality, community focus and cohesion rise.
The experiment is reproducible with `scripts/experiment_spectral.py`.

- Method and formulas: [`docs/SPECTRAL.md`](docs/SPECTRAL.md).
- Results: [`docs/EXPERIMENT.md`](docs/EXPERIMENT.md).
- Raw rows: [`docs/experiment.json`](docs/experiment.json).

## Web UI

The UI is plain HTML, CSS and JavaScript served by the Python process. It has:

- a search bar with example queries;
- a result list with fused, vector and text scores;
- a paper panel with abstract, authors, topics, venue and DOI;
- an SVG citation neighbourhood: references on the left, citing papers on the
  right, authors below and topics above, clickable to keep walking;
- a **Graph-aware** search toggle that applies heat-kernel diffusion;
- a bridge finder, a collaborator finder and a **Spectral lab** with
  communities, a Fiedler core and closeness centrality;
- a citation-path tool between two papers;
- graph stats, top topics and papers per year.

No framework, no build step, no CDN. The screenshot at the top is the real UI.

## Data

- `data/knowledge-graph.json` — 200 OpenAlex works with 1,291 internal
  citation edges and 384-dimension embeddings (the bundled store).
- `data/demo.json` — a 50-work subset for a fast ingest.
- `data/demo.bib` — the same 50 works as BibTeX, with a custom `cites`
  field for the BibTeX ingest demo.
- `data/raw/openalex-knowledge-graph.json` — the trimmed OpenAlex API
  response the dataset is built from.

Provenance and licenses: [`docs/PROVENANCE.md`](docs/PROVENANCE.md) and
[`data/ATTRIBUTION.md`](data/ATTRIBUTION.md). OpenAlex data is CC0; the code
is MIT.

## Where the data lives

The persistent Relate store is committed at **`store/citeweave/`**:

```
store/citeweave/
  manifest.json
  nodes/
  relationships/
  wal/
  .relate/
```

Point any command at it with `--store store/citeweave`; that is the default.
Judges can inspect the directory directly, or open it with Relate and run Cypher.
The store is regenerated from `data/knowledge-graph.json` by `citeweave ingest`
and is deterministic in content apart from the write-ahead log.

## How it works

```
BibTeX / OpenAlex JSON
        │
        ▼
normalize → local embeddings → Relate directory store
        │
        ├── constraints + range indexes
        ├── full-text index on title/abstract
        └── vector index on embedding (384, cosine)
        │
        ▼
hybrid search (RRF) · citation BFS · bridges · collaborators
        │
        ▼
CLI + JSON API + web UI
```

`GraphStore.ingest()` is idempotent: `MERGE` on keys, `SET` on properties,
`MERGE` on relationships, then `flush()`. Re-running it does not duplicate
nodes or edges. `--reset` removes the store first.

Embeddings run locally. The default install includes `fastembed` and uses
`BAAI/bge-small-en-v1.5` (384 dimensions); the model is downloaded once on
first use. The bundled JSON already contains the document vectors, so only the
query is embedded. Without `fastembed`, `citeweave/embed.py` falls back to a
deterministic hashed bag-of-words embedding, which is lexical, not semantic.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

81 tests cover:

- BibTeX parsing (nested braces, quotes, concatenation, authors, keywords,
  citations);
- embedding dimension, norm and determinism;
- OpenAlex and BibTeX normalization;
- ingestion counts, idempotency, persistence, reset and schema;
- search, traversal, bridges, collaborators, timeline and export;
- the JSON API, the HTTP server and every CLI command;
- the spectral methods and the spectral experiment;
- the bundled demo dataset and the full 200-work dataset.

`citeweave verify` also checks the live store:

```
OK: schema, embeddings and citations look consistent
```

## Project layout

```
citeweave/
  bibtex.py      dependency-free BibTeX reader
  data.py        OpenAlex / BibTeX normalization
  embed.py       local embeddings + deterministic fallback
  graph.py       Relate schema, ingestion, counts
  queries.py     search, traversal, bridges, collaborators
  web.py         stdlib HTTP API + web UI
  cli.py         command line
web/             HTML, CSS, JavaScript (no build step)
data/            bundled datasets and raw snapshot
store/citeweave/ persistent Relate directory store
scripts/         fetch/build the dataset
tests/           81 tests
docs/            architecture, provenance, demo script, submission notes
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — graph model, schema, ingestion, search.
- [Spectral methods](docs/SPECTRAL.md) — heat kernel, Fiedler communities, core, paths.
- [Experiment](docs/EXPERIMENT.md) — reproducible structural comparison.
- [Video script](docs/DEMO.md) — 2:40 shot map and narration.
- [Slides](docs/SLIDES.md) — slide content and the HTML deck.
- [YouTube metadata](docs/YOUTUBE.md) — title, description, chapters, tags.
- [Storyboard](docs/STORYBOARD.md) — visual direction per shot.
- [Provenance](docs/PROVENANCE.md) — OpenAlex query, license, embeddings.
- [Submission notes](docs/SUBMISSION.md) — Devpost fields and checklist.

## Rebuilding the dataset

The snapshot is already in the repository. To rebuild the derived files and
embeddings:

```bash
.venv/bin/pip install -r requirements-build.txt   # fastembed
.venv/bin/python scripts/build_dataset.py
```

This reads `data/raw/openalex-knowledge-graph.json`, writes
`data/knowledge-graph.json`, `data/demo.json` and `data/demo.bib`. It is
deterministic apart from the embedding model version.

## Limitations

- The corpus is 200 works, not the whole OpenAlex. Citation edges outside it
  are dropped by design.
- A paper has one primary topic in this model.
- The web server is single-threaded because Relate connections are
  thread-affine; it is a local demo, not a multi-user service.
- The hashed fallback embedding is lexical. Install `fastembed` for semantic
  embeddings.

## Hackathon submission

Public repository with the **`relate`** GitHub topic (required) and
`relate-neo4j-hackathon` (recommended). The Devpost fields, the judging
criteria mapping and the final checklist are in
[`docs/SUBMISSION.md`](docs/SUBMISSION.md).

## License

MIT. See [`LICENSE`](LICENSE).
