"""The writing routes of `factory serve`: the decision on a change (IR-028) and the operations of IR-035 (RC-018, RC-019).

Every route has the pattern of IR-028: `POST`, the identifiers in the path, typed text in the body only where the
operation needs it (a reason, a note, the text of an intent or of answers), taken only from the page of this start of
the server (its Host, its Origin and the header X-Factory-Token), within a rate limit. The server holds no key and
decides nothing: it starts the core in a process of its own with the words of the command line and returns the answer
of the core unchanged. The text of an intent and of answers reaches the core in a temporary file, never on the command
line (ADR-0018). The process gets no path of a key and `FACTORY_NO_HUMAN_KEY=1`, so that the core resolves no human key
from the configuration either (SR-055).

An operation of the owner's authority (FR-192) is signed by the core with the key of the session opened when the server
started (ADR-0022). Without an open session the route is refused before a core is started, with the command for the
terminal; with one, the core checks the policy, the grant, the time and the count again. A plan is started through the
service of plans of this server (FR-191). The mock answers the fixtures of the contract.

Eight operations wait for the core for minutes (`jobs.LONG`). They answer `202 Accepted` with a job as soon as the process
of the core is started, and the page asks `GET /v0/jobs/{job}` for the answer (C.1d). Every check of the request, and the
look for its project, happens before, synchronously, and refuses as for every other route.
"""

from __future__ import annotations

import json
import re
import secrets
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from factory import shell
from factory.center import adapters, jobs, plans_service, resources

TOKEN_HEADER = "X-Factory-Token"
# A decision on a change (FR-174, IR-028): the run in the path, the token of this start of the server in a header
DECISION = re.compile(r"/v0/changes/(?P<run>RUN-\d{8}T\d{6}Z-[0-9a-f]{6})/(?P<decision>approve|reject)")
DECISIONS_PER_MINUTE = 5
REASON_BODY = 4 * 1024                          # bytes of the body of a rejection: {"reason": "<why>"} and nothing else
ACTIONS_PER_MINUTE = 5                          # the operations of IR-035 together, as the decisions of IR-028
ACTION_BODY = 16 * 1024                         # bytes of a body: the text of an intent with room for its encoding
LONGEST = {"text": 4000, "reason": 500, "note": 500}   # characters of a typed field (ADR-0018; FR-173 for a reason)
ACTION_TIMEOUT = 30 * 60.0                      # seconds: an intent follows its drafting job, `verify` the checks on GitHub
WHERE = {"decision": "decide in the screen Decisions of this command center", "action": "act from the page of this command center"}
NOUN = {"decision": ("a decision", "decisions"), "action": ("an operation", "operations")}

_ID = r"\d{8}T\d{6}Z-[0-9a-f]{6}"
PROJECT, TASK, RUN = r"/v0/projects/(?P<project>[\w.-]+)", r"(?P<task>TASK-\d{4})", rf"(?P<run>RUN-{_ID})"
HEAD = r"heads/(?P<head>[0-9a-f]{40})"          # the commit of the draft the page showed: the approval is bound to it (issue #150)
PLAN, BLOCKER = rf"(?P<plan>PLN-{_ID})", rf"(?P<blocker>BLK-{_ID})"


@dataclass(frozen=True)
class Action:
    """One operation of IR-035: its route, the typed fields of its body, the words of the core, and whether it needs the
    owner's authority and so an open session (FR-192)."""

    operation: str                              # the operationId of openapi.json, and the name of its fixtures
    path: str
    words: Callable[[dict[str, str]], list[str]]
    fields: tuple[str, ...] = ()
    owner: bool = False


