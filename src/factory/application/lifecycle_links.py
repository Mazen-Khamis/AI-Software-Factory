"""The nine links of the chain of one task, each made from the facts that `lifecycle` read (A-4 of the proposal for vision 1.4).

Pure functions: `TaskFacts` in, one link out. A link says whether its record is there (`state`), the entries that count now
(`current`) and the others (`history`). It judges nothing: the word of an entry (`result`) is the word of its record, and
whether a record still counts follows the rules of the core (`status.derived_status`, `views.phase_of`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from factory import plan as plan_module, roles, use as use_module
from factory.application import activity, views, workflow
from factory.records_branch import Record, ROLE_SESSION, role_of
from factory.status import States

INTENT, REQUIREMENT, PLAN, CODE, TESTS = "intent", "requirement", "plan", "code", "tests"
RESULTS, REVIEW, APPROVAL, MERGE = "results", "review", "approval", "merge"
LINKS = (INTENT, REQUIREMENT, PLAN, CODE, TESTS, RESULTS, REVIEW, APPROVAL, MERGE)
# What a link says of its record. `planned` is for a link the product has no source for: today each of the nine has one,
# and only the parts in PLANNED_PARTS have none.
RECORDED, NOT_YET, ABSENT, STALE, INVALID, PLANNED = "recorded", "not_yet", "absent", "stale", "invalid", "planned"
STATES = (RECORDED, NOT_YET, ABSENT, STALE, INVALID, PLANNED)
PLANNED_PARTS = {REVIEW: {"owner_assessment": "the owner's own assessment as a record"},
                 MERGE: {"merged_by": "who merged the change", "gate_result": "the result of approval-gate at the merge"}}
HUMAN_KEY, SESSION, PLAN_GRADE_1 = "human_key", "session", "plan_grade_1"       # who signed an approval
STOPS = {"agent_run": CODE, "verification": RESULTS, "merge": MERGE}            # the stage a blocker stops -> its link

Link = dict[str, Any]
Entry = dict[str, Any]


@dataclass(frozen=True)
class TaskFacts:
    """Everything the links of one task are made from; every list is oldest first."""
    id: str
    on_default: bool                          # the default branch holds the task; else there is only its draft
    states: States | None                     # its current states; None if they cannot be read
    broken: str | None                        # why they cannot be read
    tests: int                                # how many acceptance tests the task names
    draft: dict[str, Any] | None              # the row of its draft, or of the draft of its plan (`drafts.draft_list`)
    draft_unreadable: str | None
    plan: dict[str, Any] | None               # the plan that names the task
    plan_code: str | None                     # where the plan is (`plan_state`)
    plan_file: str | None                     # the state of the plan file
    approvals: list[Record]                   # the approvals of its states
    runs: list[views.RunView]
    merges: dict[str, tuple[str, str | None]]     # run -> the commit that merged its change, and when
    reviews: list[Record]
    role_runs: dict[str, Record]
    blockers: list[Record]                    # the open ones
    abandoned: str | None                     # the decision that abandoned the task

    @property
    def latest(self) -> views.RunView | None:
        """The run that counts now, as for the stages of `workflow`."""
        return self.runs[-1] if self.runs else None

    @property
    def merged(self) -> bool:
        return self.latest is not None and self.latest.run in self.merges


def links_of(facts: TaskFacts) -> list[Link]:
    """The nine links in their order."""
    return [MAKERS[name](facts) for name in LINKS]


def signer_of(approval: Record) -> dict[str, Any]:
    """Who signed an approval or a rejection: from its grade and from the role of the key that signed its commit."""
    if approval.data.get("grade") == 1:
        kind = PLAN_GRADE_1
    else:
        kind = SESSION if role_of(approval.signer) == ROLE_SESSION else HUMAN_KEY
    return {"kind": kind, "session": approval.data.get("session"), "plan": approval.data.get("plan")}


# ---------------------------------------------------------------- the form of a link

def _link(name: str, state: str, reason: str | None, current: list[Entry] = (), history: list[Entry] = ()) -> Link:
    planned = [{"id": part, "text": text} for part, text in PLANNED_PARTS.get(name, {}).items()]
    return {"id": name, "state": state, "reason": reason and views.brief(reason), "current": list(current), "history": list(history),
            "planned": planned}


def _missing(facts: TaskFacts, name: str, waits: str, current: list[Entry] = (), history: list[Entry] = ()) -> Link:
    """A link without the record it needs: not there yet, for the reason nearest to the task; or never, after the merge."""
    if not facts.on_default:
        return _link(name, NOT_YET, "follows the approval of the draft")
    if facts.merged:
        return _link(name, ABSENT, f"the change was merged without it: {waits}", current, history)
    stop = next((blocker for blocker in facts.blockers if STOPS.get(activity.stage_of_blocker(blocker.data["reason"]["code"])) == name), None)
    if stop is not None:
        waits = f"stopped by the blocker {stop.id} ({stop.data['reason']['code']}), which waits for a decision"
    elif facts.abandoned:
        waits = f"the task was abandoned by the decision {facts.abandoned}"
    return _link(name, NOT_YET, waits, current, history)


def _split(entries: list[tuple[str, Entry]], counting: str | None) -> tuple[list[Entry], list[Entry]]:
    """The entry with the identifier that counts, and all others."""
    return [entry for key, entry in entries if key == counting], [entry for key, entry in entries if key != counting]


# ---------------------------------------------------------------- what the default branch holds

def _intent(facts: TaskFacts) -> Link:
    if facts.draft_unreadable:
        return _link(INTENT, INVALID, facts.draft_unreadable)
    if facts.draft is None:
        return _link(INTENT, ABSENT, "the task came to the default branch without a draft: no intent is kept")
    merged = facts.draft["merged"]
    return _link(INTENT, RECORDED, None, [{"id": facts.draft["task"], "at": facts.draft["created"], "result": facts.draft["state"],
                                           "role": "owner", "pull_request": merged and merged["pull_request"]}])


def _approved(name: str, facts: TaskFacts, kind: str, entry: Entry) -> Link:
    """An artifact with the approval that covers its current state; the earlier approvals and what they covered are history."""
    covered = [(approval, next((c["state"] for c in approval.data["covers"] if (c["kind"], c["ref"]) == (kind, entry["id"])), None))
               for approval in facts.approvals]
    now = next((approval for approval, state in reversed(covered) if state == entry["state"]), None)
    history = [{"id": entry["id"], "at": None, "result": None, "state": state, "approval": _signature(approval)}
               for approval, state in covered if state and approval is not now]
    current = [{**entry, "approval": now and _signature(now)}]
    if now is None and history:
        return _link(name, STALE, f"{history[-1]['approval']['id']} approved another state of it; no approval covers the current one", current, history)
    return _link(name, RECORDED, None, current, history)


def _signature(approval: Record) -> dict[str, Any]:
    return {"id": approval.id, "at": approval.data["created"], "signer": signer_of(approval)}


def _requirement(facts: TaskFacts) -> Link:
    if facts.broken:
        return _link(REQUIREMENT, INVALID, facts.broken)
    if facts.states is None:
        return _missing(facts, REQUIREMENT, "")
    return _approved(REQUIREMENT, facts, "requirement",
                     {"id": facts.states.requirement_id, "at": None, "result": None, "state": facts.states.requirement})


def _tests(facts: TaskFacts) -> Link:
    if facts.broken:
        return _link(TESTS, INVALID, facts.broken)
    if facts.states is None:
        return _missing(facts, TESTS, "")
    return _approved(TESTS, facts, "tests", {"id": facts.id, "at": None, "result": None, "state": facts.states.tests, "files": facts.tests})


def _plan(facts: TaskFacts) -> Link:
    if facts.plan is not None:
        return _approved(PLAN, facts, "plan", {"id": facts.plan["id"], "at": None, "result": facts.plan_code, "state": facts.plan_file})
    if not facts.on_default:
        return _missing(facts, PLAN, "")
    earlier = next((approval for approval in reversed(facts.approvals) if approval.data.get("plan")), None)
    if earlier is not None:
        return _link(PLAN, STALE, f"{earlier.id} approved the task with the plan {earlier.data['plan']}, and no plan of the default "
                                  "branch that can be read names the task now")
    return _link(PLAN, ABSENT, "no plan of the default branch that can be read names the task: it is approved and run on its own")


# ---------------------------------------------------------------- what the records branch holds

def _outdated(facts: TaskFacts) -> str | None:
    """Why nothing of the latest run counts any more: its states are no longer the current ones. A merged change stays."""
    run = facts.latest
    if run is None or facts.merged or facts.states is None or run.order.data["starts_from"]["states"] == facts.states.as_dict():
        return None
    return f"the run {run.run} started from states that are no longer current"


def _counted(facts: TaskFacts, name: str, current: list[Entry], history: list[Entry], stale: str | None = None) -> Link:
    """A link whose record is there: it counts, unless its run is outdated or `stale` says why it does not."""
    stale = _outdated(facts) or stale
    return _link(name, STALE if stale else RECORDED, stale, current, history)


def _code(facts: TaskFacts) -> Link:
    run = facts.latest
    current, history = _split([(view.run, _run_entry(view)) for view in facts.runs], run and run.run)
    if run is None:
        return _missing(facts, CODE, "no run was started")
    if run.record is None:
        return _missing(facts, CODE, f"the run {run.run} " + ("was closed by a decision without a run record" if run.closed
                                                              else "is open: it has no run record yet"), current, history)
    return _counted(facts, CODE, current, history)


def _run_entry(view: views.RunView) -> Entry:
    said, order = workflow.run_detail(view), view.order.data
    return {"id": view.run, "at": (view.record or view.order).data["created"], "result": view.record.data["outcome"] if view.record else "open",
            "role": "implementer", "work_order": view.order.id, "ordered": order["created"], "attempt": order.get("attempt", 1),
            "commit": view.head, "model": said["model_reported"], "duration_seconds": said["duration_seconds"],
            "estimated_cost_usd": said["estimated_cost_usd"]}


def _results(facts: TaskFacts) -> Link:
    run = facts.latest
    last = run.evidence[-1] if run and run.evidence else None
    current, history = _split([(e.id, _evidence_entry(e)) for view in facts.runs for e in view.evidence], last and last.id)
    if last is None:
        return _missing(facts, RESULTS, "the verification of the run is not recorded yet" if run and run.head else "waits for a completed run",
                        history=history)
    data, stale = last.data, None
    if data["result"] == "passed" and data["attestation"].get("verified") is not True:
        return _link(RESULTS, INVALID, f"the attestation of {last.id} is not verified", current, history)
    if data["implementation_commit"] != run.head:
        stale = f"{last.id} is for the commit {data['implementation_commit']}, the change is {run.head}"
    elif not facts.merged and facts.states and data["test_state"] != facts.states.tests:
        stale = f"{last.id} is for acceptance tests that are no longer current"
    return _counted(facts, RESULTS, current, history, stale)


def _evidence_entry(evidence: Record) -> Entry:
    data = evidence.data
    return {"id": evidence.id, "at": data["created"], "result": data["result"], "role": "verifier", "run": data["agent_run"],
            "commit": data["implementation_commit"]}


def _review(facts: TaskFacts) -> Link:
    team = (facts.plan or {}).get("team", [])
    head = facts.latest and facts.latest.head
    counting = {review.id for review in plan_module.latest_reviews(facts.reviews, team, head).values()} if head else set()
    entries = [(review.id, _review_entry(review, facts.role_runs.get(review.data["role_run"]))) for review in facts.reviews]
    current, history = ([entry for key, entry in entries if (key in counting) is wanted] for wanted in (True, False))
    if not roles.reviewing(team) and facts.on_default:
        return _link(REVIEW, ABSENT, "no plan with a reviewing role names the task", current, history)
    reviewed = {entry["role"] for entry in current}
    missing = [role.name for role in roles.reviewing(team) if role.key not in reviewed]
    if missing or not head:
        return _missing(facts, REVIEW, f"no review of the {' and the '.join(missing)} for the change {head}" if head
                        else "waits for a verified change", current, history)
    return _counted(facts, REVIEW, current, history)


def _review_entry(review: Record, role_run: Record | None) -> Entry:
    data, ran = review.data, role_run.data if role_run else {}
    return {"id": review.id, "at": data["created"], "result": data["verdict"], "role": data["role"], "run": data["run"], "commit": data["head"],
            "findings": len(data["findings"]), "blocking": sum(found["severity"] == "blocking" for found in data["findings"]),
            "model": ran.get("model_reported"), "duration_seconds": activity.seconds_between(ran["started"], ran["ended"]) if ran else None,
            "estimated_cost_usd": use_module.estimate_of(ran.get("usage"))}


def _approval(facts: TaskFacts) -> Link:
    run = facts.latest
    entries = [(record.id, _decision_entry(record, view)) for view in facts.runs for record in (*view.approvals, *view.rejections)]
    decided = [*run.approvals, *run.rejections] if run else []           # a rejection outweighs an approval (`views.phase_of`)
    current, history = _split(entries, decided[-1].id if decided else None)
    if not decided:
        waits = "the change waits for its approval" if run and run.passed else "waits for a passed verification"
        return _missing(facts, APPROVAL, waits, history=history)
    covers, stale = decided[-1].data["covers"][0].get("evidence"), None
    if not run.rejections and not facts.merged and (not run.passed or covers != run.passed[-1].id):
        stale = f"{decided[-1].id} covers {covers}, which is not the latest passed evidence of the change"
    return _counted(facts, APPROVAL, current, history, stale)


def _decision_entry(record: Record, view: views.RunView) -> Entry:
    covered = record.data["covers"][0]
    return {"id": record.id, "at": record.data["created"], "result": "rejected" if record.kind == "rejection" else "approved",
            "signer": signer_of(record), "run": view.run, "commit": covered["commit"], "evidence": covered.get("evidence")}


def _merge(facts: TaskFacts) -> Link:
    entries = [(view.run, {"id": facts.merges[view.run][0], "at": facts.merges[view.run][1], "result": "merged", "run": view.run,
                           "commit": view.head}) for view in facts.runs if view.run in facts.merges]
    current, history = _split(entries, facts.latest and facts.latest.run)
    if current:
        return _link(MERGE, RECORDED, None, current, history)
    approved = facts.latest is not None and views.phase_of(facts.latest) == views.TO_MERGE
    return _missing(facts, MERGE, "the change is approved and not merged" if approved else "waits for the approval of the change", history=history)


MAKERS = {INTENT: _intent, REQUIREMENT: _requirement, PLAN: _plan, CODE: _code, TESTS: _tests, RESULTS: _results, REVIEW: _review,
          APPROVAL: _approval, MERGE: _merge}
