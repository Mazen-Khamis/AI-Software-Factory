"""Setting up and checking: the checks of `doctor`, the setup of a clone by `init`, and the check of `shipped`."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Callable

from factory import project_init, project_setup
from factory import role_runs, roles as roles_module, shell
from factory.application import guard, init_run, key_agent, portfolio as portfolio_module
from factory.application.config import NO_HUMAN_KEY
from factory.application.context import _time, Context, Result
from factory.application.errors import Environment, action, command
from factory.application.keys import _forbidden_credentials
from factory.application.recording import REMOTE
from factory.verification import GH_MINIMUM, GitHubError

from factory.application import seams

# The key of the assistant of the command center (SR-046, proposed), and the variable with which the coding agent on
# this machine bills the API when it is set (draft ADR-0012). `factory doctor` says whether each is set, nothing else.
ASSISTANT_KEY_VARIABLE, API_BILLING_KEY_VARIABLE = "FACTORY_ASSISTANT_API_KEY", "ANTHROPIC_API_KEY"
# A check of `doctor` whose detail starts so is a warning: it does not fail the command (decided on 5 Dec 2026).
WARNING = "warning: "
# The state of a check (FR-204). `off`: nothing is set and nothing needs it; `not_visible`: this call cannot look, which is no failure.
OK, FAILED, WARNED, OFF, NOT_VISIBLE = "ok", "failed", "warning", "off", "not_visible"
LOCAL_ONLY = "not asked: this check needs GitHub, and doctor ran with --local"
# The names of the checks that ask GitHub, or a remote.
GITHUB_LOGIN = "login of gh on GitHub"
RULES, LOCAL_MAIN = "rules of the project (github-and-ci.md, 8.3)", "local main is the one of origin (github-and-ci.md, 8.5)"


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


def doctor(context: Context, local: bool = False) -> Result:
    """Checks the environment and the project, one line per check. With `local` nothing is asked of GitHub.

    Every check says what it is about, its state and, unless it is `ok`, the step that fixes it (FR-204). Under `factory serve`
    no human key is visible (SR-055) and the path of no key is told; what such a call or a local one finds is not kept for the
    portfolio, because it is not the whole answer."""
    config, checks, served = context.config, [], os.environ.get(NO_HUMAN_KEY) == "1"

    def check(name: str, ok: bool, detail: str = "", about: str = "machine", fix: dict[str, str] | None = None, state: str | None = None) -> None:
        state = state or (FAILED if not ok else WARNED if detail.startswith(WARNING) else OK)
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "about": about, "state": state, "fix": None if state == OK else fix})

    def not_asked(name: str, about: str) -> None:
        check(name, True, LOCAL_ONLY, about, command(context.command("doctor")), NOT_VISIBLE)

    for tool, executable, arguments in (("git", "git", ("--version",)), ("gh", config.gh or "gh", ("--version",)),
                                        ("gitleaks", "gitleaks", ("version",))):
        found = seams.tool_version(executable, *arguments)
        detail = found or "cannot be run"
        if tool == "gh" and found:
            numbers = re.search(r"(\d+)\.(\d+)\.(\d+)", found)
            if not numbers or tuple(int(n) for n in numbers.groups()) < GH_MINIMUM:
                found, detail = None, f"{detail}; attestations need {'.'.join(map(str, GH_MINIMUM))} or later"
        check(tool, found is not None, detail, fix=action(f"install {tool}" + (f" {'.'.join(map(str, GH_MINIMUM))} or later" if tool == "gh" else "")))
    try:
        refused = guard.problem()
    except Environment as exc:
        refused = exc.text
    check("factory checkout clean on main", refused is None, refused or str(guard.FACTORY),
          fix=action(f"bring the factory checkout to a clean main, in its folder: {shell.in_words('git switch main')}, then {shell.in_words('git status')}"))
    for role, path in (("human", config.human_key), ("recording", config.recording_key)):
        name, present = f"{role} key present (not read)", bool(path) and Path(path).is_file()
        if served and role == "human":
            check(name, True, "not visible here: factory serve never holds the human key", "key", command(context.command("doctor")), NOT_VISIBLE)
            continue
        shown = "the configured path" if served and path else path
        check(name, present, shown if present else f"{shown or 'no path configured'}: no such file", "key",
              action(f"set FACTORY_{role.upper()}_KEY to the path of the {role} key"))
    for name, ok, detail in key_variable_checks():
        off = name.startswith(ASSISTANT_KEY_VARIABLE) and detail.startswith("not set")
        check(name, ok, detail, "model", action(f"set {ASSISTANT_KEY_VARIABLE} to an API key that has a spending limit, then start factory serve again"
                                               if off else f"remove the variable {API_BILLING_KEY_VARIABLE}"), OFF if off else None)
    for name, ok, detail in _role_credential_checks(context, hide_files=served):
        check(name, ok, detail, "model", action("set the variable the configuration names, or name another, then open a new terminal"))
    no_key_held, detail = key_agent.check(key_agent.ask())
    check("no key in an ssh-agent", True, detail if no_key_held else WARNING + detail, "key", action("take the keys out of the ssh-agent"))
    if local:
        not_asked(GITHUB_LOGIN, "github")
    else:
        ok, detail = _login_check(context)
        check(GITHUB_LOGIN, ok, detail, "github", command("gh auth login"))
    try:
        head = context.head
        check("project", True, f"{context.project.resolve()} at {head[:7]}", "project")
    except Environment as exc:
        head = None
        check("project", False, exc.text, "project", exc.next)
    if head is not None:
        shipped = project_setup.shipped_problems(context.project, "main", head)
        check("shipped files", not shipped, "; ".join(shipped), "shipped", command(context.command("ship")))
    if head is not None and local:
        not_asked(RULES, "verification")
        not_asked(LOCAL_MAIN, "project")
    elif head is not None:
        try:
            problems = [p for p in project_setup.check_project(context.project, context.github, head, context.clock).problems
                        if p not in shipped]
        except Environment as exc:
            problems = [exc.text]
        check(RULES, not problems, "; ".join(problems), "verification", command(context.command("init")))
        behind = project_setup.default_branch_problems(context.project, REMOTE, "main")
        check(LOCAL_MAIN, not behind, "; ".join(behind) or f"main at {head[:7]}", "project", command(context.command("pull")))

    failed = [c for c in checks if not c["ok"]]
    data = {"checks": checks, "failed": len(failed)}
    if not (local or served):
        portfolio_module.store_result(context.project, "doctor", "failed" if failed else "passed", _time(context.clock.now()),
                                      failed=[c["name"] for c in failed])
    if failed:
        text = f"{len(failed)} of {len(checks)} checks failed: {', '.join(c['name'] for c in failed)}"
        return Result("environment", data, action(f"repair: {failed[0]['name']} ({failed[0]['detail']})"),
                      {"code": "doctor_failed", "text": text})
    return Result("done", data, context.next_from_inbox())


def _login_check(context: Context) -> tuple[bool, str]:
    """Whether the login of `gh` answers, and the names of its scopes; never the login's token."""
    try:
        scopes = context.github.token_scopes()
    except Environment as exc:
        return False, exc.text
    except GitHubError as exc:
        return False, str(exc)
    return True, "answers; GitHub names no scopes for it" if scopes is None else f"answers; scopes: {', '.join(sorted(scopes)) or 'none'}"


