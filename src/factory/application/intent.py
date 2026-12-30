"""From an intent to a draft: the intent, the answers, the rejection of a draft, and the approval of a draft as an owner
change followed by the approval of its states (RC-013, ADR-0016, FR-179, FR-180)."""

from __future__ import annotations

import functools
import json
import re
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable

import factory.adapters
import factory.records_branch
from factory import draft as draft_module, owner_draft, shell, status as status_module
from factory.application import overview as overview_view
from factory.application.alone import alone
from factory.application.context import _epoch, _task, Context, Result
from factory.application.errors import Environment, PlatformProblem, Refused, Usage, action, command
from factory.application.keys import _with_key
from factory.application.recording import (
    _as, _human, _merged_owner_change, _pushed_or_not, adapter_name as _adapter_name, approve_states, push_if_ahead, REMOTE, state_lines,
)
from factory.records_branch import session_principal
from factory.session import OpenSession, POLICY_PATH

from factory.application import seams


def intent(context: Context, task: str, text: str | None = None, *, file: str | None = None, answers: str | None = None,
           reject: bool = False, reason: str | None = None, model: str | None = None, poll: float = 30, collect: bool = False) -> Result:
    """Records the intent of the human for a task that does not exist yet and has the drafting agent draft it (FR-179).

    Without a text it continues the draft: a drafting job that was started for the draft as it is now is followed, and
    what it returned is written; if it returned nothing that can be written, a new one is started. With `collect` no job
    is started: what the command center does without a click (issue #139).
    """
    key = _with_key(context, "recording")
    task = _task(task)
    if collect and (text or file or answers or reject):
        raise Usage("collect_alone", "--collect writes what a drafting job returned; it takes no intent, no answers and no rejection")
    with alone(context, f"the draft of {task}"):
        return _drafted(context, key, task, _intent_text(text, file), answers, reject, reason, model, poll, collect)


def _drafted(context: Context, key, task: str, text: str | None, answers: str | None, reject: bool, reason: str | None,
             model: str | None, poll: float, collect: bool) -> Result:
    try:
        found = draft_module.read_draft(context.project, task)
        principal = context.records.principal_of(key)
        now = context.clock.now()
        if text is not None:
            if found is not None:
                raise Refused("draft_exists", f"the branch {found.branch} exists; answer its questions, reject its draft or approve it",
                              command(context.command(f"intent {task}")))
            model = model or factory.adapters.drafting_model(_adapter_name(context, context.head))
            found = draft_module.start(context.project, REMOTE, task, text, context.head, key, principal, now, model)
            context.report.show(f"intent for {task} written on {found.branch} at {found.head[:7]}; it adds {found.requirement}", "green")
        elif answers is not None:
            found = _answer(context, found, task, answers, key, principal)
        elif reject:
            if found is None or not found.has_draft:
                raise Refused("no_draft", f"there is no draft of {task} to reject", command(context.command(f"intent {task}")))
            if not reason or not reason.strip():
                raise Usage("reason_missing", "--reject needs --reason")
            found = draft_module.reject(context.project, REMOTE, found, reason, now, key, principal)
            context.report.show(f"draft {found.rejections} of {task} rejected; the reason is on {found.branch}", "yellow")
        elif found is None:
            raise Usage("intent_missing", f"there is no draft of {task}; type the intent, or name a file with --file",
                        command(context.command(f'intent {task} "…"')))
        phase = found.phase_due
        if phase == "draft" and found.rejections >= draft_module.MAX_DRAFTS:
            return _intent_result(context, found, None)
        if phase is not None:
            if context.head != found.base:
                raise Refused("base_moved", f"the default branch moved from {found.base[:7]} to {context.head[:7]} since the intent; "
                                            f"delete {found.branch} on GitHub and here, and write the intent again",
                              action("run in this order: " + ", then ".join(shell.in_words(line) for line in (
                                  context.git_command(f"push origin --delete {found.branch}"), context.git_command(f"branch -D {found.branch}"),
                                  context.command(f'intent {task} "…"')))))
            found = _run_draft_job(context, found, phase, key, principal, poll, collect)
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", str(exc), command(context.command(f"intent {task}"))) from None
    return _intent_result(context, found, phase)


