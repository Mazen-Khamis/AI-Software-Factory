"""A role run: the core hands a role exactly the inputs its scope names, takes one answer back and writes the records
(RC-016, ADR-0020, points 3 to 6, proposed).

A role holds no key and no checkout. The core builds the inputs from the records branch and the project repository in
the scope the catalog gives the role (`factory.roles`), scans them for the form of a secret, sends them to the role's
adapter as text and takes back one answer. The answer reaches the records branch only as the records the catalog lets
the role write, after the core checked their form and their scope; the role run itself is a record that names the
inputs it was given, its model and its cost (FR-186, SR-053). Nothing here approves, signs, starts or merges.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from factory import plan as plan_module
from factory import role_output
from factory import roles
from factory.programs import program
from factory.records import form_problem, new_record_id
from factory.records_branch import DEFAULT_BRANCH, Record
from factory.role_output import CHANGES_REQUESTED, NO_PATH, NOT_REPORTED, OK
from factory.secret_forms import SECRETS
from factory.status import read_task, role_refusal

SEVERITIES = ("blocking", "should", "note")
VERDICTS = (OK, CHANGES_REQUESTED)
OTHER_PROVIDER = {"anthropic": "openai", "openai": "anthropic"}      # the default of a reviewing role: not the Implementer's provider
# The variables no role's credential may name (SR-053): the owner's keys, the gh login and the model keys of the human;
# the key files come per project from `forbidden_credentials`.
OWNER_VARIABLES = ("FACTORY_HUMAN_KEY", "FACTORY_RECORDING_KEY", "GH_TOKEN", "GITHUB_TOKEN", "ANTHROPIC_API_KEY", "FACTORY_ASSISTANT_API_KEY")
_TIME = "%Y-%m-%dT%H:%M:%SZ"


# ------------------------------------------------------------------ the contract

@dataclass(frozen=True)
class Access:
    """The model access of one role: names only, never a key (ADR-0020, point 5)."""
    model: str
    provider: str
    credential: str          # the name of an environment variable or the path of a file that holds the key


TEST_ACCESS = Access("test-reviewer", "test", "none")                # beside the test adapter of a project, a role needs no model either


@dataclass(frozen=True)
class Input:
    """One input the core hands a role: its kind as the catalog names it, what it refers to, and the text itself."""
    kind: str
    ref: str
    text: str

    def state(self) -> str:
        return "sha256:" + hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Request:
    """What a role's adapter is given: the role, the model, the instruction of the core and the inputs; nothing else. For the
    one corrective retry, also the previous answer of the model and why it was not accepted."""
    role: str
    model: str
    instruction: str
    inputs: tuple[Input, ...]
    previous: str | None = None
    correction: str | None = None


@dataclass(frozen=True)
class Finding:
    severity: str
    path: str                # a path of the diff, or `none`
    text: str


@dataclass(frozen=True)
class Answer:
    """What a role's adapter returns: data, never a signature and never a record; `text` is the answer as the model gave it."""
    model_reported: str
    usage: Any               # the usage of the run record's form, or `not reported`
    findings: tuple[Finding, ...] = ()
    verdict: str | None = None
    text: str = ""


@dataclass(frozen=True)
class Ranking:
    """What the General Manager's adapter returns: the candidates in order, each with a reason, and those left out with why
    (RC-017, ADR-0021, point 3); identifiers only, never a command."""
    model_reported: str
    usage: Any
    ranked: tuple[tuple[str, str], ...]
    left_out: tuple[tuple[str, str], ...] = ()


class RoleAdapter(ABC):
    """How the core reaches the model of a role: one request, one answer, no tools, no file system."""

    @abstractmethod
    def answer(self, request: Request) -> Answer:
        """Send the request with the role's own access and return the answer."""

    def propose(self, request: Request, max_tokens: int) -> Ranking:
        """Rank the candidates of the General Manager; an adapter without a model for it refuses."""
        raise RoleRefused(f"the adapter {self.describe()} ranks nothing; the General Manager needs one that does")

    @abstractmethod
    def describe(self) -> str:
        """The name of the adapter."""


class RoleRefused(Exception):
    """No role run starts, and nothing is written; the text says why."""


@dataclass(frozen=True)
class Performed:
    """What a role run left: its record, the review it wrote if any, how it ended, its usage, and for a failed one where the
    answers of the model are kept."""
    role_run: str
    outcome: str             # completed | failed
    review: str | None = None
    verdict: str | None = None
    reason: str | None = None
    usage: Any = None
    model: str | None = None  # the model reported
    kept: str | None = None   # where the answers of a failed role run are kept, or why they could not be


