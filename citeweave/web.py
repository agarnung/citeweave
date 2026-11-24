"""A dependency-free HTTP API and web UI for a CiteWeave store."""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import queries
from .graph import GraphStore

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
if not WEB_ROOT.is_dir():
    WEB_ROOT = Path.cwd() / "web"


class Api:
    def __init__(self, store: GraphStore):
        self.store = store
        self.lock = threading.Lock()

    def search(self, query: str, limit: int, smooth: float = 0.0) -> dict:
        with self.lock:
            results = queries.search(
                self.store, query, limit=limit, smooth=smooth
            )
        return {
            "query": query,
            "smooth": smooth,
            "count": len(results),
            "results": results,
        }

    def paper(self, key: str) -> dict | None:
        with self.lock:
            return queries.paper(self.store, key)

    def graph(self, key: str, depth: int) -> dict:
        with self.lock:
            return queries.subgraph(self.store, key, depth=depth)

    def stats(self) -> dict:
        with self.lock:
            return {
                "counts": self.store.counts(),
                "topics": queries.topics(self.store, limit=20),
                "timeline": queries.timeline(self.store),
                "authors": queries.top_authors(self.store, limit=10),
            }

    def topics(self, query: str, limit: int) -> list[dict]:
        with self.lock:
            if query:
                topic = queries.resolve_topic(self.store, query)
                return [topic] if topic else []
            return queries.topics(self.store, limit=limit)

    def collaborators(self, author: str, limit: int) -> list[dict]:
        with self.lock:
            return queries.collaborators(self.store, author, limit=limit)

    def bridges(self, left: str, right: str, limit: int) -> dict:
        with self.lock:
            return {
                "left": left,
                "right": right,
                "results": queries.bridges(self.store, left, right, limit=limit),
            }

    def export(self) -> dict:
        with self.lock:
            return queries.export_graph(self.store)

    def communities(self, max_communities: int, min_size: int, top: int) -> dict:
        with self.lock:
            return {
                "communities": queries.communities(
                    self.store,
                    max_communities=max_communities,
                    min_size=min_size,
                    top=top,
                )
            }

    def simplify(self, key: str, depth: int, size: int) -> dict:
        with self.lock:
            return queries.simplify(self.store, key, depth=depth, size=size)

    def path(self, source: str, target: str) -> dict | None:
        with self.lock:
            return queries.citation_path(self.store, source, target)

    def closeness(
        self, limit: int, key: str | None = None, depth: int | None = None
    ) -> dict:
        with self.lock:
            return {
                "key": key,
                "depth": depth,
                "results": queries.closeness(
                    self.store, limit=limit, key=key, depth=depth
                ),
            }


def _handler_factory(api: Api):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CiteWeave/1.0"

        def log_message(self, format, *args):  # noqa: A003
            return

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data, status: int = 200) -> None:
            body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _file(self, path: Path) -> None:
            if not path.is_file():
                self._json({"error": "not found"}, 404)
                return
            content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            self._send(200, path.read_bytes(), content_type)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query)
            try:
                if path == "/":
                    self._file(WEB_ROOT / "index.html")
                elif path.startswith("/static/"):
                    relative = path[len("/static/") :]
                    target = (WEB_ROOT / relative).resolve()
                    if WEB_ROOT.resolve() not in target.parents and target != WEB_ROOT.resolve():
                        self._json({"error": "invalid path"}, 400)
                        return
                    self._file(target)
                elif path == "/api/search":
                    query = (params.get("q") or [""])[0]
                    limit = int((params.get("limit") or ["10"])[0])
                    smooth = float((params.get("smooth") or ["0"])[0])
                    self._json(
                        api.search(
                            query,
                            max(1, min(limit, 50)),
                            max(0.0, min(smooth, 3.0)),
                        )
                    )
                elif path.startswith("/api/paper/"):
                    key = path[len("/api/paper/") :]
                    result = api.paper(key)
                    if result is None:
                        self._json({"error": "paper not found"}, 404)
                    else:
                        self._json(result)
                elif path.startswith("/api/graph/"):
                    key = path[len("/api/graph/") :]
                    depth = int((params.get("depth") or ["1"])[0])
                    self._json(api.graph(key, max(1, min(depth, 3))))
                elif path == "/api/stats":
                    self._json(api.stats())
                elif path == "/api/topics":
                    query = (params.get("q") or [""])[0]
                    limit = int((params.get("limit") or ["50"])[0])
                    self._json({"topics": api.topics(query, max(1, min(limit, 200)))})
                elif path == "/api/collaborators":
                    author = (params.get("author") or [""])[0]
                    limit = int((params.get("limit") or ["10"])[0])
                    self._json(
                        {
                            "author": author,
                            "results": api.collaborators(author, max(1, min(limit, 50))),
                        }
                    )
                elif path == "/api/bridges":
                    left = (params.get("left") or [""])[0]
                    right = (params.get("right") or [""])[0]
                    limit = int((params.get("limit") or ["10"])[0])
                    self._json(api.bridges(left, right, max(1, min(limit, 50))))
                elif path == "/api/communities":
                    maximum = int((params.get("max") or ["6"])[0])
                    min_size = int((params.get("min_size") or ["3"])[0])
                    top = int((params.get("top") or ["5"])[0])
                    self._json(
                        api.communities(
                            max(1, min(maximum, 12)),
                            max(1, min(min_size, 20)),
                            max(1, min(top, 20)),
                        )
                    )
                elif path.startswith("/api/simplify/"):
                    key = path[len("/api/simplify/") :]
                    depth = int((params.get("depth") or ["1"])[0])
                    size = int((params.get("size") or ["12"])[0])
                    self._json(
                        api.simplify(
                            key,
                            max(1, min(depth, 3)),
                            max(2, min(size, 40)),
                        )
                    )
                elif path == "/api/path":
                    source = (params.get("source") or [""])[0]
                    target = (params.get("target") or [""])[0]
                    result = api.path(source, target)
                    if result is None:
                        self._json({"error": "no path"}, 404)
                    else:
                        self._json(result)
                elif path == "/api/closeness":
                    limit = int((params.get("limit") or ["10"])[0])
                    key = (params.get("key") or [None])[0]
                    raw_depth = (params.get("depth") or [None])[0]
                    depth = int(raw_depth) if raw_depth else None
                    self._json(
                        api.closeness(
                            max(1, min(limit, 50)),
                            key=key,
                            depth=depth,
                        )
                    )
                elif path == "/api/export":
                    self._json(api.export())
                else:
                    self._json({"error": "not found"}, 404)
            except ValueError as error:
                self._json({"error": str(error)}, 400)
            except Exception as error:  # pragma: no cover - defensive
                self._json({"error": type(error).__name__, "detail": str(error)}, 500)

    return Handler


def make_server(
    store: GraphStore, host: str = "127.0.0.1", port: int = 8000
) -> HTTPServer:
    api = Api(store)
    return HTTPServer((host, port), _handler_factory(api))


def serve(store: GraphStore, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = make_server(store, host=host, port=port)
    print(f"CiteWeave web UI: http://{host}:{server.server_port}/")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
