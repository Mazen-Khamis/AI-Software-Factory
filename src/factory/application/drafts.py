"""The drafts of a project as the command center reads them (RC-013, ADR-0016; C.1e): every local branch `draft/TASK-NNNN`
with its state, and one draft with its intent, the questions of the drafting agent with the answers the human gave, and
the files of the draft as text; and every draft that was approved, whose branch is deleted, from the default branch.

Read only: everything comes from Git, the way the core reads a draft (`draft.read_draft`); nothing is checked out and
nothing is written. No record names the pull request of a draft. What the default branch holds of it: the commit of the
owner, `Draft of TASK-NNNN approved`, with the whole draft, and its merge commit, whose subject GitHub writes with the
number. The number is None where the subject does not say it (issue #148).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from factory import draft as draft_module, plan as plan_module
from factory.application import overview as overview_view
from factory.application.context import _task, Context, Result
from factory.application.errors import Refused, Usage, action
from factory.application.plan import _team_rows
from factory.programs import program
from factory.status import ArtifactError, at_commit, read_task

DRAFT_BRANCHES = "refs/heads/draft/"
TASK = re.compile(r"TASK-\d{4}")
ITEM = re.compile(r"^ {0,3}(\d+)[.)]\s+(.*?)\s*$")                       # an item of a numbered list in Markdown
ASSUMPTION = re.compile(r"^\W*Assumption if not answered:?\**\s*(.*?)\s*$", re.IGNORECASE)
OWNER_COMMIT = re.compile(r"Draft of (TASK-\d{4}) approved")                 # its subject, and the draft it was made from (`draft.owner_commit`)
FROM_DRAFT = re.compile(r"^From draft/TASK-\d{4} at ([0-9a-f]{40})$", re.M)
MERGE_COMMIT = re.compile(r"Merge pull request #(\d+)")
DRAFTER, OWNER = "drafter", "owner"                                      # whom a draft waits for
WAITS = ANSWER, APPROVE, RENEW = "answer_draft", "approve_draft", "renew_draft"      # the kinds of an item of the inbox that is a draft
CONTENT = {"requirements": "requirements/", "tasks": "tasks/", "tests": "tests/"}       # the plan is the one file plans/<plan>.yaml


@dataclass(frozen=True)
class Merged:
    """An approved draft as the default branch holds it."""
    owner_commit: str              # the draft as one commit of the owner
    draft_head: str                # the commit of the draft branch it was made from
    commit: str                    # the merge commit
    pull_request: int | None
    created: str                   # of the intent
    plan: str | None               # the plan the draft put on the default branch; None for a single task

    def as_data(self) -> dict[str, Any]:
        return {"commit": self.commit, "pull_request": self.pull_request, "plan": self.plan}


def draft_list(context: Context) -> Result:
    """Every draft of the project with its state; a branch whose intent cannot be read is named under `unreadable`."""
    on_default, merged = set(overview_view.tasks_of(context.project, context.head)), merged_drafts(context.project, context.head)
    open_tasks, unreadable = draft_tasks(context.project), []
    drafts = [row for row in approved(context.project, context.head) if row["task"] not in open_tasks]
    for task in open_tasks:
        try:
            found = draft_module.read_draft(context.project, task)
            drafts.append(_row(context.project, found, task in on_default, merged.get(task)))
        except draft_module.DraftError as exc:
            unreadable.append({"branch": draft_module.branch_of(task), "text": str(exc)})
    return Result("done", {"drafts": sorted(drafts, key=lambda row: row["task"]), "unreadable": unreadable})


def approved(repo: Path | str, commit: str) -> list[dict[str, Any]]:
    """The rows of the drafts that were approved, from the default branch at the commit."""
    return [{"task": task, "branch": draft_module.branch_of(task), "state": "approved", "created": found.created, "waits_for": None,
             "merged": found.as_data()} for task, found in merged_drafts(repo, commit).items()]


def draft_show(context: Context, task: str) -> Result:
    """One draft: its intent, the questions with the answers given, and its files as text; an approved one, whose branch is
    deleted, as it was merged. `not_found` without either."""
    task = _task(task)
    try:
        merged = merged_drafts(context.project, context.head).get(task)
        found = draft_module.read_draft(context.project, task)
        if found is None and merged is not None:
            found = draft_module.read_draft_at(context.project, task, merged.owner_commit)
            return Result("done", {**_details(context, found, merged), "head": merged.draft_head})
        if found is None:
            raise Usage("not_found", f"this project has no draft of {task}: there is no branch {draft_module.branch_of(task)} "
                        "in its clone, and its default branch holds none", action("choose a draft from the list of drafts"))
        return Result("done", _details(context, found, merged))
    except (draft_module.DraftError, ArtifactError) as exc:
        raise Refused("draft_unreadable", f"the branch {draft_module.branch_of(task)} cannot be read: {exc}",
                      action("look at the branch in a terminal")) from None


@at_commit
def merged_drafts(repo: Path | str, commit: str) -> dict[str, Merged]:
    """The approved drafts by their task, from the history of the default branch at the commit: one `git log`, and one
    `git cat-file` for the intents of all."""
    log = _git(repo, "log", "--extended-regexp", "--grep=^Draft of TASK-[0-9]{4} approved$", "--grep=^Merge ",
               "--format=%H%x00%P%x00%B%x01", commit)
    commits = {entry[0]: entry[1:] for entry in (text.strip().split("\0") for text in log.split("\1")) if len(entry) == 3}
    found = {}
    for merge, (parents, message) in commits.items():
        owner = parents.split()[1:2]
        body = commits[owner[0]][1] if owner and owner[0] in commits else ""
        subject, source = OWNER_COMMIT.fullmatch(body.split("\n", 1)[0]), FROM_DRAFT.search(body)
        if subject and source:
            number = MERGE_COMMIT.match(message)
            found.setdefault(subject[1], (owner[0], source[1], merge, int(number[1]) if number else None))    # the newest first
    intents = _files(repo, {task: f"{entry[0]}:{draft_module.folder_of(task)}/intent.md" for task, entry in found.items()})
    plans, merged = set(plan_module.plans_of(repo, commit)), {}
    for task, text in intents.items():
        header = draft_module.parse_intent(text)
        merged[task] = Merged(*found[task], header["created"], header.get("plan") if header.get("plan") in plans else None)
    return merged


def _files(repo: Path | str, names: dict[str, str]) -> dict[str, bytes]:
    """The content of the files `commit:path`, by the key of each, read by one process; one that is not there is left out."""
    if not names:
        return {}
    done = subprocess.run([program("git"), "-C", str(repo), "cat-file", "--batch"], input="".join(f"{name}\n" for name in names.values()).encode(),
                          capture_output=True)
    found, rest = {}, done.stdout
    for key in names:
        head, _, rest = rest.partition(b"\n")
        if head.endswith(b" missing"):
            continue
        size = int(head.rsplit(b" ", 1)[1])
        found[key], rest = rest[:size], rest[size + 1:]
    return found


def _details(context: Context, found: draft_module.Draft, merged: Merged | None) -> dict[str, Any]:
    on_default = found.task in overview_view.tasks_of(context.project, context.head)
    asked = _intent_file(context.project, found, "questions.md")
    answers = _intent_file(context.project, found, "answers.md")
    row = _row(context.project, found, on_default, merged)
    return {**row, "phase_due": found.phase_due if row["waits_for"] == DRAFTER else None, "head": found.head, "requirement": found.requirement,
            "rejections": found.rejections, "intent": intent_text(draft_module.file_text(context.project, found, "intent.md")),
            "questions": questions_of(asked or "", answers), "answers": answers, "content": _content(context.project, found),
            "plan": _plan(context.project, found) if found.has_plan else None}


def _plan(repo: Path | str, found: draft_module.Draft) -> dict[str, Any]:
    """What the human approves if the draft is a plan: the summary of FR-181 (goal, tasks with their allowed paths, budget) and
    the team, read at the head of the draft branch. Raises ArtifactError."""
    plan = plan_module.read_plan(repo, found.head, found.plan)
    tasks = [{"id": entry["id"], "purpose": entry["purpose"], "after": list(entry.get("after", [])),
              "allowed_paths": read_task(repo, found.head, entry["id"])["allowed_paths"]} for entry in plan["tasks"]]
    return {"plan": found.plan, "goal": plan["goal"], "tasks": tasks, "attempts_max": plan["attempts"]["max"],
            "budget": plan["budget"], "team": _team_rows(plan)}


def state(repo: Path | str) -> str:
    """The heads of the draft branches: part of what the command center derives its answers from. Raises nothing."""
    return _run(repo, "for-each-ref", "--format=%(refname) %(objectname)", DRAFT_BRANCHES).stdout.decode("utf-8", errors="replace")


def draft_tasks(repo: Path | str) -> list[str]:
    """The tasks that have a local draft branch, in the order of their numbers."""
    names = _git(repo, "for-each-ref", "--format=%(refname)", DRAFT_BRANCHES).splitlines()
    return sorted(name.removeprefix(DRAFT_BRANCHES) for name in names if TASK.fullmatch(name.removeprefix(DRAFT_BRANCHES)))


def waiting(repo: Path | str, head: str, command: Callable[[str], str]) -> list[dict[str, Any]]:
    """The drafts whose next step is the owner's, as items of `factory inbox`: questions to answer, a draft to approve or reject,
    an intent to write anew after the last rejection. One call of Git where nothing is drafted; a draft is read once per head."""
    lines = _run(repo, "for-each-ref", "--format=%(refname) %(objectname)", DRAFT_BRANCHES).stdout.decode("utf-8", errors="replace").splitlines()
    heads = {ref.removeprefix(DRAFT_BRANCHES): commit for ref, commit in (line.split(" ") for line in lines)}
    merged, items = set(overview_view.tasks_of(repo, head)) if heads else set(), []
    for task in sorted(name for name in heads if TASK.fullmatch(name) and name not in merged):
        try:
            kind, plan, reason, text = _owner_step(repo, heads[task], task)
        except draft_module.DraftError as exc:
            kind, plan, reason, text = RENEW, None, f"the draft of {task} cannot be read: {exc}", None
        if kind:
            items.append({"kind": kind, "task": task, "run": None, "record": None, "reason": reason, "command": text and command(text), "plan": plan})
    return items


@at_commit
def _owner_step(repo: Path | str, head: str, task: str) -> tuple[str | None, str | None, str, str | None]:
    """The kind, the plan, the reason and the command of the item for a draft at the head of its branch; no kind while it waits
    for the drafting agent."""
    found = draft_module.read_draft_at(repo, task, head)
    state, waits_for = state_of(found, on_default=False)
    if waits_for != OWNER:
        return None, None, "", None
    if state == "questions":
        return ANSWER, None, f"the drafting agent asks questions about {task}; it drafts after your answers", f"intent {task}"
    if state == "rejected":
        return RENEW, None, f"{found.rejections} drafts of {task} were rejected; no further draft is made", f"intent {task}"
    if found.has_plan:
        return APPROVE, found.plan, f"the plan {found.plan} drafted for {task} waits for your decision", f"approve plan {found.plan} --from {found.branch}"
    return APPROVE, None, f"the draft of {task} waits for your decision", f"approve task {task} --from {found.branch}"


def state_of(found: draft_module.Draft, on_default: bool) -> tuple[str, str | None]:
    """The state of a draft on its branch, and whom it waits for. `approved` once the task is on the default branch, `ready`
    while a draft waits for the human, `rejected` after a rejection until the next draft, `drafting` while the drafting
    agent is due (its questions, or the draft after the answers), `questions` while they wait for the human. Whether a job
    of the agent runs right now is on no branch."""
    if on_default:
        return "approved", None
    if found.has_draft:
        return "ready", OWNER
    if found.rejections:
        return "rejected", OWNER if found.rejections >= draft_module.MAX_DRAFTS else DRAFTER
    return ("drafting", DRAFTER) if found.phase_due else ("questions", OWNER)


def intent_text(text: str) -> str:
    """The intent as the human typed it, without the header the core reads back."""
    return text.split("\n## Intent\n", 1)[-1].strip()


def numbered(text: str) -> dict[int, list[str]]:
    """The items of a numbered list by their number, each with its lines; what stands before the first item is left out."""
    items: dict[int, list[str]] = {}
    current = None
    for line in text.splitlines():
        found = ITEM.match(line)
        if found:
            current = int(found[1])
            items[current] = [found[2]]
        elif current is not None and line.strip():
            items[current].append(line.strip())
    return items


def questions_of(asked: str, answers: str | None) -> list[dict[str, Any]]:
    """The questions of the drafting agent, each with its assumption and the answer of the same number, if the answers are
    numbered; questions that are no numbered list are one question."""
    given = {number: "\n".join(lines) for number, lines in numbered(answers or "").items()}
    found = []
    for number, lines in numbered(asked).items():
        assumption = next((match[1] for match in map(ASSUMPTION.match, lines) if match), None)
        text = "\n".join(line for line in lines if not ASSUMPTION.match(line))
        found.append({"number": number, "text": text, "assumption": assumption, "answer": given.get(number)})
    if not found and asked.strip():
        found.append({"number": 1, "text": asked.strip(), "assumption": None, "answer": answers.strip() if answers else None})
    return found


def _row(repo: Path | str, found: draft_module.Draft, on_default: bool, merged: Merged | None) -> dict[str, Any]:
    created = draft_module.parse_intent(draft_module.file_text(repo, found, "intent.md").encode("utf-8"))["created"]
    state, waits_for = state_of(found, on_default)
    return {"task": found.task, "branch": found.branch, "state": state, "created": created, "waits_for": waits_for,
            "merged": merged.as_data() if merged else None}


def _intent_file(repo: Path | str, found: draft_module.Draft, name: str) -> str | None:
    """A file of the intent folder as text, or None if the branch does not hold it."""
    return draft_module.file_text(repo, found, name) if f"{draft_module.folder_of(found.task)}/{name}" in found.files else None


def _content(repo: Path | str, found: draft_module.Draft) -> dict[str, Any] | None:
    """The files of the draft at the head of its branch, as text; None while the branch holds no draft."""
    if not found.has_draft:
        return None
    present = set(_git(repo, "ls-tree", "-r", "--name-only", found.head, "--", *found.draft_paths()).splitlines())
    files = [path for path in draft_module.draft_files(repo, found) if path in present]
    content = {name: [_file(repo, found.head, path) for path in files if path.startswith(prefix)] for name, prefix in CONTENT.items()}
    return {**content, "plan": _file(repo, found.head, found.plan_path) if found.plan_path in files else None}


def _file(repo: Path | str, commit: str, path: str) -> dict[str, str]:
    return {"path": path, "text": _git(repo, "show", f"{commit}:{path}", strip=False)}


def _run(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([program("git"), "-C", str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True)


def _git(repo: Path | str, *args: str, strip: bool = True) -> str:
    done = _run(repo, *args)
    if done.returncode != 0:
        raise draft_module.DraftError(f"git {args[0]}: {done.stderr.decode('utf-8', errors='replace').strip() or 'failed'}")
    text = done.stdout.decode("utf-8", errors="replace")
    return text.strip() if strip else text
