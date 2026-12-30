"""Generate the JSON Schemas under schemas/ from the record formats.

Specification: docs/03-architecture/spec/record-formats.md.
Run: python tools/make_schemas.py schemas
The generated files are committed; edit this script, not the files.
"""
import json, os, sys
out = sys.argv[1]
T = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
C = r"^[0-9a-f]{40}$"
S = r"^sha256:[0-9a-f]{64}$"
HUMAN = r"^[^@\s]+@role-human$"
PATH = r"^(?!/)(?!.*(^|/)\.\.(/|$))[^\s].*$"
NR = {"const": "not reported"}
# Model provider, sections 2 and 4: the identifier of an access, which is not secret, and the name of a model.
CRED = r"^CRED-[a-z0-9][a-z0-9-]*-[1-9][0-9]*$"
MODEL = r"^claude-[a-z0-9.-]{1,60}$"
def rid(kind): return {"type": "string", "pattern": rf"^{kind}-\d{{8}}T\d{{6}}Z-[0-9a-f]{{6}}$"}
# The principal of a session key is the identifier of its grant with the role session (ADR-0013, RC-005).
SESSION = r"^SES-\d{8}T\d{6}Z-[0-9a-f]{6}@role-session$"
PUBLIC_KEY = r"^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(256|384|521)|sk-[a-z0-9@.-]+) [A-Za-z0-9+/]+=*$"
def s(p): return {"type": "string", "pattern": p}
txt = {"type": "string", "minLength": 1}
def obj(props, req=None, extra=False):
    return {"type": "object", "properties": props, "required": req if req is not None else list(props), "additionalProperties": extra}
