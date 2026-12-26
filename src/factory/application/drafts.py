"""The drafts of a project as the command center reads them (RC-013, ADR-0016; C.1e): every local branch `draft/TASK-NNNN`
with its state, and one draft with its intent, the questions of the drafting agent with the answers the human gave, and
the files of the draft as text.

Read only: everything comes from `git show`, `git ls-tree` and `git for-each-ref` of the branch, the way the core reads
a draft (`draft.read_draft`); nothing is checked out and nothing is written.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from factory import draft as draft_module, plan as plan_module
from factory.application import overview as overview_view
from factory.application.context import _task, Context, Result
from factory.application.errors import Refused, Usage, action
from factory.application.plan import _team_rows
from factory.status import ArtifactError, read_task

DRAFT_BRANCHES = "refs/heads/draft/"
TASK = re.compile(r"TASK-\d{4}")
ITEM = re.compile(r"^ {0,3}(\d+)[.)]\s+(.*?)\s*$")                       # an item of a numbered list in Markdown
ASSUMPTION = re.compile(r"^\W*Assumption if not answered:?\**\s*(.*?)\s*$", re.IGNORECASE)
CONTENT = {"requirements": "requirements/", "tasks": "tasks/", "tests": "tests/"}       # the plan is the one file plans/<plan>.yaml


def draft_list(context: Context) -> Result:
    """Every draft of the project with its state; a branch whose intent cannot be read is named under `unreadable`."""
    on_default = set(overview_view.tasks_of(context.project, context.head))
    drafts, unreadable = [], []
    for task in draft_tasks(context.project):
        try:
            found = draft_module.read_draft(context.project, task)
            drafts.append(_row(context.project, found, task in on_default))
        except draft_module.DraftError as exc:
            unreadable.append({"branch": draft_module.branch_of(task), "text": str(exc)})
    return Result("done", {"drafts": drafts, "unreadable": unreadable})


def draft_show(context: Context, task: str) -> Result:
    """One draft: its intent, the questions with the answers given, and its files as text. `not_found` without a branch."""
    task = _task(task)
    try:
        found = draft_module.read_draft(context.project, task)
        if found is None:
            raise Usage("not_found", f"this project has no draft of {task}: there is no branch {draft_module.branch_of(task)} "
                        "in its clone", action("choose a draft from the list of drafts"))
        return Result("done", _details(context, found))
    except (draft_module.DraftError, ArtifactError) as exc:
        raise Refused("draft_unreadable", f"the branch {draft_module.branch_of(task)} cannot be read: {exc}",
                      action("look at the branch in a terminal")) from None


def _details(context: Context, found: draft_module.Draft) -> dict[str, Any]:
    on_default = found.task in overview_view.tasks_of(context.project, context.head)
    asked = _intent_file(context.project, found, "questions.md")
    answers = _intent_file(context.project, found, "answers.md")
    return {**_row(context.project, found, on_default), "head": found.head, "requirement": found.requirement,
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


def state_of(found: draft_module.Draft, on_default: bool) -> str:
    """`approved` once the task is on the default branch, `ready` while a draft waits for the human, `rejected` after a
    rejection until the next draft, `questions` before the first draft: asked, answered, or not yet asked."""
    if on_default:
        return "approved"
    if found.has_draft:
        return "ready"
    return "rejected" if found.rejections else "questions"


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


def _row(repo: Path | str, found: draft_module.Draft, on_default: bool) -> dict[str, Any]:
    created = draft_module.parse_intent(draft_module.file_text(repo, found, "intent.md").encode("utf-8"))["created"]
    return {"task": found.task, "branch": found.branch, "state": state_of(found, on_default), "created": created}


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
    return subprocess.run(["git", "-C", str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True)


def _git(repo: Path | str, *args: str, strip: bool = True) -> str:
    done = _run(repo, *args)
    if done.returncode != 0:
        raise draft_module.DraftError(f"git {args[0]}: {done.stderr.decode('utf-8', errors='replace').strip() or 'failed'}")
    text = done.stdout.decode("utf-8", errors="replace")
    return text.strip() if strip else text
