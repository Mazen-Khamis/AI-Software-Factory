"""The steps `factory init` performs itself, one at a time, each read again before it is done (FR-175, SR-048).

A step is performed from the plan as it stands: `init` plans again after every
step, so an interrupted run continues from what it finds and repeats nothing.
Each change the owner must stand behind is confirmed first at the terminal;
the signed commit is confirmed by the passphrase `ssh-keygen` asks for.
"""

from __future__ import annotations

import json
import os

from factory import project_github, project_init, project_publish, project_setup, shell
from factory.merge_rule import GitHubError
from factory.project_publish import OWNER_BRANCH, PublishError
from factory.records_branch import RECORDS_BRANCH, RecordsInvalid, WriteRefused


class Stopped(Exception):
    """A step failed; the message says which, why, and what stays. The next run continues from there."""


class NotKept(Exception):
    """A step was done, but the plan read afterwards still shows it open: GitHub did not keep the change."""


class Blocked(Exception):
    """GitHub refused a change of the baseline: the item is BLOCKED, never set weaker (RC-010)."""

    def __init__(self, step: str, why: str) -> None:
        super().__init__(why)
        self.step = step


def perform(context, made: project_init.Plan, step: project_init.Step, github, confirm, again: bool = False) -> bool | str | None:
    """Perform one open step. True: done; False: the owner declined; None: a step init does not perform;
    a text: what init leaves to the owner, because it would have to lower a setting. `confirm(question)` asks the owner.
    `again`: the step was done in this run and is open again; it is sent once only (SR-048: read back, never repeated blindly)."""
    try:
        if step.kind == project_init.REMOTE:
            return _github_item(context, step, github, confirm, again)
        if again:
            raise NotKept(f"{step.id} was done, but the plan still shows: {step.observed}")
        if step.id == "commit":
            return _commit(context, made, step)
        if step.id == "default-branch":
            return _push_main(context, confirm)
        if step.id == "publish":
            return _publish(context, made, step, github, confirm)
        if step.id == "records-branch":
            return _records_branch(context, step, confirm)
        if step.id == "signing-config":
            return _signing_config(context, step, confirm)
    except (PublishError, GitHubError, WriteRefused, RecordsInvalid) as exc:
        raise Stopped(f"{step.id}: {exc}") from None
    return None


def _commit(context, made: project_init.Plan, step: project_init.Step) -> bool:
    key = context.config.key("human")
    branch = OWNER_BRANCH if OWNER_BRANCH in step.work else None
    context.report.show(f"committing {len(made.to_stage)} files on {branch or 'main'}, signed with the human key {key} "
                        "(ssh-keygen may ask its passphrase)")
    commit = project_publish.commit_signed(context.project, key, list(made.to_stage), branch)
    context.report.show(f"committed {commit[:7]} and verified against {project_publish.SIGNERS_PATH}")
    return True


def _push_main(context, confirm) -> bool:
    if not confirm("Push main to origin? [y/N]"):
        return False
    project_publish.push(context.project, "main")
    context.report.show("pushed main to origin")
    return True


def _github_item(context, step: project_init.Step, github, confirm, again: bool) -> bool | str:
    """One item of the baseline: each change shown in full, confirmed, sent. Nothing is ever lowered (SR-048)."""
    changes = project_github.changes_for(step.id, github)
    if not changes:
        return (f"{step.id}: {step.observed}. init lowers no setting, so this stays as it is; change it yourself on GitHub "
                f"if you want the baseline exactly, then run {shell.in_words('factory init')} again")
    if again:
        raise NotKept(f"{step.id} was set, but reading it back still shows: {step.observed}")
    for change in changes:
        context.report.show(f"{step.id}: {change.summary}")
        context.report.show(json.dumps(change.body, indent=2))
        if not confirm("Send this change to GitHub? [y/N]"):
            return False
        try:
            change.send(github)
        except GitHubError as exc:
            raise Blocked(step.id, f"GitHub refused the change: {exc}. The setting stays as it is; init never sets a weaker one. "
                          "A plan, a visibility or a missing permission of your login can be the reason") from None
        context.report.show("sent; read back by the next plan")
    return True


def _signing_config(context, step: project_init.Step, confirm) -> bool:
    """The signing configuration of the clone for the owner's own commits; only the path of the .pub file is written."""
    public = f"{os.path.abspath(context.config.key('human'))}.pub"
    if not confirm(f"Set gpg.format ssh and user.signingkey {public} in the configuration of this clone? [y/N]"):
        return False
    project_publish.configure_signing(context.project, public)
    context.report.show(f"set gpg.format ssh and user.signingkey {public} for this clone")
    return True


def _records_branch(context, step: project_init.Step, confirm) -> bool:
    """Create, push or fetch the records branch (8.1, step 4). The recording key signs the first commit; nothing else."""
    if step.work.startswith("fetch"):
        project_publish.fetch(context.project, RECORDS_BRANCH)
        context.report.show(f"fetched {RECORDS_BRANCH} from origin")
        return True
    if step.work.startswith("create"):
        key = context.config.key("recording")
        if not confirm(f"Create the branch {RECORDS_BRANCH}, its first commit signed with the recording key {key}, and push it? [y/N]"):
            return False
        commit = project_setup.create_records_branch(context.project, key)
        context.report.show(f"created {RECORDS_BRANCH} at {commit[:7]}")
    elif not confirm(f"Push {RECORDS_BRANCH} to origin? [y/N]"):
        return False
    project_publish.push(context.project, RECORDS_BRANCH)
    context.report.show(f"pushed {RECORDS_BRANCH} to origin")
    return True


def _publish(context, made: project_init.Plan, step: project_init.Step, github, confirm) -> bool:
    if step.work.startswith("push"):
        if not confirm(f"Push {OWNER_BRANCH} to origin? [y/N]"):
            return False
        project_publish.push(context.project, OWNER_BRANCH)
        context.report.show(f"pushed {OWNER_BRANCH} to origin")
    if not confirm(f"Open a pull request for {OWNER_BRANCH} on GitHub? [y/N]"):
        return False
    pull = project_publish.open_pull_request(github, OWNER_BRANCH, list(made.to_stage))
    project_publish.switch(context.project, "main")
    context.report.show(f"opened pull request #{pull['number']} ({pull.get('html_url', '')}); HEAD is main again")
    return True
