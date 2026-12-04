"""The server of `factory serve`: the command center on 127.0.0.1, read-only (IR-025, proposed).

GET only. The resources of the contract that are built, under /v0/, a stream of events under
/v0/events, and the static frontend. Any other method is answered by the
standard library with 501, because no handler for it exists.

The stream (IR-026, proposed) carries no state. At a fixed interval the server
asks its adapter what the picture is derived from, and when that moved it
sends one event `stream.reset`, after which a client fetches again what it
shows. Between events it sends a comment line, so that a closed client is
noticed.
"""

from __future__ import annotations

import itertools
import json
import re
import threading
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
EVENTS_INTERVAL = 5.0                           # seconds between two looks at the branches: the update interval of IR-026
HTTP_STATUS = {"done": 200, "nothing_to_do": 200, "usage": 400, "refused": 409, "environment": 503, "platform": 502}
ROUTES = (
    (re.compile(r"/v0/overview"), "overview"),
    (re.compile(r"/v0/inbox"), "inbox"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)"), "project"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/chains/(?P<requirement>REQ-\d{4})"), "chain"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/graph"), "graph"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/workflow"), "workflow"),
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
        if url.path == "/v0/events":
            return self._send_events()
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

    def _send_events(self) -> None:
        """Server-Sent Events until the client closes or the server stops."""
        server = self.server
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        text = f"retry: {int(server.events_interval * 1000)}\n: connected\n\n"
        seen = server.adapter.state()
        try:
            while True:
                self.wfile.write(text.encode("utf-8"))
                self.wfile.flush()
                if server.stopping.wait(server.events_interval):
                    return
                now = server.adapter.state()
                text = ": nothing moved\n\n" if now == seen else _reset_event(next(server.event_numbers))
                seen = now
        except OSError:
            return                                  # the client closed the stream

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.end_headers()
        self.wfile.write(body)


def _reset_event(number: int) -> str:
    """One event of the contract, as a block of the stream: fetch again what you show."""
    event = {"specversion": "1.0", "id": str(number), "source": "/", "type": "stream.reset", "time": resources.now(),
             "subject": None, "data": {"project": None, "refetch": ["/v0/overview", "/v0/inbox"]}}
    return f"id: {number}\ndata: {json.dumps(event)}\n\n"


def make_server(adapter, port: int, events_interval: float = EVENTS_INTERVAL) -> ThreadingHTTPServer:
    """The server, bound to 127.0.0.1 and not yet serving."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.daemon_threads = True                    # an open stream never keeps the process alive
    server.adapter, server.static = adapter, static_files()
    server.events_interval, server.event_numbers, server.stopping = events_interval, itertools.count(1), threading.Event()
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
        server.stopping.set()
        server.server_close()
    return address
