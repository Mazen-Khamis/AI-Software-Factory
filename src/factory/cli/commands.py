"""What each subcommand of `factory` does (command-line.md, section 4).

Two layers. The functions of the first half take a project folder, a key
path and what else they need, call the core, and return what the core
returned; the scripts of `tools/owner` call the same functions. The
functions of the second half, one per subcommand, add what the command line
adds: the answer to a repeated command (principle 2), what is shown before a
signature, and the next step (section 5).

No function checks less than the core. The core is asked every time; what a
command adds, it adds before the core is asked, and it never writes a record
the core would not write.
"""

from __future__ import annotations

import calendar
import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

import factory.adapters
import factory.records_branch
import factory.verification
from factory import code_graph, draft as draft_module, local_cache, plan as plan_module, project_init, project_setup, session as session_module, status as status_module, use as use_module
from factory import general_manager, grades
from factory import role_output, role_runs
from factory import roles as roles_module
from factory.cli import activity, guard, init_run, key_agent, plan_run as plan_run_module, portfolio as portfolio_module, registry, views, workflow as workflow_module
from factory.cli.config import ASSISTANT_PROJECTS, OPTION, VARIABLE, Config, project_here, read_file, repository_name
from factory.cli.errors import Environment, PlatformProblem, Refused, Usage, action, command
from factory.cli.output import Output
from factory.merge import REASON_LENGTH, ChangeRefused, Merge
from factory.records import RecordError, new_record_id
from factory.records_branch import ROLE_HUMAN, role_of
from factory.runs import RunController, StartedRun
from factory.runs import Refused as StartRefused
from factory.status import Permitted, Waiting, current_states, read_task, start_permission
from factory.verification import GH_MINIMUM, Verification, awaiting_verification

TEST_ADAPTER = "test"
CREDENTIAL_VARIABLE = "FACTORY_CREDENTIAL_ID"
REMOTE = "origin"
DECISIONS = ("retry", "abandon")                     # the decisions the record formats allow
# what `RunController.advance` says while a run has not ended
STILL_OPEN = ("nothing: the run is pending", "nothing: the run is running", "start requested again",
              "termination requested", "not started")
RUNNING = ("nothing: the run is running", "termination requested")
STATUS_ROWS = 10                                     # how many runs `status` shows unless --all is given

# The code an answer of `overview` was derived with: a changed checkout of the factory derives again.
_CODE = local_cache.digest(*(Path(module.__file__).read_bytes() for module in (views, activity, workflow_module, use_module, status_module, factory.records_branch)))

_FULL = {"RUN": re.compile(r"RUN-\d{8}T\d{6}Z-[0-9a-f]{6}"), "BLK": re.compile(r"BLK-\d{8}T\d{6}Z-[0-9a-f]{6}"),
         "PRP": re.compile(r"PRP-\d{8}T\d{6}Z-[0-9a-f]{6}")}
_SHORT = re.compile(r"[0-9a-f]{6}")
_NAMES = {"RUN": "run", "BLK": "blocker", "PRP": "proposal"}


# ------------------------------------------------- seams the tests replace

def sleep(seconds: float) -> None:
    """The pause between two looks at a run."""
    time.sleep(seconds)


def new_clock():
    """The clock of the core and of the adapter."""
    return factory.adapters.Clock()


def confirm(out: Output, question: str) -> bool:
    """Ask the person at the terminal one yes-or-no question. Only `yes` or `y` is a yes."""
    out.note(question)
    return input().strip().lower() in ("y", "yes")


def stdin_is_terminal() -> bool:
    """Whether a person sits at standard input. A subcommand with the human key signs nothing otherwise."""
    import sys
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError):
        return False


def package_scanner():
    """The secret scanner of the package check; None is the one of the core (Gitleaks)."""
    return None


def tool_version(executable: str, *arguments: str) -> str | None:
    """The first line a tool prints about its version, or None if it cannot be run."""
    try:
        done = subprocess.run([executable, *arguments], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (done.stdout or done.stderr).strip().splitlines()
    return lines[0].strip() if done.returncode == 0 and lines else None


# The key of the assistant of the command center (SR-046, proposed), and the variable with which the coding agent on
# this machine bills the API when it is set (draft ADR-0012). `factory doctor` says whether each is set, nothing else.
ASSISTANT_KEY_VARIABLE, API_BILLING_KEY_VARIABLE = "FACTORY_ASSISTANT_API_KEY", "ANTHROPIC_API_KEY"
# A check of `doctor` whose detail starts so is a warning: it does not fail the command (decided on 5 Dec 2026).
WARNING = "warning: "


def key_variable_checks() -> list[tuple[str, bool, str]]:
    """Whether the two key variables are set, as (name of the check, ok, detail); no value reaches the detail."""
    assistant = bool(os.environ.get(ASSISTANT_KEY_VARIABLE))
    claude_code = bool(os.environ.get(API_BILLING_KEY_VARIABLE))
    return [(f"{ASSISTANT_KEY_VARIABLE} (value not read)", True,
             "set: the assistant of the command center is on" if assistant else "not set: the assistant is off"),
            (f"{API_BILLING_KEY_VARIABLE} not set", True,
             f"{WARNING}set: the coding agent on this machine bills the API with it instead of the subscription; "
             "remove it, the factory never needs it" if claude_code else "not set")]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# =================================================================== layer 1
# What the scripts of tools/owner and the subcommands share.

def records_of(repo_dir, remember_checks: bool = False):
    """The records branch of a project. A reading command keeps the checks that passed in the local cache."""
    if not remember_checks:
        return factory.records_branch.RecordsBranch(repo_dir)
    return factory.records_branch.RecordsBranch(repo_dir, remember_checks=True)


def github_of(name: str, executable: str | None = None):
    """GitHub for a repository, through `gh` with the login the owner gave it."""
    return factory.verification.GhCli(name, executable) if executable else factory.verification.GhCli(name)


def unpushed(repo_dir, branch: str = "factory-records", remote: str = REMOTE) -> bool:
    """Whether the local records branch holds a commit that `origin` does not have, as far as this clone knows.

    Compared with the remote-tracking branch, which every push and fetch of
    the records branch moves; nothing is asked of the remote. Without a
    remote-tracking branch there is nothing to compare with, and the answer is no.
    """
    counted = subprocess.run(["git", "-C", str(repo_dir), "rev-list", "--count",
                              f"refs/remotes/{remote}/{branch}..refs/heads/{branch}"],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return counted.returncode == 0 and counted.stdout.strip() not in ("", "0")


def push_if_ahead(records, repo_dir) -> bool:
    """Push the records branch only if it has something to push. Returns whether it pushed.

    A command that wrote nothing does not touch the remote; a record that an
    earlier call wrote and could not push goes out with the repeat.
    """
    if not unpushed(repo_dir):
        return False
    records.push_records(REMOTE)
    return True


def _write(records, data: dict[str, Any], path: str, key) -> str:
    with tempfile.TemporaryDirectory(prefix="factory-cli-") as tmp:
        file = Path(tmp) / "record.yaml"
        file.write_bytes(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))
        return records.write_record(file, path, key)


def _human(records, key) -> str:
    """The principal of a human key. A record only a human signs is never written with another key (SR-006).

    Raises WriteRefused, as the records branch does for a record signed with the wrong key.
    """
    principal = records.principal_of(key)
    if role_of(principal) != ROLE_HUMAN:
        raise factory.records_branch.WriteRefused(
            f"an approval, a rejection or a decision is signed with a human key, not with the key of {principal}")
    return principal


def states_to_approve(repo_dir, task: str):
    """(records branch, its records, head of the default branch, current states, approval that covers them or None).

    The approval that is returned is one after which a start is still
    possible as far as approvals go: it covers exactly the current states,
    no decision `abandon` on the task is newer than it, and fewer work orders
    start from it than the limit `runs` of the task allows. Otherwise a new
    approval is the transition the owner authorises (principle 2), and None is returned.
    """
    head = views.default_head(repo_dir)
    records = records_of(repo_dir)
    found = records.read_records()
    states = current_states(repo_dir, head, task)
    permission = start_permission(found, repo_dir, head, task)
    existing = None
    if isinstance(permission, Permitted):
        existing = permission.approval_id
        position = {r.id: index for index, r in enumerate(found)}
        blockers = {r.id: r for r in found if r.kind == "blocker"}
        for decision in (r for r in found if r.kind == "decision" and r.data["decision"] == "abandon"):
            blocker = blockers.get(decision.data["blocker"])
            if blocker is not None and blocker.data["affects"]["task"] == task and position[existing] < position[decision.id]:
                existing = None
                break
        if existing and RunController.runs_from(found, task, existing) >= read_task(repo_dir, head, task)["limits"]["runs"]:
            existing = None
    return records, found, head, states, existing


def approve_states(repo_dir, key, task: str, note: str | None = None, show: Callable[[str], None] = print,
                   again: bool = False) -> dict[str, Any]:
    """Approve the current states of a task with the human key, and push the records branch (FR-030).

    Shows the four states before the record is written. Writes nothing if an
    approval of exactly these states exists after which a start is still
    possible, unless `again` asks for a new one in every case.
    """
    records, found, head, states, existing = states_to_approve(repo_dir, task)
    covers = [{"kind": kind, "ref": states.refs()[kind], "state": state} for kind, state in states.as_dict().items()]
    if existing and not again:
        return {"task": task, "approval": existing, "written": False, "commit": None, "covers": covers,
                "pushed": push_if_ahead(records, repo_dir)}
    principal = _human(records, key)
    show(f"signs: approval of the states of {task} at the commit {head} of the default branch, as {principal}")
    for cover in covers:
        show(f"approves: {cover['kind']} {cover['ref']} {cover['state']}")
    now = _now()
    approval = {"schema": "factory/approval/1", "id": new_record_id("APR", [r.id for r in found], now),
                "created": _time(now), "by": principal, "covers": covers}
    if note:
        approval["note"] = note
    commit = _write(records, approval, f"approvals/states/{approval['id']}.yaml", key)
    records.push_records(REMOTE)
    return {"task": task, "approval": approval["id"], "written": True, "commit": commit, "covers": covers, "pushed": True}


def approve_plan_states(repo_dir, key, plan_id: str, note: str | None = None, show: Callable[[str], None] = print) -> dict[str, Any]:
    """Approve a plan with the human key: one approval of states with the field `plan`, covering the frame, the plan and
    every task of the plan with its requirement and tests (FR-181, proposed); the records branch is pushed.

    Shows the summary of the plan (its goal, every task with its purpose and allowed paths, the budget) and every state
    before the record is written. Writes nothing if an approval of exactly these states exists. Raises ArtifactError if
    the plan or one of its tasks is missing or does not conform.
    """
    head = views.default_head(repo_dir)
    records = records_of(repo_dir)
    found = records.read_records()
    plan = plan_module.read_plan(repo_dir, head, plan_id)
    differs = roles_module.team_problems(plan, {task: read_task(repo_dir, head, task) for task in plan_module.task_ids(plan)})
    if differs:                                        # the factory picks the team, never a person or the drafting agent (FR-185)
        raise Refused("team_differs", f"the team of the plan {plan_id} is not what the rules give: " + "; ".join(differs),
                      action("the core writes the team when it commits a drafted plan; redraft the plan, or correct "
                             "the plan file by an owner change so that it holds the team the rules give"))
    covers = plan_module.plan_covers(repo_dir, head, plan)
    existing = next((a.id for a in reversed(plan_module.plan_approvals(found, plan_id)) if a.data["covers"] == covers), None)
    result = {"plan": plan_id, "tasks": plan_module.task_ids(plan), "covers": covers}
    if existing:
        return {**result, "approval": existing, "written": False, "commit": None, "pushed": push_if_ahead(records, repo_dir)}
    principal = _human(records, key)
    show(f"signs: approval of the plan {plan_id} at the commit {head} of the default branch, as {principal}")
    for line in plan_module.summary_lines(repo_dir, head, plan):
        show(line)
    for cover in covers:
        show(f"approves: {cover['kind']} {cover['ref']} {cover['state']}")
    now = _now()
    approval = {"schema": "factory/approval/1", "id": new_record_id("APR", [r.id for r in found], now),
                "created": _time(now), "by": principal, "plan": plan_id, "covers": covers}
    if note:
        approval["note"] = note
    commit = _write(records, approval, f"approvals/states/{approval['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "approval": approval["id"], "written": True, "commit": commit, "pushed": True}


def decide_blocker(repo_dir, key, blocker_id: str, decision: str, reason: str,
                   show: Callable[[str], None] = print) -> dict[str, Any]:
    """Decide on a blocker with the human key, and push the records branch (FR-066).

    Shows the blocker before the record is written. Writes nothing if the
    blocker has this decision already; refuses if it has another one.
    """
    if decision not in DECISIONS:
        raise Usage("decision_unknown", f"the decision must be {' or '.join(DECISIONS)}")
    if not isinstance(reason, str) or not reason.strip():
        raise Usage("reason_missing", "a decision needs a reason")
    records = records_of(repo_dir)
    found = records.read_records()
    blockers = [r for r in found if r.kind == "blocker" and r.id == blocker_id]
    if not blockers:
        raise Usage("identifier_unknown", f"no blocker {blocker_id} on the records branch")
    blocker = blockers[0].data
    result = {"blocker": blocker_id, "decision": decision, "task": blocker["affects"]["task"], "run": blocker["affects"]["run"]}
    decided = [r for r in found if r.kind == "decision" and r.data["blocker"] == blocker_id]
    if decided:
        if decided[0].data["decision"] != decision:
            raise Refused("decided_otherwise", f"the blocker {blocker_id} has a decision already: "
                                               f"{decided[0].data['decision']} ({decided[0].id}); a decision is not changed")
        return {**result, "record": decided[0].id, "written": False, "commit": None, "pushed": push_if_ahead(records, repo_dir)}
    principal = _human(records, key)
    show(f"signs: the decision {decision} on the blocker {blocker_id}, as {principal}")
    show(f"blocker: {blocker['reason']['code']} - {blocker['reason']['text']}")
    show(f"affects: {blocker['affects']}")
    show(f"reason: {reason.strip()}")
    now = _now()
    record = {"schema": "factory/decision/1", "id": new_record_id("DEC", [r.id for r in found], now), "created": _time(now),
              "by": principal, "blocker": blocker_id, "decision": decision, "reason": reason.strip()}
    commit = _write(records, record, f"decisions/{record['id']}.yaml", key)
    records.push_records(REMOTE)
    return {**result, "record": record["id"], "written": True, "commit": commit, "pushed": True}


def approve_change(repo_dir, github, key, run: str, note: str | None = None, *, session=None, default_head=None, clock=None, graded=None):
    """Approve the change of a run with the human key, or with the session key of an open session (FR-033). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).approve_change(run, key, note=note, session=session,
                                                                               default_head=default_head, graded=graded)


def reject_change(repo_dir, github, key, run: str, reason: str, *, session=None, default_head=None, clock=None):
    """Reject the change of a run with the human key, or with the session key of an open session (FR-034). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).reject_change(run, key, reason, session=session,
                                                                              default_head=default_head)


def merge_change(repo_dir, github, key, run: str):
    """Merge the approved change of a run, by the core (FR-032). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github).merge(run, key)


def merge_owner_change(repo_dir, github, branch: str):
    """Merge a change of the owner (ADR-0009). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github).merge_owner_change(branch)


def step_lines(step) -> list[str]:
    """What one step of the core did, as lines for the owner: the action, the records written, the pull request.

    A line is left out when there is nothing to say on it; the reasons of a refusal follow, one line each.
    """
    lines = [step.action]
    written = tuple(getattr(step, "written", ()) or ())
    if written:
        lines.append(f"records written: {', '.join(written)}")
    if getattr(step, "branch", None):
        lines.append(f"task branch: {step.branch}")
    if getattr(step, "pull_request", None) is not None:
        lines.append(f"pull request: {step.pull_request}")
    lines += [f"  - {reason}" for reason in getattr(step, "reasons", ())]
    return lines


