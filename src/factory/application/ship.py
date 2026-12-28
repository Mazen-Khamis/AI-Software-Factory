"""`factory ship`: the owner's exception of ADR-0008, point 5, as one command in the owner's own window.

The steps are those of github-and-ci.md, 8.6, and nothing else: the shipped files of a merged commit of the factory as
one commit signed with the human key, one setting lifted, the push, the setting set again, the check of `factory shipped`.

What can fail before the setting is lifted is tried before it: the commit is made with Git plumbing (no file and no
branch of the clone moves), judged by the checks of `factory shipped` as if it were pushed, and its push is rehearsed.
From the moment the lift is sent until the setting is read back as set, nothing is asked, printed or raised: Ctrl+C is
noted and answered afterwards. No state is kept: a repeated run finds on GitHub and in the clone what the run before left.
"""

from __future__ import annotations

import os
import re
import signal
import time
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from factory import draft, project_setup, shell
from factory.application import guard, seams
from factory.application.alone import alone, ports_served, AT_WORK, RUNS, SHIP
from factory.application.answer import translate
from factory.application.config import NO_HUMAN_KEY
from factory.application.context import Context, Result
from factory.application.errors import CommandError, Environment, PlatformProblem, Refused, action, command
from factory.application.setup import shipped_checks, shipped_lines
from factory.project_publish import REMOTE, NotPlain, PublishError, PushEnded, forward, origin_protocols, push_commit, require_plain_clone
from factory.project_setup import _git
from factory.records_branch import WriteRefused

MAIN = "main"
SETTING = '"Do not allow bypassing the above settings"'
SHIPPED_FOLDER = "src/factory/project_files/"
WORKFLOWS = ".github/workflows/"
MESSAGE = "Ship the files of the factory (ADR-0008)\n\nFactory commit: {factory}\nHead before: {before}\n"
SHIPPED_BY = re.compile(MESSAGE.replace("(", r"\(").replace(")", r"\)").format(factory="([0-9a-f]{40})", before="([0-9a-f]{40})"))
PULL_IS_YOURS = "Nothing was changed; the next command is yours to run, and it moves the branch"
NOTHING_DONE = "this run pushed nothing and did not lift the protection of main"
ADD_SCOPE = "gh auth refresh -h github.com -s workflow"
WINDOW = 120                                   # seconds the setting may be lifted (SR-057)
SET_AGAIN = 40                                 # of them, kept for the end of a push that hangs (5) and the call that sets it again (30)
PAUSES = (0, 2, 5, 10, 20)                     # seconds before each attempt to set the protection again


@dataclass(frozen=True)
class Shipment:
    """What one run brings into the project: the files that differ, from one commit of the factory onto one head."""
    before: str
    factory: str
    files: dict[str, bytes]
    new: frozenset[str]                        # those of `files` the project does not have yet
    warnings: tuple[str, ...] = ()


class _AsIfPushed:
    """GitHub as it would answer with the commit on main, so that the checks of `factory shipped` judge it before the push."""

    def __init__(self, github, commit: str) -> None:
        self.repository, self.branch_protection = github.repository, github.branch_protection
        self.branch = lambda name: {"sha": commit}


def ship(context: Context, *, dry_run: bool, confirm: Callable[[str], bool]) -> Result:
    """Ship the files of the factory into the project, or show with `dry_run` what a run would do.

    No other process of the factory works on the project meanwhile. A protection that was left lifted comes first: it is set
    again also while a server runs, or a run or a plan is followed."""
    _owner_present(dry_run)
    try:
        with _no_other(context, SHIP, dry_run):
            try:
                with _naming(NOTHING_DONE):
                    _require_protection(context, dry_run, confirm)
                    _require_no_server(dry_run)
            except KeyboardInterrupt:
                return _interrupted(context, {}, NOTHING_DONE)
            with _no_other(context, RUNS, dry_run):
                return _ship(context, dry_run, confirm)
    except Refused as exc:
        if exc.code != AT_WORK:
            raise
        raise Refused(AT_WORK, f"{exc.text}. {NOTHING_DONE}", exc.next) from None


