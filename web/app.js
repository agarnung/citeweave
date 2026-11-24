const $ = (selector) => document.querySelector(selector);

const COMMUNITY_COLORS = [
  "#f4b942",
  "#6ee7b7",
  "#c084fc",
  "#6aa9ff",
  "#fb7185",
  "#fde68a",
  "#a78bfa",
  "#5eead4",
];

const edgeKey = (edge) => [edge.source, edge.target].sort().join("|");

const state = {
  results: [],
  selected: null,
  graph: null,
  graphAware: false,
  lastQuery: "",
  communityMap: null,
  mode: "hybrid",
  pathKeys: new Set(),
  pathEdges: new Set(),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function truncate(value, length = 72) {
  const text = String(value ?? "");
  return text.length > length ? text.slice(0, length - 1) + "…" : text;
}

async function api(path) {
  const response = await fetch(path);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return data;
}

function setStatus(text, kind = "") {
  const status = $("#status");
  status.textContent = text;
  status.className = "status" + (kind ? " " + kind : "");
}

function renderStats(data) {
  const counts = data.counts || {};
  const labels = [
    ["papers", "papers"],
    ["authors", "authors"],
    ["topics", "topics"],
    ["venues", "venues"],
    ["citations", "citations"],
    ["authorships", "authorships"],
  ];
  $("#stats").innerHTML = labels
    .map(
      ([key, label]) =>
        `<div class="stat"><b>${escapeHtml(counts[key] ?? 0)}</b><span>${label}</span></div>`
    )
    .join("");

  const topics = (data.topics || []).slice(0, 8);
  $("#topics").innerHTML = topics
    .map(
      (topic) =>
        `<li><b>${escapeHtml(topic.name)}</b> <span>${topic.papers}</span></li>`
    )
    .join("");

  const timeline = data.timeline || [];
  const max = Math.max(1, ...timeline.map((row) => row.papers));
  $("#timeline").innerHTML = timeline
    .map(
      (row) =>
        `<div class="bar" style="height:${Math.max(6, (row.papers / max) * 90)}%" title="${row.year}: ${row.papers} papers"><span>${String(row.year).slice(2)}</span></div>`
    )
    .join("");
}

async function loadStats() {
  try {
    const data = await api("/api/stats");
    renderStats(data);
    setStatus("graph ready", "ok");
  } catch (error) {
    setStatus(error.message, "bad");
  }
}

function renderResults(results) {
  const box = $("#results");
  $("#results-count").textContent = results.length ? `${results.length} papers` : "";
  if (!results.length) {
    box.innerHTML = `<p class="empty">No papers matched. Try another phrase.</p>`;
    return;
  }
  box.innerHTML = results
    .map((paper) => {
      const topics = (paper.topics || [])
        .slice(0, 2)
        .map((topic) => `<span class="tag">${escapeHtml(topic)}</span>`)
        .join("");
      const authors = (paper.authors || []).slice(0, 3).join(", ");
      const scores = paper.scores
        ? `fused ${paper.scores.fused.toFixed(4)} · vector ${paper.scores.vector.toFixed(4)} · text ${paper.scores.text.toFixed(4)}${paper.scores.smoothed != null ? ` · smoothed ${paper.scores.smoothed.toFixed(4)}` : ""}`
        : "";
      return `
        <button class="result" data-key="${escapeHtml(paper.key)}">
          <div class="title">${escapeHtml(paper.title)}</div>
          <div class="meta">${escapeHtml(paper.year ?? "----")} · ${escapeHtml(authors || "unknown authors")}</div>
          <div class="topics">${topics}</div>
          <div class="scores">${escapeHtml(scores)}</div>
        </button>`;
    })
    .join("");
  box.querySelectorAll(".result").forEach((button) => {
    button.addEventListener("click", () => loadPaper(button.dataset.key));
  });
}

async function search(query) {
  const value = query.trim();
  if (!value) return;
  state.lastQuery = value;
  const smooth = state.graphAware ? 0.8 : 0.0;
  $("#results-title").textContent = `Results for “${value}”`;
  $("#results").innerHTML = `<p class="empty">Searching…</p>`;
  try {
    const data = await api(
      `/api/search?q=${encodeURIComponent(value)}&limit=12&smooth=${smooth}`
    );
    state.results = data.results || [];
    state.communityMap = null;
    state.pathKeys = new Set();
    state.pathEdges = new Set();
    state.mode = state.graphAware ? "graph-aware" : "hybrid";
    renderResults(state.results);
    if (state.results.length) {
      await loadPaper(state.results[0].key);
    }
    setStatus(
      state.graphAware ? "graph-aware ranking" : "hybrid ranking",
      "ok"
    );
  } catch (error) {
    $("#results").innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

function renderDetail(paper) {
  const detail = $("#detail");
  detail.classList.remove("hidden");
  const authors = (paper.authors || [])
    .map((author) => `<span class="pill author">${escapeHtml(author.name)}</span>`)
    .join("");
  const topics = (paper.topics || [])
    .map((topic) => `<span class="pill topic">${escapeHtml(topic.name)}</span>`)
    .join("");
  const venue = paper.venue
    ? `<span class="pill">${escapeHtml(paper.venue.name)}</span>`
    : "";
  const doi = paper.doi
    ? `<a class="link" href="${escapeHtml(paper.doi)}" target="_blank" rel="noreferrer">${escapeHtml(paper.doi)}</a>`
    : "";
  const abstract = paper.abstract
    ? `<p class="abstract">${escapeHtml(paper.abstract)}</p>`
    : `<p class="abstract muted">No abstract in the source record.</p>`;
  detail.innerHTML = `
    <h2>${escapeHtml(paper.title)}</h2>
    <div class="meta">${escapeHtml(paper.year ?? "----")} · ${paper.cited_by_count ?? 0} citations in OpenAlex · ${paper.key}</div>
    ${abstract}
    <div class="row">${authors}${venue}${topics}</div>
    <div class="row">${doi}</div>
  `;
}

async function loadPaper(key) {
  state.selected = key;
  state.communityMap = null;
  state.pathKeys = new Set();
  state.pathEdges = new Set();
  state.mode = state.graphAware ? "graph-aware" : "hybrid";
  document.querySelectorAll(".result").forEach((button) => {
    button.classList.toggle("active", button.dataset.key === key);
  });
  try {
    const [paper, graph] = await Promise.all([
      api(`/api/paper/${encodeURIComponent(key)}`),
      api(`/api/graph/${encodeURIComponent(key)}?depth=1`),
    ]);
    renderDetail(paper);
    state.graph = graph;
    renderGraph(graph);
  } catch (error) {
    $("#detail").classList.remove("hidden");
    $("#detail").innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

function svgNode(node) {
  const classes = ["node", node.role || ""];
  if (node.path) classes.push("path");
  return `<g class="${classes.join(" ").trim()}" data-key="${escapeHtml(node.key)}">
    <circle cx="${node.x}" cy="${node.y}" r="${node.r}" fill="${node.fill}" stroke="${node.stroke}" stroke-width="1.5" />
    <text x="${node.labelX ?? node.x}" y="${node.labelY}" text-anchor="${node.anchor}" fill="#c7d2f0" font-size="${node.fontSize}">${escapeHtml(node.label)}</text>
    <title>${escapeHtml(node.full)}</title>
  </g>`;
}

function renderGraph(data) {
  const panel = $("#graph-panel");
  const svg = $("#graph");
  panel.classList.remove("hidden");
  const modeLabel =
    state.mode === "communities"
      ? "communities"
      : state.mode === "core"
        ? "fiedler core"
        : state.mode === "graph-aware"
          ? "graph-aware"
          : "hybrid";
  $("#graph-mode").textContent = modeLabel;
  const nodes = data.nodes || [];
  const center = nodes.find((node) => node.role === "center");
  if (!center) {
    svg.innerHTML = "";
    return;
  }
  const references = nodes.filter((node) => node.role === "reference").slice(0, 8);
  const citing = nodes.filter((node) => node.role === "citing").slice(0, 8);
  const authors = (data.authors || [])
    .filter((row) => row.paper === data.center)
    .slice(0, 6);
  const topics = (data.topics || [])
    .filter((row) => row.paper === data.center)
    .slice(0, 5);

  const W = 860;
  const H = 560;
  const cx = W / 2;
  const cy = 285;
  const leftX = 150;
  const rightX = W - 150;
  const topY = 52;
  const bottomY = 512;

  const positions = new Map();
  positions.set(center.key, { x: cx, y: cy });
  const spreadVertical = (items, x, yStart, yEnd) => {
    items.forEach((item, index) => {
      const y =
        items.length === 1
          ? (yStart + yEnd) / 2
          : yStart + (index * (yEnd - yStart)) / (items.length - 1);
      positions.set(item.key, { x, y });
    });
  };
  const spreadHorizontal = (items, y, xStart, xEnd) => {
    items.forEach((item, index) => {
      const x =
        items.length === 1
          ? (xStart + xEnd) / 2
          : xStart + (index * (xEnd - xStart)) / (items.length - 1);
      positions.set(item.key, { x, y });
    });
  };
  spreadVertical(references, leftX, 92, 468);
  spreadVertical(citing, rightX, 92, 468);
  spreadHorizontal(authors, bottomY, 110, 410);
  spreadHorizontal(topics, topY, 450, 750);

  const graphNodes = [];
  graphNodes.push({
    key: center.key,
    x: cx,
    y: cy,
    r: 26,
    fill: "#f4b942",
    stroke: "#fff3c4",
    label: truncate(center.title, 42),
    labelY: cy - 38,
    anchor: "middle",
    fontSize: 12,
    full: center.title,
    role: "center",
    paper: true,
    path: state.pathKeys.has(center.key),
  });
  references.forEach((node) => {
    const point = positions.get(node.key);
    const fill =
      state.communityMap && state.communityMap.has(node.key)
        ? COMMUNITY_COLORS[
            state.communityMap.get(node.key) % COMMUNITY_COLORS.length
          ]
        : "#6aa9ff";
    graphNodes.push({
      key: node.key,
      x: point.x,
      y: point.y,
      r: 15,
      fill,
      stroke: "#b9d6ff",
      label: truncate(node.title, 24),
      labelX: point.x - 21,
      labelY: point.y + 4,
      anchor: "end",
      fontSize: 10,
      full: node.title,
      role: "reference",
      paper: true,
      path: state.pathKeys.has(node.key),
    });
  });
  citing.forEach((node) => {
    const point = positions.get(node.key);
    const fill =
      state.communityMap && state.communityMap.has(node.key)
        ? COMMUNITY_COLORS[
            state.communityMap.get(node.key) % COMMUNITY_COLORS.length
          ]
        : "#6ee7b7";
    graphNodes.push({
      key: node.key,
      x: point.x,
      y: point.y,
      r: 15,
      fill,
      stroke: "#c8ffe9",
      label: truncate(node.title, 24),
      labelX: point.x + 21,
      labelY: point.y + 4,
      anchor: "start",
      fontSize: 10,
      full: node.title,
      role: "citing",
      paper: true,
      path: state.pathKeys.has(node.key),
    });
  });
  authors.forEach((row) => {
    const point = positions.get(row.key);
    graphNodes.push({
      key: row.key,
      x: point.x,
      y: point.y,
      r: 11,
      fill: "#c084fc",
      stroke: "#e9d5ff",
      label: truncate(row.name, 15),
      labelY: point.y + 23,
      anchor: "middle",
      fontSize: 9,
      full: row.name,
      role: "author",
      paper: false,
      path: state.pathKeys.has(row.key),
    });
  });
  topics.forEach((row) => {
    const point = positions.get(row.key);
    graphNodes.push({
      key: row.key,
      x: point.x,
      y: point.y,
      r: 11,
      fill: "#fb923c",
      stroke: "#ffd7b5",
      label: truncate(row.name, 16),
      labelY: point.y - 17,
      anchor: "middle",
      fontSize: 9,
      full: row.name,
      role: "topic",
      paper: false,
      path: state.pathKeys.has(row.key),
    });
  });

  const byKey = new Map(graphNodes.map((node) => [node.key, node]));
  const edges = [];
  (data.edges || []).forEach((edge) => {
    const source = byKey.get(edge.source);
    const target = byKey.get(edge.target);
    if (source && target) edges.push({ source, target, type: edge.type });
  });
  authors.forEach((row) => {
    const source = byKey.get(row.key);
    const target = byKey.get(center.key);
    if (source && target) edges.push({ source, target, type: "AUTHORED" });
  });
  topics.forEach((row) => {
    const source = byKey.get(center.key);
    const target = byKey.get(row.key);
    if (source && target) edges.push({ source, target, type: "ABOUT" });
  });

  const edgeSvg = edges
    .map((edge) => {
      const color =
        edge.type === "AUTHORED"
          ? "#7c5aa6"
          : edge.type === "ABOUT"
            ? "#a86a2e"
            : "#3a4c7a";
      const classes = ["edge"];
      if (state.pathEdges.has(edgeKey(edge))) classes.push("path");
      return `<line class="${classes.join(" ")}" x1="${edge.source.x}" y1="${edge.source.y}" x2="${edge.target.x}" y2="${edge.target.y}" stroke="${color}" stroke-width="1.2" opacity="0.6" />`;
    })
    .join("");

  const nodeSvg = graphNodes.map(svgNode).join("");

  const refCount = (data.nodes || []).filter((n) => n.role === "reference").length;
  const citeCount = (data.nodes || []).filter((n) => n.role === "citing").length;
  const topicLabel = topics.length === 1 ? "topic" : "topics";
  const authorLabel = authors.length === 1 ? "author" : "authors";
  $("#graph-meta").textContent = `${refCount} references · ${citeCount} citing · ${authors.length} ${authorLabel} · ${topics.length} ${topicLabel}`;
  renderLegend();

  const labels = [];
  if (refCount > references.length) {
    labels.push(
      `<text x="${leftX}" y="76" text-anchor="middle" fill="#93a0c4" font-size="11">+${refCount - references.length} more</text>`
    );
  }
  if (citeCount > citing.length) {
    labels.push(
      `<text x="${rightX}" y="76" text-anchor="middle" fill="#93a0c4" font-size="11">+${citeCount - citing.length} more</text>`
    );
  }

  svg.innerHTML = `
    <text x="${leftX}" y="24" text-anchor="middle" fill="#6aa9ff" font-size="12" letter-spacing="1">REFERENCES</text>
    <text x="${rightX}" y="24" text-anchor="middle" fill="#6ee7b7" font-size="12" letter-spacing="1">CITED BY</text>
    <text x="245" y="${bottomY + 42}" text-anchor="middle" fill="#c084fc" font-size="12" letter-spacing="1">AUTHORS</text>
    <text x="600" y="${topY - 36}" text-anchor="middle" fill="#fb923c" font-size="12" letter-spacing="1">TOPICS</text>
    ${edgeSvg}
    ${nodeSvg}
    ${labels.join("")}
  `;

  svg.querySelectorAll("g.node").forEach((group) => {
    group.style.cursor = "pointer";
    group.addEventListener("click", () => {
      const key = group.dataset.key;
      const node = graphNodes.find((item) => item.key === key);
      if (node && node.paper) loadPaper(node.key);
    });
  });
}

function renderLegend() {
  const legend = document.querySelector(".graph-panel .legend");
  if (!legend) return;
  if (state.communityMap) {
    const ids = [...new Set(state.communityMap.values())].sort((a, b) => a - b);
    legend.innerHTML = ids
      .map(
        (id) =>
          `<span><i class="dot" style="background:${COMMUNITY_COLORS[id % COMMUNITY_COLORS.length]}"></i>community ${id}</span>`
      )
      .join("");
    return;
  }
  legend.innerHTML = `
    <span><i class="dot center"></i>selected</span>
    <span><i class="dot ref"></i>references</span>
    <span><i class="dot cite"></i>cited by</span>
    <span><i class="dot author"></i>authors</span>
    <span><i class="dot topic"></i>topics</span>
  `;
}

async function findBridges() {
  const left = $("#bridge-left").value.trim();
  const right = $("#bridge-right").value.trim();
  const box = $("#bridge-results");
  if (!left || !right) {
    box.innerHTML = `<p class="error">Pick two topics.</p>`;
    return;
  }
  box.innerHTML = `<p class="muted">Searching…</p>`;
  try {
    const data = await api(
      `/api/bridges?left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}&limit=8`
    );
    if (!data.results.length) {
      box.innerHTML = `<p class="muted">No bridge papers found.</p>`;
      return;
    }
    box.innerHTML = data.results
      .map(
        (paper) =>
          `<div class="mini"><b>${paper.cross}</b> cross-citations · <button data-key="${escapeHtml(paper.key)}">${escapeHtml(truncate(paper.title, 70))}</button></div>`
      )
      .join("");
    box.querySelectorAll("button").forEach((button) => {
      button.addEventListener("click", () => loadPaper(button.dataset.key));
    });
  } catch (error) {
    box.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

async function findCollaborators() {
  const author = $("#author-input").value.trim();
  const box = $("#author-results");
  if (!author) {
    box.innerHTML = `<p class="error">Type an author name.</p>`;
    return;
  }
  box.innerHTML = `<p class="muted">Searching…</p>`;
  try {
    const data = await api(
      `/api/collaborators?author=${encodeURIComponent(author)}&limit=8`
    );
    if (!data.results.length) {
      box.innerHTML = `<p class="muted">No collaborators found.</p>`;
      return;
    }
    box.innerHTML = data.results
      .map(
        (row) =>
          `<div class="mini"><b>${row.shared}</b> shared · ${escapeHtml(row.name)}</div>`
      )
      .join("");
  } catch (error) {
    box.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
  }
}

$("#search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  search($("#search-input").value);
});

$("#chips").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  $("#search-input").value = button.dataset.q;
  search(button.dataset.q);
});

$("#bridge-form").addEventListener("submit", (event) => {
  event.preventDefault();
  findBridges();
});

$("#author-form").addEventListener("submit", (event) => {
  event.preventDefault();
  findCollaborators();
});

function renderSpectral(html) {
  const box = $("#spectral-results");
  box.innerHTML = html;
  box.querySelectorAll("button[data-key]").forEach((button) => {
    button.addEventListener("click", () => loadPaper(button.dataset.key));
  });
}

function toggleGraphAware() {
  state.graphAware = !state.graphAware;
  const button = $("#graph-aware");
  button.classList.toggle("active", state.graphAware);
  button.setAttribute("aria-pressed", String(state.graphAware));
  if (state.lastQuery) {
    search(state.lastQuery);
  } else {
    setStatus(
      state.graphAware ? "graph-aware on" : "graph-aware off",
      "ok"
    );
  }
}

async function loadCommunities() {
  renderSpectral(`<p class="muted">Finding spectral communities…</p>`);
  try {
    const data = await api("/api/communities?max=6&min_size=3&top=3");
    const map = new Map();
    for (const community of data.communities) {
      for (const key of community.keys) map.set(key, community.id);
    }
    state.communityMap = map;
    state.pathKeys = new Set();
    state.pathEdges = new Set();
    state.mode = "communities";
    renderGraph(state.graph);
    renderSpectral(
      data.communities
        .map(
          (community) =>
            `<div class="community"><b>community ${community.id}</b> · ${community.size} papers${community.papers
              .map(
                (paper) =>
                  `<br><button data-key="${escapeHtml(paper.key)}">${escapeHtml(truncate(paper.title, 70))}</button>`
              )
              .join("")}</div>`
        )
        .join("")
    );
    setStatus(`spectral communities: ${data.communities.length}`, "ok");
  } catch (error) {
    renderSpectral(`<p class="error">${escapeHtml(error.message)}</p>`);
    setStatus(error.message, "bad");
  }
}

async function loadCore() {
  if (!state.selected) return;
  renderSpectral(`<p class="muted">Finding the Fiedler core…</p>`);
  try {
    const data = await api(
      `/api/simplify/${encodeURIComponent(state.selected)}?depth=1&size=12`
    );
    if (!data.nodes.length) {
      renderSpectral(`<p class="muted">No spectral core for this paper.</p>`);
      return;
    }
    state.graph = data;
    state.communityMap = null;
    state.pathKeys = new Set();
    state.pathEdges = new Set();
    state.mode = "core";
    renderGraph(data);
    renderSpectral(
      data.core
        .map(
          (row) =>
            `<div class="community"><b class="rank">${row.center ? "center" : "core"}</b> <button data-key="${escapeHtml(row.key)}">${escapeHtml(truncate(row.title, 64))}</button><br><span class="note">fiedler ${row.fiedler.toFixed(4)} · score ${row.score.toFixed(4)}</span></div>`
        )
        .join("")
    );
    setStatus(`fiedler core: ${data.size} papers`, "ok");
  } catch (error) {
    renderSpectral(`<p class="error">${escapeHtml(error.message)}</p>`);
    setStatus(error.message, "bad");
  }
}

async function loadInfluence() {
  renderSpectral(`<p class="muted">Computing closeness centrality…</p>`);
  try {
    const data = await api("/api/closeness?limit=8");
    renderSpectral(
      data.results
        .map(
          (paper) =>
            `<div class="community"><b class="rank">${paper.closeness.toFixed(4)}</b> <button data-key="${escapeHtml(paper.key)}">${escapeHtml(truncate(paper.title, 70))}</button></div>`
        )
        .join("")
    );
    setStatus("closeness centrality", "ok");
  } catch (error) {
    renderSpectral(`<p class="error">${escapeHtml(error.message)}</p>`);
    setStatus(error.message, "bad");
  }
}

async function tracePath() {
  const source = $("#path-source").value.trim();
  const target = $("#path-target").value.trim();
  const box = $("#path-results");
  if (!source || !target) {
    box.innerHTML = `<p class="error">Type two paper keys.</p>`;
    return;
  }
  box.innerHTML = `<p class="muted">Tracing…</p>`;
  try {
    const data = await api(
      `/api/path?source=${encodeURIComponent(source)}&target=${encodeURIComponent(target)}`
    );
    box.innerHTML =
      data.nodes
        .map(
          (paper, index) =>
            `<div class="mini"><b class="rank">${index + 1}</b> <button data-key="${escapeHtml(paper.key)}">${escapeHtml(truncate(paper.title, 70))}</button></div>`
        )
        .join("") +
      `<div class="mini note">${data.length} hops</div>`;
    box.querySelectorAll("button[data-key]").forEach((button) => {
      button.addEventListener("click", () => loadPaper(button.dataset.key));
    });
    setStatus(`citation path: ${data.length} hops`, "ok");
  } catch (error) {
    box.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
    setStatus("no citation path", "bad");
  }
}

$("#graph-aware").addEventListener("click", toggleGraphAware);
$("#community-view").addEventListener("click", loadCommunities);
$("#core-view").addEventListener("click", loadCore);
$("#influence-view").addEventListener("click", loadInfluence);
$("#path-form").addEventListener("submit", (event) => {
  event.preventDefault();
  tracePath();
});

const params = new URLSearchParams(window.location.search);
const demo = params.get("demo");
const query = params.get("q") || "link prediction";

async function boot() {
  await loadStats();
  await search(query);
  if (demo === "communities") {
    await loadCommunities();
  } else if (demo === "core") {
    await loadCore();
  } else if (demo === "influence") {
    await loadInfluence();
  } else if (demo === "path") {
    $("#path-source").value = params.get("source") || "W2094728533";
    $("#path-target").value = params.get("target") || "W2971167006";
    await tracePath();
  } else if (demo === "graph-aware") {
    toggleGraphAware();
  }
}

boot();