def controller_of(repo_dir, records, github, name: str, key, adapter_name: str, *, clock=None, gh: str | None = None,
                  check_project: bool = False, base: str | None = None, scan=None) -> RunController:
    """The controller of the runs of a project, with the adapter the frame or the work order names.

    The test adapter calls no model and needs nothing of GitHub. Every other
    adapter runs its agent on the platform: the work order then names the
    access identifier, read from the repository variable, and the records
    branch is pushed before the dispatch, because the job reads its work
    order there. With `check_project` the checks of github-and-ci.md, section
    8.3, are asked before a start.
    """
    options: dict[str, Any] = {"clock": clock} if clock is not None else {}
    more: dict[str, Any] = {}
    if adapter_name == TEST_ADAPTER:
        adapter = factory.adapters.get_adapter(TEST_ADAPTER, default_scenario="success", run_minutes=0, **options)
    else:
        if gh:
            options["executable"] = gh
        adapter = factory.adapters.get_adapter(adapter_name, repo=name, working_directory=repo_dir, **options)
        more = {"credential": lambda: github.variable(CREDENTIAL_VARIABLE),
                "publish_records": lambda: records.push_records(REMOTE, signing_key=key)}
    if check_project:
        more["project_check"] = lambda: project_setup.check_project(repo_dir, github, base, clock)
    if scan is not None:
        more["scan"] = scan
    return RunController(repo_dir, records, adapter, key, clock, **more)


def follow_agent(controller: RunController, run: str, wait: float = 30, on_step: Callable[[Any], None] = print,
                 pause: Callable[[float], None] | None = None, keep_waiting: bool = True):
    """Look at a run until it has ended: package, task branch, run record, or a blocker. Returns the last step.

    Never dispatches a second time: the core asks the adapter for the run by
    its identifier, and the adapter finds a dispatched run by its name
    (adapter contract, 4.4). With `keep_waiting` false it looks once.
    """
    while True:
        step = controller.advance(run)
        on_step(step)
        if not step.action.startswith(STILL_OPEN) or not keep_waiting:
            return step
        (pause or sleep)(wait)


def follow_verification(verification: Verification, run: str, wait: float = 30, on_step: Callable[[Any], None] = print,
                        pause: Callable[[float], None] | None = None, keep_waiting: bool = True):
    """Look at the verification of a completed run until it is recorded: evidence, or a blocker. Returns the last step.

    Never starts a second verification run: the core opens the pull request
    only if none is open, and finds the run of `verify-trusted` by its name
    (github-and-ci.md, 4.3).
    """
    while True:
        step = verification.advance(run)
        on_step(step)
        if not step.action.startswith("waiting") or not keep_waiting:
            return step
        (pause or sleep)(wait)


def collect(repo_dir, github):
    """Read the records branch and, with GET requests only, the pull requests and check runs on GitHub."""
    records = records_of(repo_dir).read_records()
    pulls = {}
    for pull in sorted(github.pull_requests(), key=lambda p: p["number"]):
        pulls[pull["head"]["ref"]] = pull                      # the latest pull request of a branch
    heads = {r.data["implementation_commit"] for r in records if r.kind == "run"} - {"none"}
    checks = {head: github.check_runs(head) for head in sorted(heads)}
    return records, pulls, checks


def shipped_lines(results) -> list[str]:
    """One line per check of ADR-0008, point 5, step 5, and one last line that says whether all hold."""
    lines = [f"{'ok      ' if holds else 'FAILED  '} {check}{': ' + detail if detail else ''}" for check, holds, detail in results]
    failed = sum(1 for _, holds, _ in results if not holds)
    lines.append("all checks hold: keep this output with the verification record" if not failed else
                 f"{failed} of {len(results)} checks failed: the factory refuses work on this project until they hold")
    return lines


def shipped_checks(repo_dir, github, before: str, factory_repo, factory_commit: str):
    """The check after the owner replaced shipped files by hand (ADR-0008, point 5). Reads only."""
    return project_setup.replacement_checks(repo_dir, github, before, factory_repo, factory_commit)


def use_rows(repo_dir):
    """The use per access identifier and model, from the run records of the local records branch (CR-009)."""
    return use_module.use_by_access(records_of(repo_dir).read_records())


# =================================================================== layer 2
# One function per subcommand.

@dataclass
class Result:
    """What a subcommand answers: the JSON form of section 5 without its fixed fields."""
    outcome: str = "done"
    data: dict[str, Any] = field(default_factory=dict)
    next: dict[str, str] | None = None
    error: dict[str, str] | None = None


class Session:
    """One call of `factory`: the project, the configuration, the output, and what is made from them once."""

    def __init__(self, config: Config, out: Output, reading: bool = False) -> None:
        self.config, self.out = config, out
        self.reading = reading                 # a reading subcommand: it writes no record and uses no key
        self.project = config.project
        self.clock = new_clock()
        self._records = self._found = self._head = self._github = self._name = None
        self._controllers: dict[str, RunController] = {}
        self.task: str | None = None           # the task a start was asked for, until its run is known
        self.run: str | None = None            # the run this call follows
        self.known_runs: set[str] = set()

    def command(self, text: str) -> str:
        """The text of a command of `factory` for this project, as the owner types it."""
        return f"factory {text}" + (f' --project "{self.config.project_option}"' if self.config.project_option else "")

    def git_command(self, text: str) -> str:
        return (f'git -C "{self.config.project_option}" {text}' if self.config.project_option else f"git {text}")

    @property
    def head(self) -> str:
        return views.default_head(self.project)

    @property
    def records(self):
        if self._records is None:
            views.default_head(self.project)               # a folder that is no project stops here, with exit 3
            self._records = records_of(self.project, remember_checks=self.reading)
        return self._records

    def read(self) -> list:
        """The records of the local records branch as they are now.

        The branch is read and checked in full whenever its head has moved
        since the last look of this call; the same head holds the same records.
        """
        records = self.records
        head = subprocess.run(["git", "-C", str(self.project), "rev-parse", "--verify", "--quiet",
                               f"refs/heads/{records.branch}"], stdin=subprocess.DEVNULL, capture_output=True).stdout.strip()
        if self._found is None or not head or head != self._head:
            self._found, self._head = records.read_records(), head
            if records.head_not_stored:                    # the records are valid; only the reference point is older
                self.out.note(f"Warning: {records.head_not_stored}. The records were checked and the answer is complete; "
                              "a branch that was set back is found by the head stored before.")
        return self._found

    @property
    def name(self) -> str:
        if self._name is None:
            self._name = repository_name(self.project, self.config.repo)
        return self._name

    @property
    def github(self):
        if self._github is None:
            self._github = github_of(self.name, self.config.gh)
        return self._github

    def controller(self, adapter_name: str, key, *, check_project: bool = False) -> RunController:
        if adapter_name not in self._controllers:
            test = adapter_name == TEST_ADAPTER
            self._controllers[adapter_name] = controller_of(
                self.project, self.records, None if test and not check_project else self.github,
                "" if test else self.name, key, adapter_name, clock=self.clock, gh=self.config.gh,
                check_project=check_project, base=self.head if check_project else None, scan=package_scanner())
        return self._controllers[adapter_name]

    def view(self, run: str) -> views.RunView:
        return next(view for view in views.run_views(self.read()) if view.run == run)

    def phase(self, view: views.RunView) -> str:
        return views.phase_of(view, views.merge_commit(self.project, view) is not None)

    def next_from_inbox(self) -> dict[str, str] | None:
        """What waits for the owner and is nearest to its end, as the next step; None if nothing waits."""
        return _first_step(views.inbox(self.project, self.read(), self.command))


# What the owner most likely does next, among everything that waits: what is nearest to its end comes first.
NEXT_ORDER = ("merge", "approve_change", "blocker", "open_run", "approve_states")
WAITS = {"approve_states": "states to approve", "approve_change": "change to approve", "blocker": "blocker",
         "merge": "ready to merge", "open_run": "open run"}                             # what an inbox item says it waits for
# The subcommands that only read records: they keep passed checks in the local cache (FR-148, proposed).
READING = ("inbox", "status", "chain", "overview", "workflow", "use", "roles", "serve", "export", "session status", "plan status",
           "projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss")
REGISTRY = ("projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss")   # all registered projects


def spans_registry(label: str, config: Config, args) -> bool:
    """Whether the call answers for every registered project and not for one (FR-177, FR-178, IR-030)."""
    if label == "serve":
        return not args.mock and not names_a_project(config)
    return label in REGISTRY


def names_a_project(config: Config) -> bool:
    """Whether --project, FACTORY_PROJECT or the working directory names the project, as against the configuration file."""
    return config.project_source in (OPTION, VARIABLE) or project_here() is not None


def registry_line() -> str:
    """The first line of the output of a call that spans the registry; it names no single project (VR-018, finding)."""
    return f"projects: all registered projects ({registry.registry_file()})"


def _first_step(items: list[dict[str, Any]]) -> dict[str, str] | None:
    for kind in NEXT_ORDER:
        for item in items:
            if item["kind"] == kind and item["command"]:
                return command(item["command"])
    return None


def resolve(text: str, kind: str, candidates) -> str:
    """The full identifier for what the owner typed: a full identifier, or its last six characters.

    Stops with exit 2 if it matches no record, or more than one; then it lists them.
    """
    name = _NAMES[kind]
    candidates = sorted(set(candidates))
    if _FULL[kind].fullmatch(text):
        matches = [c for c in candidates if c == text]
    elif _SHORT.fullmatch(text):
        matches = [c for c in candidates if c.endswith(f"-{text}")]
    else:
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a {name} ({kind}-…), "
                                            "and not the last six characters of one")
    if not matches:
        raise Usage("identifier_unknown", f"no {name} {text} on the records branch")
    if len(matches) > 1:
        raise Usage("identifier_ambiguous", f"{text} matches {len(matches)} {name}s: {', '.join(matches)}; give the whole identifier")
    return matches[0]


def _task(text: str) -> str:
    if not re.fullmatch(r"TASK-\d{4}", text):
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a task (TASK-0001)")
    return text


def _run_of(session: Session, text: str) -> str:
    return resolve(text, "RUN", [r.data["run"] for r in session.read() if r.kind == "workorder"])


def _with_key(session: Session, role: str) -> str:
    """The first thing every subcommand with a key does: the guard, then the terminal, then the path of the key.

    Nothing is read before the guard has passed. A subcommand with the human
    key signs nothing without a person at standard input, also with --json.
    """
    _person_present(role)
    return session.config.key(role)


def _person_present(role: str) -> None:
    guard.require()
    if role != "recording" and not stdin_is_terminal():
        raise Environment("no_terminal", f"a subcommand with the {role} key signs only with a terminal on standard input; "
                                         "nothing was signed",
                          action("run this command yourself, in a terminal"))


def _approving_key(session: Session, session_only: bool = False) -> tuple[str | None, session_module.OpenSession | None]:
    """The key an approval of a change is signed with: the session key while a session is open, else the human key.

    The guard and the terminal come first in both cases (ADR-0013, point 6,
    RC-005). The path of the human key is not asked for while
    a session is open. With `session_only` the human key is never asked for.
    """
    if session_only:
        return None, _session_only(session, command(session.command("session open")))
    _person_present("human")
    opened = _open_session(session)
    if opened is None:
        return session.config.key("human"), None
    return None, opened


def _rejecting_key(session: Session, args) -> tuple[str | None, session_module.OpenSession | None]:
    """The key a rejection is signed with: the human key, or with --session the key of an open session (RC-005, O-8).

    The reason is checked first, before any key is asked for: plain text the
    human types, not empty and at most REASON_LENGTH characters.
    """
    if not isinstance(args.reason, str) or not args.reason.strip():
        raise Usage("reason_missing", "a rejection needs its reason: --reason \"<why>\"")
    if len(args.reason.strip()) > REASON_LENGTH:
        raise Usage("reason_too_long", f"the reason of a rejection has at most {REASON_LENGTH} characters; "
                                       f"this one has {len(args.reason.strip())}")
    if args.session:
        return None, _session_only(session, command(session.command(f'reject {args.run} --reason "<why>"')))
    return _with_key(session, "human"), None


def _session_only(session: Session, without_a_session: dict[str, str]) -> session_module.OpenSession:
    """The open session that --session signs with, the way of the command center (FR-174, proposed).

    The human key is never asked for: without an open session the command is
    refused, and `without_a_session` is the next step. No terminal is needed:
    the session key asks nobody for anything.
    """
    guard.require()
    opened = _open_session(session)
    if opened is None:
        raise Refused("no_session", "no session is open; --session signs with the key of an open session only, never with "
                                    "the human key, and nothing was signed", without_a_session)
    return opened


def _open_session(session: Session) -> session_module.OpenSession | None:
    """The session whose key file lies in the state folder, or None. A key file without a grant is refused."""
    try:
        return session_module.find_open(session.project, session.read())
    except session_module.SessionRefused as exc:
        raise Refused("session_without_grant", str(exc), command(session.command("session close"))) from None


def _blocker_text(session: Session, blocker_id: str) -> tuple[str, str]:
    blocker = next(r for r in session.read() if r.kind == "blocker" and r.id == blocker_id)
    return blocker.data["reason"]["code"], blocker.data["reason"]["text"]


def _decide_command(session: Session, blocker_id: str) -> dict[str, str]:
    return command(session.command(f'decide {blocker_id} retry --note "<why>"'))


def _after_a_refused_change(session: Session, view: views.RunView, text: str) -> dict[str, str]:
    """What lifts the refusal of an approval, a rejection or a merge of the change of a run.

    Never the inbox: the next step is about this run. A run that is still
    followed or blocked is followed or decided first; a rejected change is
    final; for everything else the table of runs shows what the refusal names.
    """
    phase = session.phase(view)
    if phase in (views.AGENT, views.VERIFICATION, views.DECISION):
        return _next_of_phase(session, view, phase)
    if "was rejected" in text or phase == views.REJECTED:
        return action(f"a rejection is not taken back; a new attempt of the task starts with: {session.command('run ' + view.task)}")
    return command(session.command("status"))


def _after_a_refused_start(session: Session, task: str, reasons) -> dict[str, str]:
    """What lifts the refusal of a start, read from its first reason that names something to do."""
    for reason in reasons:
        blocker = re.search(r"open blocker (BLK-\d{8}T\d{6}Z-[0-9a-f]{6})", reason)
        if blocker:
            return _decide_command(session, blocker.group(1))
        run = re.search(r"\b(RUN-\d{8}T\d{6}Z-[0-9a-f]{6})\b", reason)
        if run:
            return command(session.command(f"resume {run.group(1)}"))
        if "was abandoned" in reason:
            return command(session.command(f"approve task {task}"))
        if "bring them together" in reason:
            return command(session.git_command("pull --ff-only origin main"))
    return action("lift what the refusal names, then run the same command again")


def _next_of_phase(session: Session, view: views.RunView, phase: str) -> dict[str, str] | None:
    """What the owner most likely does next with a run in this phase."""
    if phase in (views.AGENT, views.VERIFICATION):
        return command(session.command(f"resume {view.run}"))
    if phase == views.REVIEW:
        return command(session.command(f"approve change {view.run}"))
    if phase == views.TO_MERGE:
        return command(session.command(f"merge {view.run}"))
    if phase == views.DECISION:
        return _decide_command(session, view.open_blockers[0].id)
    return session.next_from_inbox()


# ------------------------------------------------------------------ reading

