"""The catalog of roles of a project agent team, and the rules that pick the team of a plan (RC-016, ADR-0020, proposed).

The catalog is data: every role of the owner's decision 1 of 14 Dec 2026 with its purpose, the inputs it reads, the records
it writes, what it never sees, and the rule that selects it. The team of a plan is chosen here by fixed rules from the
plan's goal and from the paths and texts of its tasks, never by a person and never by the drafting agent (R1, FR-185):
the core writes it into the plan, `approve plan` shows it and refuses a plan whose team differs. Roles work together
through records only (N6); nothing here runs a role or reads a project.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

DRAFTING, IMPLEMENTING, REVIEWING, CI, PORTFOLIO = "drafting", "implementing", "reviewing", "ci", "portfolio"
BACKEND, FRONTEND, DATA = "backend", "frontend", "data"
SPECIALISATIONS = (BACKEND, FRONTEND, DATA)


@dataclass(frozen=True)
class Role:
    """One role of the catalog (ADR-0020, point 1)."""
    key: str
    name: str
    stage: str
    purpose: str
    reads: tuple[str, ...]           # the kinds of input the core hands the role, and nothing else
    writes: tuple[str, ...]          # the records or artifacts the core accepts from it
    never_sees: tuple[str, ...]
    rule: str                        # when the role is selected for a plan, in words
    built: bool                      # whether the factory runs the role today; a selected role that is not built refuses to run


_REVIEWER_NEVER_SEES = ("the Implementer's trace", "its run record", "its usage", "its instruction", "its work order", "the policy", "any key")
_DRAFTER_NEVER_SEES = ("any task branch", "a diff", "a trace", "a run", "evidence")
_MANAGER_NEVER_SEES = ("any key", "any credential", "a page token")
_REVIEW = ("review",)

CATALOG: tuple[Role, ...] = (
    Role("analyst", "Analyst", DRAFTING, "from the intent and the answers: the requirement with verifiable criteria",
         ("intent", "default_branch"), ("requirement",), _DRAFTER_NEVER_SEES, "always: it drafted the plan", True),
    Role("architect", "Architect", DRAFTING, "components, interfaces and the decision briefs a plan needs",
         ("intent", "requirement", "default_branch"), ("decision_brief",), _DRAFTER_NEVER_SEES,
         "the plan has three or more tasks, or a task adds a module, a component or an interface, or speaks of the architecture", False),
    Role("planner", "Planner", DRAFTING, "the tasks of the plan, their order, allowed paths and test obligations",
         ("requirement", "default_branch"), ("plan", "task"), _DRAFTER_NEVER_SEES, "always: it drafted the plan", True),
    Role("ux-ui-designer", "UX/UI Designer", DRAFTING, "the screens, states and words of a change of the user interface",
         ("requirement", "task", "interface_files"), ("design_note",), _DRAFTER_NEVER_SEES,
         "a task's allowed paths hold interface files, or a task speaks of a screen, a page, a form, a button or the user interface", False),
    Role("test-designer", "Test Designer", DRAFTING, "the acceptance tests before the implementation",
         ("requirement", "task"), ("acceptance_tests",), ("any code of the implementation", "any task branch"),
         "always: it drafted the plan", True),
    Role("implementer", "Implementer", IMPLEMENTING, "the change of one task on its branch",
         ("checkout", "work_order", "findings"), ("package",), ("the acceptance tests with effect", "the records branch"),
         "always; specialised per task by its allowed paths: frontend for interface files, data for data files and schemas, else backend", True),
    Role("reviewer", "Reviewer", REVIEWING, "correctness, clarity and fit of one change with its task",
         ("task", "tests", "diff", "evidence"), _REVIEW, _REVIEWER_NEVER_SEES,
         "always: every change of a plan task is reviewed before any merge", True),
    Role("security-engineer", "Security Engineer", REVIEWING, "secrets, injection, authentication, input handling, network and dependencies of one change",
         ("task", "tests", "diff", "evidence", "dependency_files"), _REVIEW, _REVIEWER_NEVER_SEES,
         "a task or its paths speak of authentication, a password, a session, a token, a secret, a credential, a permission, the network, "
         "HTTP, a request, a socket, an upload, parsing or validating input, or a dependency, or a dependency file lies within the allowed paths", True),
    Role("devops-release", "DevOps/Release", REVIEWING, "the build, the workflows and the versioning of a release change",
         ("task", "diff", "workflow_files", "build_files"), _REVIEW, _REVIEWER_NEVER_SEES,
         "the allowed paths hold .github/, a Dockerfile, a build or packaging file, or a task speaks of a release, a deployment, a version or CI", False),
    Role("performance-engineer", "Performance Engineer", REVIEWING, "whether a stated performance goal is met and measured",
         ("requirement", "diff", "evidence", "result"), _REVIEW, _REVIEWER_NEVER_SEES,
         "a task states a performance goal (a time, a size or a throughput it must meet) or speaks of performance, latency, memory or speed", False),
    Role("accessibility-reviewer", "Accessibility Reviewer", REVIEWING, "the accessibility of a change of the user interface",
         ("task", "interface_diff", "evidence"), _REVIEW, _REVIEWER_NEVER_SEES,
         "a task's allowed paths hold interface files, or a task speaks of a screen, a page, a form, a button or the user interface", False),
    Role("technical-writer", "Technical Writer", REVIEWING, "the documentation of a change",
         ("requirement", "task", "docs_diff"), _REVIEW, ("traces", "runs"),
         "the allowed paths hold docs/ or a README, or a task speaks of documentation", False),
    Role("verifier", "Verifier", CI, "the acceptance tests in an independent run", (), ("evidence",), (),
         "always: CI, no agent (verify-trusted as since stage A)", True),
    Role("general-manager", "General Manager", PORTFOLIO, "answers, proposals and prepared actions across projects",
         ("portfolio", "records", "question"), ("proposal", "prepared_action"), _MANAGER_NEVER_SEES,
         "never for a plan: it runs above all projects (ADR-0021, step B.4)", True),
    Role("operations-manager", "Operations Manager", PORTFOLIO, "answers and prepared actions for one project",
         ("records", "question"), ("prepared_action",), (*_MANAGER_NEVER_SEES, "any other project"),
         "never for a plan: every project has one, above its team (ADR-0029, point 4)", True),
    Role("assistant", "Assistant", PORTFOLIO, "answers to a question about what the command center shows",
         ("portfolio", "records", "question"), ("answer",), _MANAGER_NEVER_SEES,
         "never for a plan: it answers on the page and prepares nothing (ADR-0026, open point 2; ADR-0027)", True),
)
BY_KEY = {role.key: role for role in CATALOG}
REVIEWING_ROLES = tuple(role.key for role in CATALOG if role.stage == REVIEWING)


def reviewing(team: list[dict[str, str]]) -> list[Role]:
    """The reviewing roles of a plan's team that the factory runs: each reviews every change of the plan (ADR-0020, point 4)."""
    return [BY_KEY[entry["role"]] for entry in team if BY_KEY[entry["role"]].stage == REVIEWING and BY_KEY[entry["role"]].built]

