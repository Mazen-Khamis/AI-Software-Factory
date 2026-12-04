// Project: its status, its requirements and tasks, the latest runs with their verification; the graph of the code is its second tab.

import { el, facts, light, next, panel, short, shown, status, table } from "/shared.js";
import { link } from "/state.js";
import { codeGraph } from "/viz/graph.js";

const NOT_DELIVERED = "not available: the core does not deliver this yet";

function requirements(list, key) {
  if (!list) return [el("p", { class: "not-available" }, NOT_DELIVERED)];
  if (!list.length) return [el("p", { class: "dim" }, "No requirement yet. Requirements and their tasks appear here once they are on the default branch.")];
  return [table(["Requirement", "Statement", "Task", "Status", "Runs", "Latest run"], list.flatMap((requirement) => {
    const link = el("a", { href: `#/projects/${key}/chains/${requirement.id}`, class: "mono" }, requirement.id);
    if (!requirement.tasks.length) return [[link, requirement.statement, shown(null), shown(null), shown(null), shown(null)]];
    return requirement.tasks.map((task) =>
      [link.cloneNode(true), requirement.statement, shown(task.id), status(task.status), shown(task.runs), shown(task.latest_run)]);
  }))];
}

function runs(list) {
  if (!list) return el("p", { class: "not-available" }, NOT_DELIVERED);
  if (!list.length) return el("p", { class: "dim" }, "No run yet. A run appears here when a task is started.");
  return table(["Run", "Task", "Outcome", "Pull request", "State", "Head", "Evidence", "Approval", "Blocker", "verify-trusted", "approval-gate"],
    list.map((run) => [shown(run.run), shown(run.task), status(run.outcome), shown(run.pr), status(run.state), shown(run.head, short),
                       status(run.evidence), status(run.approval), status(run.blocker), status(run["verify-trusted"]),
                       status(run["approval-gate"])]));
}

function summary(counts) {
  if (!counts) return el("p", { class: "not-available" }, NOT_DELIVERED);
  return facts([["Changes verified", shown(counts.changes_verified)], ["Changes merged", shown(counts.changes_merged)],
                ["Approvals", shown(counts.approvals)], ["Rejections", shown(counts.rejections)],
                ["Blocker decisions", shown(counts.blocker_decisions)], ["Steps done by the factory", shown(counts.steps_by_factory)]]);
}

export function needs(selection) {
  const path = `/v0/projects/${selection.project}`;
  return selection.tab === "graph" ? [path, `${path}/graph`] : [path];
}

function tabs(selection) {
  const tab = (name, label) => el("a", { href: link(selection, { screen: "project", tab: name }), role: "tab",
                                         "aria-selected": String(selection.tab === name) }, label);
  return el("nav", { class: "tabs", role: "tablist", "aria-label": "Parts of the project" }, tab(undefined, "Summary"), tab("graph", "Code graph"));
}

export function render(picture, selection, [envelope, graph]) {
  const data = envelope.data, key = data.project.id;
  if (graph) return [tabs(selection), codeGraph(graph)];
  return [
    tabs(selection),
    panel(`Project ${data.project.id}`,
      facts([["Status", light(data.light)], ["Why", data.light?.text ?? shown(undefined)],
             ["Repository", shown(data.project.repository)], ["Confidentiality", shown(data.project.confidentiality)],
             ["Folder", shown(data.project.folder)], ["Agent", shown(data.frame?.agent)]]),
      next(envelope.next)),
    panel("Requirements and tasks", ...requirements(data.requirements, key)),
    panel("Latest runs and their verification", runs(data.runs)),
    panel("Summary", summary(data.summary)),
  ];
}