paths = {"type": "array", "items": s(PATH), "minItems": 1, "uniqueItems": True}
def schema(kind, props, req=None, by=None, record=True, extra_rules=None):
    p = {"schema": {"const": f"factory/{kind}/1"}}
    if record:
        p.update({"id": rid({"approval":"APR","rejection":"REJ","workorder":"WO","run":"RUN","evidence":"EV","blocker":"BLK","decision":"DEC",
                             "grant":"SES","session-end":"END","plan-control":"PLC","role-run":"RR","review":"REV",
                             "gm-run":"GMR","proposal":"PRP","stop":"STP","prepared-action":"PRA"}[kind]),
                  "created": s(T), "by": by})
    p.update(props)
    r = list(p) if req is None else (["schema","id","created","by"] if record else ["schema"]) + req
    d = {"$schema": "https://json-schema.org/draft/2020-12/schema",
         "$id": f"factory-{kind}-1.schema.json", "title": f"factory/{kind}/1",
         **obj(p, r)}
    if extra_rules: d["allOf"] = extra_rules
    with open(os.path.join(out, f"factory-{kind}-1.schema.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2, ensure_ascii=False); f.write("\n")

human = s(HUMAN); factory = {"const": "factory"}
project = s(r"^[a-z0-9][a-z0-9-]*$")
schema("frame", {"project": project, "owner": human,
        "approvers": {"type": "array", "items": human, "minItems": 1, "uniqueItems": True},
        "confidentiality": {"enum": ["open", "restricted", "local only"]},
        "agent": s(r"^[a-z0-9][a-z0-9-]*$")}, record=False)
schema("requirement", {"id": s(r"^REQ-\d{4}$"), "statement": txt,
        "acceptance_criteria": {"type": "array", "items": txt, "minItems": 1}}, record=False)
schema("task", {"id": s(r"^TASK-\d{4}$"), "requirement": s(r"^REQ-\d{4}$"),
        "acceptance_tests": paths,
        "test_support": {"type": "array", "items": s(PATH), "uniqueItems": True},
        "allowed_paths": paths, "instruction": txt,
        "limits": obj({k: {"type": "integer", "minimum": 1} for k in ("time_minutes","turns","runs")}),
        "model": txt}, record=False)
state_cover = lambda kind, ref: obj({"kind": {"const": kind}, "ref": ref, "state": s(S)})
covers_states = {"type": "array", "minItems": 4, "maxItems": 4,
    "items": {"oneOf": [state_cover("frame", project), state_cover("requirement", s(r"^REQ-\d{4}$")),
                        state_cover("task", s(r"^TASK-\d{4}$")), state_cover("tests", s(r"^TASK-\d{4}$"))]},
    "allOf": [{"contains": {"properties": {"kind": {"const": k}}, "required": ["kind"]}, "minContains": 1, "maxContains": 1}
              for k in ("frame","requirement","task","tests")]}
covers_change = {"type": "array", "minItems": 1, "maxItems": 1,
    "items": obj({"kind": {"const": "change"}, "ref": s(r"^TASK-\d{4}$"), "commit": s(C), "evidence": rid("EV")})}
# The approval of a plan (RC-015, ADR-0019, proposed) is an approval of states with the field `plan`: it covers the
# frame, the plan and the requirement, the task and the tests of every task of the plan (FR-181).
def contains(kind, least=1, most=None):
    rule = {"contains": {"properties": {"kind": {"const": kind}}, "required": ["kind"]}, "minContains": least}
    return {**rule, "maxContains": most} if most else rule
covers_plan = {"type": "array", "minItems": 5,
    "items": {"oneOf": [state_cover("frame", project), state_cover("plan", rid("PLN")), state_cover("requirement", s(r"^REQ-\d{4}$")),
                        state_cover("task", s(r"^TASK-\d{4}$")), state_cover("tests", s(r"^TASK-\d{4}$"))]},
    "allOf": [contains("frame", 1, 1), contains("plan", 1, 1), contains("requirement"), contains("task"), contains("tests")]}
names_a_plan = {"contains": {"properties": {"kind": {"const": "plan"}}, "required": ["kind"]}}
# An approval of a change may be signed by a session key (RC-005, FR-173): then `by` is the principal of
# the session, and the record names the grant and the hash of the policy. Since ADR-0022 (RC-018) so may an
# approval of a task's states and of a plan, under the policy; the same two fields name the session.
session = s(SESSION)
# An approval of grade 1 (RC-015, ADR-0019, proposed; FR-183): the core signs the change of a task of a plan with the
# session key by itself. It names the plan, the grade and every criterion of grade 1 as checked; a human never has a grade.
GRADE_CRITERIA = ("evidence_passed_for_head", "plan_approval_covers_task", "within_allowed_paths", "within_budget",
                  "no_dependency", "no_acceptance_test", "no_workflow_file", "nothing_under_factory", "no_state_file",
                  "no_blocking_finding")
criteria = obj({name: txt for name in GRADE_CRITERIA})
schema("approval", {"covers": {"oneOf": [covers_states, covers_plan, covers_change]}, "note": {"type": "string"},
        "plan": rid("PLN"), "session": rid("SES"), "policy": s(S), "grade": {"const": 1}, "criteria": criteria},
       req=["covers"], by={"oneOf": [human, session]},
       extra_rules=[{"if": {"properties": {"by": session}}, "then": {"required": ["session", "policy"]}},
                    {"if": {"properties": {"by": human}}, "then": {"not": {"anyOf": [{"required": ["session"]}, {"required": ["policy"]}]}}},
                    {"if": {"required": ["grade"]}, "then": {"required": ["plan", "criteria", "session"], "properties": {"covers": covers_change}}},
                    {"if": {"required": ["criteria"]}, "then": {"required": ["grade"]}},
                    {"if": {"allOf": [{"required": ["plan"]}, {"not": {"required": ["grade"]}}]}, "then": {"properties": {"covers": covers_plan}}},
                    {"if": {"properties": {"covers": names_a_plan}}, "then": {"required": ["plan"]}}])
# The plan (RC-015, ADR-0019, proposed): an artifact of the default branch like a task. Its tasks are files of their
# own; the plan holds the order, the purpose of each task for the human who signs once, the correction attempts
# it allows (at most three) and the budget the core derived (FR-181).
plan_task = obj({"id": s(r"^TASK-\d{4}$"), "purpose": txt,
                 "after": {"type": "array", "items": s(r"^TASK-\d{4}$"), "uniqueItems": True}}, req=["id", "purpose"])
money = {"oneOf": [{"type": "null"}, {"type": "number", "minimum": 0}]}
# With RC-016 (ADR-0020, proposed) the core writes `team`: the roles the fixed rules chose for the plan, each with its reason;
# a plan written before it has none (FR-185).
ROLE_KEYS = ["analyst", "architect", "planner", "ux-ui-designer", "test-designer", "implementer", "reviewer", "security-engineer",
             "devops-release", "performance-engineer", "accessibility-reviewer", "technical-writer", "verifier", "general-manager"]
REVIEWING_ROLES = ["reviewer", "security-engineer", "devops-release", "performance-engineer", "accessibility-reviewer", "technical-writer"]
team_entry = obj({"role": {"enum": ROLE_KEYS}, "specialisation": {"enum": ["backend", "frontend", "data"]}, "reason": txt}, req=["role", "reason"])
schema("plan", {"id": rid("PLN"), "intent": s(r"^TASK-\d{4}$"), "goal": txt,
        "tasks": {"type": "array", "items": plan_task, "minItems": 2},
        "attempts": obj({"max": {"type": "integer", "minimum": 0, "maximum": 3}}),
        "budget": obj({"minutes": {"type": "integer", "minimum": 1}, "cost_usd": money, "basis": txt}),
        "team": {"type": "array", "items": team_entry, "minItems": 1}},
       req=["id", "intent", "goal", "tasks", "attempts", "budget"], record=False)
# The grant of a session (RC-005, FR-172): signed with the human key; it names the public session key, the hash
# of the policy it was opened under, the time until which the session is valid and how many approvals it may give.
# With RC-015 (proposed) a grant may name the plans whose routine changes the session covers (FR-183, SR-052).
schema("grant", {"session_key": s(PUBLIC_KEY), "policy": s(S), "valid_until": s(T),
        "max_approvals": {"type": "integer", "minimum": 1, "maximum": 50},
        "plans": {"type": "array", "items": rid("PLN"), "minItems": 1, "uniqueItems": True}},
       req=["session_key", "policy", "valid_until", "max_approvals"], by=human)
# The end of a session, signed with its own key; `approvals` counts what the session gave.
schema("session-end", {"session": rid("SES"), "approvals": {"type": "integer", "minimum": 0}}, by=session)
# The policy of a project (RC-005, FR-171): a file of the default branch, signed as a file in the namespace
# factory-policy. In stage A.1 a session approves changes only, for at most four hours and ten approvals. With RC-015
# it may also allow `plan-change`, the routine changes of named plans or of all, which the core then
# approves by itself inside a session opened for the plan (FR-183). With ADR-0022 (RC-018) it may list the kinds a
# session opened at the start of the server signs: `states`, `plan`, `decision` and `plan-control`, each only for the
# `projects` it lists; a plan only within `budget_per_plan_usd`. A policy without them means what it meant before.
# With RC-020 (FR-171): at most twelve hours and fifty approvals; a policy without max_hours means four, without
# max_approvals ten.
SERVER_KINDS = ["states", "plan", "decision", "plan-control"]
def approves_any(*kinds): return {"properties": {"approves": {"contains": {"enum": list(kinds)}}}}
session_clause = obj({"approves": {"type": "array", "items": {"enum": ["change", "plan-change", *SERVER_KINDS]}, "minItems": 1, "uniqueItems": True},
                      "tasks": {"oneOf": [{"const": "all"}, {"type": "array", "items": s(r"^TASK-\d{4}$"), "minItems": 1, "uniqueItems": True}]},
                      "plans": {"oneOf": [{"const": "all"}, {"type": "array", "items": rid("PLN"), "minItems": 1, "uniqueItems": True}]},
                      "projects": {"oneOf": [{"const": "all"}, {"type": "array", "items": s(r"^[\w.-]+/[\w.-]+$"), "minItems": 1, "uniqueItems": True}]},
                      "budget_per_plan_usd": {"type": "number", "minimum": 0},
                      "max_hours": {"type": "integer", "minimum": 1, "maximum": 12},       # without it: 4 (FR-171, RC-020)
                      "max_approvals": {"type": "integer", "minimum": 1, "maximum": 50}},  # without it: 10 (FR-171, RC-020)
                     req=["approves", "tasks"])
session_clause["allOf"] = [{"if": approves_any("plan-change", "plan", "plan-control"), "then": {"required": ["plans"]}},
                           {"if": approves_any(*SERVER_KINDS), "then": {"required": ["projects"]}},
                           {"if": approves_any("plan"), "then": {"required": ["budget_per_plan_usd"]}}]
schema("policy", {"project": project, "session": session_clause}, record=False)
# Rejection of a change (FR-034): the commit it names is never merged; the reason is required. In a session it is signed
# like an approval (RC-005, O-8 as corrected on 6 Dec 2026), with the grant, the policy and a reason of at most
# 500 characters; a rejection of the human key has neither field, and the length of its reason is not bounded here.
rejects_change = {"type": "array", "minItems": 1, "maxItems": 1,
    "items": obj({"kind": {"const": "change"}, "ref": s(r"^TASK-\d{4}$"), "commit": s(C)})}
reason = {"type": "string", "pattern": r"\S"}
schema("rejection", {"covers": rejects_change, "reason": reason, "session": rid("SES"), "policy": s(S)},
       req=["covers", "reason"], by={"oneOf": [human, session]},
       extra_rules=[{"if": {"properties": {"by": session}}, "then": {"required": ["session", "policy"], "properties": {"reason": {**reason, "maxLength": 500}}}},
                    {"if": {"properties": {"by": human}}, "then": {"not": {"anyOf": [{"required": ["session"]}, {"required": ["policy"]}]}}}])
limits2 = obj({k: {"type": "integer", "minimum": 1} for k in ("time_minutes","turns")})
states4 = obj({k: s(S) for k in ("frame","requirement","task","tests")})
# `credential` is the access identifier the core read when it wrote the work order. A work order for
# the adapter claude-code needs it, and its model name has the form of section 4 of the model provider
# specification; work orders written before work package 11, and those of other adapters, have neither rule.
# A work order of a task of a plan may be a correction attempt or a restart (RC-015, ADR-0019, proposed): `after` names
# the run it follows; a correction attempt has `attempt` (2 or more) and `continues` the task branch of the failed
# attempt at its head; a restart after the default branch moved has `after` alone (FR-182, FR-184). A correction attempt
# after a review names the review that requested the changes (RC-016, FR-187, proposed).
BRANCH = r"^factory/TASK-\d{4}/RUN-\d{8}T\d{6}Z-[0-9a-f]{6}$"
continues = obj({"branch": s(BRANCH), "commit": s(C)})
schema("workorder", {"run": rid("RUN"), "task": s(r"^TASK-\d{4}$"), "base_commit": s(C),
        "starts_from": obj({"approval": rid("APR"), "states": states4}),
        "instruction": txt, "allowed_paths": paths, "limits": limits2,
        "adapter": txt, "model_requested": txt, "credential": s(CRED),
        "attempt": {"type": "integer", "minimum": 2}, "after": rid("RUN"), "continues": continues, "review": rid("REV")},
       req=["run", "task", "base_commit", "starts_from", "instruction", "allowed_paths", "limits", "adapter", "model_requested"],
       by=factory,
       extra_rules=[{"if": {"properties": {"adapter": {"const": "claude-code"}}, "required": ["adapter"]},
                     "then": {"required": ["credential"], "properties": {"model_requested": s(MODEL)}}},
                    {"if": {"required": ["attempt"]}, "then": {"required": ["after", "continues"]}},
                    {"if": {"required": ["continues"]}, "then": {"required": ["attempt"]}},
                    {"if": {"required": ["review"]}, "then": {"required": ["attempt"]}}])
RUN_CODES = ["none","start_failed","time_limit","turn_limit","agent_error","package_rejected","cancelled"]
# Usage has two forms. The first is the one of run records written before work package 11. The second
# is the one of the model provider specification, section 5: reported tokens, the estimate of the tool and
# what was billed are kept apart, and every value names its source. `not reported` is never zero.
usage_before = obj({"tokens": {"oneOf": [NR, {"type": "object", "additionalProperties": {"type": "integer", "minimum": 0}}]},
                    "cost_usd": {"oneOf": [NR, {"type": "number", "minimum": 0}]},
                    "cost_is_estimate": {"type": "boolean"}})
amount = {"oneOf": [NR, {"type": "integer", "minimum": 0}]}
per_kind = {"type": "object", "minProperties": 1, "additionalProperties": amount}
usage_now = obj({"billing": {"enum": ["subscription", "api", "none"]},
                 "source": txt,
                 "models": {"oneOf": [NR, {"type": "object", "minProperties": 1, "additionalProperties": per_kind}]},
                 "tokens": {"oneOf": [NR, per_kind]},
                 "estimated_cost_usd": {"oneOf": [NR, {"type": "number", "minimum": 0}]},
                 "billed_cost_usd": {"oneOf": [{"type": "null"}, {"type": "number", "minimum": 0}]},
                 "turns": amount})
usage = {"oneOf": [NR, usage_before, usage_now]}
# `credential`, `report`, `credential_expires_at` and `terminal_reason` are written by every run record since
# work package 11; older ones lack them.
prov = obj({"adapter": obj({"name": txt, "version": txt}), "agent": obj({"name": txt, "version": txt}),
            "provider": txt, "credential": {"oneOf": [NR, s(CRED)]},
            "credential_expires_at": {"oneOf": [NR, s(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")]},
            "terminal_reason": {"oneOf": [NR, s(r"^[a-z][a-z0-9_]{0,39}$")]}, "model_requested": txt, "model_reported": txt,
            "parameters": {"type": "object"}, "usage": usage, "report": {"enum": ["ok", "missing", "invalid"]},
            "session": txt, "platform_run": {"oneOf": [NR, obj({"id": txt, "url": s(r"^https://")})]}},
           req=["adapter", "agent", "provider", "model_requested", "model_reported", "parameters", "usage", "session", "platform_run"])
schema("run", {"work_order": rid("WO"), "started": {"oneOf": [s(T), {"const": "not started"}]}, "ended": s(T),
        "attempt": {"type": "integer", "minimum": 2}, "after": rid("RUN"),       # as in the work order (RC-015, proposed)
        "outcome": {"enum": ["completed","failed","interrupted"]},
        "reason": obj({"code": {"enum": RUN_CODES}, "text": {"type": "string"}}),
        "provenance": prov,
        "package": {"oneOf": [{"const": "none"}, obj({"sha256": s(r"^[0-9a-f]{64}$"), "files": paths})]},
        "implementation_commit": {"oneOf": [s(C), {"const": "none"}]}},
       req=["work_order", "started", "ended", "outcome", "reason", "provenance", "package", "implementation_commit"], by=factory,
       extra_rules=[
         {"if": {"properties": {"outcome": {"const": "completed"}}}, "then": {"properties": {"reason": {"properties": {"code": {"const": "none"}}}}}},
         {"if": {"properties": {"outcome": {"enum": ["failed","interrupted"]}}}, "then": {"properties": {"reason": {"properties": {"code": {"not": {"const": "none"}}}}}}},
         {"if": {"properties": {"reason": {"properties": {"code": {"const": "start_failed"}}}}}, "then": {"properties": {"started": {"const": "not started"}}}},
         {"if": {"properties": {"started": {"const": "not started"}}}, "then": {"properties": {"reason": {"properties": {"code": {"const": "start_failed"}}}}}}])
schema("evidence", {"task": s(r"^TASK-\d{4}$"), "work_order": rid("WO"), "agent_run": rid("RUN"),
        "implementation_commit": s(C), "base_commit": s(C), "test_state": s(S),
        "verification": obj({"run": obj({"id": txt, "url": s(r"^https://")}), "definition": txt,
                             "environment": {"type": "object", "minProperties": 1, "additionalProperties": {"type": "string"}},
                             "seeds": {"oneOf": [{"const": "none"}, {"type": "array", "items": {"type": ["integer","string"]}, "minItems": 1}]}}),
        "result": {"enum": ["passed","failed","not executable"]},
        "attestation": obj({"verified": {"type": "boolean"}, "signer_workflow": txt, "repository_id": txt})}, by=factory)
BLK_CODES = [c for c in RUN_CODES if c != "none"] + ["status_unknown","verification_failed","verification_not_executable","rule_missing","base_moved","run_limit","budget_exceeded","attempts_exhausted"]
schema("blocker", {"reason": obj({"code": {"enum": BLK_CODES}, "text": txt}),
        "affects": obj({"task": s(r"^TASK-\d{4}$"), "run": {"oneOf": [rid("RUN"), {"const": "none"}]}}),
        "event": obj({"kind": {"enum": ["run_ended","start_refused","status_unknown","verification_failed","verification_not_executable","rule_missing","base_moved","run_limit","budget_exceeded","attempts_exhausted"]}, "ref": txt})}, by=factory)
# Pause and resumption of a plan (RC-015, ADR-0019, proposed): written with the recording key at the owner's word;
# they make nothing happen, they stop and release the starts and merges of the plan (FR-182). Written at a click inside
# a session (RC-019, ADR-0022), they name the session and its policy, and count toward its count.
both_or_neither = {"dependentRequired": {"session": ["policy"], "policy": ["session"]}}
schema("plan-control", {"plan": rid("PLN"), "action": {"enum": ["pause", "resume"]}, "reason": txt, "session": rid("SES"), "policy": s(S)},
       req=["plan", "action", "reason"], by=factory, extra_rules=[both_or_neither])
# Why a plan, or the run of a single task, stopped (ADR-0024): it permits, stops and resumes nothing.
schema("stop", {"plan": rid("PLN"), "task": s(r"^TASK-\d{4}$"), "code": s(r"^[a-z][a-z0-9_]*$"), "text": {**txt, "maxLength": 2000},
        "next": {**txt, "maxLength": 500}, "state": s(S)},
       req=["code", "text", "state"], by=factory, extra_rules=[{"oneOf": [{"required": ["plan"]}, {"required": ["task"]}]}])
# A decision on a blocker: the human key, or since ADR-0022 a session key under the policy, then naming the session and its policy.
schema("decision", {"blocker": rid("BLK"), "decision": {"enum": ["retry","abandon"]}, "reason": txt, "session": rid("SES"), "policy": s(S)},
       req=["blocker", "decision", "reason"], by={"oneOf": [human, session]},
       extra_rules=[{"if": {"properties": {"by": session}}, "then": {"required": ["session", "policy"]}},
                    {"if": {"properties": {"by": human}}, "then": {"not": {"anyOf": [{"required": ["session"]}, {"required": ["policy"]}]}}}])
# A role run (RC-016, ADR-0020, point 3, proposed): written by the core with the recording key when a role of the team worked
# on the change of an Implementer's run. It names the inputs the role was given (kind, reference and the state of the text),
# the records it wrote, its model and its usage; `credential` is a name, never a key. A failed role run names its reason.
RECORD_ID = r"^[A-Z]{2,3}-\d{8}T\d{6}Z-[0-9a-f]{6}$"
INPUT_KINDS = ["task", "tests", "diff", "evidence", "requirement", "dependency_files", "result", "portfolio", "records"]
role_input = obj({"kind": {"enum": INPUT_KINDS}, "ref": txt, "state": s(S)})
schema("role-run", {"role": {"enum": REVIEWING_ROLES}, "plan": rid("PLN"), "task": s(r"^TASK-\d{4}$"), "run": rid("RUN"), "head": s(C),
        "adapter": txt, "provider": txt, "credential": s(r"^(?!.*(gh[pousr]_|sk-|BEGIN ))\S{1,200}$"),
        "model_requested": txt, "model_reported": txt,
        "inputs": {"type": "array", "items": role_input, "minItems": 1},
        "outputs": {"type": "array", "items": s(RECORD_ID), "uniqueItems": True},
        "usage": usage, "started": s(T), "ended": s(T), "outcome": {"enum": ["completed", "failed"]}, "reason": txt},
       req=["role", "plan", "task", "run", "head", "adapter", "provider", "credential", "model_requested", "model_reported", "inputs",
            "outputs", "usage", "started", "ended", "outcome"], by=factory,
       extra_rules=[{"if": {"properties": {"outcome": {"const": "failed"}}}, "then": {"required": ["reason"]}},
                    {"if": {"properties": {"outcome": {"const": "completed"}}}, "then": {"not": {"required": ["reason"]}}}])
# A review (RC-016, ADR-0020, point 4, proposed): the findings and the verdict of a reviewing role on the head of a change.
# The verdict is `changes_requested` exactly when a finding is blocking; a review approves nothing (FR-187).
# anyOf, not oneOf: `none` matches the path pattern as well, and oneOf refused every finding without a path (16 Dec 2026)
finding = obj({"severity": {"enum": ["blocking", "should", "note"]}, "path": {"anyOf": [s(PATH), {"const": "none"}]}, "text": txt})
has_blocking = {"contains": {"properties": {"severity": {"const": "blocking"}}, "required": ["severity"]}}
schema("review", {"role": {"enum": REVIEWING_ROLES}, "role_run": rid("RR"), "task": s(r"^TASK-\d{4}$"), "run": rid("RUN"), "head": s(C),
        "evidence": rid("EV"), "findings": {"type": "array", "items": finding}, "verdict": {"enum": ["ok", "changes_requested"]}},
       by=factory,
       extra_rules=[{"if": {"properties": {"verdict": {"const": "changes_requested"}}}, "then": {"properties": {"findings": has_blocking}}},
                    {"if": {"properties": {"verdict": {"const": "ok"}}}, "then": {"properties": {"findings": {"not": has_blocking}}}}])
# The run of the General Manager and its proposals (RC-017, ADR-0021, points 3 and 4, proposed): files of the human's state
# (`%USERPROFILE%\.factory\general-manager\`), not records of a project, so unsigned; `by` names the core that wrote them.
# The command of a proposal is the core's, never the model's.
GM_KINDS = ["approval", "decision", "blocker", "budget", "review", "setup", "session", "portfolio"]
left_out = obj({"fact": txt, "why": txt})
schema("gm-run", {"role": {"const": "general-manager"}, "adapter": txt, "provider": txt,
        "credential": s(r"^(?!.*(gh[pousr]_|sk-|BEGIN ))\S{1,200}$"), "model_requested": txt, "model_reported": txt,
        "inputs": {"type": "array", "items": role_input, "maxItems": 1}, "outputs": {"type": "array", "items": rid("PRP"), "uniqueItems": True},
        "candidates": {"type": "integer", "minimum": 0}, "left_out": {"type": "array", "items": left_out},
        "limit": obj({"input_tokens": {"type": "number", "exclusiveMinimum": 0}, "output_tokens": {"type": "number", "exclusiveMinimum": 0},
                      "cost_usd": {"type": "number", "exclusiveMinimum": 0}}),
        "usage": usage, "started": s(T), "ended": s(T), "outcome": {"enum": ["completed", "refused", "over_limit", "nothing_to_propose"]}, "reason": txt},
       req=["role", "adapter", "provider", "credential", "model_requested", "model_reported", "inputs", "outputs", "candidates", "left_out",
            "limit", "usage", "started", "ended", "outcome"], by=factory,
       extra_rules=[{"if": {"properties": {"outcome": {"enum": ["refused", "over_limit"]}}}, "then": {"required": ["reason"]}},
                    {"if": {"properties": {"outcome": {"const": "refused"}}}, "then": {"properties": {"outputs": {"maxItems": 0}}}}])
schema("proposal", {"run": rid("GMR"), "project": {"oneOf": [s(r"^[a-z0-9][a-z0-9-]*$"), {"type": "null"}]}, "kind": {"enum": GM_KINDS},
        "rank": {"type": "integer", "minimum": 1}, "fact": txt, "reason": txt, "since": {"oneOf": [s(T), {"type": "null"}]},
        "evidence": {"type": "array", "items": obj({"kind": txt, "ref": txt, "project": {"oneOf": [s(r"^[a-z0-9][a-z0-9-]*$"), {"type": "null"}]}})},
        "command": {"oneOf": [txt, {"type": "null"}]}, "state": {"enum": ["open", "dismissed"]}, "dismissed": s(T)},
       req=["run", "project", "kind", "rank", "fact", "reason", "since", "evidence", "command", "state"], by=factory,
       extra_rules=[{"if": {"properties": {"state": {"const": "dismissed"}}}, "then": {"required": ["dismissed"]}}])
# An action a manager prepared (RC-025, ADR-0027, point 3): a file of the human's state as well, unsigned, read by no check and no gate.
# `expired` and `out_of_date` are derived at every look and never written, so the file knows two states.
or_null = lambda one: {"oneOf": [one, {"type": "null"}]}
schema("prepared-action", {"answer": rid("ANS"), "manager": {"enum": ["general-manager", "operations-manager"]}, "action": txt,
        "project": or_null(project), "subject": txt, "inputs": {"type": "object", "additionalProperties": txt}, "reason": txt,
        "links": {"type": "array", "items": obj({"kind": txt, "ref": txt, "project": or_null(project)})},
        "prepared_at": or_null(obj({"default": s(C), "records": s(C)})), "subject_state": txt, "expires": s(T),
        "state": {"enum": ["open", "dismissed"]}, "dismissed": s(T), "is_approval_evidence": {"const": False}},
       req=["answer", "manager", "action", "project", "subject", "inputs", "reason", "links", "prepared_at", "subject_state", "expires", "state",
            "is_approval_evidence"], by=factory,
       extra_rules=[{"if": {"properties": {"state": {"const": "dismissed"}}}, "then": {"required": ["dismissed"]}}])
# Result file of the verification run (github-and-ci.md, section 4.3). JSON, so it
# is written by the workflow without the factory; read with the same loader.
count = {"type": "integer", "minimum": 0}
schema("result", {"repository_id": {"type": "integer", "minimum": 1},
        "run": obj({"id": {"type": "integer", "minimum": 1}, "attempt": {"type": "integer", "minimum": 1}}),
        "task": s(r"^TASK-\d{4}$"), "run_ref": rid("RUN"), "pull_request": {"type": "integer", "minimum": 1},
        "implementation_commit": s(C), "definition_commit": s(C), "test_state": s(S),
        "result": {"enum": ["passed","failed","not executable"]},
        "environment": {"type": "object", "minProperties": 1, "additionalProperties": {"type": "string"}},
        "tests": obj({k: count for k in ("total","failed","errors","skipped")}),
        # the tests that failed or errored, as pytest names them, at most fifty (RC-015, proposed): what a correction
        # attempt is told; results written before 13 Dec 2026 have none
        "failed_tests": {"type": "array", "maxItems": 50, "items": s(r"^[\x21-\x7e][\x20-\x7e]{0,199}$")}},
       req=["repository_id", "run", "task", "run_ref", "pull_request", "implementation_commit", "definition_commit", "test_state",
            "result", "environment", "tests"], record=False)
# Result file of the verification run for an owner branch (ADR-0009, decision point 4). No task, no tests:
# it names the base and the head that were judged. Its own schema, so that it is never read as a result of a task.
schema("owner-result", {"kind": {"const": "owner_change"}, "repository_id": {"type": "integer", "minimum": 1},
        "run": obj({"id": {"type": "integer", "minimum": 1}, "attempt": {"type": "integer", "minimum": 1}}),
        "pull_request": {"type": "integer", "minimum": 1},
        "base_commit": s(C), "head_commit": s(C), "definition_commit": s(C),
        "result": {"enum": ["passed","failed","not executable"]},
        "problems": {"type": "array", "items": {"type": "string"}}}, record=False)
print("ok")
