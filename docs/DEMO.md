# Video — CiteWeave (1:56)

> **Objective:** a 1:56 screen recording (limit 1–2 min) in English, showing
> CiteWeave working on the bundled store. No secrets, no network, no real data.
>
> **Final duration:** 1:56. Recorded at 1920×1080, 30 fps, H.264 + AAC.

## 1. Before recording

- Chrome or Firefox, zoom **100 %**, dark theme, window **1920×1080**.
- Close personal tabs, mail, Slack and notifications; hide the bookmarks bar.
- Run:
  ```bash
  cd /opt/proyectos_personales/concursos/programacion/20-relate-neo4j
  .venv/bin/citeweave verify
  .venv/bin/citeweave serve --store store/citeweave --port 8123
  # http://127.0.0.1:8123/
  ```
- The page auto-runs `link prediction`; the graph and the first paper are ready.
- Record with OBS or Playwright: **1920×1080, 30 fps, H.264, MP4**.
- Microphone **off**: the voice-over is added in the editor.

## 2. Shot map

| # | Final | Visual | Type |
|---|---|---|---|
| 01 | 0:00–0:11 | Title card (`video-edit/slides/slide-01.png`) | Slide |
| 02 | 0:11–0:31 | The problem (`slide-02.png`) | Slide |
| 03 | 0:31–0:49 | Search `link prediction`, results and detail | Screen |
| 04 | 0:49–0:59 | **Graph-aware** toggle: smoothed scores | Screen |
| 05 | 0:59–1:11 | **Spectral lab**: communities, Fiedler core, influence | Screen |
| 06 | 1:11–1:22 | Citation path between two papers | Screen |
| 07 | 1:22–1:37 | Experiment table (`slide-08.png`) | Slide |
| 08 | 1:37–1:47 | Tests and `verify` (`slide-09.png`) | Slide |
| 09 | 1:47–1:56 | Close (`slide-10.png`) | Slide |

## 3. Narration (English)

The exact text is in `video-edit/narration/01.txt` … `09.txt`. Summary:

1. **Intro** — CiteWeave is a local-first citation graph on Relate by Neo4j.
2. **Problem** — BibTeX loses the relationships; a vector store loses the graph;
   a server graph is heavy. Relate is an embedded graph in one directory.
3. **Search** — hybrid vector + full-text search with RRF; the graph is the result.
4. **Graph-aware** — heat-kernel diffusion of the hybrid scores over `CITES`.
5. **Spectral lab** — Fiedler communities, Fiedler core, closeness centrality.
6. **Path** — BFS shortest citation path between two papers.
7. **Experiment** — 12 queries, 5 diffusion times, 4 structural proxies.
8. **Tests** — 81 tests plus `citeweave verify`.
9. **Close** — store in the repo, MIT, reproducible experiment.

## 4. Voice

- Voice: `en-US-AndrewNeural`, rate `-4 %`, pitch `-2 Hz`.
- Per shot: `video-edit/narration/01.mp3` … `09.mp3`.
- Regenerate:
  ```bash
  for i in 01 02 03 04 05 06 07 08 09; do
    .venv/bin/edge-tts --voice en-US-AndrewNeural --rate=-4% --pitch=-2Hz \
      --file "video-edit/narration/$i.txt" \
      --write-media "video-edit/narration/$i.mp3"
  done
  ```

## 5. Build the video

```bash
.venv/bin/python video-edit/build.py       # segments + concat
ffmpeg -i video-edit/citeweave-demo.mp4 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=115.5:d=0.5" \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11" \
  -c:v libx264 -crf 18 -c:a aac -b:a 192k \
  video-edit/citeweave-demo-final.mp4
```

## 6. Export and upload

1. Export **H.264, 1920×1080, 30 fps, AAC 192 kbps**.
2. Check the duration:
   ```bash
   ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 \
     video-edit/citeweave-demo-final.mp4
   ```
   It must be **≤ 120 s**.
3. Upload to YouTube as **public**, not “made for kids”.
4. Add English subtitles `video-edit/citeweave-demo.srt`.
5. Copy the URL into `README.md` and Devpost.
6. Test the URL in an incognito window.

## 7. Checklist

- [x] `verify` prints `OK`.
- [x] The page auto-runs `link prediction`.
- [x] Graph-aware, communities, Fiedler core, path and influence work.
- [x] `pytest` shows 81 passed.
- [x] No secrets, no real data, no network tab.
- [ ] Video is public and between 1 and 2 minutes.
- [x] Subtitles are in English (`video-edit/citeweave-demo.srt`).
