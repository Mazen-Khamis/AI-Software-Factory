"""From an intent to a draft: `factory intent` and `factory approve task --from` (RC-013, ADR-0016)."""

from __future__ import annotations

import functools
import json
from datetime import timedelta
from pathlib import Path

import factory.adapters
from factory import draft as draft_module, status as status_module
from factory.application.errors import Environment, PlatformProblem, Refused, Usage, action, command
from factory.status import current_states
from factory.cli.commands._shared import (
    _adapter_name,
    _draft_to_merge,
    _merge_draft,
    _sign_merged_draft,
    _task,
    _with_key,
    approve_states,
    REMOTE,
    Result,
    Session,
)

# The names the tests replace (`monkeypatch.setattr(commands, …)`) are looked up on the package at the time
# of the call, so that a replacement reaches every module of the package.
from factory.cli import commands as seams


# ------------------------------------------------------ the drafting of a task (RC-013, ADR-0016)

def draft_platform(session: Session):
    """The platform of the drafting job, from the registry by the adapter the frame names. A seam the tests replace with a fake."""
    return factory.adapters.drafting_platform(_adapter_name(session, session.head), session.name, session.config.gh or "gh",
                                              workflow=draft_module.WORKFLOW, title=draft_module.RUN_TITLE)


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
    platform, run_id = seams.draft_platform(session), f"{found.task} {found.head}"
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
                seams.sleep(poll)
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
