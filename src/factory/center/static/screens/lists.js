// The screens that are one list of what the records say: evidence, activity, costs, and the agents.

import { el, eventTable, panel, pick, shown, status, table } from "/shared.js";
import { inProject, link } from "/state.js";

const usd = (value) => value.toFixed(4);

function events(picture, selection) {
  return picture.overview.activity?.events.filter(inProject(selection));
}

export function evidence(picture, selection) {
  const found = events(picture, selection)?.filter((event) => event.kind === "evidence");
  return [panel("Evidence: the results of the independent verification",
    eventTable(selection, found, "No evidence yet. A record appears here when a verification of a run has ended."))];
}

export function activity(picture, selection) {
  const found = events(picture, selection), total = picture.overview.activity?.total;
  return [panel("Activity: every record, newest first",
    found && total > picture.overview.activity.events.length ? el("p", { class: "dim" }, `The latest ${found.length} of ${total} records.`) : "",
    eventTable(selection, found, "No record yet. Every approval, run, verification, blocker and decision appears here."))];
}

function useRows(entry) {
  const use = entry.summary?.use;
  if (!use) return el("p", { class: "not-available" }, "not available: the use of this project is not delivered");
  if (!use.rows.length) return el("p", { class: "dim" }, "No run record yet, so no use to show.");
  const tokens = (row, kind) => shown(`${row.lower_bound.includes(kind) ? "≥ " : ""}${row.tokens[kind]}`);
  return [
    table(["Access", "Model", "Runs", "Use unknown", "Input", "Output", "Cache written", "Cache read", "Estimated cost (USD)", "Without estimate"],
      use.rows.map((row) => [shown(row.access), shown(row.model), shown(row.runs), shown(row.unknown_runs), tokens(row, "input"),
                             tokens(row, "output"), tokens(row, "cache_creation"), tokens(row, "cache_read"),
                             shown(row.estimated_cost_usd, usd), shown(row.cost_unknown_runs)])),
    el("p", {}, `Sum over ${use.runs} runs: `, shown(use.estimated_cost_usd, usd), ` USD; ${use.runs_without_estimate} runs gave no estimate.`),
  ];
}

export function costs(picture, selection) {
  const entries = picture.overview.projects.filter(inProject(selection));
  if (!entries.length) return [panel("Costs", el("p", { class: "dim" }, "No project to show, so no use and no cost."))];
  return [
    ...entries.map((entry) => panel(`Use and cost of ${entry.project.id}`, useRows(entry))),
    panel("What these numbers are", el("p", { class: "dim" },
      "Estimated, not billed: the use the factory observed in its own run records, with the estimate of the agent's tool. "
      + "It is no price of a provider and no payment. A run that reported nothing is unknown, never zero; ≥ marks a lower bound.")),
  ];
}

// Until the workflow of each task is drawn here: the tasks of each requirement, and the chain of its records.
export function workflows(picture, selection) {
  const rows = Object.entries(picture.projects).filter(([project]) => inProject(selection)({ project })).flatMap(([project, data]) =>
    (data.requirements ?? []).flatMap((requirement) => requirement.tasks.map((task) => [
      shown(project), el("a", { class: "mono", href: link({ screen: "chain", project, requirement: requirement.id }) }, requirement.id),
      pick(selection, { project, task: task.id, run: undefined, record: undefined }, task.id), status(task.status), shown(task.runs),
      pick(selection, { project, task: task.id, run: task.latest_run, record: undefined }, task.latest_run)])));
  return [panel("Workflows", rows.length ? table(["Project", "Requirement and its chain", "Task", "Status", "Runs", "Latest run"], rows)
    : el("p", { class: "dim" }, "No task yet. A task appears here once it is on the default branch of a project."))];
}

export function agents() {
  return [panel("Agents", el("p", { class: "not-available" }, "not available: the agents of the runs are not delivered yet"))];
}