ACTIONS = (                                     # ADR-0018 points 2 and 3, without registering a project; then ADR-0022, RC-019
    Action("submitIntent", rf"{PROJECT}/intents/{TASK}", lambda g: ["intent", g["task"], "--file", g["text"]], ("text",)),
    Action("answerQuestions", rf"{PROJECT}/intents/{TASK}/answers", lambda g: ["intent", g["task"], "--answers", g["text"]], ("text",)),
    Action("continueDraft", rf"{PROJECT}/intents/{TASK}/continue", lambda g: ["intent", g["task"]]),
    Action("rejectDraft", rf"{PROJECT}/intents/{TASK}/reject",
           lambda g: ["intent", g["task"], "--reject", f"--reason={g['reason']}"], ("reason",)),
    Action("startRun", rf"{PROJECT}/tasks/{TASK}/runs", lambda g: ["run", g["task"], "--no-wait"]),
    Action("mergeChange", rf"/v0/changes/{RUN}/merge", lambda g: ["merge", g["run"]]),
    Action("resumeRun", rf"/v0/runs/{RUN}/resume", lambda g: ["resume", g["run"]]),
    Action("verifyRun", rf"/v0/runs/{RUN}/verify", lambda g: ["verify", g["run"]]),
    Action("approveStates", rf"{PROJECT}/tasks/{TASK}/approve", lambda g: ["approve", "task", g["task"], "--session"], owner=True),
    Action("approveDraft", rf"{PROJECT}/drafts/{TASK}/{HEAD}/approve",
           lambda g: ["approve", "task", g["task"], "--from", f"draft/{g['task']}", "--draft-head", g["head"], "--session"], owner=True),
    Action("approvePlanDraft", rf"{PROJECT}/drafts/{TASK}/{HEAD}/plans/{PLAN}/approve",
           lambda g: ["approve", "plan", g["plan"], "--from", f"draft/{g['task']}", "--draft-head", g["head"], "--session"], owner=True),
    Action("approvePlan", rf"{PROJECT}/plans/{PLAN}/approve", lambda g: ["approve", "plan", g["plan"], "--session"], owner=True),
    Action("decideBlocker", rf"{PROJECT}/blockers/{BLOCKER}/(?P<decision>retry|abandon)",
           lambda g: ["decide", g["blocker"], g["decision"], f"--note={g['note']}", "--session"], ("note",), owner=True),
    Action("startPlan", rf"{PROJECT}/plans/{PLAN}/start", lambda g: ["plan", "run", g["plan"]]),
    Action("pausePlan", rf"{PROJECT}/plans/{PLAN}/pause",
           lambda g: ["plan", "pause", g["plan"], f"--reason={g['reason']}", "--session"], ("reason",), owner=True),
    Action("resumePlan", rf"{PROJECT}/plans/{PLAN}/resume", lambda g: ["plan", "resume", g["plan"], "--session"], owner=True),
    Action("closeSession", rf"{PROJECT}/session/close", lambda g: ["session", "close", "--session"], owner=True),
)


class Refused(Exception):
    """A request the server does not hand to the core: its HTTP status, code and text."""

    def __init__(self, status: int, code: str, text: str) -> None:
        super().__init__(text)
        self.status, self.code, self.text = status, code, text

    def answer(self, resource: str, source: str) -> dict[str, Any]:
        return resources.failure(resource, "usage", self.code, self.text, {"action": WHERE[resource]}, source)


def find(path: str) -> tuple[Action, dict[str, str]] | None:
    """The operation of IR-035 at this path, with the identifiers of the path; None if there is none."""
    for action in ACTIONS:
        match = re.fullmatch(action.path, path)
        if match:
            return action, match.groupdict()
    return None


def decide(handler, run: str, decision: str) -> dict[str, Any]:
    """A confirmed click on a change: the core gets the run, and the reason of a rejection, in a process of its own. Raises Refused."""
    _from_this_page(handler, "decision")
    length = handler.headers.get("Content-Length") or "0"
    if decision == "approve" and length != "0":
        raise Refused(400, "decision_with_body", "an approval names the run in its path and carries no body")
    if decision == "reject" and not (length.isdigit() and 0 < int(length) <= REASON_BODY):
        raise Refused(400, "decision_without_reason", 'a rejection carries its reason as JSON, {"reason": "<why>"}, '
                                                      f"in a body of at most {REASON_BODY} bytes")
    _within_rate(handler, handler.server.decisions, DECISIONS_PER_MINUTE, "decision")
    reason = None
    if decision == "reject":
        body = _json_object(handler.rfile.read(int(length)), "decision")
        if set(body) != {"reason"} or not isinstance(body["reason"], str):
            raise Refused(400, "decision_not_understood", 'the body of a rejection is {"reason": "<why>"} and nothing else')
        reason = body["reason"]                 # the core checks its text
    return handler.server.adapter.decide(run, decision, reason)