def access_for(role_key: str, configured: dict[str, str], implementer_provider: str) -> Access:
    """The access of a role from the owner's `[roles.<role>]` table (ADR-0020, point 5): the provider defaults to another than
    the Implementer's; the model and the credential name must be configured. Raises RoleRefused with what to set."""
    role = roles.BY_KEY[role_key]
    provider = configured.get("provider") or OTHER_PROVIDER.get(implementer_provider, "openai")
    for name in ("model", "credential"):
        if not configured.get(name):
            raise RoleRefused(f"the {role.name} has no {name}: set {name} in the table [roles.{role_key}] of the configuration file")
    if SECRETS.search(configured["credential"]):
        raise RoleRefused(f"the credential of the {role.name} in the table [roles.{role_key}] has the form of a secret; it must be "
                          "the name of a variable or the path of a file that holds the key, never the key")
    return Access(configured["model"], provider, configured["credential"])


def read_credential(credential: str) -> str:
    """The key the credential names: the value of the variable, else the content of the file; empty when there is neither.
    Never shown, never recorded."""
    value = os.environ.get(credential, "").strip()
    if value:
        return value
    try:
        return Path(credential).read_text(encoding="utf-8").strip() if Path(credential).is_file() else ""
    except OSError:
        return ""


def credential_problem(credential: str) -> str | None:
    """Why the credential gives this process no key, or None while it does; the value is read and never shown."""
    if read_credential(credential):
        return None
    return (f"the credential {credential} gives this process no key: the variable {credential} is not set and no file {credential} "
            "can be read; a window opened before the variable was set does not see it")


def forbidden_credentials(*key_files: Path | str | None) -> frozenset[str]:
    """What no role's credential may name (SR-053): the owner's variables, the hosts file of gh and the key files given (the
    human key, the recording key, the session key of a project), each as written and as the path it resolves to."""
    names = set(OWNER_VARIABLES)
    for file in (gh_hosts_file(), *key_files):
        if file:
            names.update((str(file), _resolved(file)))
    return frozenset(names)


def names_the_owner(credential: str, forbidden: frozenset[str]) -> bool:
    """Whether the credential is one of the forbidden names, as written or as the path it resolves to."""
    return credential in forbidden or _resolved(credential) in forbidden


