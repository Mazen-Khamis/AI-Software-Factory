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
# what `RunController.advance` says while a run has not ended
STILL_OPEN = ("nothing: the run is pending", "nothing: the run is running", "start requested again",
              "termination requested", "not started")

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


def approve_change(repo_dir, github, key, run: str, note: str | None = None, *, session=None, default_head=None, clock=None, graded=None):
    """Approve the change of a run with the human key, or with the session key of an open session (FR-033). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github, clock).approve_change(run, key, note=note, session=session,
                                                                               default_head=default_head, graded=graded)


def merge_change(repo_dir, github, key, run: str):
    """Merge the approved change of a run, by the core (FR-032). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github).merge(run, key)


def merge_owner_change(repo_dir, github, branch: str):
    """Merge a change of the owner (ADR-0009). Returns the step of the core."""
    return Merge(repo_dir, records_of(repo_dir), github).merge_owner_change(branch)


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


def _open_session(session: Session) -> session_module.OpenSession | None:
    """The session whose key file lies in the state folder, or None. A key file without a grant is refused."""
    try:
        return session_module.find_open(session.project, session.read())
    except session_module.SessionRefused as exc:
        raise Refused("session_without_grant", str(exc), command(session.command("session close"))) from None


def _decide_command(session: Session, blocker_id: str) -> dict[str, str]:
    return command(session.command(f'decide {blocker_id} retry --note "<why>"'))


def _adapter_name(session: Session, head: str) -> str:
    """The adapter the frame of the project names at this commit of the default branch (ADR-0007)."""
    frame = yaml.safe_load(subprocess.run(["git", "-C", str(session.project), "show", f"{head}:.factory/frame.yaml"],
                                          stdin=subprocess.DEVNULL, capture_output=True).stdout.decode("utf-8", errors="replace"))
    adapter_name = frame.get("agent") if isinstance(frame, dict) else None
    if not isinstance(adapter_name, str):
        raise Refused("frame_unreadable", "the frame of the project names no adapter (.factory/frame.yaml, agent)")
    return adapter_name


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


def _plans_data(session: Session, records: list) -> list[dict[str, Any]]:
    """Every plan on the default branch, as `_plan_data` reads it."""
    head = session.head
    return [_plan_data(session, plan_id, head, records) for plan_id in plan_module.plans_of(session.project, head)]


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


def _forbidden_credentials(session: Session, *folders: Path) -> frozenset[str]:
    """What no role's credential may name (SR-053, SR-054): the owner's key variables and files, the gh login, and the session
    key of the project, or of every registered project for the General Manager, which belongs to none."""
    projects = folders or ((session.project,) if session.project else ())
    return role_runs.forbidden_credentials(session.config.human_key, session.config.recording_key,
                                           *(session_module.key_file(folder) for folder in projects))


def _role_adapter(access: role_runs.Access, clock) -> role_runs.RoleAdapter:
    """The adapter that reaches the model of a role: the test adapter needs nothing; a provider is reached with the access."""
    if access.provider == TEST_ADAPTER:
        return factory.adapters.get_role_adapter(TEST_ADAPTER, clock=clock)
    return factory.adapters.get_role_adapter(access.provider, access=access)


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


def _epoch(session: Session) -> int:
    return calendar.timegm(session.clock.now().timetuple())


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