def act(handler, action: Action, ids: dict[str, str], case: str | None) -> tuple[int, dict[str, Any]]:
    """An operation of IR-035 from the page of this server: the HTTP status and the answer of the core as the envelope of
    `action`, or `202` and the job the core works on. Raises Refused."""
    _from_this_page(handler, "action")
    length = handler.headers.get("Content-Length") or "0"
    if not action.fields and length != "0":
        raise Refused(400, "action_with_body", "this operation names what it acts on in its path and carries no body")
    if action.fields and not (length.isdigit() and 0 < int(length) <= ACTION_BODY):
        raise Refused(400, "action_without_body", f"this operation carries {_shape(action)} as JSON in a body of at most "
                                                  f"{ACTION_BODY} bytes")
    _within_rate(handler, handler.server.actions, ACTIONS_PER_MINUTE, "action")
    fields = _typed(action, handler.rfile.read(int(length))) if action.fields else {}
    server = handler.server
    if server.adapter.source == "mock":
        answer = server.adapter.act(action.operation, case)
        if action.operation in jobs.LONG and (answer["error"] or {}).get("code") != "fixture_unknown":
            # the mock's job is done at once, with the fixture; a case the contract has not is refused as every mock route does
            return start_job(server.jobs, action, ids.get("run") or f"{ids['project']}/{ids['task']}", lambda: answer)
        return answered(answer)
    return perform(server.adapter, server.plans, server.jobs, action, {**ids, **fields})


def perform(adapter, plans: plans_service.PlanService | None, running: jobs.Jobs | None, action: Action,
            given: dict[str, str]) -> tuple[int, dict[str, Any]]:
    """The operation for the project it names, or the project of its run, as status and answer: refused without a session if
    it needs one; a job for a long operation."""
    located = adapter.locate("action", project=given.get("project"), run=given.get("run"))
    if isinstance(located, dict):
        return answered(located)
    if action.owner:
        refused = _without_session(located, action, given)
        if refused:
            return answered(refused)
    if action.operation == "startPlan":
        return answered(start_plan(plans, located.project, given["plan"]))
    if action.operation in jobs.LONG and running is not None:
        subject = jobs.subject_of(located.project, run=given.get("run"), task=given.get("task"))
        return start_job(running, action, subject, lambda: in_envelope(run_action(located.project, action, given)))
    answer = run_action(located.project, action, given)
    if action.operation == "resumePlan" and answer["outcome"] in resources.ANSWERED:
        started = start_plan(plans, located.project, given["plan"])     # the resumed plan runs on in the background (FR-191)
        if started["outcome"] not in resources.ANSWERED:
            return answered(started)
    return answered(in_envelope(answer))


