from __future__ import annotations

import json
import threading
import urllib.request

from citeweave.graph import GraphStore
from citeweave.web import Api, make_server


def test_api_search(ingested):
    data = Api(ingested).search("link prediction", 3)
    assert data["count"] >= 1
    assert data["results"][0]["key"] == "W1"


def test_api_paper_and_graph(ingested):
    api = Api(ingested)
    paper = api.paper("W1")
    assert paper is not None
    assert paper["title"].startswith("Graph Neural Networks")
    graph = api.graph("W1", 1)
    assert len(graph["nodes"]) == 5
    assert len(graph["edges"]) == 4


def test_api_stats(ingested):
    data = Api(ingested).stats()
    assert data["counts"]["papers"] == 5
    assert data["timeline"]
    assert data["topics"]
    assert data["authors"]


def test_api_topics_and_bridges(ingested):
    api = Api(ingested)
    assert api.topics("", 5)
    assert api.topics("graph", 5)[0]["key"] == "T1"
    bridge_data = api.bridges("Graph Learning", "Topic Modeling", 5)
    assert {paper["key"] for paper in bridge_data["results"]} >= {"W1", "W4"}


def test_api_collaborators(ingested):
    data = Api(ingested).collaborators("Ada Lovelace", 5)
    assert {row["name"] for row in data} == {
        "Grace Hopper",
        "Katherine Johnson",
    }


def test_api_export(ingested):
    data = Api(ingested).export()
    assert len(data["nodes"]) == 14
    assert len(data["relationships"]) == 29


def test_http_endpoints(store_path, tiny_dataset):
    ready = threading.Event()
    holder: dict = {}

    def run() -> None:
        graph = GraphStore(store_path)
        graph.ingest(tiny_dataset)
        server = make_server(graph, "127.0.0.1", 0)
        holder["server"] = server
        holder["port"] = server.server_port
        ready.set()
        server.serve_forever()
        graph.close()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    assert ready.wait(15)
    port = holder["port"]
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(base + "/api/stats") as response:
            stats = json.load(response)
        assert stats["counts"]["papers"] == 5

        with urllib.request.urlopen(base + "/api/search?q=graph&limit=2") as response:
            search = json.load(response)
        assert search["count"] >= 1

        with urllib.request.urlopen(base + "/api/paper/W1") as response:
            paper = json.load(response)
        assert paper["key"] == "W1"

        with urllib.request.urlopen(base + "/api/graph/W1?depth=1") as response:
            graph_data = json.load(response)
        assert len(graph_data["nodes"]) == 5

        with urllib.request.urlopen(base + "/") as response:
            html = response.read().decode("utf-8")
        assert "CiteWeave" in html

        with urllib.request.urlopen(base + "/static/app.js") as response:
            script = response.read().decode("utf-8")
        assert "renderGraph" in script
    finally:
        holder["server"].shutdown()
        thread.join(5)
        holder["server"].server_close()


def test_api_smoothed_search(ingested):
    data = Api(ingested).search("link prediction", 3, smooth=0.8)
    assert data["smooth"] == 0.8
    assert data["results"]
    assert data["results"][0]["scores"]["smoothed"] is not None


def test_api_spectral_endpoints(ingested):
    api = Api(ingested)
    communities = api.communities(3, 2, 2)
    assert communities["communities"]
    simplified = api.simplify("W1", 1, 3)
    assert simplified["center"] == "W1"
    path = api.path("W1", "W3")
    assert path is not None
    assert path["length"] == 1
    assert api.path("W1", "missing") is None
    closeness = api.closeness(3)
    assert len(closeness["results"]) == 3
