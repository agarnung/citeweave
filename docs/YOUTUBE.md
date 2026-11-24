# YouTube metadata — CiteWeave

## Title

CiteWeave — a local-first citation graph on Relate by Neo4j (Kiroween 2026)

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

#Kiroween #Kiro #Neo4j #Relate #GraphDatabase #Cypher #InformationRetrieval

## Chapters

0:00 Intro
0:12 The problem
0:30 Search
0:52 Graph-aware
1:12 Spectral lab
1:34 Path and influence
1:56 Experiment
2:14 Tests
2:30 Close

## Thumbnail

The CiteWeave UI with the graph in gold and the text “A citation graph
that answers back.” No faces, no logos, high contrast.
