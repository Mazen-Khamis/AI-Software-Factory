"""The server of `factory serve`: the command center on 127.0.0.1, read-only (IR-025, proposed).

GET only. Four resources of the contract under /v0/, and the static frontend.
Any other method is answered by the standard library with 501, because no
handler for it exists.
"""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from factory.center import resources

HOST = "127.0.0.1"                              # never another address: the server is for one person on one machine
STATIC = Path(__file__).resolve().parent / "static"
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8"}
JSON = "application/json; charset=utf-8"
HTTP_STATUS = {"done": 200, "nothing_to_do": 200, "usage": 400, "refused": 409, "environment": 503, "platform": 502}
ROUTES = (
    (re.compile(r"/v0/overview"), "overview"),
    (re.compile(r"/v0/inbox"), "inbox"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)"), "project"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/chains/(?P<requirement>REQ-\d{4})"), "chain"),
)


def static_files(folder: Path = STATIC) -> dict[str, Path]:
    """Every file of the frontend by the path it is served at; nothing outside this list is ever read."""
    files = {"/" + path.relative_to(folder).as_posix(): path for path in folder.rglob("*") if path.suffix in CONTENT_TYPES}
    files["/"] = folder / "index.html"
    return files


class Handler(BaseHTTPRequestHandler):
    """One request. The adapter and the static files are those of the server."""

    def do_GET(self) -> None:
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"{HOST}:{port}", f"localhost:{port}"):
            return self._send(403, "text/plain; charset=utf-8", b"this server answers on the loopback address only\n")
        url = urlsplit(self.path)
        if url.path.startswith("/v0/"):
            return self._send_resource(url.path, parse_qs(url.query).get("case", [None])[0])
        path = self.server.static.get(url.path)
        if path is None:
            return self._send(404, "text/plain; charset=utf-8", b"not found\n")
        self._send(200, CONTENT_TYPES[path.suffix], path.read_bytes())

    def _send_resource(self, path: str, case: str | None) -> None:
        for pattern, resource in ROUTES:
            match = pattern.fullmatch(path)
            if match:
                answer = self.server.adapter.get(resource, case=case, **match.groupdict())
                return self._send(HTTP_STATUS[answer["outcome"]], JSON, json.dumps(answer).encode("utf-8"))
        answer = resources.failure("overview", "usage", "route_unknown", f"command center v0 has no resource at {path}",
                                   {"action": "open the overview"}, self.server.adapter.source)
        self._send(404, JSON, json.dumps(answer).encode("utf-8"))

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.end_headers()
        self.wfile.write(body)


def make_server(adapter, port: int) -> ThreadingHTTPServer:
    """The server, bound to 127.0.0.1 and not yet serving."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.adapter, server.static = adapter, static_files()
    return server


def serve(adapter, port: int, announce: Callable[[str], None]) -> str:
    """Serve until interrupted with Ctrl+C. Returns the address that was served."""
    server = make_server(adapter, port)
    address = f"http://{HOST}:{server.server_address[1]}/"
    announce(f"command center: {address}  (read-only; Ctrl+C ends it)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return address