@contextmanager
def _naming(left: str) -> Iterator[None]:
    """An error that does not know of `ship`, as when GitHub does not answer, also says what this run leaves (SR-057)."""
    try:
        yield
    except CommandError:
        raise
    except Exception as exc:
        error = translate(exc)
        raise type(error)(error.code, f"{error.text}. {left}", error.next, error.data) from exc


def _require_no_server(dry_run: bool) -> None:
    """Asked at the start, and again before the lift: a server may start while the passphrase is typed."""
    ports = [] if dry_run else ports_served()
    if ports:
        raise Refused("server_running", f"factory serve runs on this machine (port {', '.join(map(str, ports))}), and factory ship works "
                      f"only while no server does. {NOTHING_DONE}",
                      action("press Ctrl+C in the window of the server, wait until it has ended, then run the same command again"))


def _no_other(context: Context, work: str, dry_run: bool):
    return nullcontext() if dry_run else alone(context, work)


def _ship(context: Context, dry_run: bool, confirm: Callable[[str], bool]) -> Result:
    try:
        with _naming(NOTHING_DONE):
            prepared = _prepare(context, dry_run, confirm)
    except KeyboardInterrupt:
        return _interrupted(context, {}, NOTHING_DONE)
    if isinstance(prepared, Result):
        return prepared
    shipment, commit = prepared
    stopped = _publish(context, shipment, commit)
    if stopped is not None:
        return stopped
    left = f"the commit {commit} is on main and the protection is set again; only the check is missing"
    try:
        with _naming(left):
            return _finish(context, shipment, commit)
    except KeyboardInterrupt:
        return _interrupted(context, _data(context, shipment, commit, pushed=True), left)


def _interrupted(context: Context, data: dict[str, Any], left: str) -> Result:
    return Result("interrupted", data, command(context.command("ship")), {"code": "interrupted", "text": f"interrupted: {left}."})


def _data(context: Context, shipment: Shipment, commit: str | None = None, *, dry_run: bool = False, pushed: bool = False,
          protected: bool = True, checks=()) -> dict[str, Any]:
    return {"dry_run": dry_run, "repository": context.name, "before": shipment.before, "factory": shipment.factory,
            "files": [{"path": path, "change": "new" if path in shipment.new else "changed"} for path in shipment.files],
            "warnings": list(shipment.warnings), "commit": commit, "pushed": pushed, "protected": protected,
            "checks": [{"name": name, "ok": bool(holds), "detail": detail} for name, holds, detail in checks]}


# ------------------------------------------------------- before anything is lifted

def _prepare(context: Context, dry_run: bool, confirm: Callable[[str], bool]) -> Result | tuple[Shipment, str]:
    """Everything that can be refused, and the signed commit. Returns the shipment and its commit, or the result of a run
    that ends here."""
    shipment = _observe(context)
    if not shipment.files:
        return _nothing_differs(context, shipment, dry_run)
    _show(context, shipment)
    if dry_run:
        context.report.note("a dry run: nothing was changed")
        return Result("done", _data(context, shipment, dry_run=True), command(context.command("ship")))
    commit = _signed_commit(context, shipment)
    if not confirm(f"Lift {SETTING} of {MAIN} on {context.name}, push {commit[:7]}, and set it again at once? [y/N]"):
        context.report.note("not confirmed: nothing was pushed and no setting was changed")
        return Result("nothing_to_do", _data(context, shipment), command(context.command("ship")))
    _require_no_server(dry_run)
    return shipment, commit


def _owner_present(dry_run: bool) -> None:
    """ADR-0008: the owner alone, on their own machine. Never the server, never a process without a person."""
    if os.environ.get(NO_HUMAN_KEY) == "1":
        raise Environment("not_the_owner", f"this process runs under factory serve ({NO_HUMAN_KEY}=1); only the owner ships, in a "
                          "terminal of their own. Nothing was changed", action("run this command yourself, in your terminal"))
    guard.require()
    if not dry_run and not seams.stdin_is_terminal():
        raise Environment("no_terminal", "factory ship runs only with a person at the terminal; nothing was changed",
                          action("run this command yourself, in a terminal, or look at the plan with --dry-run"))


