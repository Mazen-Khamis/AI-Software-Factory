"""Tests of what Ctrl+C at `factory serve` does with the work that runs (issue #175, V5; FR-191).

`serve` runs in the thread of the test, as in the terminal, and gets real signals. The process of the core is a real one
that the test holds at a file. Nothing calls GitHub or a model.
"""

import signal
import subprocess
import sys
import threading
import time

import pytest

from factory.center import adapters, plans_service, server as server_module, stopping
from factory.center.adapters import MockAdapter

APPROVE = ["approve", "plan", "PLN-20261213T100000Z-000000", "--from", "draft/TASK-0003", "--session"]
NAME = "factory approve plan PLN-20261213T100000Z-000000"
# stands in for `factory.cli`: says it started, waits for the file `go`, then answers with the exit code it was given
CORE = """import json, pathlib, sys, time
folder, code = pathlib.Path(sys.argv[1]), int(sys.argv[2])
(folder / "started").touch()
while not (folder / "go").exists(): time.sleep(0.02)
print(json.dumps({"outcome": "done" if code == 0 else "refused", "data": {}, "next": None, "error": {"text": "the gate said no"}}))
sys.exit(code)"""


def until(condition, seconds=30):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "waited in vain"
        time.sleep(0.02)


class Plans:
    """Stands in for the service of plans; its stop closes the sessions and pauses the plans."""

    def __init__(self, order):
        self.order = order

    def sessions(self):
        return []

    def all_running(self):
        return []

    def stop(self):
        self.order.append("the sessions end")
        return []


@pytest.fixture
def stand(tmp_path, monkeypatch):
    """`stand(words, code, act)`: a click with these words runs while the server serves; then `act` presses the keys."""
    real, said = subprocess.Popen, []

    def core(words, **options):
        return real([sys.executable, "-c", CORE, str(tmp_path), str(stand.code)], **options) if "factory.cli" in words else real(words, **options)

    def stand(words, code, act):
        stand.code, answers = code, []
        monkeypatch.setattr(stopping.subprocess, "Popen", core)
        click = threading.Thread(target=lambda: answers.append(adapters.run_core(plans_service.core_words(tmp_path, *words))), daemon=True)

        def pressing():
            until(lambda: any(line.startswith("command center:") for line in said))
            click.start()
            until((tmp_path / "started").exists)
            act(said, tmp_path / "go")

        threading.Thread(target=pressing, daemon=True).start()
        before = signal.getsignal(signal.SIGINT)
        server_module.serve(MockAdapter(), server_module.bind(0), said.append, plans=Plans(said))
        assert signal.getsignal(signal.SIGINT) is before
        click.join(10)
        return said[2:], answers[0]

    return stand


def press():
    signal.raise_signal(signal.SIGINT) if threading.current_thread() is threading.main_thread() else signal.pthread_kill(
        threading.main_thread().ident, signal.SIGINT)


@pytest.mark.req("FR-191", "SR-056")
@pytest.mark.parametrize("code, end", [(0, "finished"), (1, "ended: the gate said no")])
def test_issue_175_ctrl_c_names_a_running_approval_and_lets_it_end_before_its_session_ends(stand, code, end):
    """Issue #175 (V5): before, Ctrl+C said nothing and the approval was lost."""
    def act(said, go):
        press()
        until(lambda: any(NAME in line for line in said))
        time.sleep(0.3)
        assert "the sessions end" not in said                        # it waits
        go.touch()

    said, answer = stand(APPROVE, code, act)
    assert said[0].startswith(f"the server stops, but {NAME} still runs") and "Ctrl+C again" in said[0]
    assert said[1:] == [f"{NAME}: {end}", "the sessions end"] and answer["error"]["text"] == "the gate said no"


@pytest.mark.req("FR-191", "SR-056")
def test_issue_175_a_second_ctrl_c_ends_it_at_once_says_what_is_left_and_still_ends_the_sessions(stand):
    """Issue #175 (V5)."""
    def act(said, go):
        press()
        until(lambda: any(NAME in line for line in said))
        press()

    before = time.monotonic()
    said, _ = stand(APPROVE, 0, act)
    assert time.monotonic() - before < 30
    assert said[1].startswith(f"{NAME}: ended unfinished") and "factory inbox" in said[1] and said[2:] == ["the sessions end"]


@pytest.mark.req("FR-191")
def test_issue_175_what_only_follows_a_job_on_github_is_named_and_not_waited_for(stand):
    """Issue #175 (V5): a drafting job may take twenty minutes; its result is taken at the next start (issue #172)."""
    said, _ = stand(["intent", "TASK-0003", "--file", "text.md"], 0, lambda said, go: press())
    assert said == ["factory intent TASK-0003 ends now; a job it started on GitHub runs on, and factory serve --session goes on with it at the "
                    "next start", "the sessions end"]


@pytest.mark.req("FR-191")
def test_issue_175_the_wait_is_bounded(monkeypatch):
    """Issue #175 (V5): an approval that waits for checks that never end does not keep the server for ever."""
    class Process:
        returncode = None

        def terminate(self):
            self.returncode = 1
            click.over = True

    click, now, said = stopping.Click(NAME, Process()), [0.0], []
    stopping.finish([click], lambda: False, said.append, sleep=lambda seconds: now.__setitem__(0, now[0] + seconds), clock=lambda: now[0])
    assert stopping.FINISH_WAIT <= now[0] < stopping.FINISH_WAIT + 1 and said[0].startswith(f"{NAME}: ended unfinished")


@pytest.mark.req("FR-191")
def test_issue_175_ctrl_c_in_the_terminal_does_not_reach_the_process_of_a_click(monkeypatch):
    """Issue #175 (V5): on Windows it reached every process of the console and ended the approval first; Ctrl+Break also
    reaches another process group, so the process gets a console of its own."""
    options = {}

    class Process:
        returncode = 0

        def __init__(self, words, **given):
            options.update(given)

        def communicate(self, timeout=None):
            return "{}", None

    monkeypatch.setattr(stopping.subprocess, "Popen", Process)
    clicks = stopping.Clicks()
    clicks.run([sys.executable, "-m", "factory.cli", *APPROVE], timeout=1)
    if sys.platform == "win32":
        assert options["creationflags"] & subprocess.CREATE_NO_WINDOW
    else:
        assert options["start_new_session"]
    clicks.close()
    with pytest.raises(stopping.Closed):                             # a click that comes too late starts nothing
        clicks.run([sys.executable, "-m", "factory.cli", *APPROVE], timeout=1)
