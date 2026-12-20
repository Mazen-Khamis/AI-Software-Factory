"""The server of `factory serve`: the command center on 127.0.0.1, read-only (IR-025, proposed).

GET only, with two exceptions. The resources of the contract that are built, under /v0/, a stream of events under
/v0/events, and the static frontend. Without a named project the adapter is
the registry of the human (IR-030, RC-012): every registered project, one
adapter per project, and a decision finds its project by the run. PUT, PATCH and DELETE are answered by the
standard library with 501, because no handler for them exists.

The first exception (IR-027, proposed): `POST /v0/ask` takes a question for the
assistant and nothing else. It is answered only for a request of the command
center's own page: the Host and the Origin of this server and a header that a
page of another origin cannot send without being asked first. It signs
nothing, writes no record and calls GitHub no more than the other routes.

The second (IR-028, the second step of RC-005): `POST
/v0/changes/<run>/approve` and `/reject`, a confirmed click of the human while
a session is open. The request names the run in its path; an approval carries
no body, a rejection carries the reason the human typed as JSON and nothing
else. It is taken only from the page of this server, and only with the token
the server made at its start and wrote into the page. The server holds no key
and decides nothing: it hands the identifier, and the reason, to the core in a
process of its own, which checks policy, grant, time, count and, for an
approval, the evidence, and signs with the session key or refuses (RC-005,
O-8 as the human corrected it on 6 Dec 2026).

The server owns the service of plans (FR-191, `plans_service`): a plan it starts runs in a process of the core while
no page is open, `GET /v0/plans/<plan>/live` reads its state, and when the server stops the service asks the core to
pause every running plan before it ends.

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
import secrets
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from factory import local_cache
from factory.application import registry
from factory.application.config import ASSISTANT_PROJECTS, read_file
from factory.application.errors import Environment, action
from factory.center import adapters, assistant, plans_service, resources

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
# A decision on a change (FR-174, proposed): the run in the path, the token of this start of the server in a header
DECISION = re.compile(r"/v0/changes/(?P<run>RUN-\d{8}T\d{6}Z-[0-9a-f]{6})/(?P<decision>approve|reject)")
TOKEN_HEADER = "X-Factory-Token"
TOKEN_PLACE = b'name="factory-token" content=""'   # in index.html; the served page carries the token of this start
DECISIONS_PER_MINUTE = 5
REASON_BODY = 4 * 1024                          # bytes of the body of a rejection: {"reason": "<why>"} and nothing else
EVENTS_INTERVAL = 5.0                           # seconds between two looks at the branches: the update interval of IR-026
HTTP_STATUS = {"done": 200, "nothing_to_do": 200, "usage": 400, "refused": 409, "environment": 503, "platform": 502,
               "interrupted": 503}
NOT_THIS_PAGE = (403, "ask_not_from_this_page", "a question is taken only from the page of this command center")
ROUTES = (
    (re.compile(r"/v0/overview"), "overview"),
    (re.compile(r"/v0/inbox"), "inbox"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)"), "project"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/chains/(?P<requirement>REQ-\d{4})"), "chain"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/graph"), "graph"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/workflow"), "workflow"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/plans"), "plans"),
    (re.compile(r"/v0/session"), "session"),
)
# The routes that come with a registry of projects (IR-030; RC-012). ROUTES above are the routes of one project and are
# left as they were: the tests of the read-only boundary cover them by their count.
# The state of a plan the server runs in the background (FR-191; C.1b-2): read only, from the service of this server.
PLAN_LIVE = re.compile(r"/v0/plans/(?P<plan>PLN-\d{8}T\d{6}Z-[0-9a-f]{6})/live")
REGISTRY_ROUTES = (
    (re.compile(r"/v0/projects"), "projects"),
    (re.compile(r"/v0/portfolio"), "portfolio"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/session"), "session"),
    (re.compile(r"/v0/proposals"), "proposals"),       # the General Manager's, across the registry (RC-017, IR-034); GET only
)


def static_files(folder: Path = STATIC) -> dict[str, Path]:
    """Every file of the frontend by the path it is served at; nothing outside this list is ever read."""
    files = {"/" + path.relative_to(folder).as_posix(): path for path in folder.rglob("*") if path.suffix in CONTENT_TYPES}
    files["/"] = folder / "index.html"
    dist = folder.parent / "next" / "dist"
    files.update({"/next/" + path.relative_to(dist).as_posix(): path
                  for path in dist.rglob("*") if path.suffix in CONTENT_TYPES})
    if "/next/index.html" in files:
        files["/next"] = files["/next/"] = files["/next/index.html"]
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
        case = parse_qs(url.query).get("case", [None])[0]
        if PLAN_LIVE.fullmatch(url.path):
            return self._send_plan_live(PLAN_LIVE.fullmatch(url.path)["plan"], case)
        if url.path.startswith("/v0/"):
            return self._send_resource(url.path, case)
        path = self.server.static.get(url.path)
        if path is None:
            return self._send(404, TEXT, b"not found\n")
        body = path.read_bytes()
        if path in (self.server.static["/"], self.server.static.get("/next")):
            body = body.replace(TOKEN_PLACE, TOKEN_PLACE[:-1] + self.server.token.encode("ascii") + b'"')
        self._send(200, CONTENT_TYPES[path.suffix], body)

    def do_POST(self) -> None:
        """`POST /v0/ask` and a decision on a change, both only from the page of this server; nothing else."""
        path = urlsplit(self.path).path
        if DECISION.fullmatch(path):
            return self._decide(**DECISION.fullmatch(path).groupdict())
        if path != ASK:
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
        if not self._from_this_page() or self.headers.get(ASK_HEADER) != "1":
            return NOT_THIS_PAGE
        if not (self.headers.get("Content-Length") or "").isdigit():
            return 411, "ask_without_length", "a question needs the header Content-Length"
        if int(self.headers["Content-Length"]) > MAX_BODY:
            return 413, "ask_too_large", f"a question with its conversation may have at most {MAX_BODY} bytes"
        if self._rate_reached(self.server.asks, ASKS_PER_MINUTE):
            return 429, "ask_rate_reached", f"at most {ASKS_PER_MINUTE} questions per minute are taken; wait a moment"
        return None

    def _from_this_page(self) -> bool:
        """Whether the Host and the Origin of the request are this server: a page of another site has another Origin."""
        names = self._names_of_this_server()
        return self.headers.get("Host") in names and self.headers.get("Origin") in [f"http://{name}" for name in names]

    def _rate_reached(self, taken: collections.deque, limit: int) -> bool:
        """Whether `limit` requests were taken in the last minute; a request that was not refused counts."""
        now = time.monotonic()
        with self.server.rate_lock:
            while taken and now - taken[0] >= 60:
                taken.popleft()
            if len(taken) >= limit:
                return True
            taken.append(now)
        return False

    def _decide(self, run: str, decision: str) -> None:
        """A confirmed click: the core gets the identifier of the run, and the reason of a rejection, in a process of its own."""
        refused = self._decision_refused(decision)
        reason = None
        if not refused and decision == "reject":
            try:
                reason = self._reason()
            except ValueError as exc:
                refused = 400, "decision_not_understood", str(exc)
        if refused:
            status, code, text = refused
            return self._send_json(status, resources.failure("decision", "usage", code, text,
                                                             {"action": "decide in the screen Decisions of this command center"},
                                                             self.server.adapter.source))
        answer = self.server.adapter.decide(run, decision, reason)
        self._send_json(HTTP_STATUS[answer["outcome"]], answer)

    def _decision_refused(self, decision: str) -> tuple[int, str, str] | None:
        """Why a decision is not handed to the core, as status, code and text; None if it is."""
        token = self.headers.get(TOKEN_HEADER) or ""
        if not self._from_this_page() or not secrets.compare_digest(token, self.server.token):
            return 403, "decision_not_from_this_page", "a decision is taken only from the page of this command center, with its token"
        length = self.headers.get("Content-Length") or "0"
        if decision == "approve" and length != "0":
            return 400, "decision_with_body", "an approval names the run in its path and carries no body"
        if decision == "reject" and not (length.isdigit() and 0 < int(length) <= REASON_BODY):
            return 400, "decision_without_reason", ('a rejection carries its reason as JSON, {"reason": "<why>"}, '
                                                    f"in a body of at most {REASON_BODY} bytes")
        if self._rate_reached(self.server.decisions, DECISIONS_PER_MINUTE):
            return 429, "decision_rate_reached", f"at most {DECISIONS_PER_MINUTE} decisions per minute are taken; wait a moment"
        return None

    def _reason(self) -> str:
        """The reason of a rejection, from a body that holds it and nothing else; the core checks its text. Raises ValueError."""
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not isinstance(body, dict) or set(body) != {"reason"} or not isinstance(body["reason"], str):
            raise ValueError('the body of a rejection is {"reason": "<why>"} and nothing else')
        return body["reason"]

    def _send_resource(self, path: str, case: str | None) -> None:
        for pattern, resource in ROUTES + REGISTRY_ROUTES:
            match = pattern.fullmatch(path)
            if match:
                answer = self.server.adapter.get(resource, case=case, **match.groupdict())
                return self._send_json(HTTP_STATUS[answer["outcome"]], answer)
        self._send_json(404, resources.failure("overview", "usage", "route_unknown", f"command center v0 has no resource at {path}",
                                               {"action": "open the overview"}, self.server.adapter.source))

    def _send_plan_live(self, plan: str, case: str | None) -> None:
        """The resource `plan-live`: what the service of this server knows of the plan; the mock answers its fixtures."""
        plans, adapter = self.server.plans, self.server.adapter
        if plans is not None:
            data = plans.live(plan)
            done = {"outcome": "nothing_to_do" if data["state"] == plans_service.NOT_STARTED else "done",
                    "next": {"command": f"factory plan status {plan}"}, "error": None}
            answer = resources.envelope("plan-live", done, data)
        elif adapter.source == "mock":
            answer = adapter.get("plan-live", case=case)
        else:
            answer = resources.failure("plan-live", "environment", "plans_not_served", "this server runs no plans",
                                       {"action": "start factory serve again"}, adapter.source)
        self._send_json(HTTP_STATUS[answer["outcome"]], answer)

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
        # no other page may frame this one: the page carries the token and the buttons of a decision (FR-174, proposed)
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)


def _reset_event(number: int) -> str:
    """One event of the contract, as a block of the stream: fetch again what you show."""
    event = {"specversion": "1.0", "id": str(number), "source": "/", "type": "stream.reset", "time": resources.now(),
             "subject": None, "data": {"project": None, "refetch": ["/v0/overview", "/v0/inbox"]}}
    return f"id: {number}\ndata: {json.dumps(event)}\n\n"


def make_server(adapter, port: int, events_interval: float = EVENTS_INTERVAL,
                access: assistant.Access = assistant.Access(None), plans: plans_service.PlanService | None = None) -> ThreadingHTTPServer:
    """The server, bound to 127.0.0.1 and not yet serving. Without an access the assistant is not configured; without a
    service of plans it runs none (the mock)."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.daemon_threads = True                    # an open stream never keeps the process alive
    server.adapter, server.static, server.plans = adapter, static_files(), plans
    server.events_interval, server.event_numbers, server.stopping = events_interval, itertools.count(1), threading.Event()
    server.access, server.asks, server.decisions, server.rate_lock = access, collections.deque(), collections.deque(), threading.Lock()
    server.token = secrets.token_urlsafe(32)        # one per start; the page gets it, nobody else
    return server