def _require_protection(context: Context, dry_run: bool, confirm: Callable[[str], bool]) -> None:
    """The rule of main is complete. A setting an earlier run left lifted is set again first, after a confirmation."""
    rule = context.github.branch_protection(MAIN)
    if rule is not None and not _holds_for_administrators(rule):
        lifted = (f"the protection of {MAIN} on {context.name} is already lifted ({SETTING} is off): an earlier run or a change "
                  "by hand left it so")
        context.report.note(f"{lifted}. By hand it is set again with: {shell.in_words(_set_again_command(context))}")
        try:
            agreed = not dry_run and confirm("Set it again now? [y/N]")
        except (KeyboardInterrupt, EOFError):  # no answer: what counts is that it is still lifted
            agreed = False
        if not agreed:
            raise Refused("protection_lifted", f"{lifted}. This run changed nothing. Set it again at {_settings_page(context)}, "
                          "or with the next command", command(_set_again_command(context)))
        with _interruptions_noted():
            set_again = _set_again(context)
        if not set_again:
            raise _still_lifted(context, "this run pushed nothing", {})
        context.report.note(f"set again, and read back from GitHub. Look at what reached {MAIN} while it was lifted: "
                            + shell.in_words(context.git_command("log --show-signature -5")))
        rule = context.github.branch_protection(MAIN)
    problems = project_setup.protection_rule_problems(rule, MAIN)
    if problems:
        raise Refused("protection_incomplete", f"{'; '.join(problems)}. Nothing was shipped", command(context.command("init")))


def _holds_for_administrators(rule: dict[str, Any]) -> bool:
    return (rule.get("enforce_admins") or {}).get("enabled") is True


def _observe(context: Context) -> Shipment:
    """Both repositories as they must be, and the files that differ. Reads only."""
    if _git(guard.FACTORY, "remote", "get-url", REMOTE).returncode != 0:
        raise Refused("factory_not_merged", f"the factory checkout {guard.FACTORY} has no remote {REMOTE}, so nothing shows that its "
                      "commit is merged. Nothing was changed", action("use the factory from a clone of its repository"))
    problems = project_setup.default_branch_problems(guard.FACTORY, REMOTE, MAIN, origin_protocols())
    if problems:
        raise Refused("factory_not_merged", f"the files come from a merged commit of the factory only: {'; '.join(problems)}. "
                      f"{PULL_IS_YOURS}", command(shell.line("git -C", str(guard.FACTORY), f"pull --ff-only {REMOTE} {MAIN}")))
    try:
        require_plain_clone(context.project, context.name)                   # before origin is asked, which would follow it too
    except PublishError as exc:
        raise Refused("clone_configuration", f"{exc}. Nothing was changed",
                      _put_right(context, context.command("ship"))) from None
    problem = guard._common().checkout_problem(context.project)
    if problem:
        raise Refused("project_not_clean", f"the clone of the project {context.config.project_folder()}: {problem}. Nothing was changed",
                      command(context.git_command("status")))
    problems = project_setup.default_branch_problems(context.project, REMOTE, MAIN, origin_protocols())
    if problems:
        raise Refused("main_not_current", f"{'; '.join(problems)}. {PULL_IS_YOURS}",
                      command(context.git_command(f"pull --ff-only {REMOTE} {MAIN}")))
    before, factory = context.head, _commit_of(guard.FACTORY)
    on_github = context.github.branch(MAIN)["sha"]
    if on_github != before:
        raise Refused("repository_differs", f"{MAIN} of {context.name} on GitHub is at {on_github}, not at {before} as {REMOTE} of the "
                      "clone: the clone belongs to another repository. Nothing was changed", action("name the right clone with --project"))
    files, new = _differing_files(context.project, before, factory)
    held = [path for path in files if _is_held(Path(context.project) / path)]
    if held:
        raise Environment("file_held", f"another program holds {', '.join(held)}, or the file is read-only; Git could not replace it "
                          "in the clone. Nothing was changed", action("close the program that holds the file, then run the same command again"))
    return Shipment(before, factory, files, new, _scope_warning(context, files))


