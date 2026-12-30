"""Generate the JSON Schemas of the output of `factory --json` under schemas/cli/.

Specification: docs/03-architecture/spec/command-line.md, section 5.
Run: python tools/make_cli_schemas.py schemas/cli
The generated files are committed; edit this script, not the files.

`envelope.schema.json` is the object every subcommand writes. Its field
`data` has one schema per subcommand, in the file named after the subcommand
(`approve task` -> `approve-task.schema.json`). `data` is the empty object
where a subcommand stopped before it had anything to say: wrong use, the
environment, the platform.
"""
import json
import os
import sys

RUN = r"^RUN-\d{8}T\d{6}Z-[0-9a-f]{6}$"
COMMIT = r"^[0-9a-f]{40}$"
STATE = r"^sha256:[0-9a-f]{64}$"
OUTCOMES = ["done", "nothing_to_do", "refused", "usage", "environment", "platform", "interrupted"]
COMMANDS = ["doctor", "init", "inbox", "status", "chain", "overview", "workflow", "graph", "intent", "approve task", "approve plan", "plan list", "plan status", "roles",
            "plan run", "plan pause", "plan resume", "run", "resume", "verify", "approve change", "reject",
            "decide", "merge", "ship", "pull", "look", "shipped", "use", "serve", "export", "session open", "session status", "session close",
            "project create", "projects add", "projects list", "projects remove", "portfolio", "gm run", "gm proposals", "gm dismiss",
            "gm ask", "gm show", "gm new", "ops ask", "ops show", "ops new", "ops dismiss"]
PHASES = ["agent", "verification", "ready_for_review", "needs_decision", "ready_to_merge", "merged", "rejected", "ended", "closed"]

text = {"type": "string"}
number = {"type": "integer", "minimum": 0}
flag = {"type": "boolean"}


def s(pattern):
    return {"type": "string", "pattern": pattern}


def rid(kind):
    return s(rf"^{kind}-\d{{8}}T\d{{6}}Z-[0-9a-f]{{6}}$")