def _role_credential_checks(context: Context, among: tuple[str, ...] | None = None, hide_files: bool = False) -> list[tuple[str, bool, str]]:
    """Whether the credential of every configured role, or of those `among` them, gives this process a key, as (name of the
    check, ok, detail); the value is read and never shown (SR-053; the acceptance of 15 Dec 2026, in which a window opened
    before the variable did not see it). With `hide_files` a credential that is the path of a file is not named."""
    checks = []
    for role_key, table in context.config.roles.items():
        credential = table.get("credential")
        if not credential or (among is not None and role_key not in among):
            continue
        role = roles_module.BY_KEY[role_key].name if role_key in roles_module.BY_KEY else role_key
        if role_runs.names_the_owner(credential, _forbidden_credentials(context)):
            problem = "names the owner's own key or login; a role never uses it"
        else:
            problem = role_runs.credential_problem(credential)
        named = "a key file" if hide_files and re.search(r"[\\/.]", credential) else credential
        checks.append((f"credential of the {role} ({named}, value not shown)", problem is None,
                       problem.replace(credential, named) if problem else "gives this process a key"))
    return checks


def _public_key(path: str | None) -> str | None:
    """The public part of a key, from the file `<path>.pub`; the private file is never opened (SR-048)."""
    if not path or not Path(f"{path}.pub").is_file():
        return None
    return Path(f"{path}.pub").read_text(encoding="utf-8", errors="replace").strip()


def _github_or_none(context: Context):
    """GitHub for the project, or None if the clone names no repository on GitHub. Asks GitHub nothing yet."""
    try:
        return context.github
    except Environment:
        return None


