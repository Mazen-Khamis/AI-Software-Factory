"""The steps `factory init` performs itself, one at a time, each read again before it is done (FR-175, SR-048).

A step is performed from the plan as it stands: `init` plans again after every
step, so an interrupted run continues from what it finds and repeats nothing.
Each change the owner must stand behind is confirmed first at the terminal;
the signed commit is confirmed by the passphrase `ssh-keygen` asks for.
"""

from __future__ import annotations

from factory import project_init, project_publish
from factory.merge_rule import GitHubError
from factory.project_publish import OWNER_BRANCH, PublishError


class Stopped(Exception):
    """A step failed; the message says which, why, and what stays. The next run continues from there."""


def perform(session, made: project_init.Plan, step: project_init.Step, github, confirm) -> bool | None:
    """`confirm(question)` asks the owner."""
    """Perform one open step. True: done; False: the owner declined; None: a step init does not perform."""
    try:
        if step.id == "commit":
            return _commit(session, made, step)
        if step.id == "default-branch":
            return _push_main(session, confirm)
        if step.id == "publish":
            return _publish(session, made, step, github, confirm)
    except (PublishError, GitHubError) as exc:
        raise Stopped(f"{step.id}: {exc}") from None
    return None


def _commit(session, made: project_init.Plan, step: project_init.Step) -> bool:
    key = session.config.key("human")
    branch = OWNER_BRANCH if OWNER_BRANCH in step.work else None
    session.out.show(f"committing {len(made.to_stage)} files on {branch or 'main'}, signed with the human key {key} "
                     "(ssh-keygen may ask its passphrase)")
    commit = project_publish.commit_signed(session.project, key, list(made.to_stage), branch)
    session.out.show(f"committed {commit[:7]} and verified against {project_publish.SIGNERS_PATH}")
    return True


def _push_main(session, confirm) -> bool:
    if not confirm("Push main to origin? [y/N]"):
        return False
    project_publish.push(session.project, "main")
    session.out.show("pushed main to origin")
    return True


def _publish(session, made: project_init.Plan, step: project_init.Step, github, confirm) -> bool:
    if step.work.startswith("push"):
        if not confirm(f"Push {OWNER_BRANCH} to origin? [y/N]"):
            return False
        project_publish.push(session.project, OWNER_BRANCH)
        session.out.show(f"pushed {OWNER_BRANCH} to origin")
    if not confirm(f"Open a pull request for {OWNER_BRANCH} on GitHub? [y/N]"):
        return False
    pull = project_publish.open_pull_request(github, OWNER_BRANCH, list(made.to_stage))
    project_publish.switch(session.project, "main")
    session.out.show(f"opened pull request #{pull['number']} ({pull.get('html_url', '')}); HEAD is main again")
    return True