def doctor(session: Session, args) -> Result:
    """Checks the environment and the project, one line per check."""
    config, checks = session.config, []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for tool, executable, arguments in (("git", "git", ("--version",)), ("gh", config.gh or "gh", ("--version",)),
                                        ("gitleaks", "gitleaks", ("version",))):
        found = tool_version(shutil.which(executable) or executable, *arguments)
        detail = found or "cannot be run"
        if tool == "gh" and found:
            numbers = re.search(r"(\d+)\.(\d+)\.(\d+)", found)
            if not numbers or tuple(int(n) for n in numbers.groups()) < GH_MINIMUM:
                found, detail = None, f"{detail}; attestations need {'.'.join(map(str, GH_MINIMUM))} or later"
        check(tool, found is not None, detail)
    try:
        refused = guard.problem()
    except Environment as exc:
        refused = exc.text
    check("factory checkout clean on main", refused is None, refused or str(guard.FACTORY))
    for role, path in (("human", config.human_key), ("recording", config.recording_key)):
        present = bool(path) and Path(path).is_file()
        check(f"{role} key present (not read)", present, path if present else f"{path or 'no path configured'}: no such file")
    for name, ok, detail in key_variable_checks():
        check(name, ok, detail)
    for name, ok, detail in _role_credential_checks(session):
        check(name, ok, detail)
    no_key_held, detail = key_agent.check(key_agent.ask())
    check("no key in an ssh-agent", True, detail if no_key_held else WARNING + detail)
    try:
        head = session.head
        check("project", True, f"{session.project.resolve()} at {head[:7]}")
    except Environment as exc:
        head = None
        check("project", False, exc.text)
    if head is not None:
        shipped = project_setup.shipped_problems(session.project, "main", head)
        check("shipped files", not shipped, "; ".join(shipped))
        try:
            problems = [p for p in project_setup.check_project(session.project, session.github, head, session.clock).problems
                        if p not in shipped]
        except Environment as exc:
            problems = [exc.text]
        check("rules of the project (github-and-ci.md, 8.3)", not problems, "; ".join(problems))
        behind = project_setup.default_branch_problems(session.project, REMOTE, "main")
        check("local main is the one of origin (github-and-ci.md, 8.5)", not behind, "; ".join(behind) or f"main at {head[:7]}")

    def status(found: dict[str, Any]) -> str:
        return "MISSING" if not found["ok"] else "warning" if found["detail"].startswith(WARNING) else "ok"

    session.out.table(("check", "", "detail"), [(c["name"], status(c), c["detail"]) for c in checks])
    failed = [c for c in checks if not c["ok"]]
    data = {"checks": checks, "failed": len(failed)}
    portfolio_module.store_result(session.project, "doctor", "failed" if failed else "passed", _time(session.clock.now()),
                                  failed=[c["name"] for c in failed])
    if failed:
        text = f"{len(failed)} of {len(checks)} checks failed: {', '.join(c['name'] for c in failed)}"
        return Result("environment", data, action(f"repair: {failed[0]['name']} ({failed[0]['detail']})"),
                      {"code": "doctor_failed", "text": text})
    return Result("done", data, session.next_from_inbox())


def _role_credential_checks(session: Session) -> list[tuple[str, bool, str]]:
    """Whether the credential of every configured role gives this process a key, as (name of the check, ok, detail); the value
    is read and never shown (SR-053; the acceptance of 15 Dec 2026, in which a window opened before the variable did not see it)."""
    checks = []
    for role_key, table in session.config.roles.items():
        credential = table.get("credential")
        if not credential:
            continue
        role = roles_module.BY_KEY[role_key].name if role_key in roles_module.BY_KEY else role_key
        if role_runs.names_the_owner(credential, _forbidden_credentials(session)):
            problem = "names the owner's own key or login; a role never uses it"
        else:
            problem = role_runs.credential_problem(credential)
        checks.append((f"credential of the {role} ({credential}, value not shown)", problem is None, problem or "gives this process a key"))
    return checks


def _public_key(path: str | None) -> str | None:
    """The public part of a key, from the file `<path>.pub`; the private file is never opened (SR-048)."""
    if not path or not Path(f"{path}.pub").is_file():
        return None
    return Path(f"{path}.pub").read_text(encoding="utf-8", errors="replace").strip()


def _github_or_none(session: Session):
    """GitHub for the project, or None if the clone names no repository on GitHub. Asks GitHub nothing yet."""
    try:
        return session.github
    except Environment:
        return None


def init(session: Session, args) -> Result:
    """Set up a clone as a project: the plan, then every open step, each after a confirmation (FR-175, FR-176).

    Without --dry-run the guard comes first (ADR-0014, SR-048): nothing is read
    before it has passed. --dry-run reads only and may run from any install.
    The files of the factory are written and staged after one confirmation,
    committed with the human key (ssh-keygen asks the passphrase) and pushed
    after another; on a protected main they go through an owner branch and a
    pull request (ADR-0009). A file that exists is never replaced. The plan is
    made again after every step, so a repeated run finds what the run before
    it left and goes on from there.
    """
    if not args.dry_run:
        guard.require()
    inputs = project_init.Inputs(agent=args.agent, confidentiality=args.confidentiality,
                                 human_public_key=_public_key(session.config.human_key),
                                 recording_public_key=_public_key(session.config.recording_key), human_key=session.config.human_key)
    github = _github_or_none(session)
    made = project_init.plan(session.project, github, inputs, session.clock, session.config.repo)
    written: list[str] = []
    if not args.dry_run and made.files:
        if not stdin_is_terminal():
            raise Environment("no_terminal", "init writes files only after a confirmation at a terminal; nothing was written",
                              action("run this command yourself, in a terminal, or look at the plan with --dry-run"))
        _show_plan(session, made, [], args.dry_run)
        if not confirm(session.out, f"Write {len(made.files)} files into {session.config.project_folder()} and stage them? [y/N]"):
            session.out.show("nothing was written")
            return Result("nothing_to_do", _init_data(session, made, args.dry_run, []), command(session.command("init")))
        try:
            written = project_init.write_missing(session.project, made.files, made.to_stage)
        except (PermissionError, RuntimeError) as exc:
            raise Environment("file_not_written", str(exc), command(session.command("init"))) from None
        made = project_init.plan(session.project, github, inputs, session.clock, session.config.repo)
    declined = None
    if not args.dry_run:
        made, declined = _perform_steps(session, made, github, inputs)
    _show_plan(session, made, written, args.dry_run)
    data = _init_data(session, made, args.dry_run, written)
    if declined is not None:
        session.out.show(f"stopped at the step {declined.id}: not confirmed; nothing after it was changed")
        return Result("done", data, command(session.command("init")))
    blocked = [step for step in made.steps if step.blocked]
    if blocked:
        return Result("refused", data, action(f"{blocked[0].id}: {blocked[0].diagnosis}"),
                      {"code": "init_blocked", "text": f"{len(blocked)} steps are blocked: {', '.join(s.id for s in blocked)}"})
    left = [step for step in made.steps if step.open]
    waiting = sorted((step for step in made.steps if step.waiting), key=lambda step: not step.work)   # the one with the owner's command first
    if not left and waiting:
        return Result("done", data, action(f"{waiting[0].id}: {waiting[0].diagnosis}"))
    if not left:
        return Result("done", data, session.next_from_inbox() if made.repository else None)
    if args.dry_run and made.files:
        return Result("done", data, command(session.command("init")))
    return Result("done", data, action(f"{left[0].id}: {left[0].work}" + (f" ({left[0].diagnosis})" if left[0].diagnosis else "")))


def _perform_steps(session: Session, made: project_init.Plan, github, inputs) -> tuple[project_init.Plan, project_init.Step | None]:
    """Every open step init performs itself, in order, planning again after each. Returns the plan and a declined step.

    A setting is confirmed only by reading it back: a step that is open again
    after its change was sent stops the run and names what GitHub still shows.
    """
    done: list[str] = []
    while (step := next((s for s in made.steps if s.open), None)) is not None:
        if not stdin_is_terminal():
            raise Environment("no_terminal", f"the step {step.id} needs a confirmation at a terminal; nothing more was changed",
                              action("run this command yourself, in a terminal, or look at the plan with --dry-run"))
        try:
            outcome = init_run.perform(session, made, step, github, lambda question: confirm(session.out, question), step.id in done)
        except init_run.NotKept as exc:
            raise Environment("init_not_confirmed_by_github", str(exc), command(session.command("init"))) from None
        except init_run.Stopped as exc:
            _show_plan(session, made, [], False)
            raise Environment("init_step_failed", str(exc), command(session.command("init"))) from None
        except init_run.Blocked as exc:
            return made.with_blocked(exc.step, str(exc)), None
        if outcome is None:
            return made, None
        if outcome is False:
            return made, step
        if isinstance(outcome, str):
            raise Environment("init_setting_kept", outcome, command(session.command("init")))
        done.append(step.id)
        made = project_init.plan(session.project, github, inputs, session.clock, session.config.repo)
    return made, None


def _init_data(session: Session, made: project_init.Plan, dry_run: bool, written: list[str]) -> dict[str, Any]:
    """What `factory init` answers; the result and its time are stored for the portfolio (FR-178)."""
    portfolio_module.store_result(session.project, "init", made.result, _time(session.clock.now()), dry_run=dry_run)
    return {"dry_run": dry_run, "repository": made.repository, "result": made.result,
            "plan": [step.as_dict() for step in made.steps], "written": written}


def _show_plan(session: Session, made: project_init.Plan, written: list[str], dry_run: bool) -> None:
    session.out.table(("step", "", "observed", "desired", "work needed", "authority"),
                      [(s.id, s.state, s.observed, s.desired, s.work or "-", s.authority) for s in made.steps])
    for step in made.steps:
        if step.diagnosis and (step.open or step.blocked):
            session.out.show(f"  {step.id}: {step.diagnosis}")
    if written:
        session.out.show(f"written and staged: {', '.join(written)}")
    session.out.show(f"{'Plan' if dry_run else 'Result'}: {made.result}" +
                     (" (a dry run: nothing was changed)" if dry_run else ""))