def _intent_text(text: str | None, file: str | None) -> str | None:
    if text is not None and file is not None:
        raise Usage("intent_twice", "type the intent or name a file with --file, not both")
    if file is None:
        return text
    try:
        text = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Environment("file_unreadable", f"{file} cannot be read: {exc}") from None
    if not text.strip():
        raise Usage("intent_empty", f"{file} is empty")
    return text


def _answer(context: Context, found, task: str, file: str, key, principal):
    if found is None:
        raise Refused("no_draft", f"there is no draft of {task} to answer for", command(context.command(f'intent {task} "…"')))
    if found.phase_due == "questions":
        raise Refused("no_questions", "the drafting agent has not asked its questions yet", command(context.command(f"intent {task}")))
    if found.has_draft:
        raise Refused("draft_present", f"a draft of {task} waits for your decision; approve it, or reject it with --reject --reason",
                      command(context.command(f"approve task {task} --from {found.branch}")))
    try:
        answers = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Environment("file_unreadable", f"{file} cannot be read: {exc}") from None
    if not answers.strip():
        raise Usage("answers_empty", f"{file} is empty")
    files = {f"{draft_module.folder_of(task)}/answers.md": answers.encode("utf-8")}
    found = draft_module.add_files(context.project, REMOTE, found, files, f"Answers for {task}", key, principal)
    context.report.show(f"answers for {task} written on {found.branch} at {found.head[:7]}", "green")
    return found


def _run_draft_job(context: Context, found, phase: str, key, principal, poll: float, collect: bool = False):
    """One phase of the drafting job on the platform: waited for, its patch applied to the draft branch. A job that was
    started for this commit of the draft is taken up; only if it returned nothing that applies, and `collect` does not
    forbid it, a new one is dispatched."""
    platform, run_id = seams.draft_platform(context), f"{found.task} {found.head}"
    try:
        earlier = {run["id"] for run in platform.runs(run_id)}
        if earlier:
            try:
                return _collected(context, platform, found, phase, frozenset(), key, principal, poll)
            except (Refused, PlatformProblem, draft_module.DraftError) as exc:
                if collect:
                    raise
                context.report.note(f"the drafting job before this one is of no use: {exc}")
        elif collect:
            raise Refused("no_draft_job", f"no drafting job was started for the draft of {found.task} as it is now; nothing was written",
                          command(context.command(f"intent {found.task}")))
        platform.dispatch(found.job_inputs(phase))
        return _collected(context, platform, found, phase, frozenset(earlier), key, principal, poll)
    except factory.adapters.PlatformError as exc:
        raise PlatformProblem("platform", f"the drafting job could not be followed: {exc}", command(context.command(f"intent {found.task}"))) from None


def _collected(context: Context, platform, found, phase: str, earlier: frozenset, key, principal, poll: float):
    """The draft with what the newest drafting job returned, once it has ended; the jobs `earlier` are not asked."""
    run_id, limit = f"{found.task} {found.head}", draft_module.LIMITS["time_minutes"]
    deadline = context.clock.now() + timedelta(minutes=limit + 15)
    with context.report.waiting(run_id, limit) as line:
        line.to("drafting", f"phase {phase}")
        while True:
            runs = sorted((run for run in platform.runs(run_id) if run["id"] not in earlier),
                          key=lambda run: (run.get("created_at", ""), run.get("id", 0)), reverse=True)
            attempt = platform.attempt(runs[0]["id"]) if runs else None
            if attempt is not None and attempt.get("status") == "completed":
                break
            if context.clock.now() > deadline:
                raise PlatformProblem("draft_job_lost", f"the drafting job of {found.task} did not end within {limit + 15} minutes",
                                      command(context.command(f"intent {found.task}")))
            seams.sleep(poll)
    package = platform.artifact(runs[0]["id"], "draft-package")
    report = platform.artifact(runs[0]["id"], "draft-report") or {}
    if package is None:
        raise Refused("draft_job_failed", f"the drafting job of {found.task} ended with '{attempt.get('conclusion')}' and no package: "
                      + _draft_job_reason(report), command(context.command(f"intent {found.task}")))
    found = draft_module.apply_patch(context.project, REMOTE, found, phase, package["change.patch"], key, principal, context.read())
    context.report.show(f"{'questions' if phase == 'questions' else 'draft'} of the drafting agent written on {found.branch} at {found.head[:7]}", "green")
    return found