# ------------------------------------------------------------------- the rules

def _words(*stems: str) -> re.Pattern:
    """A pattern for any of the words, with a plural or a verb ending."""
    return re.compile(r"\b(?:" + "|".join(stems) + r")(?:s|es|ed|ing)?\b", re.IGNORECASE)


INTERFACE_FILES = re.compile(r"(^|/)(static|frontend|ui|templates)/|\.(html|css|js|ts|tsx|vue)$")
DATA_FILES = re.compile(r"(^|/)(data|migrations)/|\.sql$")
DEPENDENCY_FILES = re.compile(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|package(-lock)?\.json|poetry\.lock|Pipfile(\.lock)?|go\.(mod|sum)|Cargo\.(toml|lock))$")
BUILD_FILES = re.compile(r"(^|/)(\.github/|Dockerfile|Makefile|pyproject\.toml|setup\.(py|cfg)|package\.json|.*\.(toml|lock)$)")
DOCS_FILES = re.compile(r"(^|/)docs/|(^|/)README(\.[a-z]+)?$", re.IGNORECASE)
PERFORMANCE_GOAL = re.compile(r"\b\d+(\.\d+)?\s*(ms|milliseconds?|seconds?|minutes?|[kmg]i?b|megabytes?|requests per second|rps)\b", re.IGNORECASE)

_RULES: tuple[tuple[str, re.Pattern | None, re.Pattern | None], ...] = (
    ("security-engineer", _words("auth\\w*", "password", "session", "token", "secret", "credential", "permission", "network", "http",
                                 "request", "socket", "upload", "pars", "validat", "input", "dependenc(?:y|ies)"), DEPENDENCY_FILES),
    ("architect", _words("module", "component", "interface", "architecture"), None),
    ("ux-ui-designer", _words("screen", "page", "form", "button", "user interface", "ui"), INTERFACE_FILES),
    ("accessibility-reviewer", _words("screen", "page", "form", "button", "user interface", "ui"), INTERFACE_FILES),
    ("devops-release", _words("release", "deploy", "deployment", "version", "ci"), BUILD_FILES),
    ("performance-engineer", _words("performance", "latency", "memory", "speed", "throughput"), None),
    ("technical-writer", _words("documentation", "document"), DOCS_FILES),
)


