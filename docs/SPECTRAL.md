# Spectral methods

CiteWeave uses four spectral graph methods. They are the scientific
contribution of the project: the product is a citation graph, so the retrieval and
the views should use the graph, not only the text.

## Notation

- `G = (V, E)` is the undirected citation graph of the ingested papers.
- `A` is the symmetric adjacency matrix, `A_ij = 1` when `i` and `j` are joined
  by a citation, `0` otherwise.
- `d_i = sum_j A_ij` is the degree, `D = diag(d)`.
- `L = I - D^{-1/2} A D^{-1/2}` is the normalized Laplacian.
- `s` is the hybrid relevance vector from reciprocal-rank fusion (RRF).

The graph is undirected for diffusion and distances because a citation is a
relationship between two papers, not a direction of influence. The `CITES` edge
keeps its direction for provenance.

## Heat-kernel retrieval

The heat kernel of the graph is

```
K_t = exp(-t L) = U exp(-t Lambda) U^T
```

where `L = U Lambda U^T` is the eigendecomposition of the normalized
Laplacian. The graph-aware score is

```
s_t = K_t s
```

and the returned ranking is `s_t` normalized to `[0, 1]`, with the hybrid score
as the tie-break. `t = 0` is exactly the hybrid ranking; larger `t` diffuses
relevance along citation paths. The implementation computes `K_t` with
`numpy.linalg.eigh` and applies it in `citeweave/spectral.py`.

Why the normalized Laplacian: it is scale-free with respect to degree, so a highly
cited survey does not dominate the diffusion only because it has many edges.

## Fiedler communities

The second eigenvector `u_2` of `L` (the Fiedler vector) is the smoothest
non-trivial function on the graph. Its sign split is the best one-dimensional
cut. `citeweave/spectral.py` splits the largest community by the median of
`u_2`, recursively, until `max_communities` is reached or a split would create a
community smaller than `min_size`. The result is deterministic: ties are broken by
paper key. This is the same spectral idea as the author's knowledge-graph
exploration work, reduced to 200 nodes so it runs in milliseconds.

## Fiedler core

A citation neighbourhood can be dense (a survey can have hundreds of references).
The Fiedler core keeps the papers that define the principal split of the
neighbourhood:

```
score(i) = |u_2(i)| * (1 + log(1 + cited_by_count(i)))
```

The centre and the highest-scoring papers form the core. The two sides of the
split are preserved, so the simplification is structural, not a random sample.

## Closeness and paths

BFS gives the unweighted shortest path between two papers and the closeness
centrality

```
C(i) = (r_i - 1) / sum_{j in reach(i)} d(i, j)
```

where `r_i` is the number of reachable papers. For an unweighted graph this is
the all-pairs BFS that Johnson's algorithm reduces to; the implementation uses
BFS directly, which is simpler and exact here. The path is the "citation thread"
between two papers.

## Experiment

`scripts/experiment_spectral.py` runs 12 fixed queries at
`t in {0, 0.25, 0.5, 0.8, 1.2}` and reports four structural proxies for
the top 10:

- mean OpenAlex citation count (foundationality);
- share in the most common primary topic (topic focus);
- share in the most common spectral community (community focus);
- `1 / (1 + mean pairwise citation distance)` (citation cohesion).

The full table is in [`EXPERIMENT.md`](EXPERIMENT.md) and the raw rows in
[`experiment.json`](experiment.json).

## Results

At `t = 1.2`, relative to `t = 0`:

| Metric | Change |
|---|---:|
| mean cited-by | +33.6 % |
| community purity | +19.6 % |
| cohesion | +9.2 % |
| topic purity | -3.2 % |

At `t = 0.5`, the conservative operating point:

| Metric | Change |
|---|---:|
| mean cited-by | +14.3 % |
| community purity | +5.9 % |
| cohesion | +4.8 % |
| topic purity | -2.1 % |

The trade-off is expected: diffusion mixes in structurally relevant papers from
neighbouring topics, so topic purity can fall while foundationality, community
focus and cohesion rise. `t = 0.5` is the default for the "Graph-aware" toggle;
`t = 0.8` is the more aggressive setting used in the demo.

## Limitations

- 200 works and 1,291 internal citation edges; one primary topic per paper.
- 12 fixed queries; the proxies are structural and content summaries, not human
  relevance judgments, so this is not an nDCG benchmark.
- The graph is undirected for diffusion and distances.
- A different snapshot or topic would change the magnitudes.

## Reproducibility

```bash
.venv/bin/python scripts/experiment_spectral.py
```

The script is deterministic and writes `docs/EXPERIMENT.md` and
`docs/experiment.json`. It uses the bundled store's data, not the network.

## References

- F. R. K. Chung, *Spectral Graph Theory*, AMS, 1997.
- M. Fiedler, “Algebraic connectivity of graphs”, 1973.
- D. B. Johnson, “Efficient algorithms for shortest paths in sparse
  networks”, 1977.
- L. Page, S. Brin, R. Motwani and T. Winograd, “The PageRank citation
  ranking”, 1999.
- G. V. Cormack, C. L. A. Clarke and S. Buettcher, “Reciprocal rank fusion
  outperforms Condorcet and individual rank learning methods”, 2009.