def _draft_job_reason(report: dict[str, bytes]) -> str:
    try:
        made = json.loads(report["draft-report.json"])
        return str(made["package"].get("reason") or f"the check step ended with {made['steps']['check']}")
    except (KeyError, ValueError, TypeError, AttributeError):
        return "the job left no readable report"


def _intent_result(context: Context, found, phase: str | None) -> Result:
    """What the owner sees of the draft, and the step that follows."""
    folder, report, task = draft_module.folder_of(found.task), context.report, found.task
    files = draft_module.draft_files(context.project, found)
    data = {"task": task, "branch": found.branch, "head": found.head, "base": found.base, "requirement": found.requirement,
            "plan": found.plan, "is_plan": found.has_plan, "phase_run": phase, "rejections": found.rejections,
            "intent_files": [p.removeprefix(folder + "/") for p in found.files], "draft_files": files, "redraft_changes": []}
    if found.rejections >= draft_module.MAX_DRAFTS and not found.has_draft:
        text = f"{draft_module.MAX_DRAFTS} drafts of {task} were rejected; no further draft is made. The branch {found.branch} holds them"
        report.show(text, "red")
        return Result("refused", {**data, "waits_for": "you"}, action(f"write the task yourself, or delete {found.branch} and start with a new intent"),
                      {"code": "drafts_exhausted", "text": text})
    if found.has_draft:
        what = f"the plan {found.plan} drafted for {task}" if found.has_plan else f"the draft of {task}"
        report.show(f"{what} on {found.branch} at {found.head[:7]} changes:")
        for path in files:
            report.show(f"  {path}")
        data["redraft_changes"] = _show_redraft(context, found)
        approve = f"approve plan {found.plan}" if found.has_plan else f"approve task {task}"
        return Result("done", {**data, "waits_for": "approval"}, command(context.command(f"{approve} --from {found.branch}")))
    if f"{folder}/answers.md" not in found.files:
        report.show(f"the drafting agent asks ({folder}/questions.md):")
        report.show(draft_module.file_text(context.project, found, "questions.md").rstrip())
        return Result("done", {**data, "waits_for": "answers"},
                      action(f"write your answers to a file, then run: {shell.in_words(context.command(f'intent {task} --answers FILE'))}"))
    return Result("done", {**data, "waits_for": "draft"}, command(context.command(f"intent {task}")))


def _show_redraft(context: Context, found) -> list[str]:
    """After a rejection: every difference of the draft against the rejected one, and the notes of the agent, for the human
    to hold against the reason. The core cannot tell a change the reason asked for from one it did not; the human can."""
    changes = draft_module.redraft_changes(context.project, found)
    if not changes:
        return []
    folder, report = draft_module.folder_of(found.task), context.report
    report.show(f"compared with the rejected draft {found.rejections}, this draft:")
    for line in changes:
        report.show(f"  {line}")
    if f"{folder}/notes.md" in found.files:
        report.show(f"the notes of the drafting agent ({folder}/notes.md):")
        report.show(draft_module.file_text(context.project, found, "notes.md").rstrip())
    return changes


def _from_words(from_draft: str | None, draft_head: str | None) -> str:
    """The words `--from … --draft-head …` of the command as typed, for a command that is named again. Raises Usage."""
    if draft_head is None:
        return f" --from {from_draft}" if from_draft else ""
    if not from_draft or not draft_module.COMMIT.fullmatch(draft_head):
        raise Usage("draft_head_invalid", "--draft-head takes the full commit of the draft you read (40 hexadecimal digits), with --from")
    return f" --from {from_draft} --draft-head {draft_head}"


def _alone_with(context: Context, branch: str):
    """One approval of a draft at a time: a second one would go on with the commit the first is still merging (issue #174)."""
    if not re.fullmatch(r"draft/TASK-\d{4}", branch):
        raise Usage("draft_mismatch", f"{branch} is not the branch of a draft (draft/TASK-…)")
    return alone(context, f"the approval of the draft of {branch.removeprefix('draft/')}")