def select(plan: dict[str, Any], tasks: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """The team of the plan by the fixed rules (ADR-0020, point 2): one entry per role, with the reason in words.

    Decided from the plan's goal, the purpose, instruction and allowed paths of each task, and nothing else.
    `tasks` maps the identifier of every task of the plan to the task as read from the default branch.
    """
    always = "always: it drafted the plan"
    team = [_entry("analyst", always), _entry("planner", always), _entry("test-designer", always)]
    team += _implementers(plan, tasks)
    team.append(_entry("reviewer", "always: every change of a plan task is reviewed before any merge"))
    for key, words, files in _RULES:
        reason = _reason(plan, tasks, words, files)
        if key == "architect" and len(plan["tasks"]) >= 3:
            reason = f"the plan has {len(plan['tasks'])} tasks"
        if key == "performance-engineer" and not reason:
            reason = _reason(plan, tasks, PERFORMANCE_GOAL, None, what="states a performance goal")
        if reason:
            team.append(_entry(key, reason))
    return team


def _entry(key: str, reason: str, specialisation: str | None = None) -> dict[str, str]:
    return {"role": key, **({"specialisation": specialisation} if specialisation else {}), "reason": reason}


def _implementers(plan: dict[str, Any], tasks: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """One Implementer per specialisation the tasks need, naming the tasks and why."""
    by_specialisation: dict[str, list[str]] = {}
    for entry in plan["tasks"]:
        task = tasks[entry["id"]]
        paths, text = task["allowed_paths"], _text_of(entry, task)
        if any(INTERFACE_FILES.search(path) for path in paths):
            specialisation, why = FRONTEND, "interface files"
        elif any(DATA_FILES.search(path) for path in paths) or _words("schema", "database", "migration").search(text):
            specialisation, why = DATA, "data files or a schema"
        else:
            specialisation, why = BACKEND, "no interface and no data files"
        by_specialisation.setdefault(specialisation, []).append(f"{entry['id']} ({why})")
    return [_entry("implementer", "the allowed paths of " + ", ".join(found), specialisation)
            for specialisation, found in by_specialisation.items()]


def _reason(plan: dict[str, Any], tasks: dict[str, dict[str, Any]], words: re.Pattern | None, files: re.Pattern | None,
            what: str = "speaks of") -> str | None:
    """Why a rule selects its role, in words, or None if nothing of the plan triggers it."""
    if words is not None:
        found = words.search(plan["goal"])
        if found:
            return f"the goal {what} '{found.group(0)}'"
    for entry in plan["tasks"]:
        task = tasks[entry["id"]]
        if files is not None:
            path = next((p for p in task["allowed_paths"] if files.search(p)), None)
            if path:
                return f"{entry['id']} may change {path}"
        found = words.search(_text_of(entry, task)) if words is not None else None
        if found:
            return f"{entry['id']} {what} '{found.group(0)}'"
    return None


def _text_of(entry: dict[str, Any], task: dict[str, Any]) -> str:
    return f"{entry['purpose']} {task['instruction']}"


def team_problems(plan: dict[str, Any], tasks: dict[str, dict[str, Any]]) -> list[str]:
    """Why the team written in the plan is not what the rules give (ADR-0020, point 2; FR-185): the roles that differ."""
    expected = {(e["role"], e.get("specialisation")): e["reason"] for e in select(plan, tasks)}
    given = plan.get("team")
    if given is None:
        return ["the plan has no team; the rules give " + ", ".join(_shown(*key) for key in expected)]
    found = {(e["role"], e.get("specialisation")) for e in given}
    problems = [f"{_shown(*key)} is missing; the rule: {reason}" for key, reason in expected.items() if key not in found]
    problems += [f"{_shown(*key)} is not selected by any rule" for key in found if key not in expected]
    return problems


def _shown(role: str, specialisation: str | None) -> str:
    name = BY_KEY[role].name if role in BY_KEY else role
    return f"{name} ({specialisation})" if specialisation else name


def team_lines(team: list[dict[str, str]]) -> list[str]:
    """The team as the human reads it before the signature: one line per role with its reason."""
    return [f"  role {_shown(e['role'], e.get('specialisation'))}: {e['reason']}" for e in team]


def as_data(role: Role) -> dict[str, Any]:
    """One role of the catalog as `factory roles` answers it."""
    return {"key": role.key, "name": role.name, "stage": role.stage, "built": role.built, "purpose": role.purpose,
            "reads": list(role.reads), "writes": list(role.writes), "never_sees": list(role.never_sees), "rule": role.rule}