def _put_right(context: Context, then: str) -> dict[str, str]:
    return action(f"put it right with {shell.in_words(context.git_command('config --local --edit'))}, then run {shell.in_words(then)}; "
                  f"a setting that you need belongs into your own configuration, {shell.in_words('git config --global --edit')}")


def _commit_of(repo: Path | str) -> str:
    return _git(repo, "rev-parse", f"refs/heads/{MAIN}").stdout.decode().strip()


def _differing_files(project: Path | str, before: str, factory: str) -> tuple[dict[str, bytes], frozenset[str]]:
    """The shipped files of the commit of the factory that the project has otherwise or not at all, byte for byte from Git:
    a working folder may hold other line endings."""
    files, new = {}, set()
    for line in _git(guard.FACTORY, "ls-tree", "-r", factory, "--", SHIPPED_FOLDER).stdout.decode("utf-8").splitlines():
        meta, _, source = line.partition("\t")
        blob, path = meta.split()[2], source.removeprefix(SHIPPED_FOLDER)
        there = _git(project, "rev-parse", "--verify", "--quiet", f"{before}:{path}")
        if there.stdout.decode().strip() != blob:
            files[path] = _git(guard.FACTORY, "cat-file", "blob", blob).stdout
            if there.returncode != 0:
                new.add(path)
    return files, frozenset(new)


def _is_held(file: Path) -> bool:
    try:
        with file.open("r+b"):
            return False
    except FileNotFoundError:
        return False
    except PermissionError:                    # Windows: another program has the file open
        return True


def _scope_warning(context: Context, files: dict[str, bytes]) -> tuple[str, ...]:
    """GitHub refuses a push that changes a workflow with a token without the scope `workflow`. Git may use another
    credential than gh, so this is a warning and no refusal."""
    scopes = context.github.token_scopes() if any(path.startswith(WORKFLOWS) for path in files) else None
    if scopes is None or "workflow" in scopes:
        return ()
    return ("a workflow file is among them, and your gh login lacks the scope workflow: GitHub refuses the push if Git uses this "
            f"login. To add it: {shell.in_words(ADD_SCOPE)}",)


def _nothing_differs(context: Context, shipment: Shipment, dry_run: bool) -> Result:
    """Nothing to ship. If main is the commit of an earlier run, that run may have ended before its check: it is made now."""
    shown = _git(context.project, "log", "-1", "--format=%P%n%B", shipment.before).stdout.decode("utf-8", errors="replace")
    parents, _, message = shown.partition("\n")
    named = SHIPPED_BY.fullmatch(message.rstrip("\n") + "\n")
    if named and parents == named.group(2):
        context.report.note(f"every shipped file is current; {MAIN} is the commit of an earlier factory ship, and this is its check")
        earlier = Shipment(before=named.group(2), factory=named.group(1), files={}, new=frozenset())
        return _checked(context, earlier, shipment.before, dry_run)
    context.report.note(f"nothing to ship: every shipped file on {MAIN} is the one of the factory at {shipment.factory}")
    return Result("nothing_to_do", _data(context, shipment, dry_run=dry_run), command(context.command("inbox")))


def _show(context: Context, shipment: Shipment) -> None:
    say = context.report.note
    say(f"repository: {context.name}")
    say(f"head before: {shipment.before}")
    say(f"commit of the factory: {shipment.factory}")
    for path in shipment.files:
        say(f"  {'new    ' if path in shipment.new else 'changed'}  {path}")
    for warning in shipment.warnings:
        say(f"Warning: {warning}")
    say("the steps (ADR-0008, point 5):")
    say(f"  1. one commit on {MAIN} with exactly these {len(shipment.files)} files, signed with your human key and checked before anything is lifted")
    say(f"  2. after your confirmation, lift {SETTING} of {MAIN}, and nothing else")
    say("  3. push the commit")
    say("  4. set the setting again at once, and read it back")
    say("  5. the check of factory shipped")


