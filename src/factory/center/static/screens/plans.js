// Plans: per project each plan as a group of tasks, the chain of attempts under each task, the grade of every approval
// and the budget used, as `factory plan list` delivers them (IR-032, proposed); the team of the plan and the reviews of
// every attempt with their findings (RC-016, IR-033, proposed). Read-only: pause and resume come prepared
// as text to copy, because the contract lets this page start nothing (IR-028).

import { command, commandHeader, el, facts, panel, pick, shown, status, table, when } from "/shared.js";
import { inProject } from "/state.js";

const NOT_STARTED = "not started";

export function needs(selection, ids) {
  return ids.filter((id) => inProject(selection)({ project: id })).map((id) => `/v0/projects/${id}/plans`);
}

// A word of the core, coloured; nothing (null) is a dash.
function word(value) {
  return value === null || value === undefined ? shown(value) : status(value);
}

function budgetLine(plan) {
  const { used, budget } = plan;
  const minutes = `${used.minutes} of ${budget.minutes} minutes`;
  const cost = used.cost_usd !== null && budget.cost_usd !== null ? `, ${used.cost_usd.toFixed(2)} of ${budget.cost_usd.toFixed(2)} USD` : "";
  const runs = `; ${used.runs} run${used.runs === 1 ? "" : "s"}${used.open_runs ? ` (${used.open_runs} open)` : ""}`;
  return el("span", { title: budget.basis }, minutes + cost + runs);
}

function stateOf(plan) {
  if (plan.paused) return status("paused", plan.paused_by_control ? `paused by ${plan.paused_by_control}` : `paused: ${plan.over_budget ?? "budget exceeded"}`);
  if (plan.over_budget) return status("blocked", plan.over_budget);
  return plan.approval ? status("open", "approved, open") : status("not approved");
}

function gradeOf(run) {
  if (run.grade) return status("approved", `grade ${run.grade} · signed by the core in a session`);
  return run.approval ? shown("grade 2 · signed by the human") : shown(null);
}

// The team the rules chose for the plan, each role with the reason (RC-016, proposed): shown, never configured here.
function teamTable(plan) {
  return table(["Role", "Specialisation", "Selected because", "Runs in the factory"], plan.team.map((role) => [
    shown(role.name), shown(role.specialisation), role.reason, role.built ? status("ok", "built") : shown("not built yet")]));
}

// The reviews of the head of one attempt: each role with its verdict, coloured, and the count of its findings.
function reviewsOf(run) {
  if (!run.reviews.length) return shown(null);
  return el("span", {}, run.reviews.flatMap((review) => [
    status(review.verdict, `${review.role}: ${review.verdict}, ${review.findings.length} finding(s), model ${review.model}`), " "]));
}

// The chain of attempts of one task: each run, the run it followed, how it ended, its reviews and the approval of its change.
function attemptsTable(selection, project, task) {
  const to = (run) => (run ? pick(selection, { project, task: task.id, run, record: undefined }, run) : shown(null));
  return table(["Attempt", "Run", "After", "Outcome", "Verification", "Reviews", "Approval", "Grade", "Approved (UTC)"],
    task.runs.map((run) => [shown(run.attempt), to(run.run), to(run.after), word(run.outcome), word(run.verification), reviewsOf(run),
                            shown(run.approval), gradeOf(run), run.approved_at ? shown(run.approved_at, when) : shown(null)]));
}

// Every finding of the reviews of a task, with the run and the role it comes from; nothing when there is none.
function findingsTable(selection, project, task) {
  const rows = task.runs.flatMap((run) => run.reviews.flatMap((review) => review.findings.map((finding) => [
    pick(selection, { project, task: task.id, run: run.run, record: undefined }, run.run), shown(review.role), status(finding.severity),
    shown(finding.path), finding.text])));
  return rows.length ? [el("h3", {}, `Findings on ${task.id}`), table(["Run", "Role", "Severity", "Path", "Finding"], rows)] : [];
}

function tasksTable(selection, project, plan) {
  return table(["Task", "Purpose", "After", "Status", "Phase", "Attempts", "Blocker"], plan.tasks.map((task) => [
    pick(selection, { project, task: task.id, run: undefined, record: undefined }, task.id), task.purpose,
    task.after.length ? shown(task.after.join(", ")) : shown(null), status(task.status), task.phase ? status(task.phase) : shown(NOT_STARTED),
    shown(`${task.attempts} of ${plan.attempts_max}`), shown(task.open_blocker)]));
}

// What the plan approved by itself: an audit list, to read after the decisions (IR-032).
export function auditTable(selection, rows) {
  if (!rows.length) return el("p", { class: "dim" }, "The plan approved nothing by itself yet.");
  return table(["Project", "Plan", "Task", "Run", "Approval", "When (UTC)"], rows.map((row) => [
    shown(row.project), shown(row.plan), pick(selection, { project: row.project, task: row.task, run: undefined, record: undefined }, row.task),
    pick(selection, { project: row.project, task: row.task, run: row.run, record: undefined }, row.run), shown(row.approval), shown(row.created, when)]));
}

export function auditRows(project, plans) {
  return plans.flatMap((plan) => plan.approved_by_plan.map((row) => ({ ...row, project, plan: plan.plan })));
}

function prepared(plan) {
  if (!commandHeader) return "";                                                          // a public snapshot holds no command
  return [el("h3", {}, "Pause or resume"),
    el("p", { class: "dim" }, "Prepared as text to copy, not started from here: the recording key signs it in a terminal (IR-028)."),
    facts([["Pause", command(plan.commands.pause)], ["Resume", command(plan.commands.resume)]])];
}

function planPanel(selection, project, plan) {
  return panel(`Plan ${plan.plan} of ${project}`,
    facts([["Goal", plan.goal], ["State", stateOf(plan)], ["Approval of the plan", shown(plan.approval)],
           ["Attempts allowed per task", shown(plan.attempts_max)], ["Budget used", budgetLine(plan)],
           ["Paused by", shown(plan.paused_by_control ?? plan.paused_by.at(-1) ?? null)]]),
    el("h3", {}, "Team"), teamTable(plan),
    tasksTable(selection, project, plan),
    plan.tasks.filter((task) => task.runs.length).map((task) => [el("h3", {}, `Attempts of ${task.id}`), attemptsTable(selection, project, task),
                                                                 findingsTable(selection, project, task)]),
    el("h3", {}, "Approved by the plan, read it"), auditTable(selection, auditRows(project, [plan])),
    prepared(plan));
}

export function render(picture, selection, answers) {
  const ids = picture.overview.projects.filter(inProject(selection)).map((entry) => entry.project.id);
  if (!ids.length) return [panel("Plans", el("p", { class: "dim" }, "No project to show, so no plan."))];
  return ids.flatMap((id, index) => {
    const data = answers[index]?.data;
    if (!data) return panel(`Plans of ${id}`, el("p", { class: "not-available" }, "not available: the plans of this project did not answer"));
    if (!data.plans.length) return panel(`Plans of ${id}`, el("p", { class: "dim" }, "No plan yet. A plan appears here once plans/PLN-….yaml is on the default branch and approved."));
    return data.plans.map((plan) => planPanel(selection, id, plan));
  });
}
