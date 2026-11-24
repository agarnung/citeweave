# Video — CiteWeave (2:40)

> **Objective:** a 2:40 screen recording (≤3 min) in English, showing CiteWeave
> working on the bundled store. No secrets, no network, no real data.
>
> **Final duration = the audio duration.** Record at least the seconds in the
> “Record ≥” column and let the editor trim to the voice.

## 1. Before recording

- Chrome or Firefox, zoom **100 %**, dark theme, window **1600×1000**.
- Close personal tabs, mail, Slack and notifications; hide the bookmarks bar.
- Run:
  ```bash
  cd /opt/proyectos_personales/concursos/programacion/20-relate-neo4j
  .venv/bin/citeweave verify
  .venv/bin/citeweave serve --store store/citeweave
  # http://127.0.0.1:8000/
  ```
- The page auto-runs `link prediction`; the graph and the first paper are ready.
- Record with OBS: **1920×1080, 30 fps, H.264, MP4**, window capture.
- Microphone **off**: add the voice-over in the editor.

## 2. Shot map

| # | Final | Record ≥ | Visual | Type |
|---|---|---|---|---|
| 01 | 0:00–0:12 | — | Title card (`docs/slides.html`, slide 1) | Slide |
| 02 | 0:12–0:30 | 22 s | The problem: papers, citations and the graph | Screen |
| 03 | 0:30–0:52 | 26 s | Search `link prediction`, results and detail | Screen |
| 04 | 0:52–1:12 | 24 s | **Graph-aware** toggle: smoothed scores | Screen |
| 05 | 1:12–1:34 | 26 s | **Spectral lab**: communities, Fiedler core | Screen |
| 06 | 1:34–1:56 | 26 s | Citation path and closeness (influence) | Screen |
| 07 | 1:56–2:14 | — | Experiment table (`docs/EXPERIMENT.md`) | Slide |
| 08 | 2:14–2:30 | 20 s | Terminal: `pytest` 81 pass and `verify` OK | Screen |
| 09 | 2:30–2:40 | — | Close: repo + MIT (slide 9) | Slide |

**Summary:** record 02–06 and 08; the rest are slides.

## 3. Narration (English)

### Shot 01 — 0:00–0:12 — Intro

> CiteWeave is a local-first citation graph on Relate by Neo4j. It turns a
> BibTeX file into a graph you can search, traverse and simplify, with no server.

### Shot 02 — 0:12–0:30 — The problem

> Researchers have papers and BibTeX, but the relationships are lost: who cites
> whom, who shares an author, which paper bridges two topics. A vector store
> keeps the text and loses the graph; a graph database keeps the graph but usually
> needs a server. Relate is the middle: an embedded graph in one directory.

### Shot 03 — 0:30–0:52 — Search

> Search is hybrid: a 384-dimension vector index over local embeddings, plus a
> full-text index, fused with reciprocal rank fusion. The selected paper is the
> centre; references on the left, citing papers on the right, authors below and
> topics above.

### Shot 04 — 0:52–1:12 — Graph-aware

> Graph-aware turns on the heat kernel. The hybrid scores are diffused over the
> citation graph with the normalized Laplacian. The scores show vector, text, fused
> and smoothed, and the ranking changes: structurally connected papers move up.

### Shot 05 — 1:12–1:34 — Spectral lab

> Communities use the Fiedler vector and recursive bisection: the colours are
> spectral communities, not hand labels. The Fiedler core keeps the papers that
> define the main split of a dense neighbourhood, so fifty references become a
> readable core.

### Shot 06 — 1:34–1:56 — Path and influence

> The citation path is a breadth-first shortest path between two papers. Influence is
> closeness centrality, the unweighted all-pairs BFS that Johnson reduces to. The
> graph is the product, not a picture of the product.

### Shot 07 — 1:56–2:14 — Experiment

> This is reproducible: twelve queries, five diffusion times, four structural
> proxies. At t equals one point two, the top ten gain thirty-three percent in
> cited-by, nineteen percent in community purity and nine percent in cohesion, with
> a three percent drop in topic purity. The trade-off is the point.

### Shot 08 — 2:14–2:30 — Tests

> The codec-free project is covered by eighty-one tests: ingestion, search,
> traversal, spectral methods, the API and every CLI command. `verify` checks the
> live store.

### Shot 09 — 2:30–2:40 — Close

> The store is a directory in the repo, the code is MIT, and the experiment is
> reproducible. The line is in the description. Thanks for watching.

## 4. Voice

- Full voice-over: `docs/audio/full.mp3` (2:40).
- Voice: `en-US-AndrewNeural`, rate `-4 %`, pitch `-2 Hz`.
- Per shot: `docs/audio/01.mp3` … `09.mp3`.
- Regenerate:
  ```bash
  for i in 01 02 03 04 05 06 07 08 09; do
    edge-tts --voice en-US-AndrewNeural --rate=-4% --pitch=-2Hz \
      --file "docs/audio/$i.txt" --write-media "docs/audio/$i.mp3"
  done
  ```

## 5. Export and upload

1. Export **H.264, 1920×1080, 30 fps, AAC 192 kbps**.
2. Check the duration:
   ```bash
   ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 citeweave-demo.mp4
   ```
   It must be **≤ 180 s**.
3. Upload to YouTube as **public**, not “made for kids”.
4. Add English subtitles `docs/subtitles.srt`.
5. Copy the URL into `README.md` and Devpost.
6. Test the URL in an incognito window.

## 6. Checklist

- [ ] `verify` prints `OK`.
- [ ] The page auto-runs `link prediction`.
- [ ] Graph-aware, communities, Fiedler core, path and influence work.
- [ ] `pytest` shows 81 passed.
- [ ] No secrets, no real data, no network tab.
- [ ] Video is public and under three minutes.
- [ ] Subtitles are in English.
