"""The server of `factory serve`: the command center on 127.0.0.1, read-only (IR-025, proposed).

GET only, with three exceptions. The resources of the contract that are built, under /v0/, a stream of events under
/v0/events, and the built frontend (ADR-0017, `next/dist`) at `/`, with `/next` redirected to it since the old frontend
was removed (C.1d). Without a named project the adapter is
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

The third (IR-035; RC-018, RC-019): the operations of ADR-0018, points 2 and 3, and of ADR-0022, each in the pattern of
the second, in the module `routes`: an intent and its answers, the continuation of a draft, the rejection of a draft, a run, a merge, the resume and
the verification of a run; and, inside the session opened when the server started, the approval of states, of a draft
and of a plan, the decision on a blocker, the pause and the resume of a plan, the close of the session. A plan is
started through the service of plans below. Eight of these operations wait for the core for minutes and answer `202` with
a job (C.1d, `jobs`); `GET /v0/jobs/<job>` reads what the server knows of it, from its memory, until the server stops.

The server owns the service of plans (FR-191, `plans_service`): a plan it starts runs in a process of the core while
no page is open, `GET /v0/plans/<plan>/live` reads its state, and when the server stops the service asks the core to
pause every running plan before it ends.

In a session (`factory serve --session`) a watcher per project carries on what a human would type next: a plan whose
approval came, a run or a drafting job nobody follows, the local main behind GitHub (issue #139, `carry_on`). It starts the
core as a click does, never decides, and ends first when the server stops.

In a session the core also looks at GitHub while a page is open: the jobs of the agents, the pull requests and their
checks (issue #149, `github_watch`), in a process of its own, never the server itself.

The stream (IR-026, proposed) carries no state. At a fixed interval the server
asks its adapter what the picture is derived from, and looks at its jobs, its plans and the
last look at GitHub; when that moved it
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
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from factory import local_cache, shell
from factory.application import registry
from factory.application.config import ASSISTANT_PROJECTS, read_file
from factory.application.errors import Environment, action
from factory.center import adapters, assistant, carry_on, github_watch, jobs, live_rows, plans_service, port as port_module, resources, routes, settings, stopping
from factory.center.port import HOST

DIST = Path(__file__).resolve().parent / "next" / "dist"        # the built frontend (ADR-0017), the one command center
TOKENS = Path(__file__).resolve().parent / "tokens.css"         # the only colours and fonts; the page links it at /tokens.css
MOVED = ("/next", "/next/")                     # where the frontend was served before it moved to / (ADR-0017, migration)
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}
JSON = "application/json; charset=utf-8"
TEXT = "text/plain; charset=utf-8"
ASK = "/v0/ask"                                 # the one route that takes a body
ASK_HEADER = "X-Factory-Ask"                    # a page of another origin cannot send it without a preflight, which is refused
MAX_BODY = 16 * 1024                            # bytes of a question with its conversation
ASKS_PER_MINUTE = 10
TOKEN_PLACE = b'name="factory-token" content=""'   # in index.html; the served page carries the token of this start
EVENTS_INTERVAL = 5.0                           # seconds between two looks at the branches: the update interval of IR-026
HTTP_STATUS = resources.HTTP_STATUS
CLOSED_BY_CLIENT = (ConnectionAbortedError, BrokenPipeError, ConnectionResetError)   # the browser left while the server wrote
NOT_FOUND = "not_found"                         # a draft (C.1e) or a node (FR-202) the project does not have: 404, not the 400 of its outcome
NOT_THIS_PAGE = (403, "ask_not_from_this_page", "a question is taken only from the page of this command center")
ROUTES = (
    (re.compile(r"/v0/overview"), "overview"),
    (re.compile(r"/v0/inbox"), "inbox"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)"), "project"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/chains/(?P<requirement>REQ-\d{4})"), "chain"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/graph"), "graph"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/workflow"), "workflow"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/plans"), "plans"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/lifecycle"), "lifecycle"),                 # the nine links of every task
    (re.compile(r"/v0/session"), "session"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/drafts"), "drafts"),                       # read from the draft branches (C.1e)
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/drafts/(?P<task>TASK-\d{4})"), "draft"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/network"), "network"),                      # the engineering network (FR-202)
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/network/(?P<node>[a-z]+\.[\w-]+)"), "network-node"),
)
# The routes that come with a registry of projects (IR-030; RC-012). ROUTES above are the routes of one project: the tests
# of the read-only boundary cover them by their count.
# The state of a plan the server runs in the background (FR-191; C.1b-2): read only, from the service of this server.
PLAN_LIVE = re.compile(r"/v0/plans/(?P<plan>PLN-\d{8}T\d{6}Z-[0-9a-f]{6})/live")
# A job of a long operation of IR-035 (C.1d): what this server knows of it, from its memory
JOB = re.compile(rf"/v0/jobs/(?P<job>{jobs.JOB.pattern})")
REGISTRY_ROUTES = (
    (re.compile(r"/v0/projects"), "projects"),
    (re.compile(r"/v0/portfolio"), "portfolio"),
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/session"), "session"),
    (re.compile(r"/v0/proposals"), "proposals"),       # the General Manager's, across the registry (RC-017, IR-034); GET only
    (re.compile(r"/v0/manager"), "conversation"),      # with the General Manager (FR-197)
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/manager"), "conversation"),              # with the Operations Manager (FR-198)
    (re.compile(r"/v0/memory"), "memory"),             # derived from the records (FR-201), of the workspace or of one project
    (re.compile(r"/v0/projects/(?P<project>[\w.-]+)/memory"), "memory"),
    (re.compile(r"/v0/agent-registry"), "agent-registry"),                                    # FR-203
    (re.compile(r"/v0/settings"), settings.RESOURCE),  # what `factory doctor` sees, in a process of its own (FR-204)
)


def static_files(dist: Path = DIST) -> dict[str, Path]:
    """Every file of the frontend by the path it is served at; nothing outside this list is ever read. The built assets
    and the fonts answer at /assets/ and /fonts/ and, for a page built before the move to /, below /next/ too."""
    files = {"/": dist / "index.html", "/index.html": dist / "index.html", "/tokens.css": TOKENS}
    for path in [*(dist / "assets").glob("*"), *(dist / "fonts").glob("*")]:
        if path.suffix in CONTENT_TYPES:
            served = f"/{path.parent.name}/{path.name}"
            files[served] = files["/next" + served] = path
    return files


class Handler(BaseHTTPRequestHandler):
    """One request. The adapter and the static files are those of the server."""

    def log_date_time_string(self) -> str:
        """The time of a line of the log, with its zone (issue #179)."""
        return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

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
        asked = parse_qs(url.query)
        case = asked.get("case", [None])[0]
        if url.path == "/v0/settings" and self.server.settings is not None:
            answer = self.server.settings.answer(refresh=asked.get("refresh") == ["1"])
            return self._send_json(HTTP_STATUS[answer["outcome"]], answer)
        if PLAN_LIVE.fullmatch(url.path):
            return self._send_plan_live(PLAN_LIVE.fullmatch(url.path)["plan"], case)
        if JOB.fullmatch(url.path):
            return self._send_job(JOB.fullmatch(url.path)["job"], case)
        if url.path.startswith("/v0/"):
            return self._send_resource(url.path, case)
        if url.path in MOVED:
            return self._send(302, TEXT, b"the command center is at /\n", location="/")
        path = self.server.static.get(url.path)
        if path is None:
            return self._send(404, TEXT, b"not found\n")
        body = path.read_bytes()
        if path == self.server.static["/"]:
            told = f'><meta name="factory-shell" content="{shell.name()}"'               # where its commands are typed (issue #154)
            if isinstance(self.server.adapter, adapters.LiveAdapter):                    # one project: no portfolio (issue #176)
                told += '><meta name="factory-one-project" content="yes"'
            body = body.replace(TOKEN_PLACE, TOKEN_PLACE[:-1] + f'{self.server.token}"{told}'.encode("ascii"))
        self._send(200, CONTENT_TYPES[path.suffix], body)

    def do_POST(self) -> None:
        """`POST /v0/ask`, a decision on a change and the operations of IR-035, all only from the page of this server."""
        url = urlsplit(self.path)
        decision, action = routes.DECISION.fullmatch(url.path), routes.find(url.path)
        if decision or action:
            resource = "decision" if decision else "action"
            try:
                if decision:
                    answer = routes.decide(self, **decision.groupdict())
                    status = HTTP_STATUS[answer["outcome"]]
                else:
                    status, answer = routes.act(self, *action, parse_qs(url.query).get("case", [None])[0])
            except routes.Refused as refused:
                return self._send_json(refused.status, refused.answer(resource, self.server.adapter.source))
            return self._send_json(status, answer)
        if url.path != ASK:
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
        if not self.from_this_page() or self.headers.get(ASK_HEADER) != "1":
            return NOT_THIS_PAGE
        if not (self.headers.get("Content-Length") or "").isdigit():
            return 411, "ask_without_length", "a question needs the header Content-Length"
        if int(self.headers["Content-Length"]) > MAX_BODY:
            return 413, "ask_too_large", f"a question with its conversation may have at most {MAX_BODY} bytes"
        if self.rate_reached(self.server.asks, ASKS_PER_MINUTE):
            return 429, "ask_rate_reached", f"at most {ASKS_PER_MINUTE} questions per minute are taken; wait a moment"
        return None

    def from_this_page(self) -> bool:
        """Whether the Host and the Origin of the request are this server: a page of another site has another Origin."""
        names = self._names_of_this_server()
        return self.headers.get("Host") in names and self.headers.get("Origin") in [f"http://{name}" for name in names]

    def rate_reached(self, taken: collections.deque, limit: int) -> bool:
        """Whether `limit` requests were taken in the last minute; a request that was not refused counts."""
        now = time.monotonic()
        with self.server.rate_lock:
            while taken and now - taken[0] >= 60:
                taken.popleft()
            if len(taken) >= limit:
                return True
            taken.append(now)
        return False

    def _send_resource(self, path: str, case: str | None) -> None:
        for pattern, resource in ROUTES + REGISTRY_ROUTES:
            match = pattern.fullmatch(path)
            if match:
                answer = self.server.live.added(self.server.adapter, self.server.adapter.get(resource, case=case, **match.groupdict()))
                found = (answer["error"] or {}).get("code") != NOT_FOUND
                return self._send_json(HTTP_STATUS[answer["outcome"]] if found else 404, answer)
        self._send_json(404, resources.failure("overview", "usage", "route_unknown", f"command center v0 has no resource at {path}",
                                               {"action": "open the overview"}, self.server.adapter.source))

    def _send_plan_live(self, plan: str, case: str | None) -> None:
        """The resource `plan-live`: the state of the plan from the records of its project, and beside it the process of this
        server that runs or ran it (FR-164, issue #148); the mock answers its fixtures."""
        plans, adapter = self.server.plans, self.server.adapter
        if plans is not None:
            process, (folder, row) = plans.process(plan), adapter.plan(plan)
            if process is None and row is None:
                return self._send_json(404, resources.failure("plan-live", "usage", "plan_unknown", f"no project of this server has "
                                                              f"a plan {plan} it can read", {"action": "open the plans"}, adapter.source))
            done = {"outcome": "done", "next": {"command": f"factory plan status {plan}"}, "error": None}
            answer = resources.envelope("plan-live", done, plans_service.live(plan, row, process, folder))
        elif adapter.source == "mock":
            answer = adapter.get("plan-live", case=case)
        else:
            answer = resources.failure("plan-live", "environment", "plans_not_served", "this server runs no plans",
                                       {"action": "start factory serve again"}, adapter.source)
        self._send_json(HTTP_STATUS[answer["outcome"]], answer)

    def _send_job(self, job: str, case: str | None) -> None:
        """The resource `job`: what this server knows of a job of its own; the mock answers a named case from its fixtures."""
        source = self.server.adapter.source
        if case is not None and source == "mock":
            answer = self.server.adapter.get("job", case=case)
            return self._send_json(404 if (answer["error"] or {}).get("code") == "job_unknown" else HTTP_STATUS[answer["outcome"]], answer)
        known = self.server.jobs.get(job)
        if known is None:
            return self._send_json(404, jobs.unknown(job, source))
        self._send_json(200, jobs.answer(known, source))

    def _send_events(self) -> None:
        """Server-Sent Events until the client closes or the server stops. While one is open, a page listens."""
        with self.server.rate_lock:
            self.server.listeners += 1
        try:
            self._stream_events()
        finally:
            with self.server.rate_lock:
                self.server.listeners -= 1

    def _stream_events(self) -> None:
        server = self.server
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        text = f"retry: {int(server.events_interval * 1000)}\n: connected\n\n"
        seen = server.picture()
        while True:                                 # a client that closed the stream ends it with an exception (`handle_error`)
            self.wfile.write(text.encode("utf-8"))
            self.wfile.flush()
            if server.stopping.wait(server.events_interval):
                return
            now = server.picture()
            text = ": nothing moved\n\n" if now == seen else _reset_event(next(server.event_numbers))
            seen = now

    def _send_json(self, status: int, answer: dict) -> None:
        self._send(status, JSON, json.dumps(shell.sent(answer)).encode("utf-8"))

    def _send(self, status: int, content_type: str, body: bytes, location: str | None = None) -> None:
        self.send_response(status)
        if location:
            self.send_header("Location", location)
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


class Server(ThreadingHTTPServer):
    """The server of the command center: one thread per request, and a browser that leaves is no error."""

    daemon_threads = True                           # an open stream never keeps the process alive
    allow_reuse_address = False                     # `claim` sets the option that is right for this system

    def server_bind(self) -> None:
        port_module.claim(self.socket)
        super().server_bind()

    def picture(self) -> str:
        """What the page shows is derived from this: the branches, and what this server knows beside them."""
        return self.adapter.state() + self.live.state() + (self.settings.state() if self.settings else "")

    def look_at_github(self, projects: list[Path]) -> github_watch.GitHubWatches:
        """From now on the core looks at GitHub for the open pages (`github_watch`), for the projects with a session."""
        watches = github_watch.GitHubWatches(projects, lambda: self.listeners)
        self.live = live_rows.LiveRows(self.jobs, self.plans, watches)
        return watches

    def handle_error(self, request, client_address) -> None:
        """A page that is closed or loaded again closes its connections: that is normal and is not logged (issue #177).
        Every other error keeps its traceback."""
        if not isinstance(sys.exc_info()[1], CLOSED_BY_CLIENT):
            super().handle_error(request, client_address)


def bind(port: int) -> Server:
    """The server on its port, which nobody else gets from now on; it answers nothing before `start`. A port that is taken
    stops here, with who holds it, so that nothing is asked and no session is opened for a server that cannot start (#152)."""
    try:
        return Server((HOST, port), Handler)
    except OSError as exc:
        raise port_module.problem(port, exc) from None


def make_server(adapter, port: int, events_interval: float = EVENTS_INTERVAL,
                access: assistant.Access = assistant.Access(None), plans: plans_service.PlanService | None = None) -> Server:
    """The server, bound to 127.0.0.1 and not yet serving. Without an access the assistant is not configured; without a
    service of plans it runs none (the mock)."""
    return _equip(bind(port), adapter, events_interval, access, plans)


def _equip(server: Server, adapter, events_interval: float, access: assistant.Access, plans: plans_service.PlanService | None) -> Server:
    """Gives a bound server what its requests read."""
    server.adapter, server.static, server.plans = adapter, static_files(), plans
    server.jobs = jobs.Jobs()                       # the jobs of the long operations (C.1d); they end with the server
    server.live, server.listeners = live_rows.LiveRows(server.jobs, plans, None), 0        # beside the records: jobs, plans, GitHub
    server.settings = None if adapter.source == "mock" else settings.Settings(adapter, lambda: plans.sessions() if plans else [])
    server.events_interval, server.event_numbers, server.stopping = events_interval, itertools.count(1), threading.Event()
    server.access, server.asks, server.rate_lock = access, collections.deque(), threading.Lock()
    server.decisions, server.actions, server.questions = (collections.deque() for _ in range(3))    # taken in the last minute (IR-028, IR-035)
    server.token = secrets.token_urlsafe(32)        # one per start; the page gets it, nobody else
    return server


def serve(adapter, bound: Server, announce: Callable[[str], None], access: assistant.Access = assistant.Access(None),
          plans: plans_service.PlanService | None = None) -> str:
    """Serve on a bound server until interrupted with Ctrl+C or a request to end (SIGTERM; Ctrl+Break on Windows). Returns the
    address that was served. The stop names what runs before it ends anything (`stopping`); the running plans are paused
    (FR-191)."""
    server = _equip(bound, adapter, EVENTS_INTERVAL, access, plans)
    address = f"http://{HOST}:{server.server_address[1]}/"
    announce(f"command center: {address}  (reads; approves on a confirmed click only while a session is open; Ctrl+C ends it)")
    announce(f"assistant: model {access.model}" if access.key else f"assistant: not configured ({assistant.KEY_VARIABLE} is not set)")
    sessions = plans.sessions() if plans else []
    stopping.CLICKS.open()
    with stopping.Interrupts() as interrupts:
        watchers, github = carry_on.Watchers(sessions, plans, server.jobs, announce), server.look_at_github(sessions)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            _stop(server, plans, watchers, github, interrupts, announce)
    return address


def _stop(server: Server, plans: plans_service.PlanService | None, watchers: carry_on.Watchers, github: github_watch.GitHubWatches,
          interrupts: stopping.Interrupts, announce: Callable[[str], None]) -> None:
    """The order matters: first it is said what runs, then what starts work by itself ends, then the clicks, which may need
    their session, and last the sessions and the plans."""
    clicks = stopping.CLICKS.close()
    stopping.say_what_runs(clicks, watchers.followed(), plans.all_running() if plans else [], announce)
    server.stopping.set()
    server.server_close()
    github.stop()
    if server.settings:
        server.settings.stop()
    watchers.stop()
    stopping.finish(clicks, interrupts.hurry, announce)
    if plans is not None:
        for paused in plans.stop():
            announce(f"plan: {(paused.get('error') or {}).get('text') or 'paused; factory plan resume and plan run go on from here'}")


def start(bound: Server, announce: Callable[[str], None], *, mock: bool, project: Path | None) -> str:
    """`factory serve`: the command center for the fixtures (`mock`), for one project, or for the registered projects when
    `project` is None, on the server `bind` returned, until Ctrl+C. Returns the address that was served."""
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
    return serve(adapter, bound, announce, assistant.access_from_environment(use_log, listed), plans)
