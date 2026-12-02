# YouTube metadata — CiteWeave

## Title

CiteWeave — a local-first citation graph on Relate by Neo4j

## Description

CiteWeave turns a BibTeX file into a citation graph in Relate by Neo4j and
answers the questions a vector store cannot: what does this paper build on, who
works on it, and which paper bridges two areas.

- Hybrid search: 384-dimension vector index + full-text index + RRF.
- Graph-aware search: heat-kernel diffusion of the hybrid scores.
- Spectral lab: Fiedler communities, Fiedler core, closeness centrality.
- Citation path: BFS shortest path between two papers.
- 200 papers, 768 authors, 1,291 citation edges, local embeddings.
- 81 tests, `verify` OK, persistent store committed.

Code (MIT): https://github.com/agarnung/citeweave
Built with: Python, relate-db, Neo4j, numpy, fastembed, HTML, CSS, JavaScript.

#Neo4j #Relate #GraphDatabase #Cypher #InformationRetrieval #Python

## Chapters

0:00 Intro
0:11 The problem
0:31 Search
0:49 Graph-aware
0:59 Spectral lab
1:11 Citation path
1:22 Experiment
1:37 Tests
1:47 Close

## Thumbnail

`video-edit/thumbnail.png` — the CiteWeave UI with the graph in gold and the
text “A citation graph that answers back.” No faces, no logos, high contrast.
