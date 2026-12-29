"""Approval, rejection and merge of a change.

Specifications: docs/03-architecture/spec/github-and-ci.md, sections 6.2 and 9;
record formats, section 6; ADR-0005.

Three steps, each for the change of one completed agent run:

    approve_change    the owner approves exactly the head of the pull request (FR-022)
    reject_change     the owner rejects it, with a reason (FR-034); in a session with the session key, like an approval
    merge             the core merges it, only if every condition holds (FR-032, FR-033)

The first two write a record that only a human key can sign. This module has no
configuration for that key and stores nothing about it: the key is the one the
caller passes, in a command the owner runs himself on his own machine (SR-006).
`merge` needs no human key, and no key at all unless it has to write a blocker.

The rule for a merge is not written here. It is `factory.merge_rule`, the same
text that the job `approval-gate` of the project runs. The core applies it with
the bundle and the trusted root stored in the evidence, and in addition asks
GitHub for the result of both required checks on the head.

The core never merges around GitHub: it calls `gh pr merge` without `--admin`,
so the protection rule of the default branch refuses what it refuses for
everyone (FR-033).
"""

from __future__ import annotations

import calendar
import inspect
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from factory import merge_rule, project_setup, session as session_module
from factory.adapters import Clock
from factory.merge_rule import GitHubError
from factory.programs import program
from factory.records import new_record_id
from factory.task_branch import branch_name
from factory.records_branch import ROLE_HUMAN, SIGNERS_PATH, Record, RecordsBranch, role_of
from factory.verification import GitHub, PullRequest

RECHECK_LABEL = "factory-recheck"
REASON_LENGTH = 500                 # characters of the reason of a rejection: plain text the human types (RC-005, O-8)
REQUIRED_CHECKS = project_setup.REQUIRED_CHECKS
ACTIONS_APP = "github-actions"
SHIPPED = project_setup.SHIPPED


class ChangeRefused(Exception):
    """The step was not taken. Nothing was written and nothing was changed on GitHub."""


@dataclass(frozen=True)
class MergeStep:
    """What one step did, the records it wrote, and why it refused."""
    run_id: str
    action: str
    written: tuple[str, ...] = ()
    pull_request: int | None = None
    reasons: tuple[str, ...] = ()
    merged: bool = False


def _time(moment) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


shipped_files = project_setup.shipped_files