def inbox(session: Session, args) -> Result:
    """Everything that waits for the owner, each with its reason and the command that resolves it (FR-146)."""
    items = views.inbox(session.project, session.read(), session.command)
    session.out.table(("waits", "task", "run", "reason", "command"),
                      [(WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"], i["command"] or "-")
                       for i in items],
                      empty=None)                          # an empty inbox is said once, by the line Next:
    return Result("done", {"items": items, "count": len(items)}, _first_step(items))


def status(session: Session, args) -> Result:
    """The table of runs: what the records and GitHub say about each."""
    session.records                                        # a folder that is no project of the factory stops here
    records, pulls, checks = collect(session.project, session.github)
    rows = views.status_rows(records, pulls, checks, full=True)
    tasks = {r.data["run"]: r.data["task"] for r in records if r.kind == "workorder"}
    shown = rows if args.all else rows[-STATUS_ROWS:]
    brief = views.status_rows(records, pulls, checks)[-len(shown):] if shown else []
    session.out.table(views.COLUMNS, [[views.short(row["run"]), *(row[c] for c in views.COLUMNS[1:])] for row in brief],
                      empty="no run on the records branch")
    if len(shown) < len(rows):
        session.out.show(f"the latest {len(shown)} of {len(rows)} runs; --all shows every run")
    return Result("done", {"runs": [{"task": tasks[row["run"]], **row} for row in shown], "total": len(rows)},
                  session.next_from_inbox())


def _kept(session: Session, name: str, derive) -> dict[str, Any]:
    """The answer of a reading view, kept in the local cache under everything it was derived from (FR-148).

    It is derived again when a branch, the configuration of the clone or the code of the factory moved.
    """
    key = local_cache.digest(views.snapshot(session.project), session.command(""), _CODE)
    data = local_cache.load(session.project, name).get(key)
    if data is None:
        data = derive(session.project, session.read(), session.command)
        local_cache.store(session.project, name, {key: data})
    return data


def workflow(session: Session, args) -> Result:
    """The stages of the work on each task, each with its state, its records and the next command (FR-150, proposed)."""
    data = _kept(session, "workflow", workflow_module.workflow)
    tasks = [task for requirement in data["requirements"] for task in requirement["tasks"]]
    if args.task:
        wanted = _task(args.task)
        tasks = [task for task in tasks if task["id"] == wanted]
        if not tasks:
            raise Usage("unknown_task", f"the project has no task {wanted} at the head of its default branch")
    session.out.table(("task", "stage", "state", "why", "next"),
                      [(task["id"], stage["id"], stage["state"], stage["text"], stage["command"] or "-")
                       for task in tasks for stage in task["stages"]], empty="no task on the default branch")
    for text in data["unreadable"]:
        session.out.show(text)
    return Result("done", data, session.next_from_inbox())


def overview(session: Session, args) -> Result:
    """The state of the project in one answer, from local records and the local clone only (FR-147, proposed)."""
    data = _kept(session, "overview", views.overview)
    out, light = session.out, data["light"]
    out.show(f"{data['frame']['project']}  {light['status']}  ({light['rule']}): {light['text']}")
    out.table(("requirement", "task", "status", "runs", "latest run"),
              [(r["id"], t["id"], t["status"], str(t["runs"]), views.short(t["latest_run"] or "-"))
               for r in data["requirements"] for t in r["tasks"]], empty="no task on the default branch")
    out.table(("run", "task", "outcome", "phase", "evidence", "approval"),
              [(views.short(r["run"]), r["task"], r["outcome"], views.PHASE_TEXT[r["phase"]],
                ", ".join(e["result"] for e in r["evidence"]) or "-", "approved" if r["approvals"] else "-")
               for r in data["runs"]], empty="no run on the records branch")
    for text in data["unreadable"]:
        out.show(text)
    sums, use = data["summary"], data["summary"]["use"]
    out.show("verification: " + ", ".join(f"{count} {result}" for result, count in sums["evidence"].items())
             + f"; estimated cost {use['estimated_cost_usd']:.4f} USD over {use['runs']} runs, an estimate of the agent's tool, "
             f"not billed ({use['runs_without_estimate']} without estimate)")
    out.show(f"{len(data['waiting'])} waiting (factory inbox). Not shown, because only GitHub knows it: "
             + "; ".join(data["needs_github"]))
    return Result("done", data, _first_step(data["waiting"]))


def graph(session: Session, args) -> Result:
    """The graph of the code as an external tool wrote it into the project folder (FR-165, proposed). Runs no tool."""
    try:
        data = code_graph.read(session.project)
    except code_graph.GraphRefused as exc:
        raise Refused("graph_refused", str(exc), action(f"make the graph again: {code_graph.HOW_TO_MAKE}")) from None
    if not data["available"]:
        session.out.show("no graph of the code: the project folder has no graphify-out/graph.json")
        return Result("nothing_to_do", data, action(f"make a graph: {code_graph.HOW_TO_MAKE}"))
    origin = data["origin"]
    session.out.show(f"{len(data['nodes'])} nodes, {len(data['links'])} links, made by {origin['tool']} {origin['version']} "
                     f"at {origin['generated_at']}, from the commit {origin.get('commit', 'not recorded')[:12]}"
                     + ("; more than one answer carries, the rest is left out" if data["truncated"] else ""))
    return Result("done", data, session.next_from_inbox())


def export(session: Session, args) -> Result:
    """Write a static, read-only snapshot of the command center of an open project (FR-166). Writes no record."""
    from factory.center import export as public
    try:
        records = session.read()
        files = public.write(args.public, public.answers(session.project, records, _plans_data(session, records)))
    except public.ExportRefused as exc:
        raise Refused("export_refused", str(exc), action("nothing was written")) from None
    session.out.show(f"{len(files)} files written to {args.public}; open index.html in a browser, or host the folder as it is")
    return Result("done", {"folder": str(args.public), "files": files}, session.next_from_inbox())


def serve(session: Session, args) -> Result:
    """The command center on 127.0.0.1, read-only, until Ctrl+C (IR-025, proposed). Signs nothing, writes no record.

    With a project named by --project, FACTORY_PROJECT or the working directory
    it shows that project; without one it shows the registered projects (IR-030).
    """
    from factory.center import adapters, assistant, server
    if args.mock and not adapters.FIXTURES.is_dir():
        raise Environment("fixtures_missing", f"the fixtures of the contract are not at {adapters.FIXTURES}",
                          action("install the factory again, or run it from a checkout of its repository"))
    named = names_a_project(session.config)
    if args.mock:
        adapter, use_log = adapters.MockAdapter(), None            # the mock has no project and keeps no use
    elif named:
        adapter, use_log = adapters.LiveAdapter(session.project), local_cache.state_folder(session.project) / assistant.USE_LOG
    else:                                                          # the use of the assistant is kept beside the registry
        adapter, use_log = adapters.RegistryAdapter(), local_cache.state_folder(registry.registry_file().parent) / assistant.USE_LOG
        session.out.note("name a project with --project to show that one")
    try:
        listed = tuple(read_file().get(ASSISTANT_PROJECTS, ()))
        address = server.serve(adapter, args.port, session.out.note, assistant.access_from_environment(use_log, listed))
    except OSError as exc:
        raise Environment("port_not_usable", f"the port {args.port} on 127.0.0.1 cannot be used: {exc}",
                          action("name another port with --port")) from None
    return Result("done", {"address": address, "mock": args.mock, "registry": not (args.mock or named)})


def projects_add(session: Session, args) -> Result:
    """Register a local clone as a project of the human (FR-177). Reads the clone only; nothing on GitHub is asked."""
    folder, listed = Path(args.folder), registry.read()
    found = registry.describe(folder)
    if any(registry.same_folder(folder, known) for known in listed):
        session.out.show(f"{found['id']} is registered already: {found['folder']}")
        return Result("nothing_to_do", {**found, "count": len(listed)}, command("factory portfolio"))
    taken = next((row for row in registry.entries(listed) if row["id"] == found["id"]), None)
    if taken is not None:
        raise Refused("identifier_taken", f"a registered project is named {found['id']} already: {taken['folder']}; the command "
                      "center refuses two projects with one identifier", action("change the frame of one of them, or remove the other"))
    registry.write([*listed, folder.resolve()])
    session.out.show(f"registered {found['id']} ({found['repository'] or 'no repository on GitHub'}, {found['confidentiality']}): "
                     f"{found['folder']}; nothing of the clone was changed", "green")
    return Result("done", {**found, "count": len(listed) + 1}, command("factory portfolio"))


def projects_list(session: Session, args) -> Result:
    """Every registered project with what its clone says now (FR-177)."""
    rows = registry.entries(registry.read())
    session.out.table(("project", "folder", "repository", "confidentiality", "clone"),
                      [(row["id"] or "-", row["folder"], row["repository"] or "-", row["confidentiality"] or "-",
                        "readable" if row["readable"] else f"cannot be read: {row['error']}") for row in rows],
                      empty=f"no project is registered in {registry.registry_file()}")
    step = command("factory portfolio") if rows else action("register a project: factory projects add FOLDER")
    return Result("done", {"projects": rows, "count": len(rows)}, step)


def projects_remove(session: Session, args) -> Result:
    """Forget a registered project, named by its identifier or its folder; nothing on disk or on GitHub is deleted (FR-177)."""
    listed = registry.read()
    rows = registry.entries(listed)
    kept = [(folder, row) for folder, row in zip(listed, rows)
            if not (row["id"] == args.project or registry.same_folder(folder, Path(args.project)))]
    if len(kept) == len(listed):
        raise Usage("not_registered", f"no registered project is named {args.project} and none lies at that folder",
                    command("factory projects list"))
    (folder, row), = [(folder, row) for folder, row in zip(listed, rows) if (folder, row) not in kept]
    registry.write([folder for folder, _ in kept])
    key_kept = session_module.key_file(folder).is_file()
    session.out.show(f"forgot {row['id'] or row['folder']}; the clone {row['folder']}, its state folder and its repository "
                     "on GitHub are as they were", "green")
    if key_kept:
        session.out.show(f"a session key of this project lies in {session_module.key_file(folder).parent}: close the session with "
                         f'factory session close --project "{row["folder"]}"', "yellow")
    return Result("done", {"id": row["id"], "folder": row["folder"], "session_key_kept": key_kept, "count": len(kept)},
                  command("factory projects list"))


def portfolio(session: Session, args) -> Result:
    """Every registered project in one answer, from the local clones only; GitHub is never asked (FR-178)."""
    folders = registry.read()
    data = portfolio_module.read(folders, _epoch(session), _CODE)
    out = session.out

    def setup(found: dict[str, Any] | None) -> str:
        return f"{found['result']} {found['at']}" if found else "-"

    out.table(("project", "light", "waits", "blockers", "session", "doctor", "init", "last activity"),
              [(p["project"]["id"], f"{p['light']['status']} ({p['light']['rule']})", str(len(p["waiting"])), str(len(p["blockers"])),
                "open" if p["session"]["open"] else "-", setup(p["setup"]["doctor"]), setup(p["setup"]["init"]),
                p["last_activity"]["at"] if p["last_activity"] else "-") for p in data["projects"]],
              empty=f"no project is registered in {data['registry']}")
    for problem in data["errors"]:
        out.show(f"{problem['folder']}: cannot be read ({problem['code']}): {problem['text']}", "red")
    out.table(("project", "waits", "task", "run", "reason", "command"),
              [(i["project"], WAITS[i["kind"]], i["task"], views.short(i["run"]) if i["run"] else "-", i["reason"], i["command"] or "-")
               for i in data["inbox"]], empty=None)
    if not folders:
        return Result("done", data, action("register a project: factory projects add FOLDER"))
    return Result("done", data, _first_step(data["inbox"]))


def _state(text: str) -> str:
    return text[:19] + "…" if text.startswith("sha256:") else text


def chain(session: Session, args) -> Result:
    """The chain of a requirement, as a tree (FR-120)."""
    if not re.fullmatch(r"REQ-\d{4}", args.requirement):
        raise Usage("identifier_malformed", f"{args.requirement!r} is not the identifier of a requirement (REQ-0001)")
    data = views.chain(session.project, session.read(), args.requirement)
    tasks = []
    for task in data["tasks"]:
        tests = (["acceptance tests  state ", _state(task["tests"]["state"])],
                 [([path], []) for path in task["tests"]["acceptance_tests"] + task["tests"]["test_support"]])
        below = [tests]
        for approval in task["approvals"]:
            below.append(([f"approval of the states {approval['id']}  ", ("current" if approval["current"] else "stale", None),
                           "  " + "  ".join(f"{kind} {_state(state)}" for kind, state in approval["states"].items())], []))
        for run in task["runs"]:
            links = [([f"evidence {e['id']}  ", (e["result"], None), f"  test state {_state(e['test_state'])}"
                       f"  commit {e['implementation_commit'][:7]}"], []) for e in run["evidence"]]
            links += [([f"approval of the change {a['id']}  commit {a['commit'][:7]}  evidence {a['evidence']}"], [])
                      for a in run["approvals"]]
            links += [([f"rejection {r['id']}  commit {r['commit'][:7]}  ", ("rejected", None)], []) for r in run["rejections"]]
            links += [([f"blocker {b['id']}  {b['code']}  ", (b["decision"] or "open", None)], []) for b in run["blockers"]]
            if run["merge_commit"]:
                links.append(([f"merge commit {run['merge_commit'][:7]} on the default branch  ", ("merged", None)], []))
            commit = f"  commit {run['implementation_commit'][:7]}" if run["implementation_commit"] else ""
            below.append(([f"work order {run['work_order']}  base {run['base_commit'][:7]}  from {run['approval_of_states']}"],
                          [([f"run {run['run']}  ", (run["outcome"], None), commit, "  ",
                             (views.PHASE_TEXT[run["phase"]], None)], links)]))
        tasks.append(([f"task {task['id']}  ", (task["status"], None), f"  state {_state(task['state'])}"], below))
    if not tasks:
        tasks = [(["no task names this requirement"], [])]
    session.out.tree(([f"requirement {data['requirement']['id']}  state {_state(data['requirement']['state'])}"
                       f"  at {data['commit'][:7]}"], tasks))
    return Result("done", data, session.next_from_inbox())


def use(session: Session, args) -> Result:
    """Use per access and model; a run that reported no usage counts as unknown, never as zero (CR-009)."""
    rows = use_module.use_by_access(session.read())
    text = use_module.use_table(rows)
    if session.out.fancy and rows:
        lines = text.splitlines()
        session.out.table(use_module.COLUMNS, [line.split("  ") for line in _cells(lines[2:lines.index("")])])
        for line in lines[lines.index("") + 1:]:
            session.out.show(line)
    else:
        for line in text.splitlines():
            session.out.show(line)
    return Result("done", {"rows": use_module.as_data(rows)}, session.next_from_inbox())


def roles_catalog(session: Session, args) -> Result:
    """The catalog of roles and the rules that pick the team of a plan (FR-185, IR-033, proposed). Reads nothing of a project;
    the configured model and provider of each role come from the configuration file, never a credential's value."""
    found = []
    for role in roles_module.CATALOG:
        configured = session.config.roles.get(role.key, {})
        found.append({**roles_module.as_data(role), "configured": {
            "model": configured.get("model"), "provider": configured.get("provider"),
            "credential": "set" if configured.get("credential") else "not set"}})
    session.out.table(("role", "stage", "built", "selected when", "model"),
                      [(r["name"], r["stage"], "yes" if r["built"] else "not yet", r["rule"], r["configured"]["model"] or "-") for r in found])
    return Result("done", {"roles": found})


# ------------------------------------------------------------------ the General Manager (RC-017, ADR-0021, proposed)

GM_SCHEDULE = {"windows": 'schtasks /Create /SC DAILY /ST 08:00 /TN "factory gm run" /TR "factory gm run"',
               "cron": "0 8 * * * factory gm run"}


def gm_run(session: Session, args) -> Result:
    """One run of the General Manager: the portfolio of every registered project, one request to its own model, proposals as
    files of the human's state (FR-188, SR-054). Reads the clones only; holds no key; starts nothing; writes only its folder."""
    out = session.out
    if args.schedule:
        out.show("the line of the task scheduler of this machine, once a day at 08:00; the factory ships no scheduler (ADR-0021, point 2):")
        for name, line in GM_SCHEDULE.items():
            out.show(f"  {name}: {line}")
        return Result("done", {"schedule": dict(GM_SCHEDULE)})
    store = general_manager.Store(general_manager.folder())
    configured = session.config.roles.get(general_manager.ROLE, {})
    limit = general_manager.limit_of(configured)
    try:
        access = role_runs.access_for(general_manager.ROLE, configured, "")
        if role_runs.names_the_owner(access.credential, _forbidden_credentials(session, *registry.read())):
            raise role_runs.RoleRefused("the credential of the General Manager names the owner's own key or login; a role never uses it")
        refusal = general_manager.refusal_before(store, limit)
        if refusal:
            raise role_runs.RoleRefused(refusal)
        now = session.clock.now()
        portfolio = portfolio_module.read(registry.read(), _epoch(session), _CODE)
        details = {p["project"]["id"]: general_manager.Details(
            Path(p["project"]["folder"]), factory.records_branch.RecordsBranch(p["project"]["folder"], remember_checks=True).read_records(),
            views.default_head(p["project"]["folder"])) for p in portfolio["projects"]}
        found = general_manager.candidates(portfolio, details, now)
        outcome = general_manager.run(store, found, access, _role_adapter(access, session.clock), limit, session.clock,
                                      str(registry.registry_file()))
    except role_runs.RoleRefused as exc:
        raise Refused("general_manager_refused", f"the General Manager did not run: {exc}",
                      action(f"set the table [roles.{general_manager.ROLE}] of the configuration file, then run factory gm run again")) from None
    record = outcome.run
    out.show(f"run {record['id']}: {record['outcome']}; {record['candidates']} candidate(s), {len(outcome.proposals)} proposal(s), "
             f"{len(record['left_out'])} left out" + (f"; {record['reason']}" if record.get("reason") else ""))
    _gm_table(out, outcome.proposals)
    return Result("done", {"run": record["id"], "outcome": record["outcome"], "candidates": record["candidates"],
                           "left_out": len(record["left_out"]), "reason": record.get("reason"), "proposals": outcome.proposals},
                  command("factory gm proposals"))


def gm_proposals(session: Session, args) -> Result:
    """The open proposals of the General Manager, ranked, each with its fact, reason, links and prepared command (FR-189). Reads only."""
    store = general_manager.Store(general_manager.folder())
    runs = store.runs()
    found = [p for p in store.proposals() if args.all or p["state"] == general_manager.OPEN]
    found.sort(key=lambda p: (p["created"], p["rank"]), reverse=False)
    found.sort(key=lambda p: p["created"], reverse=True)
    last = {"run": runs[-1]["id"], "created": runs[-1]["created"], "outcome": runs[-1]["outcome"]} if runs else None
    if last:
        session.out.show(f"last run {last['run']} at {last['created']}: {last['outcome']}")
    else:
        session.out.show("the General Manager has not run yet: factory gm run")
    _gm_table(session.out, found)
    return Result("done", {"proposals": found, "last_run": last})


def gm_dismiss(session: Session, args) -> Result:
    """Mark one proposal dismissed; nothing else changes, and nothing is acted on (FR-189)."""
    store = general_manager.Store(general_manager.folder())
    proposals = store.proposals()
    proposal_id = resolve(args.proposal, "PRP", [p["id"] for p in proposals])
    proposal = next(p for p in proposals if p["id"] == proposal_id)
    if proposal["state"] == general_manager.DISMISSED:
        return Result("nothing_to_do", {"proposal": proposal_id, "state": proposal["state"]})
    changed = general_manager.dismiss(store, proposal, session.clock.now())
    session.out.show(f"{proposal_id} dismissed; the fact stays in the portfolio until the human acts on it")
    return Result("done", {"proposal": proposal_id, "state": changed["state"]})


def _gm_table(out, proposals: list[dict[str, Any]]) -> None:
    out.table(("rank", "proposal", "project", "kind", "since (UTC)", "fact", "command"),
              [(str(p["rank"]), p["id"], p["project"] or "portfolio", p["kind"], p["since"] or "-", p["fact"], p["command"] or "-")
               for p in proposals], empty="no proposal")


def _cells(lines: list[str]) -> list[str]:
    """The lines of an aligned text table with exactly two spaces between their cells."""
    return [re.sub(r" {2,}", "  ", line.strip()) for line in lines]


def shipped(session: Session, args) -> Result:
    """The check after shipped files were replaced by hand (ADR-0008, point 5). Reads only."""
    factory_repo = args.factory_repo or str(guard.FACTORY)
    results = shipped_checks(session.project, session.github, args.before, factory_repo, args.factory)
    session.out.show(f"head before: {args.before}")
    session.out.show(f"commit of the factory: {args.factory}")
    lines = shipped_lines(results)
    for line in lines:
        session.out.show(line)
    data = {"before": args.before, "factory": args.factory,
            "checks": [{"name": name, "ok": bool(holds), "detail": detail} for name, holds, detail in results]}
    if all(holds for _, holds, _ in results):
        return Result("done", data, session.next_from_inbox())
    failed = next(name for name, holds, _ in results if not holds)
    return Result("refused", data, action(f"repair: {failed}; then run this command again"),
                  {"code": "shipped_check_failed", "text": lines[-1]})


# ------------------------------------------------------------ the human key

def approve_task(session: Session, args) -> Result:
    """Approves the states of a task (FR-030); with `--again` also when an approval of these states exists."""
    key = _with_key(session, "human")
    # `--again` is the owner's explicit decision for another attempt of the task: `run` starts a new attempt
    # once the newest approval of the current states is another one than the one the latest run started from.
    # What is signed is shown as for every signature.
    task = _task(args.task)
    if getattr(args, "from_draft", None):
        return _approve_draft(session, key, task, args)
    again = bool(getattr(args, "again", False))
    done = approve_states(session.project, key, task, args.note, show=session.out.note, again=again)
    data = {**{key_: done[key_] for key_ in ("task", "approval", "written", "covers")}, "again": again}
    go_on = command(session.command(f"run {task}"))
    if not done["written"]:
        session.out.show(f"approval {done['approval']} of the current states of {task} exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    if again:
        session.out.show(f"asked for with --again: the next run of {task} is a new attempt")
    return Result("done", data, go_on)


# ------------------------------------------------------ the drafting of a task (RC-013, ADR-0016)

def draft_platform(session: Session):
    """The platform of the drafting job, from the registry by the adapter the frame names. A seam the tests replace with a fake."""
    return factory.adapters.drafting_platform(_adapter_name(session, session.head), session.name, session.config.gh or "gh",
                                              workflow=draft_module.WORKFLOW, title=draft_module.RUN_TITLE)


def _adapter_name(session: Session, head: str) -> str:
    """The adapter the frame of the project names at this commit of the default branch (ADR-0007)."""
    frame = yaml.safe_load(subprocess.run(["git", "-C", str(session.project), "show", f"{head}:.factory/frame.yaml"],
                                          stdin=subprocess.DEVNULL, capture_output=True).stdout.decode("utf-8", errors="replace"))
    adapter_name = frame.get("agent") if isinstance(frame, dict) else None
    if not isinstance(adapter_name, str):
        raise Refused("frame_unreadable", "the frame of the project names no adapter (.factory/frame.yaml, agent)")
    return adapter_name


def intent(session: Session, args) -> Result:
    """Records the intent of the human for a task that does not exist yet and has the drafting agent draft it (FR-179)."""
    key = _with_key(session, "recording")
    task = _task(args.task)
    text = _intent_text(args)
    try:
        found = draft_module.read_draft(session.project, task)
        principal = session.records.principal_of(key)
        now = session.clock.now()
        if text is not None:
            if found is not None:
                raise Refused("draft_exists", f"the branch {found.branch} exists; answer its questions, reject its draft or approve it",
                              command(session.command(f"intent {task}")))
            model = args.model or factory.adapters.drafting_model(_adapter_name(session, session.head))
            found = draft_module.start(session.project, REMOTE, task, text, session.head, key, principal, now, model)
            session.out.show(f"intent for {task} written on {found.branch} at {found.head[:7]}; it adds {found.requirement}", "green")
        elif args.answers is not None:
            found = _answer(session, found, task, args.answers, key, principal)
        elif args.reject:
            if found is None or not found.has_draft:
                raise Refused("no_draft", f"there is no draft of {task} to reject", command(session.command(f"intent {task}")))
            if not args.reason or not args.reason.strip():
                raise Usage("reason_missing", "--reject needs --reason")
            found = draft_module.reject(session.project, REMOTE, found, args.reason, now, key, principal)
            session.out.show(f"draft {found.rejections} of {task} rejected; the reason is on {found.branch}", "yellow")
        elif found is None:
            raise Usage("intent_missing", f"there is no draft of {task}; type the intent, or name a file with --file",
                        command(session.command(f'intent {task} "…"')))
        phase = found.phase_due
        if phase == "draft" and found.rejections >= draft_module.MAX_DRAFTS:
            return _intent_result(session, found, None)
        if phase is not None:
            if session.head != found.base:
                raise Refused("base_moved", f"the default branch moved from {found.base[:7]} to {session.head[:7]} since the intent; "
                                            f"delete {found.branch} and write the intent again",
                              command(session.git_command(f"push origin --delete {found.branch}")))
            found = _run_draft_job(session, found, phase, key, principal, args.poll)
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", str(exc), command(session.command(f"intent {task}"))) from None
    return _intent_result(session, found, phase)


def _intent_text(args) -> str | None:
    if args.text is not None and args.file is not None:
        raise Usage("intent_twice", "type the intent or name a file with --file, not both")
    if args.file is None:
        return args.text
    try:
        text = Path(args.file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Environment("file_unreadable", f"{args.file} cannot be read: {exc}") from None
    if not text.strip():
        raise Usage("intent_empty", f"{args.file} is empty")
    return text


def _answer(session: Session, found, task: str, file: str, key, principal):
    if found is None:
        raise Refused("no_draft", f"there is no draft of {task} to answer for", command(session.command(f'intent {task} "…"')))
    if found.phase_due == "questions":
        raise Refused("no_questions", "the drafting agent has not asked its questions yet", command(session.command(f"intent {task}")))
    if found.has_draft:
        raise Refused("draft_present", f"a draft of {task} waits for your decision; approve it, or reject it with --reject --reason",
                      command(session.command(f"approve task {task} --from {found.branch}")))
    try:
        answers = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Environment("file_unreadable", f"{file} cannot be read: {exc}") from None
    if not answers.strip():
        raise Usage("answers_empty", f"{file} is empty")
    files = {f"{draft_module.folder_of(task)}/answers.md": answers.encode("utf-8")}
    found = draft_module.add_files(session.project, REMOTE, found, files, f"Answers for {task}", key, principal)
    session.out.show(f"answers for {task} written on {found.branch} at {found.head[:7]}", "green")
    return found


def _run_draft_job(session: Session, found, phase: str, key, principal, poll: float):
    """One phase of the drafting job on the platform: dispatched, waited for, its patch applied to the draft branch."""
    platform, run_id = draft_platform(session), f"{found.task} {found.head}"
    limit = draft_module.LIMITS["time_minutes"]
    deadline = session.clock.now() + timedelta(minutes=limit + 15)
    try:
        platform.dispatch(found.job_inputs(phase))
        with session.out.waiting(run_id, limit) as line:
            line.to("drafting", f"phase {phase}")
            while True:
                runs = sorted(platform.runs(run_id), key=lambda run: (run.get("created_at", ""), run.get("id", 0)), reverse=True)
                attempt = platform.attempt(runs[0]["id"]) if runs else None
                if attempt is not None and attempt.get("status") == "completed":
                    break
                if session.clock.now() > deadline:
                    raise PlatformProblem("draft_job_lost", f"the drafting job of {found.task} did not end within {limit + 15} minutes",
                                          command(session.command(f"intent {found.task}")))
                sleep(poll)
        package = platform.artifact(runs[0]["id"], "draft-package")
        report = platform.artifact(runs[0]["id"], "draft-report") or {}
    except factory.adapters.PlatformError as exc:
        raise PlatformProblem("platform", f"the drafting job could not be followed: {exc}", command(session.command(f"intent {found.task}"))) from None
    if package is None:
        raise Refused("draft_job_failed", f"the drafting job of {found.task} ended with '{attempt.get('conclusion')}' and no package: "
                      + _draft_job_reason(report), command(session.command(f"intent {found.task}")))
    found = draft_module.apply_patch(session.project, REMOTE, found, phase, package["change.patch"], key, principal, session.read())
    session.out.show(f"{'questions' if phase == 'questions' else 'draft'} of the drafting agent written on {found.branch} at {found.head[:7]}", "green")
    return found


def _draft_job_reason(report: dict[str, bytes]) -> str:
    try:
        made = json.loads(report["draft-report.json"])
        return str(made["package"].get("reason") or f"the check step ended with {made['steps']['check']}")
    except (KeyError, ValueError, TypeError, AttributeError):
        return "the job left no readable report"


def _intent_result(session: Session, found, phase: str | None) -> Result:
    """What the owner sees of the draft, and the step that follows."""
    folder, out, task = draft_module.folder_of(found.task), session.out, found.task
    files = draft_module.draft_files(session.project, found)
    data = {"task": task, "branch": found.branch, "head": found.head, "base": found.base, "requirement": found.requirement,
            "plan": found.plan, "is_plan": found.has_plan, "phase_run": phase, "rejections": found.rejections,
            "intent_files": [p.removeprefix(folder + "/") for p in found.files], "draft_files": files, "redraft_changes": []}
    if found.rejections >= draft_module.MAX_DRAFTS and not found.has_draft:
        text = f"{draft_module.MAX_DRAFTS} drafts of {task} were rejected; no further draft is made. The branch {found.branch} holds them"
        out.show(text, "red")
        return Result("refused", {**data, "waits_for": "you"}, action(f"write the task yourself, or delete {found.branch} and start with a new intent"),
                      {"code": "drafts_exhausted", "text": text})
    if found.has_draft:
        what = f"the plan {found.plan} drafted for {task}" if found.has_plan else f"the draft of {task}"
        out.show(f"{what} on {found.branch} at {found.head[:7]} changes:")
        for path in files:
            out.show(f"  {path}")
        data["redraft_changes"] = _show_redraft(session, found)
        approve = f"approve plan {found.plan}" if found.has_plan else f"approve task {task}"
        return Result("done", {**data, "waits_for": "approval"}, command(session.command(f"{approve} --from {found.branch}")))
    if f"{folder}/answers.md" not in found.files:
        out.show(f"the drafting agent asks ({folder}/questions.md):")
        out.show(draft_module.file_text(session.project, found, "questions.md").rstrip())
        return Result("done", {**data, "waits_for": "answers"},
                      action(f"write your answers to a file, then run: {session.command(f'intent {task} --answers FILE')}"))
    return Result("done", {**data, "waits_for": "draft"}, command(session.command(f"intent {task}")))


def _show_redraft(session: Session, found) -> list[str]:
    """After a rejection: every difference of the draft against the rejected one, and the notes of the agent, for the human
    to hold against the reason. The core cannot tell a change the reason asked for from one it did not; the human can."""
    changes = draft_module.redraft_changes(session.project, found)
    if not changes:
        return []
    folder, out = draft_module.folder_of(found.task), session.out
    out.show(f"compared with the rejected draft {found.rejections}, this draft:")
    for line in changes:
        out.show(f"  {line}")
    if f"{folder}/notes.md" in found.files:
        out.show(f"the notes of the drafting agent ({folder}/notes.md):")
        out.show(draft_module.file_text(session.project, found, "notes.md").rstrip())
    return changes


def _approve_draft(session: Session, key, task: str, args) -> Result:
    """One approval puts a draft in force: merged as an owner change, then the states of the task signed (FR-180)."""
    found, data = _draft_to_merge(session, task, args.from_draft, {"task": task})
    if found.has_plan:
        raise Refused("draft_is_a_plan", f"the draft of {task} is the plan {found.plan}; it is approved as a plan, with one signature "
                      "for every task", command(session.command(f"approve plan {found.plan} --from {found.branch}")), data)
    try:
        states = current_states(session.project, found.head, task)
    except status_module.ArtifactError as exc:
        raise Refused("draft_refused", f"nothing merged, nothing signed: {exc}", None, data) from None
    approves = [f"{kind} {states.refs()[kind]} {state}" for kind, state in states.as_dict().items()]
    merged = _merge_draft(session, key, found, data, approves, args.poll, f"approve task {task} --from {found.branch}")
    sign = functools.partial(approve_states, session.project, key, task, args.note, show=session.out.note)
    return _sign_merged_draft(session, found, merged, data, sign, f"approve task {task}", f"run {task}", {"again": False})


def _approve_plan_draft(session: Session, key, plan_id: str, args) -> Result:
    """One approval puts the draft of a plan in force: merged as an owner change, then the plan signed (FR-181, proposed)."""
    task = re.fullmatch(r"draft/(TASK-\d{4})", args.from_draft)
    if task is None:
        raise Usage("draft_mismatch", f"{args.from_draft} is not the branch of a draft (draft/TASK-…)")
    found, data = _draft_to_merge(session, task.group(1), args.from_draft, {"plan": plan_id})
    if not found.has_plan or found.plan != plan_id:
        raise Refused("draft_refused", f"nothing merged, nothing signed: the draft of {found.task} holds no plan {plan_id}"
                      + (f"; it is the plan {found.plan}" if found.has_plan else ""), None, data)
    try:
        plan = plan_module.read_plan(session.project, found.head, plan_id)
        for line in plan_module.summary_lines(session.project, found.head, plan):
            session.out.note(line)
        covers = plan_module.plan_covers(session.project, found.head, plan)
    except status_module.ArtifactError as exc:
        raise Refused("draft_refused", f"nothing merged, nothing signed: {exc}", None, data) from None
    approves = [f"{cover['kind']} {cover['ref']} {cover['state']}" for cover in covers]
    merged = _merge_draft(session, key, found, data, approves, args.poll, f"approve plan {plan_id} --from {found.branch}")
    sign = functools.partial(approve_plan_states, session.project, key, plan_id, args.note, show=session.out.note)
    return _sign_merged_draft(session, found, merged, data, sign, f"approve plan {plan_id}", f"plan status {plan_id}",
                              {"tasks": plan_module.task_ids(plan)})


def _draft_to_merge(session: Session, task: str, branch: str, data: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    """The draft the branch holds, if it may be approved as it stands; the data of the answer names it."""
    if branch != draft_module.branch_of(task):
        raise Usage("draft_mismatch", f"{branch} is not the draft branch of {task} ({draft_module.branch_of(task)})")
    found = draft_module.read_draft(session.project, task)
    if found is None:
        raise Refused("no_draft", f"there is no branch {branch} in this clone", command(session.command(f"intent {task}")))
    problems = draft_module.approval_problems(session.project, found, session.head)
    data["draft"] = {"branch": branch, "head": found.head, "owner_branch": None, "pull_request": None, "merge": None,
                     "files": draft_module.draft_files(session.project, found)}
    if problems:
        raise Refused("draft_refused", "nothing merged, nothing signed: " + "; ".join(problems),
                      action(f"reject the draft with a reason ({session.command(f'intent {task} --reject --reason …')}), or write the task yourself"), data)
    return found, data


def _merge_draft(session: Session, key, found, data: dict[str, Any], approves: list[str], poll: float, again: str) -> str:
    """The draft as one change of the owner on top of the default branch, merged; the commit of the merge (FR-180)."""
    head, out = session.head, session.out
    principal = _human(session.records, key)
    out.note(f"signs: the draft of {found.task} from {found.branch} at {found.head} as one change of the owner on top of {head}, as {principal}")
    for path in data["draft"]["files"]:
        out.note(f"changes: {path}")
    for line in approves:
        out.note(f"approves, after the merge: {line}")
    owner_branch = f"owner/draft-{found.task}"
    try:
        draft_module.owner_commit(session.project, REMOTE, found, owner_branch, key, principal)
        pull = session.github.create_pull_request(owner_branch, "main", f"Draft of {found.task}", f"From {found.branch} at {found.head}.")
        data["draft"].update(owner_branch=owner_branch, pull_request=int(pull["number"]))
        step = _merged_owner_change(session, owner_branch, poll)
        if not step.merged:
            raise Refused("merge_refused", f"nothing signed; {step.action}: " + "; ".join(step.reasons),
                          command(session.command(f"merge owner {owner_branch}")), data)
        merged = session.github.branch("main")["sha"]
        draft_module.bring_default(session.project, REMOTE, merged)
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", str(exc), command(session.command(again)), data) from None
    data["draft"]["merge"] = merged
    return merged


def _sign_merged_draft(session: Session, found, merged: str, data: dict[str, Any], sign: Callable[[], dict[str, Any]],
                       finish: str, go_on: str, more: dict[str, Any]) -> Result:
    """The second signature of `approve … --from`, after the merge: the approval of the states (FR-180); `more` is what
    the answer holds besides the approval.

    The owner commit and the approval are two signatures with the human key, and the passphrase is asked for each
    (ADR-0005, point 2; ADR-0013, point 3: the key is never held unlocked). From here on the draft is on `main`, whatever
    happens: if the approval is not signed, the message says so and names the plain approval (`finish`), which signs it.
    """
    out = session.out
    merged_text = f"merged: main is at {merged[:7]} with the draft of {found.task}"
    try:
        draft_module.delete(session.project, REMOTE, found)
        deleted = f"; {found.branch} is deleted"
    except draft_module.DraftError as exc:
        out.show(f"{found.branch} could not be deleted: {exc}; delete it yourself", "yellow")
        deleted = ""
    try:
        done = sign()
    except (factory.records_branch.WriteRefused, factory.records_branch.RecordsInvalid) as exc:
        raise Refused("merged_not_signed", f"{merged_text}, but the approval of its states was not signed: {exc}",
                      command(session.command(finish)), data) from None
    except factory.records_branch.PushFailed as exc:
        raise PlatformProblem("push_failed", f"{merged_text}; the approval of its states is written, but the records branch could not "
                              f"be pushed: {exc}", command(session.command(finish)), data) from None
    data.update({name: done[name] for name in ("approval", "written", "covers")}, **more)
    out.show(f"{merged_text}; approval {done['approval']} written in commit {done['commit']}; the records branch is pushed{deleted}", "green")
    return Result("done", data, command(session.command(go_on)))


# ------------------------------------------------------------ plans (RC-015, ADR-0019, proposed)

def _plan_id(text: str) -> str:
    if not re.fullmatch(r"PLN-\d{8}T\d{6}Z-[0-9a-f]{6}", text):
        raise Usage("identifier_malformed", f"{text!r} is not the identifier of a plan (PLN-20261213T100000Z-1a2b3c)")
    return text


def approve_plan(session: Session, args) -> Result:
    """Approves a plan: one signature for the frame, the plan and every task with its requirement and tests (FR-181)."""
    key = _with_key(session, "human")
    plan_id = _plan_id(args.plan)
    if getattr(args, "from_draft", None):
        return _approve_plan_draft(session, key, plan_id, args)
    done = approve_plan_states(session.project, key, plan_id, args.note, show=session.out.note)
    data = {name: done[name] for name in ("plan", "approval", "written", "covers", "tasks")}
    go_on = command(session.command(f"plan status {plan_id}"))
    if not done["written"]:
        session.out.show(f"approval {done['approval']} of the plan {plan_id} in its current states exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"approval {done['approval']} written in commit {done['commit']}; the records branch is pushed", "green")
    return Result("done", data, go_on)


def plan_status(session: Session, args) -> Result:
    """The tasks of a plan with their state and attempts, and the budget used (FR-181, FR-182)."""
    plan_id = _plan_id(args.plan)
    head, records = session.head, session.read()
    data = _plan_data(session, plan_id, head, records)
    used, budget, paused_by, control = data["used"], data["budget"], data["paused_by"], data["paused_by_control"]
    out = session.out
    out.show(f"plan {plan_id}: {data['goal']}")
    out.show(f"approval: {data['approval'] or 'none'}; budget: {used['minutes']:g} of {budget['minutes']} minutes used"
             + (f", {used['cost_usd']:.2f} of {budget['cost_usd']:.2f} USD" if used["cost_usd"] is not None and budget["cost_usd"] is not None else "")
             + f"; {used['runs']} runs" + (f" ({used['open_runs']} open)" if used["open_runs"] else ""))
    if paused_by:
        out.show(f"paused by the blocker {paused_by[-1]} (budget_exceeded); it needs a decision", "yellow")
    if control is not None:
        out.show(f"paused by {control}; resume it to go on", "yellow")
    data["failed_role_runs"] = _failed_role_runs(records, plan_id)
    for failed in data["failed_role_runs"]:
        where = f"the answer of the model is kept at {failed['kept']}" if failed["kept"] else "the answer of the model is not kept on this machine"
        out.show(f"role run {failed['role_run']} of the {roles_module.BY_KEY[failed['role']].name} on {failed['run']} failed: "
                 f"{failed['reason']}; {where}", "yellow")
    out.table(("task", "status", "phase", "attempts", "blocker"),
              [[t["id"], t["status"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "", str(t["attempts"]), t["open_blocker"] or ""]
               for t in data["tasks"]])
    go_on = (_decide_command(session, paused_by[-1]) if paused_by else command(data["commands"]["resume"]) if control
             else None if data["approval"] else command(session.command(f"approve plan {plan_id}")))
    return Result("done", data, go_on or session.next_from_inbox())


def _failed_role_runs(records: list, plan_id: str) -> list[dict[str, Any]]:
    """The failed role runs of the plan whose head the same role has not reviewed since: what still waits on a review, each with
    its reason and where the answers of the model are kept, when they are on this machine (`factory.role_output`)."""
    reviewed = {(r.data["role"], r.data["head"]) for r in records if r.kind == "review"}
    failed = [r for r in records if r.kind == "role-run" and r.data["plan"] == plan_id and r.data["outcome"] == "failed"
              and (r.data["role"], r.data["head"]) not in reviewed]
    return [{"role_run": r.id, "role": r.data["role"], "run": r.data["run"], "reason": r.data["reason"],
             "kept": str(role_output.kept_path(r.id)) if role_output.kept_path(r.id).is_file() else None} for r in failed]


def plan_list(session: Session, args) -> Result:
    """Every plan of the project with its tasks, the chain of attempts, the grade of every approval and the budget used:
    what the command center shows, read-only (IR-032, proposed)."""
    plans, out = _plans_data(session, session.read()), session.out
    if not plans:
        out.show("no plan on the default branch (plans/PLN-….yaml)")
    out.table(("plan", "tasks", "attempts", "minutes used", "grade 1", "state"),
              [[p["plan"], str(len(p["tasks"])), str(sum(t["attempts"] for t in p["tasks"])),
                f"{p['used']['minutes']:g} of {p['budget']['minutes']}", str(len(p["approved_by_plan"])), _plan_state(p)] for p in plans])
    return Result("done", {"plans": plans}, session.next_from_inbox())


def _plans_data(session: Session, records: list) -> list[dict[str, Any]]:
    """Every plan on the default branch, as `_plan_data` reads it."""
    head = session.head
    return [_plan_data(session, plan_id, head, records) for plan_id in plan_module.plans_of(session.project, head)]


def _plan_state(data: dict[str, Any]) -> str:
    if data["paused"]:
        return "paused"
    if data["over_budget"]:
        return "over budget"
    return "open" if data["approval"] else "not approved"


def _plan_data(session: Session, plan_id: str, head: str, records: list) -> dict[str, Any]:
    """A plan with its tasks, the chain of attempts under each task, the grade of every approval and the budget used
    (FR-181, FR-182, IR-032, proposed). Reads the local clone only."""
    plan = plan_module.read_plan(session.project, head, plan_id)
    approvals = plan_module.plan_approvals(records, plan_id)
    approval_ids = {a.id for a in approvals}
    every_view = views.run_views(records)
    latest = {view.task: view for view in every_view}
    tasks = []
    for entry in plan["tasks"]:
        derived = status_module.derived_status(records, session.project, head, entry["id"])
        view = latest.get(entry["id"])
        blocker = next((b.id for b in reversed(plan_module.open_blockers(records, entry["id"]))), None)
        attempts = [_attempt_row(session, v, records) for v in every_view
                    if v.task == entry["id"] and v.order.data["starts_from"]["approval"] in approval_ids]
        tasks.append({"id": entry["id"], "purpose": entry["purpose"], "after": list(entry.get("after", [])), "status": derived.status,
                      "phase": session.phase(view) if view else None, "attempts": len(attempts),
                      "run": view.run if view else None, "open_blocker": blocker, "runs": attempts})
    used = plan_module.used_budget(records, plan_id)
    paused_by = [b.id for b in plan_module.open_blockers(records) if b.data["event"] == {"kind": "budget_exceeded", "ref": plan_id}]
    control = plan_module.paused_by(records, plan_id)
    approved = [{"approval": row["approval"], "run": row["run"], "task": task["id"], "created": row["approved_at"]}
                for task in tasks for row in task["runs"] if row["grade"]]
    return {"plan": plan_id, "goal": plan["goal"], "approval": approvals[-1].id if approvals else None, "team": _team_rows(plan), "tasks": tasks,
            "attempts_max": plan["attempts"]["max"], "budget": plan["budget"], "used": used,
            "over_budget": plan_module.over_budget(plan, used), "paused_by": paused_by, "paused_by_control": control.id if control else None,
            "paused": bool(paused_by or control),
            # prepared for the command center: IR-028 lets it start nothing, so it shows the text to copy (IR-032)
            "commands": {"pause": session.command(f'plan pause {plan_id} --reason "<why>"'), "resume": session.command(f"plan resume {plan_id}")},
            "approved_by_plan": approved}


def _team_rows(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """The team of the plan as the rules chose it, each role with its name and whether the factory runs it (RC-016, IR-033)."""
    return [{"role": entry["role"], "name": roles_module.BY_KEY[entry["role"]].name, "specialisation": entry.get("specialisation"),
             "reason": entry["reason"], "built": roles_module.BY_KEY[entry["role"]].built} for entry in plan.get("team", [])]


def _review_rows(records: list, view: views.RunView) -> list[dict[str, Any]]:
    """The reviews of the head of the run, each with its findings and the model its role run reported (RC-016, IR-033)."""
    reported = {r.id: r.data["model_reported"] for r in records if r.kind == "role-run"}
    return [{"review": r.id, "role": r.data["role"], "verdict": r.data["verdict"], "findings": r.data["findings"],
             "role_run": r.data["role_run"], "model": reported.get(r.data["role_run"], role_runs.NOT_REPORTED)}
            for r in records if r.kind == "review" and r.data["run"] == view.run and r.data["head"] == view.head]


def _attempt_row(session: Session, view: views.RunView, records: list) -> dict[str, Any]:
    """One attempt of a plan task: its run, what it followed, how it ended, its reviews, and the approval of its change with its grade."""
    approval = view.approvals[-1] if view.approvals else None
    return {"run": view.run, "attempt": view.order.data.get("attempt", 1), "after": view.order.data.get("after"),
            "reviews": _review_rows(records, view),
            "outcome": view.record.data["outcome"] if view.record is not None else "open", "phase": session.phase(view),
            "verification": view.evidence[-1].data["result"] if view.evidence else None,
            "approval": approval.id if approval else None, "grade": approval.data.get("grade") if approval else None,
            "approved_by": ("session" if approval.data["by"].endswith("@role-session") else "human") if approval else None,
            "approved_at": approval.data["created"] if approval else None}


def plan_run(session: Session, args) -> Result:
    """Works a plan off: starts its tasks in order, follows their runs and verifications, starts the correction attempts,
    and stops at a pause, at the budget and at every blocker (FR-182, FR-184, proposed). Merges nothing: a passed change
    waits for the human."""
    key = _with_key(session, "recording")
    plan_id = _plan_id(args.plan)
    head = session.head
    plan = plan_module.read_plan(session.project, head, plan_id)
    _role_credentials_present(session, plan, _adapter_name(session, head))
    verification = Verification(session.project, session.records, session.github, key, session.clock)
    out, steps, started, approved, merged, refused, review_waits = session.out, [], [], [], [], {}, []

    def note(text: str) -> None:
        steps.append(text)
        out.note(text)

    out.note(f"plan {plan_id}: {plan_module.plain(plan['goal'])}")
    while True:
        head = session.head                                # a merge of this loop moves it
        controller = session.controller(_adapter_name(session, head), key, check_project=True)
        seen = plan_run_module.look(session.project, session.read(), head, plan)
        if seen.stop:
            break
        for run in seen.agent_runs:
            step = controller.advance(run)
            if step.written or not step.action.startswith(STILL_OPEN):
                note(f"{run}: {step.action}")
        for run in seen.verifications:
            step = verification.advance(run)
            if step.written or not step.action.startswith("waiting"):
                note(f"{run}: {step.action}")
        moved = False
        # One change at a time: a merge moves the default branch, and every other passed change is looked at again on
        # the new base (a restart, FR-184). Grade 1 inside a session that covers the plan (FR-183, proposed).
        for run in seen.reviews:
            state = _reviewed(session, run, plan, _adapter_name(session, head), key, note, refused)
            if state == REVIEW_WAITS and run not in review_waits:
                review_waits.append(run)
            if state == REQUESTED:
                moved = True                                 # the next look starts the correction attempt
            if state == GRADE_NOW and _grade_one(session, run, plan, head, note, refused):
                approved.append(run)
                seen.merges.insert(0, run)
                moved = True
                break
        for run in list(seen.merges):
            step = merge_change(session.project, session.github, key, run)
            if step.merged and not step.reasons:
                merged.append(run)
                moved = True
                subprocess.run(["git", "-C", str(session.project), "pull", "--quiet", "--ff-only", REMOTE, "main"],
                               stdin=subprocess.DEVNULL, capture_output=True)
            elif not any(word in " ".join(step.reasons) for word in ("is still running", "has not run")):
                refused[run] = step.action + ": " + "; ".join(step.reasons)
                seen.merges.remove(run)                    # nothing of this loop lifts it: the table names it
            if step.written or step.merged or run in refused:
                note(f"{run}: {step.action}" + (" (" + "; ".join(step.reasons) + ")" if step.reasons else ""))
            if step.merged:
                break
        for task in seen.starts:
            answer = controller.start_task(task, head)
            if isinstance(answer, StartedRun):
                started.append(answer.run_id)
                moved = True
                order = next(r.data for r in session.read() if r.kind == "workorder" and r.id == answer.work_order_id)
                how = (f"correction attempt {order['attempt']} after {order['after']}" + (f" (review {order['review']})" if "review" in order else "")
                       if "attempt" in order
                       else f"restart after {order['after']}" if "after" in order else "first run")
                note(f"{answer.run_id} of {task} started: {how}")
            elif isinstance(answer, StartRefused) and answer.blocker_id:
                note(f"the start of {task} was refused: blocker {answer.blocker_id}")
                seen.stop = f"the start of {task} wrote the blocker {answer.blocker_id}; it needs a decision"
                break
            else:
                reasons = "; ".join(answer.reasons)
                if refused.get(task) != reasons:
                    note(f"{task} does not start yet: {reasons}")
                refused[task] = reasons
        if seen.stop or not (seen.in_flight or seen.merges or moved):
            break
        sleep(args.poll)
    session.records.push_records(REMOTE, signing_key=key)
    final = plan_run_module.look(session.project, session.read(), session.head, plan)
    tasks = [{"id": t.id, "phase": t.phase, "run": t.run, "attempts": t.attempts,
              "waits_for": refused.get(t.run) or refused.get(t.id) or t.waits_for} for t in final.tasks]
    data = {"plan": plan_id, "started": started, "approved": approved, "merged": merged, "steps": steps, "stopped_by": seen.stop,
            "tasks": tasks}
    out.table(("task", "phase", "attempts", "waits for"),
              [[t["id"], views.PHASE_TEXT[t["phase"]] if t["phase"] else "not started", str(t["attempts"]), t["waits_for"] or ""] for t in tasks])
    if seen.stop:
        out.show(f"stopped: {seen.stop}", "yellow")
        blocker = re.search(r"\b(BLK-\d{8}T\d{6}Z-[0-9a-f]{6})\b", seen.stop)
        go_on = _decide_command(session, blocker.group(1)) if blocker else command(session.command(f"plan resume {plan_id}"))
        return Result("done", data, go_on)
    out.show(f"nothing of the plan {plan_id} moves by itself now; {len(started)} run{'s' if len(started) != 1 else ''} started, "
             f"{len(approved)} approved with grade 1, {len(merged)} merged", "green")
    if review_waits:                                    # a review failed or was refused: the next look retries it (FR-187)
        for run in review_waits:
            out.show(f"{run}: {session.command(f'plan run {plan_id}')} again retries the review; "
                     f"{session.command(f'approve change {run}')} decides without it", "yellow")
        return Result("done", data, command(session.command(f"plan run {plan_id}")))
    return Result("done", data, session.next_from_inbox())


def _role_credentials_present(session: Session, plan: dict[str, Any], adapter_name: str) -> None:
    """Refuses the plan run before any run starts when a reviewing role of the team has a credential that gives this process no
    key: every review would fail (the acceptance of 15 Dec 2026). A role without a table, or with the owner's name, is refused
    by its own role run with what to set; the test adapter needs no key. The value is read and never shown."""
    for role in roles_module.reviewing(plan.get("team", [])):
        try:
            access = _role_access(session, role, adapter_name, "")
        except role_runs.RoleRefused:
            continue
        if access.provider == TEST_ADAPTER or role_runs.names_the_owner(access.credential, _forbidden_credentials(session)):
            continue
        problem = role_runs.credential_problem(access.credential)
        if problem:
            raise Environment("role_credential_missing", f"the {role.name} cannot run: {problem}",
                              action(f"set the variable, or write the file, that {access.credential} names, in a window opened "
                                     f"after that, then run {session.command('plan run ' + plan['id'])} again"))


def _grade_one(session: Session, run: str, plan: dict[str, Any], head: str, note, refused: dict[str, str]) -> bool:
    """Approves a passed change of the plan with the session key if it is grade 1 and a session covers the plan (FR-183).

    Without an open session the change waits for the human and nothing is
    said. A grade 2 change, or a session that does not cover the plan, is
    named once; the human approves it one by one.
    """
    opened = _open_session(session)
    if opened is None:
        return False
    view = session.view(run)
    graded = grades.grade_change(session.project, session.read(), view, plan, head)
    if graded.grade != 1:
        why = "; ".join(f"{name}: {problem}" for name, problem in graded.failed.items())
        return _waits(refused, run, f"grade 2, a human approves it: {why}", note)
    try:
        step = approve_change(session.project, session.github, None, run, session=opened, default_head=head, clock=session.clock, graded=graded)
    except ChangeRefused as exc:
        return _waits(refused, run, f"not approved by the session {opened.id}: {exc}", note)
    if not step.written:
        return False
    note(f"{run}: approved with grade 1 by the session {opened.id}: {step.written[0]}, every criterion checked")
    return True


GRADE_NOW, REQUESTED, REVIEW_WAITS = "grade", "requested", "waits"  # what follows the reviews of a change in `plan run`


def _reviewed(session: Session, run: str, plan: dict[str, Any], adapter_name: str, key: str, note, refused: dict[str, str]) -> str:
    """Runs every reviewing role of the plan's team that has not reviewed the head of the change yet (FR-187; ADR-0020, point 4).

    One role run and one review each, written by the core with the recording
    key. Then the change is graded (GRADE_NOW: the reviews are on record, ok or
    not), or a review written now requests changes and the next look starts
    the correction attempt (REQUESTED), or a role refused or failed and the
    change waits with the reason named once (REVIEW_WAITS).
    """
    view = session.view(run)
    team = plan.get("team", [])
    verdicts = {role: review.data["verdict"] for role, review in plan_module.latest_reviews(session.read(), team, view.head).items()}
    requesting = []
    for role in roles_module.reviewing(team):
        if role.key in verdicts:
            continue
        performed = _perform_role(session, role, view, adapter_name, key)
        if isinstance(performed, str):
            _waits(refused, run, performed, note)
            return REVIEW_WAITS
        note(f"{run}: the {role.name} reviewed the head {view.head[:7]}: role run {performed.role_run}, review {performed.review}, "
             f"verdict {performed.verdict}; {use_module.cost_text(performed.usage, performed.model)}")
        if performed.verdict == role_runs.CHANGES_REQUESTED:
            requesting.append(role.name)
    if requesting:
        note(f"{run}: changes requested by the {', '.join(requesting)}; a correction attempt follows within attempts.max")
        return REQUESTED
    return GRADE_NOW


def _perform_role(session: Session, role, view: views.RunView, adapter_name: str, key: str):
    """One role run on the change of the run: what it performed, or the text that says why no review came of it."""
    try:
        access = _role_access(session, role, adapter_name, view.record.data["provenance"]["provider"])
        runner = role_runs.RoleRunner(session.project, session.records, key, session.clock, _role_adapter(access, session.clock),
                                      _forbidden_credentials(session))
        performed = runner.perform(role.key, view.run, access)
    except (role_runs.RoleRefused, factory.adapters.UnknownAdapter, RecordError) as exc:
        return f"no review by the {role.name}: {exc}"
    if performed.outcome == "failed":
        return f"no review by the {role.name}: its role run {performed.role_run} failed: {performed.reason}; {performed.kept}"
    return performed


def _forbidden_credentials(session: Session, *folders: Path) -> frozenset[str]:
    """What no role's credential may name (SR-053, SR-054): the owner's key variables and files, the gh login, and the session
    key of the project, or of every registered project for the General Manager, which belongs to none."""
    projects = folders or ((session.project,) if session.project else ())
    return role_runs.forbidden_credentials(session.config.human_key, session.config.recording_key,
                                           *(session_module.key_file(folder) for folder in projects))


def _role_access(session: Session, role, adapter_name: str, implementer_provider: str) -> role_runs.Access:
    """The access of a role from the configuration; beside the test adapter of a project an unconfigured role needs none."""
    configured = session.config.roles.get(role.key, {})
    if not configured and adapter_name == TEST_ADAPTER:
        return role_runs.TEST_ACCESS
    return role_runs.access_for(role.key, configured, implementer_provider)


def _role_adapter(access: role_runs.Access, clock) -> role_runs.RoleAdapter:
    """The adapter that reaches the model of a role: the test adapter needs nothing; a provider is reached with the access."""
    if access.provider == TEST_ADAPTER:
        return factory.adapters.get_role_adapter(TEST_ADAPTER, clock=clock)
    return factory.adapters.get_role_adapter(access.provider, access=access)


def _waits(refused: dict[str, str], run: str, text: str, note) -> bool:
    if refused.get(run) != text:
        note(f"{run} waits for the human: {text}")
    refused[run] = text
    return False


def plan_pause(session: Session, args) -> Result:
    """Pauses a plan: a record with the recording key; nothing of the plan starts or merges until it is resumed (FR-182)."""
    return _plan_control(session, args, "pause", args.reason)


def plan_resume(session: Session, args) -> Result:
    """Resumes a paused plan: a record with the recording key, at the word of a person at the terminal (FR-182)."""
    return _plan_control(session, args, "resume", args.reason or "resumed by the owner")


def _plan_control(session: Session, args, action_name: str, reason: str) -> Result:
    key = _with_key(session, "recording")
    if not stdin_is_terminal():
        raise Environment("no_terminal", f"plan {action_name} is the word of a person at the terminal; nothing was written",
                          action("run this command yourself, in a terminal"))
    plan_id = _plan_id(args.plan)
    plan_module.read_plan(session.project, session.head, plan_id)                 # the plan must exist on main
    records = session.read()
    paused = plan_module.paused_by(records, plan_id)
    data = {"plan": plan_id, "action": action_name, "record": None, "written": False, "pushed": False}
    go_on = command(session.command(f"plan status {plan_id}"))
    if (action_name == "pause") == (paused is not None):
        session.out.show(f"the plan {plan_id} is {'paused by ' + paused.id if paused else 'not paused'} already; nothing was written")
        return Result("nothing_to_do", data, go_on)
    now = session.clock.now()
    record = {"schema": "factory/plan-control/1", "id": new_record_id("PLC", [r.id for r in records], now), "created": _time(now),
              "by": "factory", "plan": plan_id, "action": action_name, "reason": reason}
    _write(session.records, record, f"plan-controls/{record['id']}.yaml", key)
    pushed = push_if_ahead(session.records, session.project)
    data.update(record=record["id"], written=True, pushed=pushed)
    what = "paused: nothing of it starts or merges until it is resumed" if action_name == "pause" else "resumed: its tasks may start and merge again"
    session.out.show(f"plan {plan_id} {what} ({record['id']})" + _pushed_or_not(pushed), "green")
    return Result("done", data, go_on if action_name == "pause" else command(session.command(f"plan run {plan_id}")))


def _merged_owner_change(session: Session, branch: str, poll: float):
    """The merge of the owner change, asked again while a required check has not ended."""
    deadline = session.clock.now() + timedelta(minutes=30)
    while True:
        step = merge_owner_change(session.project, session.github, branch)
        waiting = step.reasons and all("has not run" in reason or "still running" in reason for reason in step.reasons)
        if step.merged or not waiting or session.clock.now() > deadline:
            return step
        sleep(poll)


def _pushed_or_not(pushed: bool) -> str:
    """What a repeated command says about the remote: it is touched only for a record that was not pushed yet."""
    return ("; the records branch was ahead of origin and is pushed now" if pushed else
            "; nothing to push, the remote was not touched")


def approve_change_command(session: Session, args) -> Result:
    """Approves the change of a run with its evidence (FR-033); with --session only in a session, as the command center asks."""
    key, in_session = _approving_key(session, args.session)
    run = _run_of(session, args.run)
    view = session.view(run)
    passed = view.passed
    existing = [a for a in view.approvals if passed and a.data["covers"][0].get("evidence") == passed[-1].id]
    if existing and not unpushed(session.project):
        # Written and pushed before: the repeat writes nothing and does not touch GitHub, not even to start the
        # gate again. A record that was written and not pushed goes on below: the core pushes it and starts the gate.
        session.out.show(f"approval {existing[-1].id} of the change of {run} exists already; nothing was written"
                         + _pushed_or_not(False))
        return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(session, view, session.phase(view)))
    if view.head and passed and not existing and not view.rejections:
        principal = _human(session.records, key) if in_session is None else in_session.principal
        session.out.note(f"signs: approval of the change of {run} ({view.task}), as {principal}"
                         + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        session.out.note(f"approves: change {view.task} commit {view.head} evidence {passed[-1].id}")
        session.out.note(f"read the change first: gh pr diff --repo {session.name} <number of its pull request>")
    try:
        step = approve_change(session.project, session.github, key, run, args.note, session=in_session,
                              default_head=session.head if in_session else None, clock=session.clock)
    except ChangeRefused as exc:
        if existing:                                       # approved before, and its pull request is no longer open
            session.out.show(f"approval {existing[-1].id} exists already; {exc}")
            return Result("nothing_to_do", _change_data(view, existing[-1].id, False, None), _next_of_phase(session, view, session.phase(view)))
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    view = session.view(run)
    approval = step.written[0] if step.written else view.approvals[-1].id
    session.out.show(step.action, "green" if step.written else None)
    data = _change_data(view, approval, bool(step.written), step.pull_request)
    go_on = command(session.command(f"merge {run}"))
    session.out.show("approval-gate runs again on the pull request; the merge needs it green")
    return Result("done" if step.written else "nothing_to_do", data, go_on)


def _change_data(view: views.RunView, record: str | None, written: bool, pull_request: int | None) -> dict[str, Any]:
    return {"run": view.run, "task": view.task, "commit": view.head, "record": record, "written": written,
            "evidence": view.passed[-1].id if view.passed else None, "pull_request": pull_request}


def reject(session: Session, args) -> Result:
    """Rejects the change of a run (FR-034); with --session with the session key, as the command center asks (RC-005, O-8)."""
    key, in_session = _rejecting_key(session, args)
    run = _run_of(session, args.run)
    view = session.view(run)
    if view.rejections:
        pushed = push_if_ahead(session.records, session.project)
        session.out.show(f"rejection {view.rejections[-1].id} of the commit {view.head} exists already; nothing was written"
                         + _pushed_or_not(pushed))
        go_on = session.next_from_inbox()
        if pushed:                                         # the call that wrote it stopped before it closed the pull request
            session.out.show("the rejection was written by a call that did not finish: its pull request may still be open")
            go_on = command(session.command("status"))
        return Result("nothing_to_do", _change_data(view, view.rejections[-1].id, False, None), go_on)
    if view.head:
        principal = _human(session.records, key) if in_session is None else in_session.principal
        session.out.note(f"signs: rejection of the change of {run} ({view.task}), as {principal}"
                         + (f" (session {in_session.id}, without the passphrase)" if in_session else ""))
        session.out.note(f"rejects: change {view.task} commit {view.head}"
                         + (f" evidence {view.passed[-1].id}" if view.passed else ""))
        session.out.note(f"reason: {args.reason.strip()}")
    try:
        step = reject_change(session.project, session.github, key, run, args.reason, session=in_session,
                             default_head=session.head if in_session else None, clock=session.clock)
    except ChangeRefused as exc:
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    session.out.show(step.action, "green")
    return Result("done", _change_data(view, step.written[0], True, step.pull_request), session.next_from_inbox())


def decide(session: Session, args) -> Result:
    """Decides a blocker (FR-066)."""
    key = _with_key(session, "human")
    blocker = resolve(args.blocker, "BLK", [r.id for r in session.read() if r.kind == "blocker"])
    done = decide_blocker(session.project, key, blocker, args.decision, args.note, show=session.out.note)
    data = {name: done[name] for name in ("blocker", "decision", "record", "written", "task", "run")}
    go_on = command(session.command(f"run {done['task']}" if args.decision == "retry" else f"approve task {done['task']}"))
    if not done["written"]:
        session.out.show(f"the decision {done['record']} ({args.decision}) on {blocker} exists already; nothing was written"
                         + _pushed_or_not(done["pushed"]))
        return Result("nothing_to_do", data, go_on)
    session.out.show(f"decision {done['record']} written in commit {done['commit']}; the records branch is pushed", "green")
    return Result("done", data, go_on)


# -------------------------------------------------------- the recording key

class Follower:
    """Tells the owner where a run is while the core is asked again and again (section 5, "Waiting")."""

    def __init__(self, session: Session, line) -> None:
        self.session, self.line, self.steps = session, line, []

    def __call__(self, step) -> None:
        written = list(getattr(step, "written", ()))
        if not self.steps or self.steps[-1]["action"] != step.action or written:
            self.steps.append({"action": step.action, "written": written})
        action_ = step.action
        if action_.startswith("waiting"):
            self.line.to("verifying", action_.removeprefix("waiting: "))
        elif action_.startswith(RUNNING):
            self.line.to("running", "" if action_.endswith("running") else action_)
        elif action_.startswith(STILL_OPEN):
            self.line.to("pending", "" if action_.endswith("pending") else action_)
        elif getattr(step, "branch", None):
            self.line.to("collecting", action_)
        else:
            self.line.line(f"{step.run_id}  {action_}")


def _follow(session: Session, key, run: str, *, agent: bool, wait: float) -> Result:
    """Continue a run in whatever phase it is, to its evidence or blocker (section 4.1)."""
    session.run = run
    view = session.view(run)
    phase = session.phase(view)
    order = view.order.data
    if phase not in (views.AGENT, views.VERIFICATION) or (phase == views.AGENT and not agent):
        return _followed(session, view, phase, [], moved=False, agent=agent)
    started = datetime.strptime(order["created"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    with session.out.waiting(run, order["limits"]["time_minutes"], started) as line:
        follower = Follower(session, line)
        try:
            if phase == views.AGENT:
                controller = session.controller(order["adapter"], key)
                follow_agent(controller, run, wait, follower)
                view = session.view(run)
            if view.record is not None and any(r.id == run for r in awaiting_verification(session.read())):
                verification = Verification(session.project, session.records, session.github, key, session.clock)
                follow_verification(verification, run, wait, follower)
        finally:
            line.stop()
    session.records.push_records(REMOTE, signing_key=key)
    view = session.view(run)
    return _followed(session, view, session.phase(view), follower.steps, moved=True, agent=agent)


def _followed(session: Session, view: views.RunView, phase: str, steps: list, *, moved: bool, agent: bool) -> Result:
    """The answer of `run`, `resume` and `verify` for a run in this phase."""
    out, run = session.out, view.run
    blocker = view.open_blockers[0].id if view.open_blockers else None
    data = {"task": view.task, "run": run, "work_order": view.order.id, "phase": phase, "steps": steps,
            "evidence": view.passed[-1].id if view.passed else None, "blocker": blocker}
    go_on = _next_of_phase(session, view, phase)
    if phase == views.AGENT and not agent:
        raise Refused("no_run_record", f"the run {run} has no run record yet; there is nothing to verify", go_on, data)
    if not moved:
        out.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}; there is nothing to follow, nothing was done")
        return Result("nothing_to_do", data, go_on)
    if phase == views.DECISION:
        code, text = _blocker_text(session, blocker)
        out.show(f"blocker {blocker} written: {code}", "red")
        out.show(text)
        return Result("refused", data, go_on, {"code": code, "text": text})
    if phase == views.REVIEW:
        out.show(f"evidence {data['evidence']} written: passed; the change {view.head} of {view.task} waits for your approval", "green")
    else:
        out.show(f"the run {run} of {view.task} is {views.PHASE_TEXT[phase]}")
    return Result("done", data, go_on)


def _earlier_attempt(session: Session, found: list, task: str, permission) -> views.RunView | None:
    """The run of the task a new start would only repeat, or None if a start is a new attempt (principle 2).

    A start is a new attempt if the task has no work order, if the approval
    of its current states is another one than the one its latest work order
    starts from, or if the owner decided `retry` on a blocker of that run or
    rejected its change.
    """
    earlier = [view for view in views.run_views(found) if view.task == task]
    if not earlier or not isinstance(permission, Permitted):
        return None
    latest = earlier[-1]
    if latest.order.data["starts_from"]["approval"] != permission.approval_id:
        return None
    if latest.rejections or any(d is not None and d.data["decision"] == "retry" for _, d in latest.blockers):
        return None
    plan_id = plan_module.plan_of_approval(found, permission.approval_id)
    if plan_id is not None:                                      # a correction attempt or a restart of a task of a plan (RC-015)
        plan = plan_module.read_plan(session.project, session.head, plan_id)
        if isinstance(plan_module.follow_up(session.project, found, task, permission.approval_id, plan, session.head), plan_module.FollowUp):
            return None
    return latest


def run(session: Session, args) -> Result:
    """Writes the work order, starts the agent and follows the run to its evidence or blocker (FR-060)."""
    key = _with_key(session, "recording")
    task = _task(args.task)
    head = session.head
    found = session.read()
    session.known_runs = {r.data["run"] for r in found if r.kind == "workorder"}
    permission = start_permission(found, session.project, head, task)
    earlier = _earlier_attempt(session, found, task, permission)
    if earlier is not None:
        phase = session.phase(earlier)
        session.out.show(f"the run {earlier.run} of {task} exists already ({views.PHASE_TEXT[phase]}); nothing was started. "
                         "A new start needs a decision retry, a rejection of its change, or a new approval of the states.")
        data = {"task": task, "run": earlier.run, "work_order": earlier.order.id, "phase": phase, "steps": [],
                "evidence": earlier.passed[-1].id if earlier.passed else None,
                "blocker": earlier.open_blockers[0].id if earlier.open_blockers else None}
        go_on = _next_of_phase(session, earlier, phase)
        if phase == views.ENDED or phase == views.CLOSED:      # decided `abandon`: only a new approval starts it again
            go_on = command(session.command(f"approve task {task}"))
        return Result("nothing_to_do", data, go_on)

    session.task = task
    started = session.controller(_adapter_name(session, head), key, check_project=True).start_task(task, head)
    if isinstance(started, Waiting):
        raise Refused("not_approved", f"the task {task} waits for an approval of its states: " + "; ".join(started.reasons),
                      command(session.command(f"approve task {task}")))
    if isinstance(started, StartRefused):
        if started.blocker_id:
            go_on = _decide_command(session, started.blocker_id)
        else:
            go_on = _after_a_refused_start(session, task, started.reasons)
        raise Refused("start_refused", f"the start of {task} was refused: " + "; ".join(started.reasons), go_on,
                      {"task": task, "run": started.run_id, "work_order": started.work_order_id, "phase": views.DECISION
                       if started.blocker_id else None, "steps": [], "evidence": None, "blocker": started.blocker_id})
    assert isinstance(started, StartedRun)
    session.run = started.run_id
    session.out.note(f"work order {started.work_order_id} written; run {started.run_id} of {task} dispatched once")
    if started.unresolved:
        session.out.note(f"the answer to the start is not known yet (blocker {started.unresolved})", "yellow")
    if args.no_wait:
        view = session.view(started.run_id)
        return Result("done", {"task": task, "run": view.run, "work_order": view.order.id, "phase": session.phase(view),
                               "steps": [], "evidence": None, "blocker": started.unresolved},
                      command(session.command(f"resume {view.run}")))
    return _follow(session, key, started.run_id, agent=True, wait=args.poll)


def resume(session: Session, args) -> Result:
    """Follows a run that was started and not followed to its end, to its evidence or blocker."""
    key = _with_key(session, "recording")
    return _follow(session, key, _run_of(session, args.run), agent=True, wait=args.poll)


def verify(session: Session, args) -> Result:
    """Follows the verification of a completed run to its evidence: `resume`, limited to the verification phase."""
    key = _with_key(session, "recording")
    return _follow(session, key, _run_of(session, args.run), agent=False, wait=args.poll)


def merge(session: Session, args) -> Result:
    """Merges an approved change (FR-032), or with `owner` a change of the owner (ADR-0009)."""
    if args.target[0] == "owner":
        if len(args.target) != 2:
            raise Usage("argument_missing", "merge owner needs the owner branch: factory merge owner owner/<topic>")
        return _merge_owner(session, args.target[1])
    if len(args.target) != 1:
        raise Usage("argument_unexpected", "merge takes one run (factory merge RUN-…), or: factory merge owner owner/<topic>")
    key = _with_key(session, "recording")
    run = _run_of(session, args.target[0])
    view = session.view(run)
    _not_paused(session, view)
    pull = command(session.git_command("pull --ff-only origin main"))

    def merged_before() -> Result | None:
        commit = views.merge_commit(session.project, view)
        if commit is None:
            return None
        session.out.show(f"the change {view.head} of {run} is merged already, in {commit}; nothing was merged")
        return Result("nothing_to_do", {"run": run, "task": view.task, "merged": True, "action": "merged already", "reasons": [],
                                        "written": [], "pull_request": None, "merge_commit": commit},
                      pull if not _is_local(session, commit) else session.next_from_inbox())

    if (before := merged_before()) is not None:
        return before
    try:
        step = merge_change(session.project, session.github, key, run)
    except ChangeRefused as exc:
        subprocess.run(["git", "-C", str(session.project), "fetch", "--quiet", "--no-tags", REMOTE, "main"],
                       stdin=subprocess.DEVNULL, capture_output=True)
        if (before := merged_before()) is not None:
            return before
        raise Refused("change_refused", str(exc), _after_a_refused_change(session, view, str(exc))) from None
    data = {"run": run, "task": view.task, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "written": list(step.written), "pull_request": step.pull_request, "merge_commit": None}
    session.out.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        session.out.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, pull)
    if step.written:
        code = step.action.removeprefix("blocker written: ")
        return Result("refused", data, _decide_command(session, step.written[0]), {"code": code, "text": "; ".join(step.reasons)})
    return Result("refused", data, _after_refused_merge(session, step, f"merge {run}"),
                  {"code": "merged_tree_differs" if step.merged else "merge_refused",
                   "text": f"{step.action}: " + "; ".join(step.reasons)})


def _not_paused(session: Session, view: views.RunView) -> None:
    """Nothing of a paused plan is merged until the owner resumes it (FR-182, proposed)."""
    records = session.read()
    plan_id = plan_module.plan_of_approval(records, view.order.data["starts_from"]["approval"])
    paused = plan_module.paused_by(records, plan_id) if plan_id else None
    if paused is not None:
        raise Refused("plan_paused", f"the plan {plan_id} is paused by {paused.id} ({paused.data['reason']}); nothing of it is merged "
                      "until it is resumed", command(session.command(f"plan resume {plan_id}")))


def _is_local(session: Session, commit: str) -> bool:
    return subprocess.run(["git", "-C", str(session.project), "merge-base", "--is-ancestor", commit, "refs/heads/main"],
                          stdin=subprocess.DEVNULL, capture_output=True).returncode == 0


def _after_refused_merge(session: Session, step, again: str) -> dict[str, str] | None:
    """What lifts the refusal of a merge."""
    text = " ".join(step.reasons)
    if "bring them together" in text:
        return command(session.git_command("pull --ff-only origin main"))
    if "is still running" in text or "has not run" in text:
        return action(f"wait until verify-trusted and approval-gate are green on the pull request, then: {session.command(again)}")
    blocker = re.search(r"the blocker (BLK-\S+) says", step.action)
    if blocker:
        return _decide_command(session, blocker.group(1))
    return command(session.command("status"))


# ------------------------------------------------------- session (ADR-0013, RC-005)

def session_open(session: Session, args) -> Result:
    """Opens a session: a key of its own signs the approvals of changes until its time or its end (FR-172)."""
    key = _with_key(session, "human")
    records = session.read()
    now = _epoch(session)
    opened = _open_session(session)
    if opened is not None and not opened.over(records, now):
        session.out.show(f"session {opened.id} is open until {opened.grant.data['valid_until']}; nothing was written")
        return Result("nothing_to_do", _session_data(session, opened, records, now), session.next_from_inbox())
    if opened is not None:                                 # ended by its time or its end record; the count ends nothing
        session_module.delete_key(session.project)
        session.out.show(f"the session {opened.id} had ended: {'; '.join(opened.over(records, now))}; its key is deleted")
    head = session.head
    if not session_module.gate_knows_sessions(session.project, head):
        raise Refused("gate_without_sessions", "the gate of the project does not know sessions: an approval of a session "
                      "would make it refuse every merge",
                      action("replace the shipped gate of the project first (ADR-0008, point 5; ADR-0013)"))
    try:
        policy = session_module.read_policy(session.project, head)
    except session_module.PolicyInvalid as exc:
        raise Refused("policy_invalid", str(exc), action(f"add a signed {session_module.POLICY_PATH} to the default "
                                                         "branch through an owner change (ADR-0013, point 1)")) from None
    plans = [_plan_id(name) for name in (args.plan or [])]
    for plan_id in plans:                                  # a session for a plan: grade 1 by the core (RC-015, proposed)
        plan_module.read_plan(session.project, head, plan_id)
        if not policy.allows_plan(plan_id):
            raise Refused("policy_without_plan", f"the policy of the default branch does not allow a session to approve changes "
                          f"of the plan {plan_id} by itself; the session is not opened",
                          action("let the policy approve plan-change for this plan (session.approves and session.plans), "
                                 "signed by the owner, through an owner change; or open the session without --plan"))
    principal = _human(session.records, key)
    grant_id = new_record_id("SES", [r.id for r in records], session.clock.now())
    key_file = session_module.make_key(session.project)
    data = session_module.grant_record(grant_id, principal, key_file, policy, now, plans)
    session.out.note(f"signs: grant of the session {grant_id}, as {principal}")
    session.out.note(f"grants: approvals of changes until {data['valid_until']}, at most {data['max_approvals']}, "
                     f"under the policy {policy.hash} signed by {policy.signer}"
                     + (f"; routine changes of the plan{'s' if len(plans) > 1 else ''} {', '.join(plans)} are approved by the core "
                        "by itself (grade 1)" if plans else ""))
    try:
        _write(session.records, data, f"sessions/{grant_id}.yaml", key)
    except BaseException:
        session_module.delete_key(session.project)         # no key without its grant
        raise
    pushed = push_if_ahead(session.records, session.project)
    session.out.show(f"session {grant_id} open until {data['valid_until']}, {data['max_approvals']} approvals"
                     + _pushed_or_not(pushed), "green")
    records = session.read()
    opened = session_module.OpenSession(next(r for r in records if r.id == grant_id), key_file)
    return Result("done", _session_data(session, opened, records, now), session.next_from_inbox())


def session_status(session: Session, args) -> Result:
    """Says whether a session is open, until when and how many approvals are left; nothing of the key (FR-172)."""
    records = session.read()
    opened = _open_session(session)
    now = _epoch(session)
    if opened is None:
        session.out.show("no session is open")
        return Result("done", {"open": False, "session": None, "valid_until": None, "approvals_left": None, "ended": [], "plans": [],
                               "policy": None})
    data = _session_data(session, opened, records, now)
    if data["open"]:
        session.out.show(f"session {opened.id} open until {data['valid_until']}, {data['approvals_left']} decisions left "
                         "(approvals and rejections)", "green")
    else:
        session.out.show(f"session {opened.id} has ended: {'; '.join(data['ended'])}", "yellow")
    return Result("done", data, None if data["open"] else command(session.command("session close")))


def session_close(session: Session, args) -> Result:
    """Closes the session: writes its end record with the session key and deletes the key (FR-172)."""
    _person_present("session")
    records = session.read()
    try:
        opened = session_module.find_open(session.project, records)
    except session_module.SessionRefused as exc:
        session_module.delete_key(session.project)
        session.out.show(f"{exc}: it is deleted")
        return Result("done", {"open": False, "session": None, "record": None, "approvals": 0})
    if opened is None:
        session.out.show("no session is open; nothing was written")
        return Result("nothing_to_do", {"open": False, "session": None, "record": None, "approvals": 0})
    now = _epoch(session)
    ended = opened.over(records, now)                      # a session that gave all its decisions still writes its end record
    written = None
    try:
        if not ended:
            end_id = new_record_id("END", [r.id for r in records], session.clock.now())
            data = session_module.end_record(end_id, opened, records, now)
            session.out.note(f"signs: end of the session {opened.id}, as {opened.principal} (session key, without the passphrase)")
            _write(session.records, data, f"sessions/ends/{end_id}.yaml", opened.key)
            written = end_id
    finally:
        session_module.delete_key(session.project)         # the key goes in every case: a session ends on this machine
    pushed = push_if_ahead(session.records, session.project) if written else False
    approvals = len(opened.decisions(records))
    if written:
        session.out.show(f"session {opened.id} closed with {written} after {approvals} decisions; its key is deleted"
                         + _pushed_or_not(pushed), "green")
    else:
        session.out.show(f"the session {opened.id} had ended: {'; '.join(ended)}; its key is deleted")
    return Result("done", {"open": False, "session": opened.id, "record": written, "approvals": approvals})


def _epoch(session: Session) -> int:
    return calendar.timegm(session.clock.now().timetuple())


def _session_data(session: Session, opened: session_module.OpenSession, records: list, now: int) -> dict[str, Any]:
    """What is left of a session, and the clause of its policy as the default branch holds it; nothing of the key."""
    ended = opened.over(records, now)
    return {"open": not ended, "session": opened.id, "valid_until": opened.grant.data["valid_until"],
            "approvals_left": max(0, opened.max_approvals - len(opened.decisions(records))), "ended": ended,
            "plans": opened.plans, "policy": session_module.policy_clause(session.project, session.head, opened.policy_hash)}


def _merge_owner(session: Session, branch: str) -> Result:
    guard.require()                                        # it takes no key, but it merges
    try:
        step = merge_owner_change(session.project, session.github, branch)
    except ChangeRefused as exc:
        raise Refused("change_refused", f"nothing merged: {exc}",
                      action(f"an owner change needs an open pull request of a branch owner/<topic>: gh pr list --repo {session.name}")) from None
    data = {"branch": branch, "merged": step.merged, "action": step.action, "reasons": list(step.reasons),
            "pull_request": step.pull_request}
    session.out.show(step.action, "green" if step.merged and not step.reasons else "red")
    for reason in step.reasons:
        session.out.show(f"  - {reason}")
    if step.merged and not step.reasons:
        return Result("done", data, command(session.git_command("pull --ff-only origin main")))
    return Result("refused", data, _after_refused_merge(session, step, f"merge owner {branch}"),
                  {"code": "merge_refused", "text": f"{step.action}: " + "; ".join(step.reasons)})


def interrupted(session: Session) -> Result:
    """What exists after Ctrl+C, and the command that continues (section 5, "Interrupted")."""
    run = session.run
    try:
        found = session.read()
        if run is None and session.task is not None:       # interrupted during the start: is its work order written?
            new = [r.data["run"] for r in found if r.kind == "workorder" and r.data["task"] == session.task
                   and r.data["run"] not in session.known_runs]
            run = new[-1] if new else None
        if run is not None:
            view = next(view for view in views.run_views(found) if view.run == run)
            has = "its run record" if view.record is not None else "its work order and no run record yet"
            text = f"interrupted. The run {run} of {view.task} has {has}; no record is half written."
            return Result("interrupted", {"run": run, "task": view.task}, command(session.command(f"resume {run}")),
                          {"code": "interrupted", "text": text})
    except Exception:                                      # what exists could not be read: say only what is known
        pass
    text = "interrupted. No record is half written."
    if session.task is not None:
        return Result("interrupted", {"run": None, "task": session.task}, command(session.command(f"run {session.task}")),
                      {"code": "interrupted", "text": text + f" No work order of {session.task} was written."})
    return Result("interrupted", {}, command(session.command("inbox")), {"code": "interrupted", "text": text})