def _signed_commit(context: Context, shipment: Shipment) -> str:
    """The commit, signed, judged by the checks of `factory shipped`, and its push rehearsed. No branch and no file moves."""
    key, untouched = context.config.key("human"), "Nothing was pushed and no setting was changed"
    try:
        principal = context.records.principal_of(key)
    except WriteRefused as exc:
        raise Refused("key_not_on_list", f"{exc}. {untouched}", action("name the human key of this project with --human-key")) from None
    if not principal.endswith("@role-human"):
        raise Refused("key_not_human", f"the key {key} is the one of {principal}, not a human key. {untouched}",
                      action("name the human key of this project with --human-key"))
    context.report.note(f"signing the commit with the human key {key} (ssh-keygen may ask for the passphrase)")
    try:
        tree = draft._tree_with(context.project, shipment.before, dict(shipment.files))
        commit = draft._sign(context.project, tree, shipment.before,
                             MESSAGE.format(factory=shipment.factory, before=shipment.before), key, principal)
    except draft.DraftError as exc:
        raise Refused("signature_failed", f"{exc}. {untouched}") from None
    judged = _judge(context, shipment, commit, _AsIfPushed(context.github, commit))
    failed = [f"{name}: {detail}" for name, holds, detail in judged if not holds]
    if failed:
        raise Refused("commit_refused", f"the commit {commit} would not pass the check: {'; '.join(failed)}. {untouched}")
    try:
        push_commit(context.project, commit, MAIN, context.name, rehearse=True)
    except PublishError as exc:
        raise Refused("push_not_possible", f"the rehearsal of the push failed: {exc}. {untouched}",
                      action(f"make a push from this clone work without a question, then run {shell.in_words(context.command('ship'))} "
                             f"again: over HTTPS sign in with {shell.in_words('gh auth login')}, then "
                             f"{shell.in_words('gh auth setup-git')}; over SSH load the key into your agent, so that "
                             "the passphrase is not asked. While the protection is lifted, nothing may ask")) from None
    context.report.note(f"committed {commit}, signed by {principal}; it would pass the check, and its push was rehearsed")
    return commit


def _judge(context: Context, shipment: Shipment, commit: str, github) -> list[tuple[str, bool, str]]:
    return shipped_checks(context.project, github, shipment.before, guard.FACTORY, shipment.factory)


# ------------------------------------------------ while the protection is lifted