class Merge:
    """The core's part of the approval, the rejection and the merge of a change."""

    def __init__(self, project_repo: Path | str, records_branch: RecordsBranch, github: GitHub,
                 clock: Clock | None = None, remote: str | None = "origin") -> None:
        self.repo = Path(project_repo)
        self.records = records_branch
        self.github = github
        self.clock = clock or Clock()
        self.remote = remote          # where the records branch is pushed; None pushes nothing

    def _records_of_sessions(self, project: str | None) -> dict[str, Any]:
        """What the rule for an owner change needs to read the grants of sessions: the records branch and the project.

        Empty without a project, and while the rule does not take them yet: the rule of before C.1c-2 knows no session,
        and an owner commit signed with a session key is then refused as one signed by a key that is not the owner's.
        """
        if project is None or "records_dir" not in inspect.signature(merge_rule.check_owner_change).parameters:
            return {}
        return {"records_dir": self.repo, "records_ref": f"refs/heads/{self.records.branch}", "project": project}

    # ------------------------------------------------------------ the change

    def _change(self, run_id: str) -> tuple[list[Record], dict[str, Any], dict[str, Any], PullRequest]:
        """Records, work order, run record and open pull request of the change of one agent run."""
        records = self.records.read_records()
        runs = [r for r in records if r.kind == "run" and r.id == run_id]
        orders = [r for r in records if r.kind == "workorder" and r.data["run"] == run_id]
        if not runs or not orders:
            raise ChangeRefused(f"the run {run_id} has no work order and run record")
        run, order = runs[0].data, orders[0].data
        if run["outcome"] != "completed":
            raise ChangeRefused(f"the run {run_id} did not end completed; it has no change")
        branch = branch_name(order)                       # a correction attempt continues the branch of the failed one (FR-182)
        pulls = self.github.open_pull_requests(branch)
        if not pulls:
            raise ChangeRefused(f"the task branch {branch} has no open pull request")
        pull = PullRequest(int(pulls[0]["number"]), pulls[0]["head"]["sha"], pulls[0].get("html_url", ""))
        if pull.head != run["implementation_commit"]:
            raise ChangeRefused(f"the head of pull request {pull.number} is {pull.head}, "
                                f"not the commit {run['implementation_commit']} the core wrote")
        return records, order, run, pull

    def _write(self, data: dict[str, Any], path: str, key: Path | str) -> None:
        with tempfile.TemporaryDirectory(prefix="factory-merge-") as tmp:
            file = Path(tmp) / "record.yaml"
            file.write_bytes(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))
            self.records.write_record(file, path, key)

    def _session_problems(self, session: session_module.OpenSession, records: list[Record], task: str,
                          default_head: str | None, plan: str | None = None) -> list[str]:
        """Why the session may not approve or reject the change of this task now; empty if it may (ADR-0013, point 6).

        With `plan`, why it may not approve a routine change of that plan by itself (FR-183, proposed).
        """
        try:
            policy = session_module.read_policy(self.repo, default_head) if default_head else None
        except session_module.PolicyInvalid as exc:
            return [str(exc)]
        now = int(calendar.timegm(self.clock.now().timetuple()))
        return session.problems(records, now, policy, task, plan)

    def _human(self, key: Path | str) -> str:
        """The principal of a human key, for the field `by` of a record only a human signs.

        Raises ChangeRefused for the recording key: no step of the factory can
        approve or reject (SR-006). A key that is on no list, and a human who
        is not an approver, are refused by the records branch.
        """
        principal = self.records.principal_of(key)
        if role_of(principal) != ROLE_HUMAN:
            raise ChangeRefused(f"an approval or a rejection is signed with a human key, not with the key of {principal}")
        return principal

    def _push(self) -> None:
        if self.remote is not None:
            self.records.push_records(self.remote)

    # --------------------------------------------------------------- approve

    def approve_change(self, run_id: str, human_key: Path | str | None, note: str | None = None, *,
                       session: session_module.OpenSession | None = None, default_head: str | None = None,
                       graded=None) -> MergeStep:
        """Write the approval of the change of a run, for the head of its pull request and its evidence (FR-022).

        Then push the records branch and start `approval-gate` again by adding
        the label `factory-recheck` to the pull request; a label that is
        already there is removed first, because only adding it is an event.

        Raises ChangeRefused, and writes nothing, if the pull request is not
        open, its head is not the commit the core wrote, no passed evidence
        exists for that head, or the commit was rejected. The approval itself
        decides nothing more: whether the change may be merged is the rule for
        a merge.

        In a session (ADR-0013, RC-005) the session key signs
        instead of the human key, only if the session is still valid, within
        its count, and the policy at `default_head` is the one of its grant
        and allows the task; the record names the session and the policy.

        With `graded` (factory.grades.Graded of grade 1; RC-015, proposed) the
        core approves a routine change of a task of a plan by itself: the
        session must cover the plan, and the record names the plan, the grade
        and every criterion as checked. A grade other than 1 is refused.
        """
        records, order, run, pull = self._change(run_id)
        if graded is not None and (session is None or graded.grade != 1):
            raise ChangeRefused(f"a change of grade {graded.grade} is approved by a human, one by one" if session
                                else "the core approves a change by itself inside an open session only")
        if session is not None:
            problems = self._session_problems(session, records, order["task"], default_head, graded.plan if graded else None)
            if problems:
                raise ChangeRefused("; ".join(problems))
        evidence = [r for r in records if r.kind == "evidence" and r.data["agent_run"] == run_id
                    and r.data["implementation_commit"] == pull.head and r.data["result"] == "passed"]
        if not evidence:
            raise ChangeRefused(f"no passed evidence exists for the commit {pull.head} of the run {run_id}")
        rejected = [r.id for r in records if r.kind == "rejection" and r.data["covers"][0]["commit"] == pull.head]
        if rejected:
            raise ChangeRefused(f"the commit {pull.head} was rejected with {rejected[0]}; a rejection is not taken back")
        cover = {"kind": "change", "ref": order["task"], "commit": pull.head, "evidence": evidence[-1].id}
        now = int(calendar.timegm(self.clock.now().utctimetuple()))
        policy = session_module.policy_or_none(self.repo, default_head) if default_head else None
        existing = [r.id for r in records if r.kind == "approval" and r.data["covers"][0] == cover
                    and session_module.still_counts(r, records, now, policy)]   # one that no longer counts is given again (#182)
        if existing:
            approval_id, written = existing[-1], ()
        else:
            now = self.clock.now()
            approval_id = new_record_id("APR", {r.id for r in records}, now)
            data = {"schema": "factory/approval/1", "id": approval_id, "created": _time(now),
                    "by": self._human(human_key) if session is None else session.principal, "covers": [cover]}
            if session is not None:
                data.update(session=session.id, policy=session.policy_hash)
            if graded is not None:
                data.update(plan=graded.plan, grade=1, criteria=dict(graded.checked))
            if note:
                data["note"] = note
            self._write(data, f"approvals/changes/{pull.head}/{approval_id}.yaml",
                        human_key if session is None else session.key)
            written = (approval_id,)
        self._push()
        self.github.remove_label(pull.number, RECHECK_LABEL)
        self.github.add_label(pull.number, RECHECK_LABEL)
        action = "approval written" if written else f"approval {approval_id} exists already"
        return MergeStep(run_id, f"{action}; approval-gate started again", written, pull.number)

    # ---------------------------------------------------------------- reject

    def reject_change(self, run_id: str, human_key: Path | str | None, reason: str, *,
                      session: session_module.OpenSession | None = None, default_head: str | None = None) -> MergeStep:
        """Write the rejection of the change of a run with its reason, and close the pull request (FR-034).

        The comment on the pull request names the rejection. The task branch is
        not deleted, so that the commit the record names stays reachable.
        Raises ChangeRefused, and writes nothing, without a reason, with one of
        more than REASON_LENGTH characters, or without an open pull request of
        the commit the core wrote.

        In a session (RC-005, O-8 as the human corrected it on 6 Dec 2026) the
        session key signs instead of the human key, under the same checks as an
        approval: the session is still valid, within its count, and the policy
        at `default_head` is the one of its grant and allows the task. The
        record names the session and the policy, and counts toward the count.
        """
        if not isinstance(reason, str) or not reason.strip():
            raise ChangeRefused("a rejection needs a reason")
        if len(reason.strip()) > REASON_LENGTH:
            raise ChangeRefused(f"the reason of a rejection has at most {REASON_LENGTH} characters; this one has {len(reason.strip())}")
        records, order, run, pull = self._change(run_id)
        if session is not None:
            problems = self._session_problems(session, records, order["task"], default_head)
            if problems:
                raise ChangeRefused("; ".join(problems))
        now = self.clock.now()
        rejection_id = new_record_id("REJ", {r.id for r in records}, now)
        data = {"schema": "factory/rejection/1", "id": rejection_id, "created": _time(now),
                "by": self._human(human_key) if session is None else session.principal,
                "covers": [{"kind": "change", "ref": order["task"], "commit": pull.head}], "reason": reason.strip()}
        if session is not None:
            data.update(session=session.id, policy=session.policy_hash)
        self._write(data, f"rejections/changes/{pull.head}/{rejection_id}.yaml", human_key if session is None else session.key)
        self._push()
        self.github.comment(pull.number, f"Rejected by the owner with the record `{rejection_id}` on the records branch. "
                                         "The reason is in that record. The task branch is kept.")
        self.github.close_pull_request(pull.number)
        return MergeStep(run_id, "rejection written; pull request closed", (rejection_id,), pull.number)

    # ----------------------------------------------------------------- merge

    def merge(self, run_id: str, recording_key: Path | str) -> MergeStep:
        """Merge the change of a run, only if every condition of section 9 holds, checked by the core itself.

        1. The checks of the project of section 8.3 (factory.project_setup).
           If one fails, a blocker `rule_missing` is written and nothing is merged.
        2. The default branch is still at the base commit of the work order.
           If it has moved, a blocker `base_moved` is written and nothing is merged.
        3. The head of the pull request is the commit of evidence and approval.
        4. The rule for a merge holds, checked with the stored bundle and
           trusted root, and `approval-gate` passed on the head.
        5. Both required checks passed on the head.

        Then `gh pr merge <n> --merge --match-head-commit <commit>`, and
        afterwards the tree of the default branch must equal the tree of the
        implementation commit. A difference is reported as a failure of FR-032.

        The local default branch must be the one of GitHub; if it is not,
        nothing is merged and nothing is written.

        A refusal writes no record, except the blockers `base_moved` and
        `rule_missing`, which are signed with `recording_key`.
        """
        records, order, run, pull = self._change(run_id)
        default = self.github.repository()["default_branch"]
        base = self.github.branch(default)["sha"]

        # condition 2
        if base != order["base_commit"]:
            existing = [r.id for r in records if r.kind == "blocker" and r.data["reason"]["code"] == "base_moved"
                        and r.data["affects"]["run"] == run_id]
            if existing:
                return MergeStep(run_id, f"nothing merged: the blocker {existing[0]} says that the default branch has moved",
                                 (), pull.number, (f"{default} is at {base}, the work order starts from {order['base_commit']}",))
            blocker = self._blocker(records, order, recording_key, pull.number,
                                    f"The default branch {default} has moved since the work order: it is at {base}, "
                                    f"the work order starts from {order['base_commit']}. The change is not merged; "
                                    "the task is started again on the new base after a decision.")
            self._push()
            return MergeStep(run_id, "blocker written: base_moved", (blocker,), pull.number,
                             (f"{default} is at {base}, the work order starts from {order['base_commit']}",))

        local = subprocess.run([program("git"), "-C", str(self.repo), "rev-parse", "--verify", "--quiet", f"refs/heads/{default}^{{commit}}"],
                               stdin=subprocess.DEVNULL, capture_output=True).stdout.decode().strip()
        if local != base:
            return MergeStep(run_id, "nothing merged: the local default branch is not the one of GitHub", (), pull.number,
                             (f"the local branch {default} is at {local or '(missing)'}, GitHub has it at {base}; "
                              "bring them together first",))

        report = project_setup.check_project(self.repo, self.github, base, self.clock)  # condition 1
        if report.problems:
            blocker = project_setup.write_rule_missing(self.records, recording_key, order["task"], run_id,
                                                       report.problems, self.clock)
            self._push()
            return MergeStep(run_id, "blocker written: rule_missing", (blocker,), pull.number, report.problems)
        reasons = self._rule_problems(pull, base)                                      # conditions 3 and 4
        reasons += self._check_problems(pull.head)                                     # conditions 4 and 5
        if reasons:
            return MergeStep(run_id, "nothing merged: a condition for the merge does not hold", (), pull.number, tuple(reasons))

        wanted = self._tree(pull.head)
        try:
            self.github.merge_pull_request(pull.number, pull.head)
        except GitHubError as exc:
            return MergeStep(run_id, "nothing merged: GitHub refused the merge", (), pull.number, (str(exc),))
        after = self.github.branch(default)
        if after["tree"] != wanted:
            return MergeStep(run_id, "merged, but FR-032 failed: the default branch is not the verified state", (),
                             pull.number, (f"the tree of {default} at {after['sha']} is {after['tree']}, the tree of the "
                                           f"implementation commit {pull.head} is {wanted}; this cannot be undone automatically",),
                             merged=True)
        return MergeStep(run_id, f"merged: {default} is at {after['sha']} with the tree of the implementation commit",
                         (), pull.number, merged=True)

    # ---------------------------------------------------------- owner change

    def merge_owner_change(self, branch: str, project: str | None = None) -> MergeStep:
        """Merge the pull request of an owner branch (ADR-0009, decision point 6).

        The core checks points 2 and 3 of that decision a third time, with the
        rule that `verify-trusted` and `approval-gate` ran: every commit from
        the head of the default branch to the head of the pull request carries
        a signature of the owner's key that is valid now, and the change holds
        what an owner change may hold. The branch must lie on top of the
        default branch as GitHub has it, the checks of the project of section
        8.3 must hold, and both required checks must have passed on the head.

        Then `gh pr merge <n> --merge --match-head-commit <commit>`, and
        afterwards the tree of the default branch must equal the tree of the
        head, as for a task. Needs no key and writes no record: the signatures
        of the commits are the owner's approval.

        With `project` (owner/name) the rule also reads the records branch, so that the owner commit of a draft signed
        with the key of a session counts under ADR-0009, point 2, as ADR-0022, decision 1, adds to it.

        Raises ChangeRefused if the branch is not an owner branch with an open
        pull request. `run_id` of the step that is returned holds the branch.
        """
        if not merge_rule.OWNER_BRANCH.fullmatch(branch or ""):
            raise ChangeRefused(f"{branch!r} is not an owner branch (owner/<topic>)")
        pulls = self.github.open_pull_requests(branch)
        if not pulls:
            raise ChangeRefused(f"the owner branch {branch} has no open pull request")
        pull = PullRequest(int(pulls[0]["number"]), pulls[0]["head"]["sha"], pulls[0].get("html_url", ""))
        default = self.github.repository()["default_branch"]
        base = self.github.branch(default)["sha"]
        local = subprocess.run([program("git"), "-C", str(self.repo), "rev-parse", "--verify", "--quiet", f"refs/heads/{default}^{{commit}}"],
                               stdin=subprocess.DEVNULL, capture_output=True).stdout.decode().strip()
        if local != base:
            return MergeStep(branch, "nothing merged: the local default branch is not the one of GitHub", (), pull.number,
                             (f"the local branch {default} is at {local or '(missing)'}, GitHub has it at {base}; "
                              "bring them together first",))
        now = calendar.timegm(self.clock.now().utctimetuple())
        reasons = merge_rule.check_owner_change(self.repo, base, pull.head, now, **self._records_of_sessions(project))
        if not reasons:
            reasons = list(project_setup.check_project(self.repo, self.github, base, self.clock).problems)
            reasons += self._check_problems(pull.head)
        if reasons:
            return MergeStep(branch, "nothing merged: a condition for the merge of an owner change does not hold", (),
                             pull.number, tuple(reasons))
        wanted = self._tree(pull.head)
        try:
            self.github.merge_pull_request(pull.number, pull.head)
        except GitHubError as exc:
            return MergeStep(branch, "nothing merged: GitHub refused the merge", (), pull.number, (str(exc),))
        after = self.github.branch(default)
        if after["tree"] != wanted:
            return MergeStep(branch, "merged, but the default branch is not the state the owner signed", (), pull.number,
                             (f"the tree of {default} at {after['sha']} is {after['tree']}, the tree of the head "
                              f"{pull.head} is {wanted}; this cannot be undone automatically",), merged=True)
        return MergeStep(branch, f"merged: {default} is at {after['sha']} with the tree of the owner's head {pull.head}; "
                                 "the states of the tasks need a new approval if the change touched them",
                         (), pull.number, merged=True)

    # ------------------------------------------------------- the conditions

    def setup_problems(self, default: str, commit: str) -> list[str]:
        """The shipped files and the protection rule of the default branch, two of the checks of section 8.3.

        All checks are `project_setup.check_project`, which `merge` applies.
        """
        return project_setup.shipped_problems(self.repo, default, commit) + project_setup.protection_problems(self.github, default)

    def _rule_problems(self, pull: PullRequest, default_head: str) -> list[str]:
        """The rule for a merge, by the module that `approval-gate` runs as a copy, with the stored bundle and root."""
        shown = subprocess.run([program("git"), "-C", str(self.repo), "show", f"{default_head}:{SIGNERS_PATH}"],
                               stdin=subprocess.DEVNULL, capture_output=True)
        if shown.returncode != 0:
            return [f"{SIGNERS_PATH} cannot be read at the head {default_head} of the default branch"]
        with tempfile.TemporaryDirectory(prefix="factory-signers-") as tmp:
            signers = Path(tmp) / "allowed_signers"
            signers.write_bytes(shown.stdout)
            decision = merge_rule.check_merge(
                self.repo, self.repo, pull.head, signers, self.github, pull_request=pull.number,
                records_ref=f"refs/heads/{self.records.branch}", trusted_ref=default_head, stored_attestation=True)
        return list(decision.reasons)

    def _check_problems(self, head: str) -> list[str]:
        """Why a required check has not passed on the head; empty if both have (section 9, condition 5)."""
        try:
            runs = self.github.check_runs(head)
        except GitHubError as exc:
            return [f"the checks of the commit {head} could not be read: {exc}"]
        problems = []
        for name in REQUIRED_CHECKS:
            mine = [r for r in runs if r.get("name") == name and (r.get("app") or {}).get("slug") == ACTIONS_APP]
            if not mine:
                problems.append(f"the required check {name} has not run on the commit {head}")
                continue
            latest = max(mine, key=lambda r: (r.get("started_at") or "", r.get("id") or 0))
            if latest.get("status") != "completed":
                problems.append(f"the required check {name} is still running on the commit {head}")
            elif latest.get("conclusion") != "success":
                problems.append(f"the required check {name} ended with '{latest.get('conclusion')}' on the commit {head}")
        return problems

    def _tree(self, commit: str) -> str:
        result = subprocess.run([program("git"), "-C", str(self.repo), "rev-parse", "--verify", "--quiet", f"{commit}^{{tree}}"],
                                stdin=subprocess.DEVNULL, capture_output=True)
        if result.returncode != 0:
            raise ChangeRefused(f"the commit {commit} is not in the local repository")
        return result.stdout.decode().strip()

    def _blocker(self, records: list[Record], order: dict[str, Any], key: Path | str, pull_request: int, text: str) -> str:
        now = self.clock.now()
        blocker = {
            "schema": "factory/blocker/1",
            "id": new_record_id("BLK", {r.id for r in records}, now),
            "created": _time(now),
            "by": "factory",
            "reason": {"code": "base_moved", "text": text},
            "affects": {"task": order["task"], "run": order["run"]},
            "event": {"kind": "base_moved", "ref": f"pull request {pull_request}"},
        }
        self._write(blocker, f"blockers/{blocker['id']}.yaml", key)
        return blocker["id"]