def init(context: Context, *, dry_run: bool, agent: str | None, confidentiality: str | None,
         confirm: Callable[[str], bool], present: Callable[[project_init.Plan, list[str], bool], None],
         readme: bytes | None = None) -> Result:
    """Set up a clone as a project: the plan, then every open step, each after a confirmation (FR-175, FR-176).

    Without --dry-run the guard comes first (ADR-0014, SR-048): nothing is read
    before it has passed. --dry-run reads only and may run from any install.
    The files of the factory are written and staged after one confirmation,
    committed with the human key (ssh-keygen asks the passphrase) and pushed
    after another; on a protected main they go through an owner branch and a
    pull request (ADR-0009). A file that exists is never replaced. The plan is
    made again after every step, so a repeated run finds what the run before
    it left and goes on from there. `confirm` asks the person a question; `present` shows the plan with the files written.
    `readme` is the README of a project that `factory project create` makes; one that exists stays.
    """
    if not dry_run:
        guard.require()
    inputs = project_init.Inputs(agent=agent, confidentiality=confidentiality,
                                 human_public_key=_public_key(context.config.human_key),
                                 recording_public_key=_public_key(context.config.recording_key), human_key=context.config.human_key, readme=readme)
    github = _github_or_none(context)
    made = project_init.plan(context.project, github, inputs, context.clock, context.config.repo)
    written: list[str] = []
    if not dry_run and made.files:
        if not seams.stdin_is_terminal():
            raise Environment("no_terminal", "init writes files only after a confirmation at a terminal; nothing was written",
                              action("run this command yourself, in a terminal, or look at the plan with --dry-run"))
        present(made, [], dry_run)
        if not confirm(f"Write {len(made.files)} files into {context.config.project_folder()} and stage them? [y/N]"):
            context.report.show("nothing was written")
            return Result("nothing_to_do", _init_data(context, made, dry_run, []), command(context.command("init")))
        try:
            written = project_init.write_missing(context.project, made.files, made.to_stage)
        except (PermissionError, RuntimeError) as exc:
            raise Environment("file_not_written", str(exc), command(context.command("init"))) from None
        made = project_init.plan(context.project, github, inputs, context.clock, context.config.repo)
    declined = None
    if not dry_run:
        made, declined = _perform_steps(context, made, github, inputs, confirm, present)
    present(made, written, dry_run)
    data = _init_data(context, made, dry_run, written)
    if declined is not None:
        context.report.show(f"stopped at the step {declined.id}: not confirmed; nothing after it was changed")
        return Result("done", data, command(context.command("init")))
    blocked = [step for step in made.steps if step.blocked]
    if blocked:
        return Result("refused", data, action(f"{blocked[0].id}: {blocked[0].diagnosis}"),
                      {"code": "init_blocked", "text": f"{len(blocked)} steps are blocked: {', '.join(s.id for s in blocked)}"})
    left = [step for step in made.steps if step.open]
    waiting = sorted((step for step in made.steps if step.waiting), key=lambda step: not step.work)   # the one with the owner's command first
    if not left and waiting:
        return Result("done", data, action(f"{waiting[0].id}: {waiting[0].diagnosis}"))
    if not left:
        return Result("done", data, context.next_from_inbox() if made.repository else None)
    if dry_run and made.files:
        return Result("done", data, command(context.command("init")))
    return Result("done", data, action(f"{left[0].id}: {left[0].work}" + (f" ({left[0].diagnosis})" if left[0].diagnosis else "")))


def _perform_steps(context: Context, made: project_init.Plan, github, inputs, confirm: Callable[[str], bool],
                   present: Callable[[project_init.Plan, list[str], bool], None]) -> tuple[project_init.Plan, project_init.Step | None]:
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
            outcome = init_run.perform(context, made, step, github, confirm, step.id in done)
        except init_run.NotKept as exc:
            raise Environment("init_not_confirmed_by_github", str(exc), command(context.command("init"))) from None
        except init_run.Stopped as exc:
            present(made, [], False)
            raise Environment("init_step_failed", str(exc), command(context.command("init"))) from None
        except init_run.Blocked as exc:
            return made.with_blocked(exc.step, str(exc)), None
        if outcome is None:
            return made, None
        if outcome is False:
            return made, step
        if isinstance(outcome, str):
            raise Environment("init_setting_kept", outcome, command(context.command("init")))
        done.append(step.id)
        made = project_init.plan(context.project, github, inputs, context.clock, context.config.repo)
    return made, None


def _init_data(context: Context, made: project_init.Plan, dry_run: bool, written: list[str]) -> dict[str, Any]:
    """What `factory init` answers; the result and its time are stored for the portfolio (FR-178)."""
    portfolio_module.store_result(context.project, "init", made.result, _time(context.clock.now()), dry_run=dry_run)
    return {"dry_run": dry_run, "repository": made.repository, "result": made.result,
            "plan": [step.as_dict() for step in made.steps], "written": written}


def shipped(context: Context, before: str, factory_commit: str, factory_repo: str | None = None) -> Result:
    """The check after shipped files were replaced by hand (ADR-0008, point 5). Reads only. `shown["lines"]` are its lines."""
    factory_repo = factory_repo or str(guard.FACTORY)
    results = shipped_checks(context.project, context.github, before, factory_repo, factory_commit)
    lines = shipped_lines(results)
    data = {"before": before, "factory": factory_commit,
            "checks": [{"name": name, "ok": bool(holds), "detail": detail} for name, holds, detail in results]}
    if all(holds for _, holds, _ in results):
        return Result("done", data, context.next_from_inbox(), shown={"lines": lines})
    failed = next(name for name, holds, _ in results if not holds)
    return Result("refused", data, action(f"repair: {failed}; then run this command again"),
                  {"code": "shipped_check_failed", "text": lines[-1]}, shown={"lines": lines})