def maybe(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def obj(props, required=None):
    return {"type": "object", "properties": props, "required": list(props) if required is None else required,
            "additionalProperties": False}


def with_command(props):
    """An object with a `command`: on Windows `powershell` holds its form for PowerShell, only where it differs (issue #154)."""
    return obj({**props, "powershell": text}, list(props))


def many(schema):
    return {"type": "array", "items": schema}


task, requirement = s(r"^TASK-\d{4}$"), s(r"^REQ-\d{4}$")
plan = rid("PLN")
budget = obj({"minutes": number, "cost_usd": maybe({"type": "number", "minimum": 0}), "basis": text})     # of a plan (RC-015, proposed)
project_id = s(r"^[a-z0-9][a-z0-9-]*$")
LEVEL = {"enum": ["open", "restricted", "local only"]}
check = obj({"name": text, "ok": flag, "detail": text})
follow = obj({"task": task, "run": maybe(s(RUN)), "work_order": maybe(rid("WO")), "phase": maybe({"enum": PHASES}),
              "steps": many(obj({"action": text, "written": many(text)})), "evidence": maybe(rid("EV")),
              "blocker": maybe(rid("BLK"))})
change = obj({"run": s(RUN), "task": task, "commit": maybe(s(COMMIT)), "record": maybe(text), "written": flag,
              "evidence": maybe(rid("EV")), "pull_request": maybe(number)})
run_of_chain = obj({
    "run": s(RUN), "task": task, "work_order": rid("WO"), "base_commit": s(COMMIT), "approval_of_states": rid("APR"),
    "outcome": {"enum": ["open", "completed", "failed", "interrupted"]}, "phase": {"enum": PHASES},
    "implementation_commit": maybe(s(COMMIT)),
    "evidence": many(obj({"id": rid("EV"), "result": text, "test_state": s(STATE), "implementation_commit": s(COMMIT)})),
    "approvals": many(obj({"id": rid("APR"), "commit": s(COMMIT), "evidence": rid("EV"), "grade": maybe({"const": 1})})),
    "rejections": many(obj({"id": rid("REJ"), "commit": s(COMMIT)})),
    "blockers": many(obj({"id": rid("BLK"), "code": text, "decision": maybe({"enum": ["retry", "abandon"]})})),
    "merge_commit": maybe(s(COMMIT))})

# the next step of a run or a task (command-line.md, section 4.8); the codes of `application.next_steps` (issue #149)
NEXT_CODES = ["blocker", "merge", "approve_change", "approve_states", "approve_plan", "run_plan", "agent_works", "checks_run",
              "nothing_left", "superseded", "abandoned", "plan_holds", "waits_for_task", "start_run"]
next_step = with_command({"code": {"enum": NEXT_CODES}, "text": text, "command": maybe(text), "who": maybe({"enum": ["owner", "agent", "github", "factory"]})})
JOB_STATES = ["queued", "running", "finished", "failed", "unknown"]
agent_job = obj({"state": {"enum": JOB_STATES}, "since": maybe(text), "url": maybe(text), "text": maybe(text)})
# what is known of a run from its start on, and why the rest is still empty
run_details = {"plan": maybe(plan), "attempt": {"type": "integer", "minimum": 1}, "ordered": text,
               "limits": obj({"time_minutes": number, "turns": number}), "branch": text, "agent_job": agent_job,
               "not_yet": obj({"head": text, "evidence": text, "approval": text}, required=[]), "next": next_step}

LIGHT_RULES = ["blocker_open", "states_unreadable", "decision_waiting", "run_in_progress", "nothing_waits"]
LIGHT_STATUS = ["blocked", "attention", "ok", "unknown"]
INIT_RESULTS = ["READY", "SETUP INCOMPLETE", "BLOCKED"]
TASK_STATUS = {"enum": ["not approved", "approved", "implemented", "verified", "stale"]}
inbox_item = with_command({
    "kind": {"enum": ["approve_plan", "approve_states", "approve_change", "blocker", "merge", "open_run", "run_plan",
                      "answer_draft", "approve_draft", "renew_draft"]}, "task": task,
    "run": maybe(s(RUN)), "record": maybe(text), "reason": text, "command": maybe(text),
    "plan": maybe(plan)})                                      # of approve_plan and run_plan (issue #148), and of a draft that is a plan
cost = {"type": "number", "minimum": 0}
use_row = obj({
    "access": text, "model": text, "runs": number, "unknown_runs": number,
    "tokens": obj({kind: number for kind in ("input", "output", "cache_creation", "cache_read")}),
    "lower_bound": many(text), "estimated_cost_usd": cost, "cost_unknown_runs": number})
RESULTS = ["passed", "failed", "not executable"]
# why a `plan run` ended (command-line.md, section 4.4); the codes of `application.plan_run` and `application.default_branch`
PLAN_ENDS = ["finished", "project_not_open", "paused", "blocked", "budget_exceeded", "waits_for_approval", "waits", "review_failed", "start_refused",
             "merge_refused", "github_unreachable", "origin_unreachable", "main_held", "main_dirty", "main_ahead", "main_diverged",
             "main_in_another_worktree"]
# where a plan is, from its records alone (command-line.md, section 4.6); the codes of `application.plan_state`
PLAN_STATES = ["finished", "paused", "budget_exceeded", "blocked", "waits_for_approval", "ready_to_merge", "not_approved", "in_progress",
               "not_started", "ready_to_continue", "waits"]
STAGES = ["requirement", "task_and_tests", "approval_of_states", "agent_run", "verification", "change_approval", "merge"]
STAGE_STATES = ["completed", "active", "waiting", "blocked", "failed", "not yet supported"]
RECORD_KINDS = ["approval", "rejection", "decision", "evidence", "workorder", "run", "blocker"]
# the grant and the end of a session (RC-005), the plan controls (RC-015) and the role runs and reviews (RC-016, proposed)
# appear as events; the sums above are those of the command center
EVENT_KINDS = RECORD_KINDS + ["grant", "session-end", "plan-control", "role-run", "review", "stop"]
# one record as an event: its time, and the task, the run and the stage of the work it belongs to
event = obj({"record": text, "kind": {"enum": EVENT_KINDS}, "at": text, "task": maybe(task), "run": maybe(s(RUN)),
             "stage": maybe({"enum": STAGES}), "text": text})

policy_clause = obj({"hash": s(STATE), "tasks": {"anyOf": [{"const": "all"}, many(task)]}, "max_hours": number, "max_approvals": number,
                     "approves": many({"enum": ["change", "plan-change", "states", "plan", "decision", "plan-control"]}),   # ADR-0022
                     "plans": {"anyOf": [{"type": "null"}, {"const": "all"}, many(rid("PLN"))]},
                     # ADR-0022 (RC-018, RC-020): null for a policy of before it, which has neither field
                     "projects": maybe({"anyOf": [{"const": "all"}, {**many(s(r"^[\w.-]+/[\w.-]+$")), "minItems": 1}]}),
                     "budget_per_plan_usd": maybe({"type": "number", "minimum": 0})})

STEP_KINDS = ["clone", "file", "key", "github", "check"]
STEP_STATES = ["ok", "to do", "waiting", "owner", "BLOCKED"]
step = obj({"id": text, "kind": {"enum": STEP_KINDS}, "state": {"enum": STEP_STATES}, "observed": text, "desired": text,
            "work": text, "blocked": flag, "waiting": flag, "authority": {"enum": ["none", "owner-confirm", "owner-github"]},
            "diagnosis": text})

# A plan with the chain of attempts under each task, the grade of every approval and its budget: what `plan status` and
# `plan list` answer and the command center shows (RC-015, IR-032, proposed)
# The reviews of a reviewing role on the head of an attempt, and the team the rules chose for the plan (RC-016, IR-033, proposed)
finding = obj({"severity": {"enum": ["blocking", "should", "note"]}, "path": text, "text": text})
review_row = obj({"review": rid("REV"), "role": text, "verdict": {"enum": ["ok", "changes_requested"]}, "findings": many(finding),
                  "role_run": rid("RR"), "model": text})
team_row = obj({"role": text, "name": text, "specialisation": maybe(text), "reason": text, "built": flag})
attempt_row = obj({"run": s(RUN), "attempt": number, "after": maybe(s(RUN)), "outcome": text, "phase": {"enum": PHASES},
                   "verification": maybe(text), "approval": maybe(rid("APR")), "grade": maybe({"const": 1}),
                   "approved_by": maybe({"enum": ["human", "session"]}), "approved_at": maybe(text), "reviews": many(review_row)})
# why a plan or a task stopped last (issue #151): `record` is null while only this machine knows it
last_stop = maybe(obj({"code": text, "text": text, "next_step": maybe(text), "at": text, "record": maybe(rid("STP"))}))
plan_status_fields = {
    "plan": plan, "goal": text, "approval": maybe(rid("APR")),
    "state": with_command({"code": {"enum": PLAN_STATES}, "text": text, "command": maybe(text), "waits_for_owner": flag, "can_run": flag, "can_approve": flag}),
    "last_activity": maybe(obj({"at": text, "record": text})), "last_stop": last_stop, "attempts_max": number, "team": many(team_row),
    "tasks": many(obj({"id": task, "purpose": text, "after": many(task), "status": TASK_STATUS, "phase": maybe({"enum": PHASES}),
                       "attempts": number, "run": maybe(s(RUN)), "open_blocker": maybe(rid("BLK")), "waits_for": maybe(text),
                       "runs": many(attempt_row)})),
    "budget": budget, "used": obj({"minutes": {"type": "number", "minimum": 0}, "cost_usd": maybe(cost), "runs": number, "open_runs": number,
                 "role_runs": number}),
    "over_budget": maybe(text), "paused_by": many(rid("BLK")), "paused_by_control": maybe(rid("PLC")), "paused": flag,
    "commands": obj({"pause": maybe(text), "resume": maybe(text)}),              # none in a public snapshot (FR-166)
    "approved_by_plan": many(obj({"approval": rid("APR"), "run": s(RUN), "task": task, "created": text}))}
plan_status_data = obj(plan_status_fields)
# a failed role run whose head the role has not reviewed since, with where the answers of the model are kept on this machine
failed_role_run = obj({"role_run": rid("RR"), "role": text, "run": s(RUN), "reason": text, "kept": maybe(text)})

# A proposal of the General Manager (RC-017, ADR-0021, point 4, proposed): the fact the core found, the reason of the model, the
# links and the command the core prepared; `rank` 1 is what the human should do first
GM_KINDS = ["approval", "decision", "blocker", "budget", "review", "setup", "session", "portfolio"]
GM_OUTCOMES = ["completed", "refused", "over_limit", "nothing_to_propose"]
# RC-025 (FR-197 to FR-199, FR-204): the conversation with a manager and what it prepared; files of the human's state as well
manager = {"enum": ["general-manager", "operations-manager"]}
link = obj({"kind": text, "ref": text, "project": maybe(text)})
estimate = maybe({"type": "number", "minimum": 0})                                             # null where no price is known, never zero
manager_turn = obj({"id": rid("ANS"), "at": text, "question": text, "answer": maybe(text), "error": maybe(obj({"code": text, "text": text})),
                    "sources": many(link), "prepared": many(rid("PRA")),
                    "usage": obj({"model": text, "input_tokens": number, "output_tokens": number, "rounds": number, "estimated_cost_usd": estimate})})
meter_part = obj({"questions": number, "input_tokens": number, "output_tokens": number, "estimated_cost_usd": estimate, "without_estimate": number})
manager_meter = obj({"conversation": meter_part, "day": meter_part})
prepared_action = obj({"id": rid("PRA"), "created": text, "expires": text, "answer": rid("ANS"), "action": text, "project": maybe(text),
                       "subject": text, "inputs": {"type": "object", "additionalProperties": text}, "reason": text, "links": many(link),
                       "title": text, "action_class": maybe({"enum": ["read_only", "pre_authorised", "approval_required"]}),
                       "effect": maybe(text), "signed_by": maybe(text), "state": {"enum": ["open", "dismissed", "expired", "out_of_date"]},
                       "why": maybe(text), "is_approval_evidence": {"const": False}})
manager_answer = obj({"manager": manager, "turn": manager_turn, "meter": manager_meter})
manager_conversation = obj({"manager": manager, "name": text, "speaks_for": maybe(text), "configured": flag, "refused": maybe(text),
                            "suggestions": many(obj({"id": text, "text": text})), "turns": many(manager_turn), "meter": manager_meter,
                            "prepared": many(prepared_action)})
manager_new = obj({"manager": manager, "deleted": number})
manager_dismissed = obj({"manager": manager, "prepared": rid("PRA"), "state": {"const": "dismissed"}})
proposal_row = obj({"schema": {"const": "factory/proposal/1"}, "id": rid("PRP"), "created": text, "by": {"const": "factory"}, "run": rid("GMR"),
                    "project": maybe(project_id), "kind": {"enum": GM_KINDS}, "rank": {"type": "integer", "minimum": 1}, "fact": text,
                    "reason": text, "since": maybe(text), "evidence": many(obj({"kind": text, "ref": text, "project": maybe(project_id)})),
                    "command": maybe(text), "powershell": text, "state": {"enum": ["open", "dismissed"]}, "dismissed": text},
                   required=["schema", "id", "created", "by", "run", "project", "kind", "rank", "fact", "reason", "since", "evidence", "command", "state"])

DATA = {
    "doctor": obj({"checks": many(obj({"name": text, "ok": flag, "detail": text,
        "about": {"enum": ["machine", "github", "key", "model", "project", "shipped", "verification"]},      # FR-204
        "state": {"enum": ["ok", "failed", "warning", "off", "not_visible"]},
        "fix": maybe({"anyOf": [with_command({"command": text}), obj({"action": text})]})})), "failed": number}),
    # RC-010 (FR-175, FR-176): the plan of `factory init`, and what a run wrote
    "init": obj({"dry_run": flag, "repository": maybe(text), "result": {"enum": INIT_RESULTS},
                 "plan": many(step), "written": many(text)}),
    "inbox": obj({"items": many(inbox_item), "count": number}),
    # proposed with RC-003 Draft 5 (FR-147); local records only
    "overview": obj({
        "frame": obj({"project": text, "confidentiality": {"enum": ["open", "restricted", "local only"]}, "agent": text}),
        "commit": s(COMMIT),
        "light": obj({"status": {"enum": LIGHT_STATUS}, "rule": {"enum": LIGHT_RULES},
                      "text": text, "records": many(text)}),
        "exceptions": many(with_command({"rule": {"enum": LIGHT_RULES[:-1]}, "status": {"enum": ["blocked", "attention", "unknown"]},
                                "text": text, "record": maybe(text), "command": maybe(text)})),
        "requirements": many(obj({"id": requirement, "state": s(STATE), "statement": text, "tasks": many(obj({
            "id": task, "status": TASK_STATUS, "runs": number, "latest_run": maybe(s(RUN)), "plan": maybe(plan), "next": next_step,
            "last_stop": last_stop}))})),
        "repository": maybe(text), "last_activity": maybe(obj({"at": text, "record": text})),
        "unreadable": many(text), "runs": many(obj({**run_of_chain["properties"], **run_details})),
        "run_counts": obj({"total": number, "open": number, "merged": number}), "waiting": many(inbox_item),
        "needs_github": many(text),
        # proposed with RC-007 (FR-149): the sums, the latest merged change, and the records as events
        "summary": obj({"decisions_waiting": number, "evidence": obj({result: number for result in RESULTS}),
                        "records": obj({kind: number for kind in RECORD_KINDS}),
                        "run_seconds": obj({"runs": number, "total": number, "shortest": maybe(number), "longest": maybe(number)}),
                        "use": obj({
            "rows": many(use_row), "runs": number, "runs_without_estimate": number, "estimated_cost_usd": cost})}),
        "latest_completed": maybe(obj({"task": task, "run": s(RUN), "merge_commit": s(COMMIT), "evidence": many(rid("EV")),
                                       "approvals": many(rid("APR")), "estimated_cost_usd": maybe(cost)})),
        "activity": obj({"events": many(event), "total": number})}),
    # proposed with RC-007 (FR-150): the stages of the work on each task, derived from records
    "workflow": obj({"commit": s(COMMIT), "stages": many({"enum": STAGES}), "unreadable": many(text), "agents": many(obj({
        "id": text, "role": {"enum": ["coding agent", "verification"]}, "name": text, "version": maybe(text), "models": many(text),
        "runs": many(s(RUN)), "evidence": many(rid("EV")), "outcomes": {"type": "object", "additionalProperties": number},
        "duration_seconds": maybe(number)})), "requirements": many(obj({
        "id": requirement, "state": s(STATE), "statement": text, "tasks": many(obj({
            "id": task, "status": TASK_STATUS, "plan": maybe(plan), "next": next_step, "last_stop": last_stop,
            "stages": many(with_command({"id": {"enum": STAGES}, "state": {"enum": STAGE_STATES}, "text": text, "records": many(text),
                                "command": maybe(text), "key": maybe({"enum": ["human", "recording"]})})),
            "blockers": many(obj({"record": rid("BLK"), "code": text, "text": text, "stage": {"enum": STAGES},
                                  "run": maybe(s(RUN)), "decision": maybe({"enum": ["retry", "abandon"]})})),
            "runs": many(obj({**run_details,
                "run": s(RUN), "work_order": rid("WO"), "adapter": text, "model_requested": text, "model_reported": maybe(text),
                "agent": maybe(obj({"name": text, "version": text})), "started": maybe(text), "ended": maybe(text),
                "duration_seconds": maybe(number), "reason": maybe(obj({"code": text, "text": text})),
                "tokens": maybe({"type": "object", "additionalProperties": number}), "estimated_cost_usd": maybe(cost),
                "outcome": {"enum": ["open", "completed", "failed", "interrupted"]}, "phase": {"enum": PHASES},
                "implementation_commit": maybe(s(COMMIT)), "merge_commit": maybe(s(COMMIT)), "trace": many(event)}))}))}))}),
    # RC-005 (FR-172): a session, its grant and what is left of it; never anything of its key. `policy` is the
    # clause of the policy the grant names, as the head of the default branch holds it, or null if it holds another one
    "session open": obj({"open": flag, "session": rid("SES"), "valid_until": text, "approvals_left": number, "ended": many(text),
                         "plans": many(rid("PLN")), "policy": maybe(policy_clause)}),
    "session status": obj({"open": flag, "session": maybe(rid("SES")), "valid_until": maybe(text), "approvals_left": maybe(number),
                           "ended": many(text), "plans": many(rid("PLN")), "policy": maybe(policy_clause)}),
    "session close": obj({"open": flag, "session": maybe(rid("SES")), "record": maybe(rid("END")), "approvals": number}),
    "status": obj({"runs": many(obj({"task": task, "run": s(RUN), **{column: text for column in (
        "outcome", "pr", "state", "head", "evidence", "approval", "rejection", "blocker", "verify-trusted", "approval-gate")}})),
        "total": number}),
    "chain": obj({"requirement": obj({"id": requirement, "state": s(STATE)}), "commit": s(COMMIT), "tasks": many(obj({
        "id": task, "state": s(STATE), "status": TASK_STATUS,
        "frame_state": s(STATE),
        "tests": obj({"state": s(STATE), "acceptance_tests": many(text), "test_support": many(text)}),
        "approvals": many(obj({"id": rid("APR"), "states": {"type": "object", "additionalProperties": s(STATE)}, "current": flag})),
        "runs": many(run_of_chain)}))}),
    "approve task": obj({"task": task, "approval": rid("APR"), "written": flag, "covers": many(obj({
        "kind": {"enum": ["frame", "requirement", "task", "tests"]}, "ref": text, "state": s(STATE)})),
        "again": flag,                                     # asked for with --again (added on 29 Nov 2026)
        # with --from: the draft that was merged first (RC-013); a refusal names it without approval and covers
        "draft": obj({"branch": text, "head": s(COMMIT), "owner_branch": maybe(text), "pull_request": maybe(number),
                      "merge": maybe(s(COMMIT)), "files": many(text)})},
        required=["task"]),
    # the approval of a plan (RC-015, ADR-0019, proposed): one approval of states with the field `plan`, covering the
    # frame, the plan and every task with its requirement and tests; with --from, the draft that was merged first
    "approve plan": obj({"plan": plan, "approval": rid("APR"), "written": flag, "tasks": many(task), "covers": many(obj({
        "kind": {"enum": ["frame", "plan", "requirement", "task", "tests"]}, "ref": text, "state": s(STATE)})),
        "draft": obj({"branch": text, "head": s(COMMIT), "owner_branch": maybe(text), "pull_request": maybe(number),
                      "merge": maybe(s(COMMIT)), "files": many(text)})},
        required=["plan"]),
    "plan status": obj({**plan_status_fields, "failed_role_runs": many(failed_role_run)}),
    # RC-017 (FR-188, FR-189, proposed): the General Manager; proposals are files of the human's state, never records of a project
    "gm run": {"anyOf": [obj({"run": rid("GMR"), "outcome": {"enum": GM_OUTCOMES}, "candidates": number, "left_out": number,
                             "reason": maybe(text), "proposals": many(proposal_row),
                             "not_open": many(obj({"project": text, "why": text}))}),
                         obj({"schedule": obj({"windows": text, "cron": text})})]},
    "gm proposals": obj({"proposals": many(proposal_row),
                         "last_run": maybe(obj({"run": rid("GMR"), "created": text, "outcome": {"enum": GM_OUTCOMES}}))}),
    "gm dismiss": {"anyOf": [obj({"proposal": rid("PRP"), "state": {"enum": ["open", "dismissed"]}}), manager_dismissed]},
    "gm ask": manager_answer, "ops ask": manager_answer, "gm show": manager_conversation, "ops show": manager_conversation,
    "gm new": manager_new, "ops new": manager_new, "ops dismiss": manager_dismissed,
    "plan list": obj({"plans": many(plan_status_data)}),
    # working a plan off, and its pause and resumption (RC-015, proposed)
    "plan run": obj({"plan": plan, "started": many(s(RUN)), "approved": many(s(RUN)), "merged": many(s(RUN)), "steps": many(text),
                     "stopped_by": maybe(text), "end": obj({"code": {"enum": PLAN_ENDS}, "text": text}), "state": maybe(text),
                     "tasks": many(obj({"id": task, "phase": maybe({"enum": PHASES}), "run": maybe(s(RUN)), "attempts": number,
                                        "waits_for": maybe(text)}))}),
    "plan pause": obj({"plan": plan, "action": {"enum": ["pause", "resume"]}, "record": maybe(rid("PLC")), "written": flag, "pushed": flag}),
    "plan resume": obj({"plan": plan, "action": {"enum": ["pause", "resume"]}, "record": maybe(rid("PLC")), "written": flag, "pushed": flag}),
    "intent": obj({"task": task, "branch": text, "head": s(COMMIT), "base": s(COMMIT), "requirement": requirement, "plan": maybe(plan),
                   "phase_run": maybe({"enum": ["questions", "draft"]}), "rejections": number, "intent_files": many(text),
                   "draft_files": many(text), "waits_for": {"enum": ["answers", "draft", "approval", "you"]},
                   "redraft_changes": many(text), "is_plan": flag}),
    "run": follow,
    "resume": follow,
    "verify": follow,
    "approve change": change,
    "reject": change,
    "decide": obj({"blocker": rid("BLK"), "decision": {"enum": ["retry", "abandon"]}, "record": rid("DEC"), "written": flag,
                   "task": task, "run": {"anyOf": [s(RUN), {"const": "none"}]}}),
    "merge": {"anyOf": [
        obj({"run": s(RUN), "task": task, "merged": flag, "action": text, "reasons": many(text), "written": many(text),
             "pull_request": maybe(number), "merge_commit": maybe(s(COMMIT))}),
        obj({"branch": text, "merged": flag, "action": text, "reasons": many(text), "pull_request": maybe(number)})]},
    # the exception of ADR-0008 as one command: what it brings, and which state it left (pushed, protected)
    "ship": obj({"dry_run": flag, "repository": text, "before": s(COMMIT), "factory": s(COMMIT),
                 "files": many(obj({"path": text, "change": {"enum": ["changed", "new"]}})), "warnings": many(text),
                 "commit": maybe(s(COMMIT)), "pushed": flag, "protected": flag, "checks": many(check)}),
    "pull": obj({"branch": text, "before": s(COMMIT), "after": s(COMMIT)}),
    # what GitHub says now about the runs that are not over (issue #149): information, never a record
    "look": obj({"at": text, "runs": many(obj({
        "run": s(RUN), "task": task, "agent_job": maybe(agent_job),
        "pull_request": maybe(obj({"number": number, "state": {"enum": ["open", "closed", "merged"]}, "head": s(COMMIT), "url": maybe(text)})),
        "checks": maybe(many(obj({"name": {"enum": ["verify-trusted", "approval-gate"]}, "state": text, "url": maybe(text)}))),
        "text": maybe(text)}))}),
    "shipped": obj({"before": s(COMMIT), "factory": s(COMMIT), "checks": many(check)}),
    "use": obj({"rows": many(use_row)}),
    # the catalog of roles and the rules (RC-016, ADR-0020, proposed; FR-185, IR-033): the configured model and provider
    # of a role, and whether its credential is named, never the name or the value of the credential
    "roles": obj({"roles": many(obj({
        "key": s(r"^[a-z][a-z-]*$"), "name": text, "stage": {"enum": ["drafting", "implementing", "reviewing", "ci", "portfolio"]},
        "built": flag, "purpose": text, "reads": many(text), "writes": many(text), "never_sees": many(text), "rule": text,
        "configured": obj({"model": maybe(text), "provider": maybe(text), "credential": {"enum": ["set", "not set"]}})}))}),
    "serve": obj({"address": text, "mock": flag, "registry": flag}),
    "export": obj({"folder": text, "files": many(text)}),      # proposed with RC-006 (FR-166)
    # RC-012 (FR-177): the registry of the projects of the human; what the clone says is read each time
    "projects add": obj({"id": project_id, "repository": maybe(text), "confidentiality": LEVEL, "folder": text, "count": number}),
    "projects list": obj({"projects": many(obj({"id": maybe(project_id), "repository": maybe(text), "confidentiality": maybe(LEVEL),
                                                "folder": text, "readable": flag, "error": maybe(text)})), "count": number}),
    "project create": obj({"name": project_id, "repository": text, "visibility": {"enum": ["public", "private"]},
                           "confidentiality": {"enum": ["open", "restricted"]}, "folder": text,
                           "steps": many(obj({"step": {"enum": ["repository", "clone", "init", "push", "register"]}, "title": text,
                                              "state": {"enum": ["done", "failed", "not_started"]}})),
                           "exists": many(text), "setup": maybe({"enum": INIT_RESULTS}), "waiting": many(obj({"step": text, "why": text}))}),
    "projects remove": obj({"id": maybe(project_id), "folder": text, "session_key_kept": flag, "count": number}),
    # RC-012 (FR-178): every registered project from its local clone, one inbox across projects, never GitHub
    "portfolio": obj({
        "registry": text,
        "projects": many(obj({
            "project": obj({"id": project_id, "repository": maybe(text), "confidentiality": LEVEL, "folder": text}),
            "commit": s(COMMIT),
            "light": obj({"status": {"enum": LIGHT_STATUS}, "rule": {"enum": LIGHT_RULES}, "text": text}),
            "waiting": many(inbox_item), "blockers": many(inbox_item),
            "runs": obj({"total": number, "open": number, "merged": number}),
            "last_activity": maybe(obj({"at": text, "record": text})),
            "session": obj({"open": flag, "session": maybe(rid("SES")), "valid_until": maybe(text), "approvals_left": maybe(number),
                            "problem": maybe(text)}),
            "setup": obj({"doctor": maybe(obj({"result": {"enum": ["passed", "failed"]}, "at": text, "failed": many(text)})),
                          "init": maybe(obj({"result": {"enum": INIT_RESULTS}, "at": text, "dry_run": flag}))})})),
        "errors": many(obj({"folder": text, "code": text, "text": text})),
        "inbox": many(obj({**inbox_item["properties"], "project": project_id}, [*inbox_item["required"], "project"])),
        "totals": obj({"projects": number, "readable": number, "waiting": number, "blockers": number,
                       "by_status": obj({status: number for status in LIGHT_STATUS})}),
        "activity": obj({"events": many(obj({**event["properties"], "project": project_id})), "total": number})}),
    # proposed with RC-006 (FR-165); the form of the resource `graph` of the contract, without its project
    "graph": obj({
        "available": flag,
        "origin": maybe(obj({"tool": text, "version": text, "options": many(text), "model_calls": {"const": False},
                             "generated_at": text, "commit": s(COMMIT)}, required=["tool", "version", "options", "model_calls",
                                                                                   "generated_at"])),
        "nodes": many(obj({"id": text, "label": text, "kind": text, "file": maybe(text), "community": maybe({"type": "integer"})})),
        "links": many(obj({"source": text, "target": text, "relation": text,
                           "provenance": {"enum": ["EXTRACTED", "INFERRED", "AMBIGUOUS"]}})),
        "truncated": flag}),     # proposed with RC-003 Draft 5 (IR-025)
}
# an interrupted `run` or `resume` names what exists
INTERRUPTED = obj({"run": maybe(s(RUN)), "task": task})
NOTHING = {"type": "object", "maxProperties": 0}
# which project the call worked on, and where that came from (added on 29 Nov 2026); or, for a call that spans the
# registry (projects, portfolio, serve without a named project), the registry file and no project (11 Dec 2026)
PROJECT = {"anyOf": [obj({"folder": text, "source": {"enum": ["--project", "FACTORY_PROJECT", "working directory", "configuration file"]}}),
                     obj({"registry": text})]}


def with_project(schema):
    """The forms of a data schema, each with the field `project` first."""
    forms = schema["anyOf"] if "anyOf" in schema else [schema]
    return [{**form, "properties": {"project": PROJECT, **form["properties"]}, "required": ["project", *form["required"]]}
            for form in forms]


def file_name(command):
    return f"{command.replace(' ', '-')}.schema.json"


def schemas():
    """File name -> schema, for every file under schemas/cli/."""
    made = {"envelope.schema.json": {
        "$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "cli/envelope.schema.json", "title": "factory/cli/1",
        **obj({"schema": {"const": "factory/cli/1"}, "command": {"enum": COMMANDS + [""]}, "outcome": {"enum": OUTCOMES},
               "data": {"type": "object"},
               "next": maybe({"oneOf": [with_command({"command": text}), obj({"action": text})]}),
               "error": maybe(obj({"code": s(r"^[a-z][a-z0-9_]*$"), "text": text}))})}}
    for command in COMMANDS:
        variants = [DATA[command], obj({})] + ([INTERRUPTED] if command in ("run", "resume", "verify") else [])
        # every form of the data names the project; only a stop before the project is known has none
        variants = [form for variant in variants for form in with_project(variant)] + [NOTHING]
        made[file_name(command)] = {
            "$schema": "https://json-schema.org/draft/2020-12/schema", "$id": f"cli/{file_name(command)}",
            "title": f"data of `factory {command} --json`", "anyOf": variants}
    return made


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, schema in schemas().items():
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            json.dump(schema, f, indent=2, ensure_ascii=False)
            f.write("\n")