def _approve_draft(context: Context, key, task: str, from_draft: str, draft_head: str | None, note: str | None, poll: float,
                   session=None) -> Result:
    """One approval puts a draft in force: merged as an owner change, then the states of the task signed (FR-180); both with
    the human key, or both with the key of an open `session` (ADR-0022, decision 1)."""
    found, data = _draft_to_merge(context, task, from_draft, draft_head, {"task": task})
    if found.has_plan:
        raise Refused("draft_is_a_plan", f"the draft of {task} is the plan {found.plan}; it is approved as a plan, with one signature "
                      "for every task", command(context.command(f"approve plan {found.plan} --from {found.branch}")), data)
    try:
        approves = state_lines(context.project, found.head, task)
    except status_module.ArtifactError as exc:
        raise Refused("draft_refused", f"nothing merged, nothing signed: {exc}", None, data) from None
    merged = _merge_draft(context, key, found, data, approves, poll, f"approve task {task}{_from_words(from_draft, draft_head)}", session)
    sign = functools.partial(approve_states, context.project, key, task, note, show=context.report.note, session=session,
                             shown=approves)
    return _sign_merged_draft(context, found, merged, data, sign, f"approve task {task}", f"run {task}", {"again": False}, approves)


def _draft_to_merge(context: Context, task: str, branch: str, read_head: str | None, data: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    """The draft the branch holds, if it may be approved as it stands; the data of the answer names it.

    The branch name is read once, here: everything after works with the commit found. `read_head` is the commit the human
    read, if the caller names one; a draft that has moved since is refused (issue #150). A draft that an interrupted
    approval merged already is returned with its merge under `data`: what is left to do is the second signature (issue #174)."""
    if branch != draft_module.branch_of(task):
        raise Usage("draft_mismatch", f"{branch} is not the draft branch of {task} ({draft_module.branch_of(task)})")
    found = draft_module.read_draft(context.project, task)
    try:
        landed = _landed(context, task)
        if landed is not None:
            return _landed_draft(context, task, found, landed, read_head, data), data
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", f"nothing signed: {exc}", None, data) from None
    if found is None:
        raise Refused("no_draft", f"there is no branch {branch} in this clone", command(context.command(f"intent {task}")))
    if read_head is not None and found.head != read_head:
        raise Refused("draft_moved", f"nothing merged, nothing signed: {branch} is at {found.head}, you read it at {read_head}; "
                      "it has changed since", action("read the draft again, then approve it as it is now"), data)
    problems = draft_module.approval_problems(context.project, found, context.head)
    data["draft"] = {"branch": branch, "head": found.head, "owner_branch": None, "pull_request": None, "merge": None,
                     "files": draft_module.draft_files(context.project, found)}
    if problems:
        lift = f"reject the draft with a reason with {shell.in_words(context.command(f'intent {task} --reject --reason "<why>"'))}, or write the task yourself"
        here, there = owner_draft.heads(context.project, REMOTE, task)
        if here or there:
            problems.append(f"the branch {owner_draft.branch_of(task)} of an earlier approval is left")
            lift += f"; for a new draft of {task}, {_remove_words(context, task, bool(here), bool(there))}"
        raise Refused("draft_refused", "nothing merged, nothing signed: " + "; ".join(problems), action(lift), data)
    return found, data


def _landed(context: Context, task: str):
    """The approved draft of the task as the default branch holds it, or None. A merge only GitHub knows, because the approval
    stopped before it brought it here, is brought here now. What is on the default branch passed the rule of the gate."""
    from factory.application.drafts import merged_drafts          # it reads the team through `plan`, which imports this module
    merged = merged_drafts(context.project, context.head).get(task)
    if merged is None:
        ahead = context.github.branch("main")["sha"]
        draft_module.fetch(context.project, REMOTE, ahead)
        merged = merged_drafts(context.project, ahead).get(task)
        if merged is not None:
            draft_module.bring_default(context.project, REMOTE, ahead)
    return merged if task in overview_view.tasks_of(context.project, context.head) else None


def _landed_draft(context: Context, task: str, found, landed, read_head: str | None, data: dict[str, Any]):
    """The draft that is merged, if it is the one the human read. Its states are held against main where they are signed; the
    policy is no state, and a session may sign only under the one its owner commit was merged under."""
    plain = f"approve plan {data['plan']}" if "plan" in data else f"approve task {data['task']}"
    lift = command(context.command(plain))
    read = read_head or (found.head if found else landed.draft_head)
    if read != landed.draft_head:
        raise Refused("draft_refused", f"nothing signed: main holds this draft already, as it was at {landed.draft_head}; "
                      f"what is new at {read} is not merged", lift, data)
    if found is None or found.head != landed.draft_head:           # the draft branch is deleted, or has moved on since
        found = draft_module.read_draft_at(context.project, task, landed.owner_commit)
    files = draft_module.draft_files(context.project, found)
    data["draft"] = {"branch": found.branch, "head": landed.draft_head, "owner_branch": owner_draft.branch_of(task),
                     "pull_request": landed.pull_request, "merge": landed.commit, "files": files}
    if draft_module.differs(context.project, landed.owner_commit, context.head, POLICY_PATH):
        raise Refused("draft_refused", f"nothing signed: the draft is merged with {landed.commit}, and {POLICY_PATH} on main has "
                      "changed since", lift, data)
    return found


def _remove_words(context: Context, task: str, here: bool, there: bool) -> str:
    """How the owner removes the owner branch of a draft himself, where it exists."""
    branch, ways = owner_draft.branch_of(task), []
    if there:
        ways.append(f"on GitHub, which closes its pull request, with {shell.in_words(context.git_command(f'push {REMOTE} --delete {branch}'))}")
    if here:
        ways.append(f"in this clone with {shell.in_words(context.git_command(f'branch -D {branch}'))}")
    return f"delete {branch} " + " and ".join(ways)


def _merge_draft(context: Context, key, found, data: dict[str, Any], approves: list[str], poll: float, again: str,
                 session=None) -> str:
    """The draft as one change of the owner on top of the default branch, merged; the head of the default branch then (FR-180).
    What an interrupted approval of this draft left is taken up where it stopped (issue #174).

    In a `session` the owner commit is signed with the session key under its principal `<grant id>@role-session`
    (ADR-0009, point 2, as ADR-0022, decision 1, adds to it); whether the gate takes it is the rule of the gate.
    """
    head, report = context.head, context.report
    if data["draft"]["merge"]:
        report.note(f"an earlier approval merged the draft already, with {data['draft']['merge']}; only the approval of its states is left")
        return head
    principal = _human(context.records, key) if session is None else session.principal
    key = key if session is None else session.key
    owner_branch = owner_draft.branch_of(found.task)
    try:
        left = _left_behind(context, found)
        if left is None:
            report.note(f"signs: the draft of {found.task} from {found.branch} at {found.head} as one change of the owner on top of "
                        f"{head}, {_as(principal, session)}")
        else:
            report.note(f"goes on with an interrupted approval: its commit {left.commit} on {owner_branch}, signed by {left.signer}, "
                        f"is the draft of {found.task} from {found.branch} at {found.head} on top of {head}")
    except owner_draft.ForeignCommit as exc:
        raise Refused("draft_refused", str(exc), action(f"look at what the branch holds; if you do not need it, "
                      f"{_remove_words(context, found.task, exc.here, exc.there)}, then approve again"), data) from None
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", str(exc), command(context.command(again)), data) from None
    for path in data["draft"]["files"]:
        report.note(f"changes: {path}")
    for line in approves:
        report.note(f"approves, after the merge: {line}")
    try:
        if left is None:
            owner_draft.make(context.project, REMOTE, found, key, principal)
        else:
            owner_draft.take_up(context.project, REMOTE, found.task, left)
        opened = context.github.open_pull_requests(owner_branch) if left else []
        pull = opened[0] if opened else context.github.create_pull_request(
            owner_branch, "main", f"Draft of {found.task}", f"From {found.branch} at {found.head}.")
        data["draft"].update(owner_branch=owner_branch, pull_request=int(pull["number"]))
        step = _merged_owner_change(context, owner_branch, poll)
        if not step.merged:
            raise Refused("merge_refused", f"nothing signed; {step.action}: " + "; ".join(step.reasons),
                          command(context.command(f"merge owner {owner_branch}")), data)
        merged = context.github.branch("main")["sha"]
        draft_module.bring_default(context.project, REMOTE, merged)
    except draft_module.DraftError as exc:
        raise Refused("draft_refused", str(exc), command(context.command(again)), data) from None
    data["draft"]["merge"] = merged
    return merged


def _left_behind(context: Context, found) -> owner_draft.OwnerCommit | None:
    """The owner commit an interrupted approval of this draft left, if it still counts.

    A commit signed in a session counts only while that session lasts (ADR-0022, decision 1; SR-047). One of a session that
    has ended is of no use to anybody: its pull request is closed and its branch removed, and this approval signs a new one."""
    records, now = context.read(), _epoch(context)
    grants = [record for record in records if record.kind == "grant"]
    left = owner_draft.left_behind(context.project, REMOTE, found, grants, now)
    grant = next((grant for grant in grants if left is not None and left.signer == session_principal(grant.id)), None)
    ended = OpenSession(grant, None).over(records, now) if grant else []
    if not ended:
        return left
    branch = owner_draft.branch_of(found.task)
    for pull in context.github.open_pull_requests(branch):
        context.github.close_pull_request(int(pull["number"]))
    owner_draft.withdraw(context.project, REMOTE, found.task, left)
    context.report.show(f"the commit {left.commit} of an interrupted approval no longer counts: {'; '.join(ended)}; its pull request is "
                        f"closed and {branch} is removed, and this approval signs a new one", "yellow")
    return None


def _sign_merged_draft(context: Context, found, merged: str, data: dict[str, Any], sign: Callable[[], dict[str, Any]],
                       finish: str, go_on: str, more: dict[str, Any], approves: list[str]) -> Result:
    """The second signature of `approve … --from`, after the merge: the approval of the states (FR-180); `more` is what
    the answer holds besides the approval. One that covers exactly `approves` is on the records branch if an earlier approval
    was interrupted after it: then nothing is signed.

    The owner commit and the approval are two signatures with the human key, and the passphrase is asked for each
    (ADR-0005, point 2; ADR-0013, point 3: the key is never held unlocked). From here on the draft is on `main`, whatever
    happens: if the approval is not signed, the message says so and names the plain approval (`finish`), which signs it.
    """
    report = context.report
    merged_text = f"merged: main is at {merged[:7]} with the draft of {found.task}"
    try:
        draft_module.delete(context.project, REMOTE, found)
        deleted = f"; {found.branch} is deleted"
    except draft_module.DraftError as exc:
        report.show(f"{found.branch} could not be deleted: {exc}; delete it yourself", "yellow")
        deleted = ""
    try:
        done = _signed_before(context, found, approves) or sign()
    except (factory.records_branch.WriteRefused, factory.records_branch.RecordsInvalid, status_module.ArtifactError) as exc:
        raise Refused("merged_not_signed", f"{merged_text}, but the approval of its states was not signed: {exc}",
                      command(context.command(finish)), data) from None
    except factory.records_branch.PushFailed as exc:
        raise PlatformProblem("push_failed", f"{merged_text}; the approval of its states is written, but the records branch could not "
                              f"be pushed: {exc}", command(context.command(finish)), data) from None
    data.update({name: done[name] for name in ("approval", "written", "covers")}, **more)
    if not done["written"]:
        report.show(f"{merged_text}; approval {done['approval']} of it exists already; nothing was written{_pushed_or_not(done['pushed'])}{deleted}")
        return Result("nothing_to_do", data, command(context.command(go_on)))
    report.show(f"{merged_text}; approval {done['approval']} written in commit {done['commit']}; the records branch is pushed{deleted}", "green")
    return Result("done", data, command(context.command(go_on)))


def _signed_before(context: Context, found, approves: list[str]) -> dict[str, Any] | None:
    """The approval of exactly these states an earlier call signed, pushed if it was not; None if there is none."""
    plan = found.plan if found.has_plan else None
    for record in reversed(context.read()):
        if record.kind == "approval" and record.data.get("plan") == plan and \
                [f"{cover['kind']} {cover['ref']} {cover.get('state')}" for cover in record.data["covers"]] == approves:
            return {"approval": record.id, "written": False, "covers": record.data["covers"],
                    "pushed": push_if_ahead(context.records, context.project)}
    return None
