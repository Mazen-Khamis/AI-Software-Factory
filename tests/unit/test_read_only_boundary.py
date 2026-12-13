"""The read-only boundary of the command center, on what can be observed (IR-025, FR-164, FR-167).

The server of `factory serve` and the frontend only read. These tests do not look at how the core is built: they ask
every route of a server that serves a real project, and fail if anything on the way signs, writes a record, merges,
approves or calls GitHub. The refusal and the scrubbing of the public export are tested in test_export.py (FR-166).
"""

import http.client
import os
import re
import subprocess
import threading
from pathlib import Path

import pytest

from factory import merge, merge_rule, project_publish, project_setup, runs, task_branch, verification
from factory.center.adapters import LiveAdapter, MockAdapter
from factory.center.server import HOST, ROUTES, STATIC, make_server
from factory.cli import commands
from factory.records_branch import RecordsBranch
from helpers.cli_project import CliProject

# Every method a client could send besides GET: the writing ones, the ones a browser sends by itself, and one that does not exist.
OTHER_METHODS = ("POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT", "PROPFIND", "WRITE")
# What signs, writes a record, merges or approves in the core. A route that reaches one of them fails the test.
WRITING = [
    (RecordsBranch, ("write_record", "push_records")),
    (merge.Merge, ("approve_change", "reject_change", "merge", "merge_owner_change")),
    (runs.RunController, ("start_task", "advance")),
    (verification.Verification, ("open_pull_request", "record_evidence", "advance")),
    (task_branch, ("write_task_branch",)),
    (project_setup, ("create_records_branch", "write_project_files", "write_rule_missing")),
    (project_publish, ("commit_signed", "push", "fetch", "open_pull_request", "configure_signing")),
    (commands, ("github_of",)),
]
# Every call of GitHub goes through one of these two classes, taken here before a test helper replaces their names.
GITHUB = (verification.GhCli, merge_rule.GhCommand)
# Subcommands of Git that change a repository or talk to a remote. A reading command needs none of them.
GIT_WRITES = {"add", "am", "apply", "branch", "checkout", "cherry-pick", "commit", "commit-tree", "fetch", "merge", "mv", "pull",
              "push", "rebase", "reset", "restore", "revert", "rm", "stash", "switch", "tag", "update-ref", "write-tree"}


