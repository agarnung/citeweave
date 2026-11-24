# Provenance

## Bibliographic data

- **Source:** OpenAlex API, <https://api.openalex.org/works>.
- **Query:** `filter=title.search:knowledge graph`, sorted by
  `cited_by_count:desc`, 200 works.
- **Snapshot date:** 2026-11-23.
- **Fields used:** `id`, `doi`, `title`, `publication_year`,
  `cited_by_count`, `referenced_works`, `authorships`, `primary_topic`,
  `primary_location`, `abstract_inverted_index`, `type`, `language`.
- **License:** OpenAlex data is released under **CC0 1.0**
  (<https://creativecommons.org/publicdomain/zero/1.0/>). The snapshot is
  redistributed here under the same terms.
- **Citation edges:** only `referenced_works` that point to another work in the
  same 200-work snapshot are kept. References outside the snapshot are dropped,
  so every `CITES` edge is verifiable inside the bundled graph.
- **Abstracts:** reconstructed from `abstract_inverted_index` and trimmed of HTML.

The bundled `data/raw/openalex-knowledge-graph.json` is the trimmed API
response used to build the dataset. `scripts/build_dataset.py` is the only code that
transforms it.

## Embeddings

- **Model:** `BAAI/bge-small-en-v1.5`, 384 dimensions, through `fastembed`.
- **Input:** `title + ". " + abstract` (or the title when there is no abstract).
- **Normalization:** L2-normalized; values rounded to six decimals for the
  bundled JSON.
- **Where they run:** locally, in process. No embedding API, no key, no network at
  query time once the model is cached.
- **Fallback:** if `fastembed` is not installed, `citeweave/embed.py` uses a
  deterministic hashed bag-of-words embedding (words + character 4-grams, signed
  hashing, L2-normalized). It is lexical, not semantic, and the README says so.

## Demo corpus

`data/demo.json` and `data/demo.bib` are a 50-work subset of the same OpenAlex
snapshot, chosen for internal citations and abstracts. `data/demo.bib` carries the
citation links in a custom `cites` field so the BibTeX ingest path can rebuild the
same graph. It is generated, not hand-edited.

## Code and assets

- All code in this repository is original and MIT-licensed (`LICENSE`).
- The web UI is plain HTML, CSS and JavaScript. No framework, no build step, no
  third-party JavaScript library.
- The only runtime dependencies are `relate-db` and `numpy`; `fastembed` is
  optional for semantic embeddings.
- No personal data, no user tracking, no telemetry, no external calls at runtime.
