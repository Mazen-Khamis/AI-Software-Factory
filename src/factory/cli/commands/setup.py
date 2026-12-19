"""Setting up and checking: `factory init`, `factory doctor` and `factory shipped`."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from factory import project_init, project_setup
from factory import role_runs
from factory import roles as roles_module
from factory.application import guard, init_run, key_agent, portfolio as portfolio_module
from factory.application.errors import Environment, action, command
from factory.cli.output import Output
from factory.verification import GH_MINIMUM
from factory.cli.commands._shared import _forbidden_credentials, _time, REMOTE, Result, Session

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


def confirm(out: Output, question: str) -> bool:
    """Ask the person at the terminal one yes-or-no question. Only `yes` or `y` is a yes."""
    out.note(question)
    return input().strip().lower() in ("y", "yes")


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


# ------------------------------------------------------------------ reading

def doctor(session: Session, args) -> Result:
    """Checks the environment and the project, one line per check."""
    config, checks = session.config, []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for tool, executable, arguments in (("git", "git", ("--version",)), ("gh", config.gh or "gh", ("--version",)),
                                        ("gitleaks", "gitleaks", ("version",))):
        found = seams.tool_version(shutil.which(executable) or executable, *arguments)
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
        if not seams.stdin_is_terminal():
            raise Environment("no_terminal", "init writes files only after a confirmation at a terminal; nothing was written",
                              action("run this command yourself, in a terminal, or look at the plan with --dry-run"))
        _show_plan(session, made, [], args.dry_run)
        if not seams.confirm(session.out, f"Write {len(made.files)} files into {session.config.project_folder()} and stage them? [y/N]"):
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
        if not seams.stdin_is_terminal():
            raise Environment("no_terminal", f"the step {step.id} needs a confirmation at a terminal; nothing more was changed",
                              action("run this command yourself, in a terminal, or look at the plan with --dry-run"))
        try:
            outcome = init_run.perform(session, made, step, github, lambda question: seams.confirm(session.out, question), step.id in done)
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
