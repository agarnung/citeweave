# Devpost submission notes

## Project name

CiteWeave

## Elevator pitch

A local-first citation graph that turns a BibTeX file into a queryable graph in
Relate by Neo4j, with hybrid search and citation traversal, and no server.

## Inspiration

Every researcher accumulates papers and BibTeX, but the interesting part — who
cites whom, who collaborates, which paper bridges two fields — is buried in
strings. A vector store keeps the text and loses the relationships; a graph
database keeps the relationships but usually needs a server. Relate is the missing
middle: an embedded graph in one directory.

## What it does

- Ingests an OpenAlex JSON snapshot or a BibTeX file.
- Builds a graph of papers, authors, topics, fields and venues.
- Runs hybrid retrieval: a 384-dimension vector index plus a full-text index,
  fused with reciprocal rank fusion.
- Walks the citation graph, finds bridge papers between two topics, ranks
  collaborators, and plots papers per year.
- Serves a dependency-free web UI and a JSON API from the same process.

## How we built it

- Python 3, `relate-db` (embedded Relate), `numpy`, `fastembed` for local
  embeddings.
- A small BibTeX reader with no dependency, a normalizer for OpenAlex and
  BibTeX, a thin `GraphStore` wrapper, a query module and a stdlib
  `http.server` UI.
- 81 tests, including idempotent ingestion, persistence across reopen, the
  JSON API and every CLI command.

## Challenges

- Keeping the graph honest: only references inside the 200-work corpus become
  `CITES` edges, so every edge is verifiable.
- Relate connections are thread-affine; the web server is single-threaded on
  purpose, and the architecture document explains why.
- Making the demo run without an API key: the bundled store already contains the
  embeddings, and the fallback embedder keeps the CLI usable offline.

## Accomplishments

- A persistent store judges can inspect, not an in-memory demo.
- Hybrid search that exposes vector, text, fused and smoothed scores.
- Heat-kernel graph-aware retrieval, Fiedler communities, a Fiedler core,
  closeness centrality and citation paths.
- A graph UI that is generated from the Relate traversal, not a static image.
- 81 tests and a reproducible dataset build script.

## What we learned

- Embedded graphs change the deployment story: the store is a directory, not a
  service.
- The graph can change the ranking, not only the view: heat-kernel diffusion of
  the hybrid scores is a real retrieval method.
- Reciprocal rank fusion is a few lines of Python and makes a hybrid search
  explainable.
- Relate's `SEARCH` clause and vector index are enough for a local research
  assistant.

## What's next

- Ingest a user's own Zotero/BibTeX library with one command.
- Add paper PDFs and page-level citations.
- Export a subgraph for a literature review.

## Built with

python, relate-db, neo4j, cypher, numpy, fastembed, bge-small-en-v1.5,
openalex, html, css, javascript, pytest

## Try it out

- Repository: <https://github.com/agarnung/citeweave>
- Video: <https://youtu.be/…> (fill after recording)
- Run: `make install && make verify && make serve`

## Devpost checklist

- [ ] Public GitHub repository.
- [ ] Topic `relate` added to the repository (required).
- [ ] Topic `relate-neo4j-hackathon` added (recommended).
- [ ] Persistent Relate store committed: `store/citeweave/`.
- [ ] README answers “how are you using Relate, and why?”.
- [ ] README states the mode (directory) and why.
- [ ] Demo video, 1–2 minutes, public on YouTube.
- [ ] Project description: use case and what connects to what.
- [ ] Working code with Relate actually running.
- [ ] `citeweave verify` passes.

## Judging criteria

| Criterion | Where it is addressed |
|---|---|
| Creativity (10) | A research graph that treats citations, authors and topics as one local object; hybrid retrieval with RRF, heat-kernel diffusion, Fiedler communities and a Fiedler core over an embedded graph. |
| Relate and connected context (30) | `CITES`, `AUTHORED`, `ABOUT`, `IN_FIELD`, `PUBLISHED_IN`; traversal, bridges, collaborators, timeline; vector + full-text `SEARCH`; persistent directory store. |
| Functionality and completeness (25) | Ingest, search, paper, cite, bridges, authors, topics, timeline, stats, serve, export, verify; 81 tests. |
| Usefulness (20) | Researchers and students can ask “what does this build on?”, “who works on this?”, “what connects these two areas?” and “what is the core of this dense neighbourhood?” without a server. |
| Documentation and reproducibility (15) | README, `docs/ARCHITECTURE.md`, `docs/PROVENANCE.md`, `docs/SPECTRAL.md`, `docs/EXPERIMENT.md`, `docs/DEMO.md`, `docs/SLIDES.md`, `make demo`, bundled store and dataset. |