def gh_hosts_file() -> Path:
    """Where `gh` keeps its login: `hosts.yml` in `GH_CONFIG_DIR`, else in `%APPDATA%\\GitHub CLI` on Windows, else in
    `$XDG_CONFIG_HOME/gh` or `~/.config/gh`."""
    folder = os.environ.get("GH_CONFIG_DIR")
    if not folder and os.name == "nt":
        folder = str(Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "GitHub CLI")
    if not folder:
        folder = str(Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gh")
    return Path(folder) / "hosts.yml"


def _resolved(path: Path | str) -> str:
    return os.path.normcase(str(Path(path).expanduser().resolve()))


# ------------------------------------------------------------------- the runner

class RoleRunner:
    """Performs role runs for the changes of one project and writes their records with the recording key."""

    def __init__(self, repo: Path | str, records, key: Path | str, clock, adapter: RoleAdapter,
                 forbidden: frozenset[str] = frozenset()) -> None:
        self.repo, self.records, self.key, self.clock, self.adapter = repo, records, key, clock, adapter
        self.forbidden = forbidden                 # what `forbidden_credentials` gives: the owner's own key names and gh login

    def perform(self, role_key: str, run_id: str, access: Access) -> Performed:
        """One run of a reviewing role on the change of the Implementer's run. Raises RoleRefused when nothing may start."""
        role = roles.BY_KEY[role_key]
        if not role.built or role.stage != roles.REVIEWING:
            raise RoleRefused(f"the {role.name} is selected and shown, but not built yet: it runs nothing")
        if names_the_owner(access.credential, self.forbidden):
            raise RoleRefused(f"the credential of the {role.name} names the owner's own key or login; a role never uses it")
        refusal = role_refusal(self.repo, self._git("rev-parse", "--verify", f"refs/heads/{DEFAULT_BRANCH}").strip())
        if refusal:
            raise RoleRefused(refusal)
        found = self.records.read_records()
        order, run, evidence, plan = self._change(found, run_id)
        if run["provenance"]["model_reported"] == access.model:
            raise RoleRefused(f"the {role.name} would run on {access.model}, the model the Implementer reported for {run_id}; "
                              "a reviewing role needs another model")
        over = plan_module.over_budget(plan, plan_module.used_budget(found, plan["id"]))
        if over:
            raise RoleRefused(f"no role run starts: {over}")
        inputs = self._inputs(role, order, run, evidence)
        request = Request(role.key, access.model, _instruction(role), inputs)
        started = self.clock.now()
        ids = {r.id for r in found}
        role_run_id = new_record_id("RR", ids, started)
        review_id = new_record_id("REV", ids | {role_run_id}, started)

        def review_of(answer: Answer, when: datetime | None = None) -> dict[str, Any]:
            """The review record the answer would be: checked in its form before anything is written, written when it conforms."""
            return {"schema": "factory/review/1", "id": review_id, "created": _time(when or self.clock.now()), "by": "factory",
                    "role": role.key, "role_run": role_run_id, "task": evidence.data["task"], "run": run["id"],
                    "head": run["implementation_commit"], "evidence": evidence.id,
                    "findings": [{"severity": f.severity, "path": f.path, "text": f.text} for f in answer.findings],
                    "verdict": answer.verdict}

        answer, problems, texts = self._ask(request, review_of)
        ended = self.clock.now()
        return self._record(role_run_id, review_of(answer, ended), role, run, evidence, plan, access, request, answer, problems, texts, started, ended)

    def _ask(self, request: Request, review_of) -> tuple[Answer, list[str], list[str]]:
        """One answer, and after one that is no review, one corrected answer from the same model: the error goes back once,
        the form of the record included. Returns the last answer in the forms of the record, the problem of every answer, and
        every answer as text."""
        changed = changed_paths(request)
        answer = role_output.conform(self.adapter.answer(request), self.repo)
        problem = _review_problem(answer, changed, review_of)
        if problem is None:
            return answer, [], [answer.text]
        again = role_output.conform(self.adapter.answer(replace(request, previous=answer.text, correction=problem)), self.repo)
        again = replace(again, usage=role_output.summed_usage(answer.usage, again.usage))
        second = _review_problem(again, changed, review_of)
        return again, [problem, *([second] if second else [])], [answer.text, again.text]

    def _change(self, found: list[Record], run_id: str) -> tuple[dict, dict, Record, dict]:
        """The work order, the run record, the passed evidence of the head and the plan of the Implementer's run."""
        order = next((r.data for r in found if r.kind == "workorder" and r.data["run"] == run_id), None)
        run = next((r.data for r in found if r.kind == "run" and r.id == run_id), None)
        if order is None or run is None or run["outcome"] != "completed":
            raise RoleRefused(f"the run {run_id} has no completed change to review")
        head = run["implementation_commit"]
        evidence = next((r for r in found if r.kind == "evidence" and r.data["agent_run"] == run_id
                         and r.data["implementation_commit"] == head and r.data["result"] == "passed"), None)
        if evidence is None:
            raise RoleRefused(f"the change {head} of the run {run_id} has no passed evidence; a review follows a passed verification")
        plan_id = plan_module.plan_of_approval(found, order["starts_from"]["approval"])
        if plan_id is None:
            raise RoleRefused(f"the run {run_id} is not a run of a plan task; only plan tasks are reviewed")
        return order, run, evidence, plan_module.read_plan(self.repo, order["base_commit"], plan_id)

    def _inputs(self, role: roles.Role, order: dict, run: dict, evidence: Record) -> tuple[Input, ...]:
        """The inputs of the role's scope, built from the default branch, the task branch and the records; nothing else."""
        base, head, task_id = order["base_commit"], run["implementation_commit"], order["task"]
        builders = {
            "task": lambda: Input("task", task_id, self._show(base, f"tasks/{task_id}.yaml")),
            "tests": lambda: Input("tests", task_id, "".join(f"# {path}\n{self._show(head, path)}\n"
                                                             for path in read_task(self.repo, base, task_id)["acceptance_tests"])),
            "diff": lambda: Input("diff", f"{base}..{head}", self._git("diff", "--no-renames", base, head)),
            "evidence": lambda: Input("evidence", evidence.id, self._git("show", f"{evidence.commit}:{evidence.path}")),
            "dependency_files": lambda: Input("dependency_files", head, "".join(
                f"# {path}\n{self._show(head, path)}\n" for path in self._paths(head) if roles.DEPENDENCY_FILES.search(path))),
        }
        inputs = []
        for kind in role.reads:
            if kind not in builders:
                raise RoleRefused(f"the input {kind} of the {role.name} is not built yet")
            inputs.append(builders[kind]())
        for one in inputs:
            if SECRETS.search(one.text):
                raise RoleRefused(f"the input {one.kind} {one.ref} has the form of a secret; no role sees it")
        return tuple(inputs)

    def _record(self, role_run_id, review, role, run, evidence, plan, access, request, answer, problems, texts, started, ended) -> Performed:
        """The role run record, then the review the catalog lets the role write; an answer that is no review, also after the
        retry, leaves a failed role run whose answers are kept in the state of the human."""
        problem = problems[-1] if len(problems) == len(texts) else None   # every answer failed: the role run fails
        review_id = None if problem else review["id"]
        record = {"schema": "factory/role-run/1", "id": role_run_id, "created": _time(ended), "by": "factory",
                  "role": role.key, "plan": plan["id"], "task": evidence.data["task"], "run": run["id"],
                  "head": run["implementation_commit"], "adapter": self.adapter.describe(), "provider": access.provider,
                  "credential": access.credential, "model_requested": access.model, "model_reported": answer.model_reported,
                  "inputs": [{"kind": one.kind, "ref": one.ref, "state": one.state()} for one in request.inputs],
                  "outputs": [review_id] if review_id else [], "usage": answer.usage,
                  "started": _time(started), "ended": _time(ended),
                  "outcome": "failed" if problem else "completed", **({"reason": problem} if problem else {})}
        self._write(record, f"role-runs/{role_run_id}.yaml")
        if problem:
            kept = role_output.kept_sentence(role_run_id, texts, problems)
            return Performed(role_run_id, "failed", reason=problem, usage=answer.usage, model=answer.model_reported, kept=kept)
        self._write(review, f"reviews/{review_id}.yaml")
        return Performed(role_run_id, "completed", review_id, answer.verdict, usage=answer.usage, model=answer.model_reported)

    # ------------------------------------------------------------------ edges

    def _git(self, *args: str) -> str:
        done = subprocess.run([program("git"), "-C", str(self.repo), *args], stdin=subprocess.DEVNULL, capture_output=True)
        if done.returncode != 0:
            raise RoleRefused(f"git {args[0]} failed in the project repository: {done.stderr.decode('utf-8', 'replace').strip()}")
        return done.stdout.decode("utf-8", errors="replace")

    def _show(self, commit: str, path: str) -> str:
        return self._git("show", f"{commit}:{path}")

    def _paths(self, commit: str) -> list[str]:
        return self._git("ls-tree", "-r", "--name-only", commit).split()

    def _write(self, data: dict[str, Any], path: str) -> None:
        with tempfile.TemporaryDirectory(prefix="factory-role-") as tmp:
            file = Path(tmp) / "record.yaml"
            file.write_bytes(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))
            self.records.write_record(file, path, self.key)


