"""Creating a project with its repository (FR-200, SR-058; ADR-0029, points 1 to 3): `factory project create`.

Five steps, in this order: the repository on GitHub, the clone, what `factory init` does, the push, the registry. The steps
`init` and `push` are one run of `factory init`, which pushes what it committed and then sets the rules of the repository.
Nothing is ever deleted. What was done is read from GitHub, the clone and the registry at every call, so the same command
goes on where the one before it stopped. What this command did not make is refused (`factory.application.new_project`).

The human key signs the frame, at the terminal. With `--session`, as the command center asks, nothing is ever created:
`owner_problems` of `factory.project_setup` takes a first frame of the human key only, so a project whose frame a session
key signed would be refused by the factory itself. The refusal names the reason and the command for the terminal.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Callable, NoReturn

from factory import project_init, project_publish, project_setup, shell
from factory.application import actions, answer, new_project, projects, registry, setup
from factory.application.config import PROJECT_CREATE, SESSION_ACTIONS, config_file
from factory.application.context import Context, Result, _epoch
from factory.application.errors import CommandError, PlatformProblem, Refused, Usage, action, command
from factory.application.keys import _held_session, _person_present
from factory.application.new_project import OPEN, Making, Wish
from factory.records_branch import RecordsInvalid
from factory.secret_forms import SECRETS
from factory.session import NAMESPACE, POLICY_PATH, SIGNATURE_PATH

STEPS = {"repository": "create the repository on GitHub", "clone": "clone it into the projects folder",
         "init": "write the files and the frame of the factory and commit them, signed with the human key",
         "push": "push main and the records branch and set the rules of the repository",
         "register": "register the project on this machine"}
LOCAL = "local"
NEEDS_THE_HUMAN_KEY = ("the first commit of a project holds its frame, and the factory takes only one signed with the human key, which the "
                       "command center never has")
STUCK = (project_init.BLOCKED, "to do", "owner")        # the states of a step of `init` that keep the project from being set up


def project_create(context: Context, name: str, description: str, confidentiality: str, *, agent: str | None = None, session_only: bool = False,
                   confirm: Callable[[str], bool], present: Callable[[project_init.Plan, list[str], bool], None]) -> Result:
    """Create a project with its repository, shown in full and confirmed by the person at the terminal before the first step.
    `init` then asks again before each of its changes (SR-048)."""
    wish = _checked(name, description, confidentiality, agent)
    if session_only:
        _refuse_the_page(context, wish)
    _person_present("human")
    making = new_project.looked_at(context, wish)
    _show(making)
    if not confirm(f"Create the project {wish.name}? [y/N]"):
        context.report.show("nothing was created")
        return Result("nothing_to_do", _data(making), command(wish.command))
    return _made(making, confirm, present)


def _show(making: Making) -> None:
    """What will happen, before the person confirms it: also with --json, which leaves out what `show` writes."""
    show, wish = making.context.report.note, making.wish
    show(f"This creates the {making.visibility} repository {making.name} on GitHub, in the account {making.name.split('/')[0]} your gh is signed "
         f"in to, and the project {wish.name} in {making.folder}. Confidentiality: {wish.confidentiality}.")
    show(f"Description, for GitHub and the README{'' if wish.private else ', where everybody can read it'}: {wish.description}")
    for number, (step, title) in enumerate(STEPS.items(), start=1):
        show(f"  {number}. {step}: {title}")
    show("What exists from an attempt before is kept and not done again. The steps init and push ask before each change.")


# ---------------------------------------------------------------- what is asked for

def _checked(name: str, description: str, confidentiality: str, agent: str | None) -> Wish:
    """The inputs within the bounds of the catalog, the description as one paragraph. Nothing is read before this."""
    if not re.fullmatch(actions.NEW_PROJECT.pattern, name):
        raise Usage("name_malformed", f"{name!r} cannot name a project: use small letters, digits and hyphens, at most 100, no hyphen first, "
                                      "and no name Windows keeps for itself")
    description = " ".join(description.split())
    if not description or len(description) > actions.DESCRIPTION.longest or any(unicodedata.category(sign) == "Cc" for sign in description):
        raise Usage("description_malformed", f"the description is a text of 1 to {actions.DESCRIPTION.longest} characters without control signs; "
                                             f"this one has {len(description)} characters")
    if SECRETS.search(description) or SECRETS.search(name):
        raise Refused("description_holds_a_secret", "the name or the description holds something with the form of a secret; nothing was created",
                      action("take it out"))
    if confidentiality == LOCAL:
        raise Refused("level_not_supported", "the factory does not work on a project of the level 'local only' (SR-040), so it creates none; "
                      "nothing was created", action("choose open or restricted, or keep this project outside the factory"))
    return Wish(name, description, confidentiality, agent)


def _refuse_the_page(context: Context, wish: Wish) -> NoReturn:
    """Why the command center does not create this project: the first condition of SR-058 that does not hold, and where all
    hold, the key that signs the frame. Reads the configuration and the registered projects; asks GitHub nothing."""
    if wish.confidentiality != OPEN:
        code, why = "project_not_open", f"a project that is {wish.confidentiality} is created from the terminal only (ADR-0029)"
    elif PROJECT_CREATE not in context.config.session_actions:
        code, why = "not_in_configuration", f"{NEEDS_THE_HUMAN_KEY}; {config_file()} does not list {PROJECT_CREATE} in {SESSION_ACTIONS} either, and that alone would open no way"
    elif not any(_has_a_session(context, folder) for folder in registry.read()):
        code, why = "no_session", f"{NEEDS_THE_HUMAN_KEY}; no session is open either, and that alone would open no way"
    else:
        code, why = "frame_needs_human_key", NEEDS_THE_HUMAN_KEY
    raise Refused(code, f"{why}; nothing was created and nothing was signed", command(wish.command))


def _has_a_session(context: Context, folder: Path) -> bool:
    """Whether the project has an open session; one that cannot be read has none to rely on."""
    reader = Context(new_project.config_of(context, folder), reading=True)
    try:
        opened = _held_session(reader)
        return opened is not None and not opened.over(reader.read(), _epoch(reader))
    except (CommandError, RecordsInvalid, ValueError, OSError):
        return False


# ---------------------------------------------------------------- the five steps

def _made(making: Making, confirm: Callable[[str], bool], present: Callable[..., None]) -> Result:
    """The steps in their order; one that fails, or a Ctrl+C, stops the rest and is named with what exists."""
    step = "repository"
    try:
        _repository(making)
        step = "clone"
        _clone(making)
        step = "init"
        done = _set_up(making, confirm, present)
        step = "register"
        projects.projects_add(making.context, str(making.folder))
    except (Exception, KeyboardInterrupt) as exc:
        return _stopped(making, "push" if step == "init" and _frame_is_on_main(making) else step, exc)
    waiting = [{"step": one["id"], "why": one["diagnosis"]} for one in done.data["plan"] if one["state"] == "waiting" and one["work"]]
    if project_setup._show(making.folder, "main", SIGNATURE_PATH) is None:
        waiting.insert(0, {"step": "policy", "why": _policy_first()})
    making.context.report.show(f"created {making.wish.name}: {making.repository['html_url']}, {making.folder}", "green")
    next_step = action(f"in the folder {making.folder}: {waiting[0]['step']}: {waiting[0]['why']}") if waiting else command("factory portfolio")
    return Result("done", {**_data(making, "done"), "exists": _exists(making), "setup": done.data["result"], "waiting": waiting}, next_step)


def _policy_first() -> str:
    """The step a new project needs next. After the first intent it would move the default branch under the draft."""
    sign = shell.in_words(shell.line(f'ssh-keygen -Y sign -f "<human key>" -n {NAMESPACE} {POLICY_PATH}'))
    return (f"sign it before the first intent and before factory serve --session, which starts for none of your projects without it: "
            f"on a new branch owner/policy, write in {POLICY_PATH} what a session may approve, run {sign}, commit both files with your signature, "
            "push the branch and open its pull request, which is also the first one the checks need")


def _repository(making: Making) -> None:
    if making.repository is not None:
        making.context.report.show(f"repository: {making.name} exists from an attempt before")
        return
    new_project.write_note(making, None)                  # before GitHub is asked: no repository is made that is not known here
    making.repository = making.github.create_repository(making.wish.body)
    new_project.write_note(making, making.repository["id"])
    making.context.report.show(f"repository: created {making.name}, {making.visibility}")


def _clone(making: Making) -> None:
    if making.folder.exists():
        making.context.report.show(f"clone: {making.folder} exists from an attempt before")
        return
    project_publish.clone(making.name, making.folder)
    making.context.report.show(f"clone: {making.folder}")


def _set_up(making: Making, confirm: Callable[[str], bool], present: Callable[..., None]) -> Result:
    """The steps `init` and `push`: one run of `factory init` in the clone. Raises Refused if it leaves a step undone that need
    not wait; the rule of main waits for the first run of the gate, as after every `factory init`."""
    wish, context = making.wish, making.context
    inside = Context(new_project.config_of(context, making.folder, making.name), context.report)
    done = setup.init(inside, dry_run=False, agent=new_project.agent_of(wish), confidentiality=wish.confidentiality, confirm=confirm,
                      present=present, readme=f"# {wish.name}\n\n{wish.description}\n".encode("utf-8"))
    stuck = sorted((one for one in done.data["plan"] if one["state"] in STUCK), key=lambda one: STUCK.index(one["state"]))
    if stuck:
        first = stuck[0]
        why = f" ({first['diagnosis']})" if first["diagnosis"] else ""
        raise Refused("setup_not_finished", f"{first['id']}: {first['work'] or first['observed']}{why}")
    return done


def _frame_is_on_main(making: Making) -> bool:
    return project_setup._show(making.folder, "main", project_setup.FRAME_PATH) is not None


# ---------------------------------------------------------------- the answer

def _stopped(making: Making, step: str, exc: BaseException) -> Result:
    """The step that did not finish, why, what exists now, and the command that goes on from there."""
    if isinstance(exc, KeyboardInterrupt):
        outcome, code, why = "interrupted", "interrupted", "it was interrupted"
    elif isinstance(exc, project_publish.PublishError):
        outcome, code, why = PlatformProblem.outcome, "project_step_failed", str(exc)
    else:
        error = answer.translate(exc)
        outcome, code, why = error.outcome, "project_step_failed", error.text
    exists = _exists(making)
    text = (f"the step {step} ({STEPS[step]}) did not finish: {why}. {'What exists: ' + '; '.join(exists) if exists else 'Nothing of the project exists yet'}. "
            "Nothing was deleted; the same command goes on from here")
    return Result(outcome, {**_data(making, "failed", step), "exists": exists}, command(making.wish.command), {"code": code, "text": text})


def _exists(making: Making) -> list[str]:
    """What there is of the project, as GitHub answered and as the clone says now."""
    if not making.repository:
        return []
    found = [f"the {making.visibility} repository {making.repository['html_url']}"]
    if making.folder.exists():
        clone = project_init.observe_clone(making.folder, making.name)
        found.append(f"the clone {making.folder}")
        if clone.local_main and _frame_is_on_main(making):
            found.append(f"the frame on main, at {clone.local_main[:7]}")
        if clone.remote_main and clone.remote_main == clone.local_main:
            found.append("main on GitHub")
        if clone.remote_records is True:
            found.append("the records branch on GitHub")
    return found


def _data(making: Making, state: str = "not_started", at: str = "register") -> dict[str, Any]:
    """The data of the answer: the steps up to `at` are done, `at` has the state, the ones after it are not started."""
    names = list(STEPS)
    states = ["done"] * names.index(at) + [state] + ["not_started"] * len(names) if state != "not_started" else [state] * len(names)
    return {"name": making.wish.name, "repository": making.name, "visibility": making.visibility, "confidentiality": making.wish.confidentiality,
            "folder": str(making.folder), "steps": [{"step": name, "title": STEPS[name], "state": of} for name, of in zip(names, states)],
            "exists": [], "setup": None, "waiting": []}
