"""Setting the baseline of github-and-ci.md 7 and 8 on GitHub, one item at a time, never lowering a setting (IR-029, SR-048).

For each item of the plan, the setting is read as it is, judged by the check
of 8.3, and a change is derived that adds what the baseline asks for and
keeps everything the owner set that is stricter: a required check that is
not ours stays, a review that is required stays, a restriction stays, a rule
of a ruleset stays. Nothing is removed, disabled or lowered; what the
baseline would have to lower is left to the owner and named. Every change is
shown before it is sent and read back after it, by the plan.

    changes_for    the changes that bring one item to the baseline; none if nothing can be added
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from factory.project_setup import ACTIONS_APP_ID, EVENT_POLICY, FORK_POLICIES, RECORDS_RULES, REQUIRED_CHECKS
from factory.records_branch import RECORDS_BRANCH

RULESET_NAME = "factory-records"
PERMISSIONS = {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}
SCANNING = ("secret_scanning", "secret_scanning_push_protection")


@dataclass(frozen=True)
class Change:
    step: str                       # the step of the plan it belongs to
    summary: str                    # one line for the owner, before the confirmation
    body: dict[str, Any]            # what is sent, shown in full
    send: Callable[[Any], Any]      # sends it through the interface GitHub


def changes_for(step: str, github) -> list[Change]:
    """The changes of one step, in order. Empty: nothing can be added without lowering something, or nothing differs."""
    makers = {"github protection main": _protection, "github ruleset factory-records": _ruleset,
              "github workflow permissions": _permissions, "github secret scanning": _scanning, "github event policy": _policies,
              "github fork approval": _fork_approval, "github allowed actions": _allowed_actions}
    return makers[step](github) if step in makers else []


# ------------------------------------------------------------- 7.1

def _enabled(rule: dict[str, Any], name: str) -> bool:
    return bool((rule.get(name) or {}).get("enabled", False))


def _logins(restrictions: dict[str, Any] | None) -> dict[str, list[str]] | None:
    """The restrictions of a rule as the API reports them, in the form it takes them back."""
    if not restrictions:
        return None
    return {"users": [u["login"] for u in restrictions.get("users") or []],
            "teams": [t["slug"] for t in restrictions.get("teams") or []],
            "apps": [a["slug"] for a in restrictions.get("apps") or []]}


def protection_body(rule: dict[str, Any] | None, *, baseline: bool) -> dict[str, Any]:
    """The rule as a body of `PUT …/protection`: as it is, or with the baseline of 7.1 added and nothing taken away."""
    rule = rule or {}
    status = rule.get("required_status_checks") or {}
    checks = {c["context"]: c.get("app_id") for c in status.get("checks") or [] if c.get("context")}
    for context in status.get("contexts") or []:
        checks.setdefault(context, None)
    reviews = rule.get("required_pull_request_reviews")
    strict, admins, force, deletions = status.get("strict", False), _enabled(rule, "enforce_admins"), \
        _enabled(rule, "allow_force_pushes"), _enabled(rule, "allow_deletions")
    if baseline:
        for name in REQUIRED_CHECKS:
            checks[name] = ACTIONS_APP_ID                         # bound to the app GitHub Actions; a binding is never looser
        reviews = reviews or {}
        strict, admins, force, deletions = True, True, False, False
    body = {"required_status_checks": {"strict": bool(strict), "checks": [
                {"context": c, "app_id": a} if a is not None else {"context": c} for c, a in sorted(checks.items())]}
            if (checks or status) else None,
            "enforce_admins": admins,
            "required_pull_request_reviews": None if reviews is None else {
                "dismiss_stale_reviews": bool(reviews.get("dismiss_stale_reviews", False)),
                "require_code_owner_reviews": bool(reviews.get("require_code_owner_reviews", False)),
                "required_approving_review_count": int(reviews.get("required_approving_review_count", 0)),
                "require_last_push_approval": bool(reviews.get("require_last_push_approval", False)),
                **({"dismissal_restrictions": _logins(reviews["dismissal_restrictions"])} if reviews.get("dismissal_restrictions") else {}),
                **({"bypass_pull_request_allowances": _logins(reviews["bypass_pull_request_allowances"])}
                   if reviews.get("bypass_pull_request_allowances") else {})},
            "restrictions": _logins(rule.get("restrictions")),
            "allow_force_pushes": force, "allow_deletions": deletions}
    for name in ("required_linear_history", "block_creations", "required_conversation_resolution", "lock_branch", "allow_fork_syncing"):
        if name in rule:
            body[name] = _enabled(rule, name)
    return body


def _protection(github) -> list[Change]:
    rule = github.branch_protection("main")
    as_is, wanted = protection_body(rule, baseline=False), protection_body(rule, baseline=True)
    if as_is == wanted:
        return []
    added = [f"{name} {'set' if wanted[name] else 'off'}" for name in ("enforce_admins", "allow_force_pushes", "allow_deletions")
             if as_is[name] != wanted[name]]
    if as_is["required_status_checks"] != wanted["required_status_checks"]:
        added.append("the checks verify-trusted and approval-gate from GitHub Actions, branch up to date")
    if as_is["required_pull_request_reviews"] != wanted["required_pull_request_reviews"]:
        added.append("a pull request required")
    summary = ("the protection rule of main is created: " if rule is None else "the protection rule of main gains: ") + ", ".join(added)
    return [Change("github protection main", summary, wanted, lambda g: g.set_branch_protection("main", wanted))]


# ------------------------------------------------------------- 7.2

def _ruleset(github) -> list[Change]:
    types = {rule.get("type") for rule in github.branch_rules(RECORDS_BRANCH)}
    missing = [kind for kind in RECORDS_RULES if kind not in types]
    if not missing:
        return []
    ours = next((r for r in github.rulesets() if r.get("name") == RULESET_NAME), None)
    if ours is None:
        body = {"name": RULESET_NAME, "target": "branch", "enforcement": "active", "bypass_actors": [],
                "conditions": {"ref_name": {"include": [f"refs/heads/{RECORDS_BRANCH}"], "exclude": []}},
                "rules": [{"type": kind} for kind in RECORDS_RULES]}
        return [Change("github ruleset factory-records", f"a ruleset {RULESET_NAME} on {RECORDS_BRANCH} is created with: "
                       + ", ".join(RECORDS_RULES[k] for k in RECORDS_RULES), body, lambda g: g.create_ruleset(body))]
    detail = github.ruleset(ours["id"])
    include = list((detail.get("conditions") or {}).get("ref_name", {}).get("include") or [])
    if f"refs/heads/{RECORDS_BRANCH}" not in include:
        include.append(f"refs/heads/{RECORDS_BRANCH}")
    body = {"name": RULESET_NAME, "target": "branch", "enforcement": "active", "bypass_actors": detail.get("bypass_actors") or [],
            "conditions": {**(detail.get("conditions") or {}), "ref_name": {"include": include, "exclude":
                           list((detail.get("conditions") or {}).get("ref_name", {}).get("exclude") or [])}},
            "rules": list(detail.get("rules") or []) + [{"type": kind} for kind in missing]}
    return [Change("github ruleset factory-records", f"the ruleset {RULESET_NAME} gains: " + ", ".join(RECORDS_RULES[k] for k in missing)
                   + (", and is active" if detail.get("enforcement") != "active" else ""), body,
                   lambda g: g.update_ruleset(ours["id"], body))]


# ------------------------------------------------------------- 7.3

def _permissions(github) -> list[Change]:
    current = github.workflow_permissions()
    if all(current.get(k) == v for k, v in PERMISSIONS.items()):
        return []
    return [Change("github workflow permissions", "workflows read the repository only, and Actions may not approve pull requests",
                   PERMISSIONS, lambda g: g.set_workflow_permissions(PERMISSIONS))]


def _fork_approval(github) -> list[Change]:
    current = github.fork_pr_approval().get("approval_policy")
    if current not in FORK_POLICIES or FORK_POLICIES.index(current) >= len(FORK_POLICIES) - 1:
        return []                                                     # already the strictest, or a value this factory does not know
    body = {"approval_policy": FORK_POLICIES[-1]}
    return [Change("github fork approval", "workflows from forks need approval for all outside collaborators", body,
                   lambda g: g.set_fork_pr_approval(body))]


def _allowed_actions(github) -> list[Change]:
    permissions = github.actions_permissions()
    if permissions.get("enabled") is False or permissions.get("allowed_actions") == "local_only":
        return []                                                     # disabled or narrower than the baseline: the owner's
    changes = []
    if permissions.get("allowed_actions") != "selected":
        body = {"enabled": True, "allowed_actions": "selected"}
        changes.append(Change("github allowed actions", "only selected actions are allowed", body, lambda g: g.set_actions_permissions(body)))
        selected: dict[str, Any] = {"patterns_allowed": []}
    else:
        selected = github.selected_actions()
    wanted = {"github_owned_allowed": True, "verified_allowed": False, "patterns_allowed": list(selected.get("patterns_allowed") or [])}
    if changes or {k: selected.get(k) for k in wanted} != wanted:
        changes.append(Change("github allowed actions", "the selection: the actions of GitHub, no other creator, the patterns kept",
                              wanted, lambda g: g.set_selected_actions(wanted)))
    return changes


def _scanning(github) -> list[Change]:
    security = github.repository().get("security_and_analysis") or {}
    off = [name for name in SCANNING if (security.get(name) or {}).get("status") != "enabled"]
    if not off:
        return []
    body = {"security_and_analysis": {name: {"status": "enabled"} for name in off}}
    return [Change("github secret scanning", "switched on: " + ", ".join(n.replace("_", " ") for n in off), body,
                   lambda g: g.set_security(body))]


def _policies(github) -> list[Change]:
    owner_id = github.repository()["owner"]["id"]
    covered = {path for policy in github.event_policies() if policy.get("enforcement") == "active"
               for path in ((policy.get("conditions") or {}).get("workflow_path") or {}).get("include") or []}
    groups: dict[tuple[str, ...], list[str]] = {}
    for workflow, events in EVENT_POLICY.items():
        if workflow not in covered:
            groups.setdefault(events, []).append(workflow)
    changes = []
    for events, workflows in groups.items():
        body = {"name": "factory-" + "-".join(events), "enforcement": "active",
                "conditions": {"workflow_path": {"include": workflows, "exclude": []}},
                "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": list(events)}},
                          {"type": "restrict_actions_actors", "parameters": {"allowed_actors": [{"id": owner_id, "type": "User"}]}}]}
        changes.append(Change("github event policy", f"a policy of Actions for {', '.join(workflows)}: only {', '.join(events)}, "
                              "only the owner", body, lambda g, body=body: g.create_event_policy(body)))
    return changes