def _instruction(role: roles.Role) -> str:
    return (f"You are the {role.name} of the factory: {role.purpose}. Read the inputs and answer with findings, each with a severity "
            f"({', '.join(SEVERITIES)}), the path of the diff it concerns or none, and a text, and with the verdict ok or "
            "changes_requested. Only a blocking finding requests changes. You approve nothing and change nothing.")


def changed_paths(request: Request) -> set[str]:
    """The paths the diff of the request touches: the only paths a finding may name."""
    diff = next((one.text for one in request.inputs if one.kind == "diff"), "")
    return {line[6:] for line in diff.splitlines() if line.startswith("+++ b/")}


def _review_problem(answer: Answer, changed: set[str], review_of=None) -> str | None:
    """Why the answer is no review: no verdict, a verdict or a severity outside the forms, a path outside the diff, a verdict
    that does not follow from the findings, or a review record (`review_of(answer)`) that does not conform to its format. Such
    an answer is sent back once and then recorded as a failed role run, never as a review."""
    if answer.verdict is None:
        return "the answer holds no verdict: it must be one object with the fields verdict and findings"
    if answer.verdict not in VERDICTS:
        return f"the verdict {answer.verdict!r} is not one of {', '.join(VERDICTS)}"
    for finding in answer.findings:
        if finding.severity not in SEVERITIES:
            return f"the severity {finding.severity!r} is not one of {', '.join(SEVERITIES)}"
        if finding.path != NO_PATH and finding.path not in changed:
            return f"the finding names {finding.path}, which the diff does not touch"
        if not finding.text.strip():
            return "a finding has no text"
    blocking = any(f.severity == "blocking" for f in answer.findings)
    if blocking != (answer.verdict == CHANGES_REQUESTED):
        return "the verdict is changes_requested exactly when a finding is blocking"
    form = form_problem(review_of(answer)) if review_of else None
    return f"the review does not conform to its format: {form}" if form else None


def _time(when: datetime) -> str:
    return when.strftime(_TIME)