@contextmanager
def _interruptions_noted() -> Iterator[list[int]]:
    """Ctrl+C, Ctrl+Break and a request to end are noted and raise nothing until the block ends. The programs started in the
    block run apart from the terminal and do not get them; the push is ended by what is noted here."""
    noted: list[int] = []
    numbers = [getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP") if hasattr(signal, name)]
    handlers = {number: signal.signal(number, lambda received, frame: noted.append(received)) for number in numbers}
    try:
        yield noted
    finally:
        for number, handler in handlers.items():
            signal.signal(number, handler)


def _publish(context: Context, shipment: Shipment, commit: str) -> Result | None:
    """Lift, push, set again. None if the commit is on main and the protection was read back as set; the result of an
    interruption, if there was one; every other end raises. The push is ended early enough that the setting can be set again
    within WINDOW."""
    problem, unknown = None, False             # unknown: the push may have arrived, or arrive yet
    context.report.note(f"lifting, pushing, setting again: keep this window open until it says that {MAIN} is protected again")
    with _interruptions_noted() as interrupted:
        until = time.monotonic() + WINDOW - SET_AGAIN
        try:
            context.github.set_enforce_admins(MAIN, False)
            if not interrupted:
                push_commit(context.project, commit, MAIN, context.name, stop=lambda: bool(interrupted), until=until)
                unknown = True
        except BaseException as exc:           # whatever it was, also an unclear answer to the lift: the setting comes first
            problem, unknown = str(exc) or type(exc).__name__, isinstance(exc, PushEnded)
        set_again = _set_again(context)
        pushed = _is_on_main(context, commit, expected=unknown)
    if pushed:
        left = f"the commit {commit} is on {MAIN}"
    elif pushed is None:
        left = f"whether the commit {commit} reached {MAIN} could not be read from GitHub"
    else:
        left = (f"{MAIN} is still at {shipment.before}: " + ("GitHub does not show the commit; should it arrive yet, the next run finds it"
                                                             if unknown else "the commit was not pushed"))
    data = _data(context, shipment, commit, pushed=bool(pushed), protected=set_again)
    if not set_again:
        raise _still_lifted(context, left + (f" ({problem})" if problem else ""), data)
    context.report.note(f"{MAIN} is protected again, read back from GitHub")
    if interrupted:
        return _interrupted(context, data, f"{left}, and the protection is set again")
    if not pushed:
        raise Refused("not_shipped", f"{problem or 'GitHub does not show the commit'}. {left}. The protection is set again",
                      command(ADD_SCOPE if "`workflow` scope" in (problem or "")
                              else context.command("ship")), data)
    return None


def _set_again(context: Context) -> bool:
    """Set the one setting again and read it back; tried several times, because a lifted protection must not stay."""
    for pause in PAUSES:
        seams.sleep(pause)
        try:
            context.github.set_enforce_admins(MAIN, True)
        except Exception:                      # an unclear answer: what counts is what is read back
            pass
        try:
            if _holds_for_administrators(context.github.branch_protection(MAIN) or {}):
                return True
        except Exception:
            pass
    return False


def _is_on_main(context: Context, commit: str, expected: bool) -> bool | None:
    """Whether GitHub shows the commit as the head of main; None if it does not answer. An `expected` one may take a moment."""
    found = None
    for pause in PAUSES[:3] if expected else PAUSES[:1]:
        seams.sleep(pause)
        try:
            found = context.github.branch(MAIN)["sha"] == commit
        except Exception:                      # nothing may keep the state of the protection from being said
            found = None
        if found:
            break
    return found


def _settings_page(context: Context) -> str:
    return f"https://github.com/{context.name}/settings/branches"


def _set_again_command(context: Context) -> str:
    return shell.line(f"gh api --method POST repos/{context.name}/branches/{MAIN}/protection/enforce_admins")


def _still_lifted(context: Context, left: str, data: dict[str, Any]) -> PlatformProblem:
    """The error whose text and next step are the last lines on the screen: the page and the command that end it by hand."""
    return PlatformProblem("protection_still_lifted", f"{left}.\nTHE PROTECTION OF {MAIN} IS STILL LIFTED: GitHub did not confirm that it "
                           f"is set again after {len(PAUSES)} attempts. Set it by hand now, with the next command, or in the browser: "
                           f"the rule of {MAIN}, tick {SETTING}, Save changes:\n{_settings_page(context)}",
                           command(_set_again_command(context)), data)


# ------------------------------------------------------------------ afterwards

def _finish(context: Context, shipment: Shipment, commit: str) -> Result:
    """The check, and the local main moved to the commit, as `git pull --ff-only` would."""
    result = _checked(context, shipment, commit)
    try:
        forward(context.project, commit, context.name)
    except PublishError as exc:
        if result.outcome == "done":
            pull = context.git_command(f"pull --ff-only {REMOTE} {MAIN}")        # it would run a filter of the clone
            return Result("environment", result.data, _put_right(context, pull) if isinstance(exc, NotPlain) else command(pull),
                          {"code": "local_main_behind", "text": f"the files are shipped and checked, but {exc}. The factory works on "
                           "this project again when the local main is the one of origin"})
    return result


def _checked(context: Context, shipment: Shipment, commit: str, dry_run: bool = False) -> Result:
    results = _judge(context, shipment, commit, context.github)
    lines = shipped_lines(results)
    for line in (f"head before: {shipment.before}", f"commit of the factory: {shipment.factory}", *lines):
        context.report.note(line)
    data = _data(context, shipment, commit, dry_run=dry_run, pushed=True, protected=results[-1][1], checks=results)
    if not all(holds for _, holds, _ in results):
        failed = next(name for name, holds, _ in results if not holds)
        return Result("refused", data, action(f"repair: {failed}; then run {shell.in_words(context.command('ship'))} again, which makes this check again"),
                      {"code": "shipped_check_failed", "text": lines[-1]})
    context.report.note("the commit changed the frame state: every task and every plan needs a new approval of its states before its "
                        "next start, and a pull request that was open before is no longer up to date")
    if any(path.startswith(WORKFLOWS) for path in shipment.new):
        return Result("done", data, command(context.command("init")))          # it adds the event policy of the new workflow (7.3)
    return Result("done", data, command(context.command("inbox")))
