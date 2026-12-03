// Project: its status, its requirements and tasks, the latest runs with their verification, and a place for the graph.

import { el, facts, light, next, panel, projectKey, short, shown, status, table } from "/shared.js";

const NOT_DELIVERED = "not available: no reading command of the core delivers this without calling GitHub";

function requirements(list, key) {
  if (!list) return [el("p", { class: "not-available" }, NOT_DELIVERED), chainForm(key)];
  if (!list.length) return [el("p", { class: "dim" }, "No requirement yet. Requirements and their tasks appear here once they are on the default branch.")];
  return [table(["Requirement", "Statement", "Task", "Status", "Runs", "Latest run"], list.flatMap((requirement) => {
    const link = el("a", { href: `#/projects/${key}/chains/${requirement.id}`, class: "mono" }, requirement.id);
    if (!requirement.tasks.length) return [[link, requirement.statement, shown(null), shown(null), shown(null), shown(null)]];
    return requirement.tasks.map((task) =>
      [link.cloneNode(true), requirement.statement, shown(task.id), status(task.status), shown(task.runs), shown(task.latest_run)]);
  }))];
}

// Navigation only: opens the chain of a requirement the human names.
function chainForm(key) {
  const input = el("input", { name: "requirement", pattern: "REQ-\\d{4}", placeholder: "REQ-0001", required: "",
                              "aria-label": "Identifier of a requirement" });
  const form = el("form", {}, "Open the chain of a requirement: ", input, " ", el("button", { type: "submit" }, "Open"));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    location.hash = `#/projects/${key}/chains/${input.value}`;
  });
  return form;
}

function runs(list) {
  if (!list) return el("p", { class: "not-available" }, NOT_DELIVERED);
  if (!list.length) return el("p", { class: "dim" }, "No run yet. A run appears here when a task is started.");
  return table(["Run", "Task", "Outcome", "Pull request", "State", "Head", "Evidence", "Approval", "Blocker", "verify-trusted", "approval-gate"],
    list.map((run) => [shown(run.run), shown(run.task), status(run.outcome), shown(run.pr), status(run.state), shown(run.head, short),
                       status(run.evidence), status(run.approval), shown(run.blocker), status(run["verify-trusted"]),
                       status(run["approval-gate"])]));
}

function summary(counts) {
  if (!counts) return el("p", { class: "not-available" }, NOT_DELIVERED);
  return facts([["Changes verified", shown(counts.changes_verified)], ["Changes merged", shown(counts.changes_merged)],
                ["Approvals", shown(counts.approvals)], ["Rejections", shown(counts.rejections)],
                ["Blocker decisions", shown(counts.blocker_decisions)], ["Steps done by the factory", shown(counts.steps_by_factory)]]);
}

function graph(value) {
  const later = el("p", { class: "dim" }, "The graph of the code is not drawn in v0; it follows after the four screens.");
  if (!value) return [later, el("p", {}, "Graph file: ", shown(value))];
  return [later, facts([["Tool", shown(`${value.tool} ${value.version}`)], ["Commit", shown(value.commit, short)],
                        ["Generated", shown(value.generated_at)], ["Nodes / links", shown(`${value.nodes} / ${value.links}`)]])];
}

export function render(data, envelope) {
  const key = projectKey(data.project);
  return [
    panel(`Project ${data.project.id ?? data.project.folder}`,
      facts([["Status", light(data.light)], ["Why", data.light?.text ?? shown(undefined)],
             ["Repository", shown(data.project.repository)], ["Confidentiality", shown(data.project.confidentiality)],
             ["Folder", shown(data.project.folder)], ["Agent", shown(data.frame?.agent)]]),
      next(envelope.next)),
    panel("Requirements and tasks", ...requirements(data.requirements, key)),
    panel("Latest runs and their verification", runs(data.runs)),
    el("div", { class: "grid" }, panel("Summary", summary(data.summary)), panel("Code graph", ...graph(data.graph))),
  ];
}
