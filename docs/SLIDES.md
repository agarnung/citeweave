# CiteWeave — slides

10 slides, 16:9. The deck is [`slides.html`](slides.html); this file is the
content. Palette: `#0b1020` night, `#f4b942` gold, `#6ee7b7` mint,
`#6aa9ff` blue, `#c084fc` violet. Type: sans for text, monospace for code.

## 1 — Title

**CITEWEAVE**
A local-first citation graph on Relate by Neo4j.
Search, traverse and simplify a research graph with no server.

## 2 — The problem

Papers and BibTeX lose the relationships that make a collection useful:

- who cites whom,
- who shares an author,
- which paper bridges two topics,
- what a dense neighbourhood actually says.

A vector store keeps the text and loses the graph. A graph database keeps the
graph but usually needs a server. Relate is the middle: an embedded graph in one
directory.

## 3 — The graph

| Node | Key |
|---|---|
| `Paper` | OpenAlex work id |
| `Author` | OpenAlex author id |
| `Topic` | OpenAlex topic id |
| `Field` | OpenAlex field id |
| `Venue` | OpenAlex source id |

`CITES`, `AUTHORED`, `ABOUT`, `IN_FIELD`, `PUBLISHED_IN`.

200 papers · 768 authors · 25 topics · 1,291 citation edges.

## 4 — Search

- A 384-dimension **vector index** over local embeddings.
- A **full-text index** over title and abstract.
- **Reciprocal rank fusion** of the two lists.
- Scores shown separately: vector, text, fused.

The selected paper is the centre: references left, citing right, authors below,
topics above.

## 5 — Graph-aware

![The UI](screenshot.png)

The **Graph-aware** toggle diffuses the hybrid scores over the citation graph with
the **heat kernel** `exp(-t L)` of the normalized Laplacian. `t = 0` is the
baseline; `t = 0.8` is the demo.

## 6 — Spectral lab

- **Communities** — Fiedler vector and recursive bisection, no hand labels.
- **Fiedler core** — the centre plus the papers that define the main split of a
  dense neighbourhood.
- **Influence** — closeness centrality.

## 7 — Path

The **citation path** is a BFS shortest path between two papers. For an
unweighted graph it is the Johnson special case, and the UI draws the thread on
the graph.

## 8 — Experiment

12 queries · 5 diffusion times · 4 structural proxies. At `t = 1.2` relative to
`t = 0`:

| Metric | Change |
|---|---:|
| mean cited-by | +33.6 % |
| community purity | +19.6 % |
| cohesion | +9.2 % |
| topic purity | -3.2 % |

Reproducible: `scripts/experiment_spectral.py`.

## 9 — Tests

```bash
pytest
# 81 passed
citeweave verify
# OK: schema, embeddings and citations look consistent
```

## 10 — Close

**CiteWeave** · MIT · store committed in the repo · built with Python and Relate.
