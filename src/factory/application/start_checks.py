"""What must hold before `factory serve --session` asks for the passphrase (issue #140): the checks of `factory doctor` without
which a plan started from the browser would stop later, for every project at once, each with what lifts it.

The checks themselves are doctor's; this module only says when they refuse the start and what the human does then. It
changes nothing in a project but the remote-tracking branch `origin/main`, and that only when main is not the one of origin.
"""

from __future__ import annotations

from dataclasses import dataclass

from factory import project_setup, role_runs, roles as roles_module, shell
from factory.application import seams
from factory.application.config import config_file
from factory.application.context import Context
from factory.application.errors import CommandError, Environment, action
from factory.application.keys import _person_present
from factory.application.recording import REMOTE, adapter_name
from factory.application.setup import _role_credential_checks

MAIN = "main"
READING_ONLY = "factory serve without --session starts all the same: it reads"


@dataclass(frozen=True)
class Problem:
    """One check that failed, and what lifts it."""
    text: str
    lift: str


def require(contexts: list[Context]) -> None:
    """Refuses the start with every problem of every project. The guard and the terminal come first, as before every
    operation with the human key; no key is asked for here."""
    _person_present("human")
    found = [(context, problems_of(context)) for context in contexts]
    failed = [(context, problems) for context, problems in found if problems]
    if not failed:
        return
    lines = []
    for context, problems in failed:
        lines.append(f"{context.config.project_folder()}:")
        lines += [f"  - {problem.text}\n    lift it: {problem.lift}" for problem in problems]
    count = sum(len(problems) for _, problems in failed)
    raise Environment("start_checks_failed", f"{count} {'check' if count == 1 else 'checks'} failed; the server was not started, "
                      "the passphrase was not asked and no session was opened\n" + "\n".join(lines) + f"\n{READING_ONLY}",
                      action(f"lift what is named above, then run this command again; first: {failed[0][1][0].lift}"))


def problems_of(context: Context) -> list[Problem]:
    """What keeps one project from the start of a server with a session; empty if nothing does."""
    problems = role_key_problems(context)
    try:
        head = context.head
        _note_missing_reviewer(context, head)
    except CommandError as exc:
        step = exc.next or {}
        return [Problem(exc.text, shell.step_in_words(step) or shell.in_words("factory doctor")), *problems]
    apart = project_setup.default_branch_problems(context.project, REMOTE, MAIN)
    if apart:
        problems.append(Problem("; ".join(apart), _bring_together(context)))
    shipped = project_setup.shipped_problems(context.project, MAIN, head)
    if shipped:
        problems.append(Problem("; ".join(shipped), ("bring main and origin together first, then look again; if it stays: " if apart else "")
                                + "replace the shipped files as github-and-ci.md, section 8.6, says; or, if the project already has "
                                  "the files of a newer factory, update this factory"))
    return problems


def role_key_problems(context: Context) -> list[Problem]:
    """The reviewing roles whose table in the configuration gives this process no key: every review of a plan would fail.
    A role without a table is no problem here, and the test adapter needs no key, as in `plan run`."""
    problems = []
    for key in roles_module.REVIEWING_ROLES:
        table = context.config.roles.get(key)
        if not table or not roles_module.BY_KEY[key].built:
            continue
        try:
            access = role_runs.access_for(key, table, "")
        except role_runs.RoleRefused as exc:
            problems.append(Problem(str(exc), f"correct the table [roles.{key}] in {config_file()}"))
            continue
        if access.provider == seams.TEST_ADAPTER:
            continue
        problems += [Problem(f"{name}: {detail}", f"set the variable, or write the file, that credential names in [roles.{key}] of "
                             f"{config_file()}, with a key of the role's own; then run this command in a window opened after that")
                     for name, ok, detail in _role_credential_checks(context, (key,)) if not ok]
    return problems


def note_role_keys(context: Context) -> None:
    """For a server without a session, which reads and starts all the same: a plan can be started from it, so what its reviews
    would lack is said. Origin is not asked."""
    for problem in role_key_problems(context):
        context.report.note(f"Warning: {problem.text}; a plan would stop at its start. To lift it: {problem.lift}", "yellow")


def _note_missing_reviewer(context: Context, head: str) -> None:
    """Every plan needs the Reviewer, a single task does not: a project without the table starts, and hears it now."""
    if not context.config.roles.get("reviewer") and adapter_name(context, head) != seams.TEST_ADAPTER:
        context.report.note(f"Warning: {context.config.project_folder()}: the configuration has no table [roles.reviewer]; a single "
                            "task runs without it, a plan would wait at its first review", "yellow")


def _bring_together(context: Context) -> str:
    """What brings the local main and the one of origin together, after a fetch. The start never pulls by itself: the folder is
    the human's working copy, and what main holds is what the session would sign for."""
    def git(*words: str):
        return project_setup._git(context.project, *words)
    if git("fetch", "--quiet", REMOTE, f"+refs/heads/{MAIN}:refs/remotes/{REMOTE}/{MAIN}").returncode != 0:
        return (f"see that this machine reaches {REMOTE} and may read it: {shell.in_words(context.git_command(f'fetch {REMOTE} {MAIN}'))} shows why "
                "it does not")
    ahead, behind = map(int, git("rev-list", "--left-right", "--count", f"{MAIN}...{REMOTE}/{MAIN}").stdout.split())
    if ahead:
        return (f"main has {ahead} commit(s) that {REMOTE} does not have" + (f", and lacks {behind}" if behind else "") + "; "
                f"{shell.in_words(context.git_command(f'log --oneline {REMOTE}/{MAIN}..{MAIN}'))} lists them. Bring them to {REMOTE} through a pull "
                f"request, or keep them on a branch of their own, until main is the one of {REMOTE}")
    if git("symbolic-ref", "--quiet", "--short", "HEAD").stdout.decode().strip() == MAIN:
        return shell.in_words(context.git_command(f"pull --ff-only {REMOTE} {MAIN}"))
    return shell.in_words(context.git_command(f"fetch {REMOTE} {MAIN}:{MAIN}"))
