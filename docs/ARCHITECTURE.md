# Architecture

CiteWeave is a small, local-first research graph. The interesting part is not
the web UI; it is that every question the UI asks is answered by walking the
graph in Relate, and that the graph survives restarts as a directory on disk.

```
OpenAlex JSON / BibTeX
        │
        ▼
  normalize (citeweave/data.py)          authors, topics, fields, venues, citations
        │
        ▼
  embeddings (citeweave/embed.py)        BAAI/bge-small-en-v1.5, 384 dims, local
        │
        ▼
  Relate directory store (citeweave/graph.py)
        │   constraints + range indexes
        │   full-text index on Paper.title/abstract
        │   vector index on Paper.embedding (cosine)
        ▼
  queries (citeweave/queries.py) ──► CLI (citeweave/cli.py)
                              └──► HTTP API + web UI (citeweave/web.py, web/)
```

## Graph model

| Node | Key | Important properties |
|---|---|---|
| `Paper` | OpenAlex work id (`W…`) | title, year, abstract, doi, type, language, cited_by_count, embedding |
| `Author` | OpenAlex author id (`A…`) | name |
| `Topic` | OpenAlex topic id (`T…`) | name |
| `Field` | OpenAlex field id (`F…`) | name |
| `Venue` | OpenAlex source id (`S…`) | name |

| Relationship | Direction | Meaning |
|---|---|---|
| `CITES` | `Paper → Paper` | the citing paper references the cited paper |
| `AUTHORED` | `Author → Paper` | authorship |
| `ABOUT` | `Paper → Topic` | primary topic |
| `IN_FIELD` | `Topic → Field` | topic taxonomy |
| `PUBLISHED_IN` | `Paper → Venue` | venue |

The graph is intentionally narrow. Every relationship is a fact from the source
metadata, not an inferred edge. Self-citations and references outside the ingested
set are dropped at ingestion time, so the graph never contains a dangling `CITES`
edge.

## Why a directory store

The hackathon asks for a persistent store that judges can inspect. A directory
store is the right shape for that:

- **It is inspectable.** `store/citeweave/` is committed in this repository:
  a manifest, a write-ahead log and Parquet snapshots. Judges can point Relate at
  it, or read the manifest, without running the app first.
- **It is local-first.** No server, no signup, no network. The whole graph is one
  directory the user owns.
- **It survives restarts.** The tests close and reopen the store to prove it.

In-memory mode is used only by the tests, where the store lifetime is the test
case.

## Schema and indexes

`GraphStore._create_schema()` creates the constraints and indexes with
`IF NOT EXISTS`, so reopening a store is safe:

- unique keys on `Paper`, `Author`, `Topic`, `Field` and `Venue`;
- a range index on `Paper.year` and on `Author.name`;
- `paper_text`, a full-text index over `Paper.title` and `Paper.abstract`;
- `paper_embed`, a vector index over `Paper.embedding`
  (`vector.dimensions: 384`, `vector.similarity_function: cosine`).

## Ingestion

`GraphStore.ingest()` is idempotent:

1. Normalize the input into `Dataset` (`citeweave/data.py`).
2. Compute embeddings only for papers that do not already carry a valid
   384-dimension vector.
3. Upsert authors, fields, topics and venues with `MERGE` + `SET`.
4. Upsert papers with `MERGE` + `SET`, including the embedding.
5. Upsert `AUTHORED`, `ABOUT`, `IN_FIELD`, `PUBLISHED_IN` and `CITES` edges
   with `UNWIND` batches and `MERGE`.
6. `flush()` so the snapshot is on disk.

Running `ingest` twice gives the same counts. `--reset` deletes the store first.

## Search

`queries.search()` runs two index queries:

- vector: `SEARCH p IN (VECTOR INDEX paper_embed FOR $vector LIMIT k)`;
- full text: `SEARCH p IN (FULLTEXT INDEX paper_text FOR $query LIMIT k)`.

The two ranked lists are fused with reciprocal rank fusion
(`1 / (60 + rank + 1)`), then the top `limit` papers are expanded with authors,
topics and venue. The response keeps the three scores, so the UI can show why a
paper matched.

The vector search uses the same local model as ingestion. If `fastembed` is not
installed, `citeweave/embed.py` falls back to a deterministic hashed
bag-of-words embedding, which keeps the demo offline; the README says the fallback
is lexical.

## Traversal

Citation traversal is breadth-first in Python over small per-level Cypher queries,
not `shortestPath`. This is deliberate:

- the UI needs the actual nodes and edges of the neighbourhood, not only a path;
- depth is capped at 3, so the frontier stays small;
- the query is easy to test and does not depend on a path procedure.

## Spectral methods

`citeweave/spectral.py` is the scientific contribution:

- **heat-kernel retrieval** — the normalized Laplacian `L = I - D^{-1/2} A
  D^{-1/2}`, the heat kernel `K_t = exp(-t L)` and the graph-smoothed scores
  `K_t s`, min-max normalized. `t = 0` is the hybrid baseline;
- **Fiedler communities** — recursive median bisection by the second
  eigenvector of `L`, with a minimum size and deterministic ties;
- **Fiedler core** — the centre plus the papers with the largest
  `|u_2| (1 + log(1 + cited_by_count))` in a citation neighbourhood;
- **closeness centrality and citation paths** — BFS, the unweighted Johnson
  special case, for the influence view and the citation thread.

The reproducible experiment is `scripts/experiment_spectral.py`; the method is in
`docs/SPECTRAL.md` and the results are in `docs/EXPERIMENT.md`.

## Web layer

`citeweave/web.py` is a dependency-free `http.server` application. It exposes a
small JSON API and serves `web/`. Relate connections are thread-affine, so the
server is single-threaded (`HTTPServer`) and the store is opened once on the serving
thread. Each request is short, and the demo is local.

## Tests

`tests/` has 81 tests:

- `test_bibtex.py`: parser edge cases;
- `test_embed.py`: dimension, norm, determinism;
- `test_data.py`: OpenAlex and BibTeX normalization;
- `test_graph.py`: counts, idempotency, persistence, reset, schema;
- `test_queries.py`: search, traversal, bridges, collaborators, export;
- `test_spectral.py`: heat kernel, smoothing, Fiedler communities and core,
  paths, closeness;
- `test_web.py`: JSON API and HTTP endpoints;
- `test_cli.py`: every CLI command;
- `test_integration.py`: the bundled datasets.

## Limitations

- The sample corpus is 200 works, not a complete bibliography. The citation
  graph is the subset of references that point inside that corpus.
- The hashed fallback embedding is lexical. With `fastembed` installed the
  embeddings are semantic, but the project does not call an LLM at query time.
- The web server is single-threaded by design (Relate connections are
  thread-affine). It is a local demo, not a multi-user service.
- Topic assignment comes from OpenAlex `primary_topic`; a paper has at most one
  topic in this model.