def answered(answer: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """An answer with the HTTP status of its outcome."""
    return resources.HTTP_STATUS[answer["outcome"]], answer


def in_envelope(answer: dict[str, Any]) -> dict[str, Any]:
    """The answer of the core, unchanged, as the envelope of `action`."""
    return resources.envelope("action", answer, answer["data"] if answer["outcome"] in resources.ANSWERED else None)


def start_job(running: jobs.Jobs, action: Action, subject: str, work: Callable[[], dict[str, Any]]) -> tuple[int, dict[str, Any]]:
    """`202` and the job that works on the operation; refused with the job that runs for the same run or task already."""
    try:
        job = running.start(action.operation, subject, work)
    except jobs.Busy as busy:
        return answered(resources.failure("action", "refused", "job_running", f"the job {busy.job} works on this already; one "
                                          "operation at a time per run or task", {"action": f"ask /v0/jobs/{busy.job}"}, "live"))
    return 202, jobs.accepted(job)


def start_plan(plans: plans_service.PlanService | None, project: Path, plan: str) -> dict[str, Any]:
    """`plan run` in the background, through the service of plans of this server; its data is that of `plan-live`."""
    if plans is None:
        return resources.failure("action", "environment", "plans_not_served", "this server runs no plans",
                                 {"action": "start factory serve again"}, "live")
    try:
        data = plans.start(project, plan)
    except plans_service.PlanRefused as exc:
        return resources.failure("action", "refused", "plan_busy", str(exc), {"command": f"factory plan status {plan}"}, "live")
    return resources.envelope("action", {"outcome": "done", "next": {"command": f"factory plan status {plan}"}, "error": None}, data)


def run_action(folder: Path, action: Action, given: dict[str, str]) -> dict[str, Any]:
    """The JSON answer of the core to the operation, made in a process of its own with the words of the command line."""
    with _text_in_a_file(given) as given:
        return adapters.run_core(plans_service.core_words(folder, *action.words(given)), ACTION_TIMEOUT)


@contextmanager
def _text_in_a_file(given: dict[str, str]) -> Iterator[dict[str, str]]:
    """The text of an intent or of answers in a temporary file, its path in its place: never on the command line (ADR-0018)."""
    if "text" not in given:
        yield given
        return
    folder = Path(tempfile.mkdtemp(prefix="factory-serve-"))
    path = folder / "text.md"
    try:
        path.write_text(given["text"], encoding="utf-8", newline="")
        yield {**given, "text": str(path)}
    finally:
        try:
            shutil.rmtree(folder)
        except PermissionError:                 # Windows: a scanner may still hold the file; the system clears its temporary folder
            pass


def _without_session(located, action: Action, given: dict[str, str]) -> dict[str, Any] | None:
    """The refusal of an operation of the owner's authority while no session is open, with the command for the terminal (FR-192)."""
    session = located.get("session")
    if session["outcome"] not in resources.ANSWERED:
        return {**session, "resource": "action"}
    if session["data"]["open"]:
        return None
    typed = {**given, **{field: f'"<{field}>"' for field in action.fields}}
    words = [word for word in action.words(typed) if word != "--session"]
    command = shell.line(f"factory {' '.join(words)} --project", str(located.project))
    return resources.failure("action", "refused", "no_session",
                             "no session is open for this project: this operation needs the owner's authority, signed with the "
                             "key of a session opened when factory serve --session started, or with the human key in the "
                             "terminal; nothing was handed to the core", {"command": command}, "live")


def _from_this_page(handler, resource: str) -> None:
    token = handler.headers.get(TOKEN_HEADER) or ""
    if not handler.from_this_page() or not secrets.compare_digest(token, handler.server.token):
        raise Refused(403, f"{resource}_not_from_this_page",
                      f"{NOUN[resource][0]} is taken only from the page of this command center, with its token")


def _within_rate(handler, taken, limit: int, resource: str) -> None:
    if handler.rate_reached(taken, limit):
        raise Refused(429, f"{resource}_rate_reached", f"at most {limit} {NOUN[resource][1]} per minute are taken; wait a moment")


def _json_object(body: bytes, resource: str) -> dict[str, Any]:
    try:
        value = json.loads(body)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise Refused(400, f"{resource}_not_understood", "the body is not a JSON object")
    return value


def _typed(action: Action, body: bytes) -> dict[str, str]:
    """The typed fields of the body, which holds them and nothing else, each a text within its bound. Raises Refused."""
    value = _json_object(body, "action")
    if set(value) != set(action.fields) or not all(isinstance(text, str) for text in value.values()):
        raise Refused(400, "action_not_understood", f"the body of this operation is {_shape(action)} and nothing else")
    for field, text in value.items():
        if len(text) > LONGEST[field]:
            raise Refused(400, "action_text_too_long", f"the {field} may have at most {LONGEST[field]} characters")
    return value


def _shape(action: Action) -> str:
    return "{" + ", ".join(f'"{field}": "<{field}>"' for field in action.fields) + "}"