def serve(adapter, port: int, announce: Callable[[str], None], access: assistant.Access = assistant.Access(None),
          plans: plans_service.PlanService | None = None) -> str:
    """Serve until interrupted with Ctrl+C or a request to end (SIGTERM; Ctrl+Break on Windows). Returns the address that was
    served. At the end the running plans are paused first (FR-191)."""
    server = make_server(adapter, port, access=access, plans=plans)
    address = f"http://{HOST}:{server.server_address[1]}/"
    announce(f"command center: {address}  (reads; approves on a confirmed click only while a session is open; Ctrl+C ends it)")
    announce(f"assistant: model {access.model}" if access.key else f"assistant: not configured ({assistant.KEY_VARIABLE} is not set)")
    earlier = _stop_on_request_to_end()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for number, handler in earlier.items():
            signal.signal(number, handler)
        server.stopping.set()
        server.server_close()
        if plans is not None:
            for paused in plans.stop():
                announce(f"plan: {(paused.get('error') or {}).get('text') or 'paused; factory plan resume and plan run go on from here'}")
    return address


def _stop_on_request_to_end() -> dict[int, object]:
    """A request to end the process stops the server as Ctrl+C does, so that the plans are paused (FR-191). Returns the
    handlers it replaced, to be put back when the server ends."""
    if threading.current_thread() is not threading.main_thread():
        return {}                                                  # a server of a test, in a thread of its own

    def stop(number, frame):
        raise KeyboardInterrupt
    numbers = [getattr(signal, name) for name in ("SIGTERM", "SIGBREAK") if hasattr(signal, name)]   # SIGBREAK: Ctrl+Break, Windows
    return {number: signal.signal(number, stop) for number in numbers}


def start(port: int, announce: Callable[[str], None], *, mock: bool, project: Path | None) -> str:
    """`factory serve`: the command center for the fixtures (`mock`), for one project, or for the registered projects when
    `project` is None, until Ctrl+C. Returns the address that was served. Raises OSError for a port that cannot be used."""
    if mock and not adapters.FIXTURES.is_dir():
        raise Environment("fixtures_missing", f"the fixtures of the contract are not at {adapters.FIXTURES}",
                          action("install the factory again, or run it from a checkout of its repository"))
    if mock:
        adapter, use_log = adapters.MockAdapter(), None            # the mock has no project and keeps no use
    elif project is not None:
        adapter, use_log = adapters.LiveAdapter(project), local_cache.state_folder(project) / assistant.USE_LOG
    else:                                                          # the use of the assistant is kept beside the registry
        adapter, use_log = adapters.RegistryAdapter(), local_cache.state_folder(registry.registry_file().parent) / assistant.USE_LOG
    listed = tuple(read_file().get(ASSISTANT_PROJECTS, ()))
    plans = None if mock else plans_service.PlanService()
    return serve(adapter, port, announce, assistant.access_from_environment(use_log, listed), plans)
