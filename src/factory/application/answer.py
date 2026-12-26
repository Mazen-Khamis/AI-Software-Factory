"""How an operation ends: its outcome, its next step and its error, and the JSON form of command-line.md, section 5.

The command line and the command center both end an operation here, so that an answer of the command center is the
answer `factory … --json` gives for the same operation.
"""

from __future__ import annotations

from typing import Any, Callable

from factory import shell
from factory.application import views
from factory.application.context import Context, Result
from factory.application.errors import CommandError, Environment, PlatformProblem, Refused, action, command
from factory.application.scrub import scrubbed

SCHEMA = "factory/cli/1"
# the next step of an outcome that names none itself
NEXT_AFTER = {
    "refused": lambda label: action("lift what the refusal names, then run the same command again"),
    "usage": lambda label: command(f"factory {label} --help" if label else "factory --help"),
    "environment": lambda label: command("factory doctor"),
    "platform": lambda label: action("try the same command again; it repeats nothing that was done"),
}
NOT_SIGNED = "the commit could not be signed"          # how the records branch starts its refusal of a signature


def translate(exc: Exception) -> CommandError:
    """An error of the core as an error of an operation, with the outcome of its kind."""
    from factory.adapters import UnknownAdapter
    from factory.merge import ChangeRefused
    from factory.merge_rule import GitHubError
    from factory.records import RecordError
    from factory.records_branch import PushFailed, RecordsInvalid, WriteRefused
    from factory.status import ArtifactError, ProjectRefused

    text = str(exc)
    if isinstance(exc, CommandError):
        return exc
    if isinstance(exc, (GitHubError, ConnectionError)):
        if "could not be run: FileNotFoundError" in text or "could not be run: PermissionError" in text:
            return Environment("tool_missing", f"the command line of GitHub cannot be run: {text}",
                               action("install gh 2.102.0 or later, or name it with --gh or FACTORY_GH"))
        return PlatformProblem("github_error", f"GitHub did not answer as expected: {text}",
                               action("try the same command again; it repeats nothing that was done"))
    if isinstance(exc, PushFailed):
        return PlatformProblem("push_failed", f"the records branch could not be pushed: {text}",
                               action("try the same command again; what is written locally is pushed then"))
    if isinstance(exc, RecordsInvalid):
        return Refused("records_invalid", f"the records branch is not valid: {text}",
                       action("nothing is written until the records branch is valid again: look at the commit the refusal "
                              "names, and bring the local branch back to the one of the remote"))
    if isinstance(exc, WriteRefused):
        if text.startswith(NOT_SIGNED):
            return Refused("signature_failed", f"the record was not signed, and nothing was written: {text}")
        return Refused("write_refused", f"the record was not written: {text}",
                       action("correct what the refusal names (the key, its role, or the record), then run the same command again"))
    if isinstance(exc, RecordError):
        return Refused("record_invalid", f"a record does not conform to its format: {text}",
                       action("correct the file the refusal names, then run the same command again"))
    if isinstance(exc, ArtifactError):
        return Refused("artifact_invalid", f"an artifact of the project is missing or does not conform: {text}",
                       action("correct the file the refusal names on the default branch of the project (an owner change), "
                              "then run the same command again"))
    if isinstance(exc, ProjectRefused):
        return Refused("project_refused", text, action("the factory does not work on this project as its frame is; "
                                                       "the frame is changed by an owner change"))
    if isinstance(exc, ChangeRefused):
        return Refused("change_refused", text, command("factory status"))
    if isinstance(exc, UnknownAdapter):
        return Refused("adapter_unknown", text, action("name an adapter the factory knows in .factory/frame.yaml (an owner change)"))
    if isinstance(exc, FileNotFoundError):
        return Environment("tool_missing", f"a tool the factory needs cannot be run: {exc.filename or text}",
                           command("factory doctor"))
    return Environment("unexpected_error", f"the command ended with an error it does not know: {type(exc).__name__}: {text}",
                       command("factory doctor"))


def interrupted(context: Context) -> Result:
    """What exists after Ctrl+C, and the command that continues (section 5, "Interrupted")."""
    run = context.run
    try:
        found = context.read()
        if run is None and context.task is not None:       # interrupted during the start: is its work order written?
            new = [r.data["run"] for r in found if r.kind == "workorder" and r.data["task"] == context.task
                   and r.data["run"] not in context.known_runs]
            run = new[-1] if new else None
        if run is not None:
            view = next(view for view in views.run_views(found) if view.run == run)
            has = "its run record" if view.record is not None else "its work order and no run record yet"
            text = f"interrupted. The run {run} of {view.task} has {has}; no record is half written."
            return Result("interrupted", {"run": run, "task": view.task}, command(context.command(f"resume {run}")),
                          {"code": "interrupted", "text": text})
    except Exception:                                      # what exists could not be read: say only what is known
        pass
    text = "interrupted. No record is half written."
    if context.task is not None:
        return Result("interrupted", {"run": None, "task": context.task}, command(context.command(f"run {context.task}")),
                      {"code": "interrupted", "text": text + f" No work order of {context.task} was written."})
    return Result("interrupted", {}, command(context.command("inbox")), {"code": "interrupted", "text": text})


def failed(exc: Exception) -> Result:
    """The result of an operation that raised: the error of its kind, with its outcome."""
    error = translate(exc)
    return Result(error.outcome, error.data or {}, error.next, {"code": error.code, "text": error.text})


def completed(result: Result, label: str) -> Result:
    """The result with the next step of its outcome, where it names none itself."""
    if result.next is None and result.outcome in NEXT_AFTER:
        result.next = NEXT_AFTER[result.outcome](label)
    return result


def as_json(label: str, result: Result, project: dict[str, Any] | None) -> dict[str, Any]:
    """The JSON object of section 5; `project` says where the project came from, and is a field of the data."""
    data = result.data if project is None else {"project": project, **result.data}
    return scrubbed({"schema": SCHEMA, "command": label, "outcome": result.outcome, "data": shell.with_powershell(data),
                     "next": shell.with_powershell(result.next), "error": result.error})


def project_of(context: Context) -> dict[str, str]:
    """Where the project of one call came from, as the JSON form names it."""
    return {"folder": context.config.project_folder(), "source": context.config.project_source}


def answer(label: str, context: Context, operation: Callable[[], Result], project: dict[str, Any] | None = None) -> dict[str, Any]:
    """The JSON object of one operation, as `factory <label> --json` answers it; `project` replaces the project of the
    context, as for an operation that spans the registry."""
    try:
        result = operation()
    except Exception as exc:
        result = failed(exc)
    return as_json(label, completed(result, label), project if project is not None else project_of(context))