def requests_to(adapter, asked):
    """Start a server on the adapter, send each (method, path) and return the status of each answer."""
    server = make_server(adapter, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        statuses = []
        for method, path in asked:
            connection = http.client.HTTPConnection(HOST, server.server_address[1], timeout=30)
            connection.request(method, path)
            response = connection.getresponse()
            statuses.append(response.status)
            if path != "/v0/events":                       # the stream never ends; its status and headers are enough
                response.read()
            connection.close()
        return statuses
    finally:
        server.stopping.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


def forbid_writing(monkeypatch):
    """Replace everything that signs, writes, merges, approves or calls GitHub. Returns the list of what was reached."""
    reached = []

    def forbidden(name):
        def stop(*arguments, **options):
            reached.append(name)
            raise AssertionError(f"a route of the command center reached {name}")
        return stop

    for owner, names in WRITING:
        for name in names:
            monkeypatch.setattr(owner, name, forbidden(f"{owner.__name__}.{name}"))
    for github in GITHUB:
        for name, member in list(vars(github).items()):
            if callable(member) and not name.startswith("__"):
                monkeypatch.setattr(github, name, forbidden(f"{github.__name__}.{name}"))

    run, popen = subprocess.run, subprocess.Popen

    def program(arguments):
        words = [str(word) for word in ([arguments] if isinstance(arguments, (str, os.PathLike)) else arguments)]
        tool = Path(words[0]).name.lower().removesuffix(".exe")
        subcommand = next((word for word in words[1:] if not word.startswith("-") and word not in after_an_option(words)), "")
        if tool in ("gh", "ssh-keygen", "ssh", "ssh-add") or (tool == "git" and subcommand in GIT_WRITES):
            reached.append(" ".join(words[:4]))
            raise AssertionError(f"a route of the command center started: {' '.join(words[:6])}")

    def guarded(original):
        def start(arguments, *more, **options):
            program(arguments)
            return original(arguments, *more, **options)
        return start

    monkeypatch.setattr(subprocess, "run", guarded(run))
    monkeypatch.setattr(subprocess, "Popen", guarded(popen))
    return reached


def after_an_option(words):
    """The values of the options of Git that stand before its subcommand: `git -C FOLDER -c NAME=VALUE subcommand`."""
    return {words[index + 1] for index, word in enumerate(words[:-1]) if word in ("-C", "-c")}


def state_of(project):
    """Everything a write would change: every reference of the repository and what Git sees in the working tree."""
    return project.git("for-each-ref"), project.git("status", "--porcelain")


@pytest.mark.req("IR-025")
def test_the_server_answers_get_only_and_refuses_every_other_method_on_every_path():
    paths = ["/v0/overview", "/v0/inbox", "/v0/projects/trusscalc", "/v0/projects/trusscalc/chains/REQ-0001",
             "/v0/projects/trusscalc/graph", "/v0/projects/trusscalc/workflow", "/v0/projects/trusscalc/plans", "/v0/session",
             "/v0/events", "/", "/app.js", "/v0/unknown"]
    assert len([path for path in paths if any(pattern.fullmatch(path) for pattern, _ in ROUTES)]) == len(ROUTES)     # every route
    asked = [(method, path) for path in paths for method in OTHER_METHODS]
    for (method, path), status in zip(asked, requests_to(MockAdapter(), asked)):
        assert status in (405, 501), f"{method} {path} was answered with {status}"
    assert requests_to(MockAdapter(), [("GET", path) for path in paths[:-1]]) == [200] * (len(paths) - 1)


@pytest.mark.req("IR-025", "FR-164")
def test_no_route_signs_writes_a_record_merges_approves_or_calls_github_for_a_real_project(tmp_path, monkeypatch, capsys):
    made = CliProject(tmp_path, monkeypatch, capsys)
    made.to_evidence()                                     # a change waits for its approval: the most there is to act on
    before = state_of(made.project)
    for name in ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY"):
        monkeypatch.delenv(name)
    reached = forbid_writing(monkeypatch)
    adapter = LiveAdapter(made.project.repo)
    name = adapter.get("overview")["data"]["projects"][0]["project"]["id"]
    paths = ["/v0/overview", "/v0/inbox", f"/v0/projects/{name}", f"/v0/projects/{name}/chains/REQ-0001",
             f"/v0/projects/{name}/graph", f"/v0/projects/{name}/workflow", f"/v0/projects/{name}/plans", "/v0/session",
             "/v0/events", "/", "/app.js"]
    assert len([path for path in paths if any(pattern.fullmatch(path) for pattern, _ in ROUTES)]) == len(ROUTES)     # every route
    statuses = dict(zip(paths, requests_to(LiveAdapter(made.project.repo), [("GET", path) for path in paths])))
    assert reached == [], reached
    graph = statuses.pop(f"/v0/projects/{name}/graph")     # this project has no file of the graph: answered, with nothing to show
    assert graph in (200, 409) and set(statuses.values()) == {200}, statuses
    assert state_of(made.project) == before


@pytest.mark.support
def test_the_guard_of_the_test_above_stops_a_write_a_call_of_github_and_a_signature(monkeypatch):
    forbid_writing(monkeypatch)
    for call in (lambda: subprocess.run(["git", "-C", ".", "-c", "user.name=x", "commit", "-m", "x"]),
                 lambda: subprocess.run(["gh", "api", "user"]), lambda: subprocess.Popen(["ssh-keygen", "-Y", "sign"]),
                 lambda: RecordsBranch.write_record(None, "record", "path", "key"), lambda: commands.github_of("owner/name"),
                 lambda: verification.GhCli.merge_pull_request(None, 1, "head")):
        with pytest.raises(AssertionError, match="a route of the command center"):
            call()
    assert subprocess.run(["git", "-C", ".", "--version"], capture_output=True).returncode == 0       # reading stays possible


@pytest.mark.req("FR-164")
def test_the_frontend_asks_the_server_in_one_module_only_and_only_with_get_but_for_the_question_of_the_tab_ask():
    scripts = {path.relative_to(STATIC).as_posix(): path.read_text(encoding="utf-8") for path in STATIC.rglob("*.js")}
    asking = sorted(name for name, text in scripts.items() if re.search(r"\b(fetch|EventSource|XMLHttpRequest)\s*\(", text))
    assert asking == ["approve.js", "ask.js", "data.js"], f"only data.js, ask.js and approve.js may ask the server, but these do: {asking}"
    fetches = re.findall(r"\bfetch\(([^)]*)\)", scripts["data.js"])
    assert fetches and all("method" not in call and "body" not in call for call in fetches), fetches
    question = scripts.pop("ask.js")                                     # IR-027, proposed: the one request with a body
    assert re.findall(r"\bfetch\(\s*([^,)]*)", question) == ['"/v0/ask"'] and question.count('"POST"') == 1
    click = scripts.pop("approve.js")                   # FR-174, proposed: the run in the path, the token; a rejection carries its reason only
    assert re.findall(r"\bfetch\(\s*([^,)]*)", click) == ["`/v0/changes/${run}/${decision}`"] and click.count('"POST"') == 1
    assert click.count("body:") == 1 and "body: JSON.stringify({ reason })" in click and "X-Factory-Token" in click
    for name, text in scripts.items():
        for sender in ("sendBeacon", "WebSocket", "XMLHttpRequest", ".submit(", "serviceWorker", "method:", "\"POST\"", "'POST'"):
            assert sender not in text, f"{name} holds {sender}"
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "<form" not in page and "<iframe" not in page and "http-equiv" not in page
