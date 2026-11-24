# Attribution

The bibliographic metadata in `data/raw/openalex-knowledge-graph.json` and the
derived files `data/knowledge-graph.json`, `data/demo.json` and `data/demo.bib`
come from **OpenAlex** (<https://openalex.org>).

OpenAlex data is released under the **CC0 1.0 Universal** public domain
dedication: <https://creativecommons.org/publicdomain/zero/1.0/>.

Snapshot: 2026-11-23. Query: `title.search:knowledge graph`, 200 works sorted
by citation count. Citation edges are the subset of `referenced_works` that point
inside the snapshot.

The embeddings were computed locally with `BAAI/bge-small-en-v1.5` through
`fastembed`; the model is distributed under its own license. No model weights are
redistributed in this repository.

The code is original and MIT-licensed (`LICENSE`).
