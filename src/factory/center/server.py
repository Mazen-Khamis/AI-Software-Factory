"""The server of `factory serve`: the command center on 127.0.0.1, read-only (IR-025, proposed).

GET only, with one exception. The resources of the contract that are built, under /v0/, a stream of events under
/v0/events, and the static frontend. PUT, PATCH and DELETE are answered by the
standard library with 501, because no handler for them exists.

The exception (IR-027, proposed): `POST /v0/ask` takes a question for the
assistant and nothing else. It is answered only for a request of the command
center's own page: the Host and the Origin of this server and a header that a
page of another origin cannot send without being asked first. It signs
nothing, writes no record and calls GitHub no more than the other routes.

The stream (IR-026, proposed) carries no state. At a fixed interval the server
asks its adapter what the picture is derived from, and when that moved it
sends one event `stream.reset`, after which a client fetches again what it
shows. Between events it sends a comment line, so that a closed client is
noticed.
"""

from __future__ import annotations

import collections
import itertools
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from factory.center import assistant, resources

HOST = "127.0.0.1"                              # never another address: the server is for one person on one machine
STATIC = Path(__file__).resolve().parent / "static"
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8"}
JSON = "application/json; charset=utf-8"
TEXT = "text/plain; charset=utf-8"
ASK = "/v0/ask"                                 # the one route that takes a body
ASK_HEADER = "X-Factory-Ask"                    # a page of another origin cannot send it without a preflight, which is refused
MAX_BODY = 16 * 1024                            # bytes of a question with its conversation
ASKS_PER_MINUTE = 10
EVENTS_INTERVAL = 5.0                           # seconds between two looks at the branches: the update interval of IR-026
HTTP_STATUS = {"done": 200, "nothing_to_do": 200, "usage": 400, "refused": 409, "environment": 503, "platform": 502}
NOT_THIS_PAGE = (403, "ask_not_from_this_page", "a question is taken only from the page of this command center")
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

    def _names_of_this_server(self) -> tuple[str, str]:
        port = self.server.server_address[1]
        return f"{HOST}:{port}", f"localhost:{port}"

    def do_GET(self) -> None:
        if self.headers.get("Host") not in self._names_of_this_server():
            return self._send(403, TEXT, b"this server answers on the loopback address only\n")
        url = urlsplit(self.path)
        if url.path == "/v0/events":
            return self._send_events()
        if url.path == "/v0/assistant":
            return self._send_json(200, assistant.status(self.server.access, self.server.adapter.source))
        if url.path.startswith("/v0/"):
            return self._send_resource(url.path, parse_qs(url.query).get("case", [None])[0])
        path = self.server.static.get(url.path)
        if path is None:
            return self._send(404, TEXT, b"not found\n")
        self._send(200, CONTENT_TYPES[path.suffix], path.read_bytes())

    def do_POST(self) -> None:
        """Only `POST /v0/ask`, and only from the page of this server; the body is read only after every check passed."""
        if urlsplit(self.path).path != ASK:
            return self._send(405, TEXT, b"this route answers GET only\n")
        status, code, text = self._ask_refused() or (0, "", "")
        if not status:
            try:
                messages = assistant.parse(self.rfile.read(int(self.headers["Content-Length"])))
            except ValueError as exc:
                status, code, text = 400, "ask_not_understood", str(exc)
        if status:
            return self._send_json(status, resources.failure("ask", "usage", code, text, {"action": "ask in the tab Ask"},
                                                             self.server.adapter.source))
        answer = assistant.answer(self.server.access, self.server.adapter, messages)
        self._send_json(HTTP_STATUS[answer["outcome"]], answer)

    def _ask_refused(self) -> tuple[int, str, str] | None:
        """Why a question is not taken, as status, code and text; None if it is taken. A taken question counts for the rate."""
        if self.headers.get("Host") not in self._names_of_this_server():
            return NOT_THIS_PAGE
        if self.headers.get("Origin") not in [f"http://{name}" for name in self._names_of_this_server()]:
            return NOT_THIS_PAGE
        if self.headers.get(ASK_HEADER) != "1":
            return NOT_THIS_PAGE
        if not (self.headers.get("Content-Length") or "").isdigit():
            return 411, "ask_without_length", "a question needs the header Content-Length"
        if int(self.headers["Content-Length"]) > MAX_BODY:
            return 413, "ask_too_large", f"a question with its conversation may have at most {MAX_BODY} bytes"
        now = time.monotonic()
        with self.server.asks_lock:
            asks = self.server.asks
            while asks and now - asks[0] >= 60:
                asks.popleft()
            if len(asks) >= ASKS_PER_MINUTE:
                return 429, "ask_rate_reached", f"at most {ASKS_PER_MINUTE} questions per minute are taken; wait a moment"
            asks.append(now)
        return None

    def _send_resource(self, path: str, case: str | None) -> None:
        for pattern, resource in ROUTES:
            match = pattern.fullmatch(path)
            if match:
                answer = self.server.adapter.get(resource, case=case, **match.groupdict())
                return self._send_json(HTTP_STATUS[answer["outcome"]], answer)
        self._send_json(404, resources.failure("overview", "usage", "route_unknown", f"command center v0 has no resource at {path}",
                                               {"action": "open the overview"}, self.server.adapter.source))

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

    def _send_json(self, status: int, answer: dict) -> None:
        self._send(status, JSON, json.dumps(answer).encode("utf-8"))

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


def make_server(adapter, port: int, events_interval: float = EVENTS_INTERVAL,
                access: assistant.Access = assistant.Access(None)) -> ThreadingHTTPServer:
    """The server, bound to 127.0.0.1 and not yet serving. Without an access the assistant is not configured."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.daemon_threads = True                    # an open stream never keeps the process alive
    server.adapter, server.static = adapter, static_files()
    server.events_interval, server.event_numbers, server.stopping = events_interval, itertools.count(1), threading.Event()
    server.access, server.asks, server.asks_lock = access, collections.deque(), threading.Lock()
    return server


def serve(adapter, port: int, announce: Callable[[str], None], access: assistant.Access = assistant.Access(None)) -> str:
    """Serve until interrupted with Ctrl+C. Returns the address that was served."""
    server = make_server(adapter, port, access=access)
    address = f"http://{HOST}:{server.server_address[1]}/"
    announce(f"command center: {address}  (read-only; Ctrl+C ends it)")
    announce(f"assistant: model {access.model}" if access.key else f"assistant: not configured ({assistant.KEY_VARIABLE} is not set)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.stopping.set()
        server.server_close()
    return address
