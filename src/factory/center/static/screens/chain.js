// Chain: the records of a requirement in the order of the work, each with its check status.

import { el, facts, next, panel, short, shown, status } from "/shared.js";

// One line of the timeline. Time and signature come from the graph of the resource, which the core does not deliver yet.
function entry(nodes, id, label, state, detail = "", kind = "") {
  const node = nodes?.[id];
  return el("li", { class: kind },
    shown(node?.at),
    el("span", {}, label, " ", el("span", { class: "mono" }, id), " ", state ?? "", detail ? ` ${detail}` : "",
      el("span", { class: "dim" }, " · signature: "), status(node?.signature)));
}

function runEntries(nodes, run) {
  const commit = (text) => `commit ${short(text)}`;
  return [
    entry(nodes, run.work_order, "work order", null, `base ${short(run.base_commit)}, from ${run.approval_of_states}`, "run"),
    entry(nodes, run.run, "run", status(run.outcome), "", ""),
    el("li", {}, el("span", { class: "dim" }, "phase"), status(run.phase, run.phase.replaceAll("_", " "))),
    ...run.evidence.map((evidence) => entry(nodes, evidence.id, "evidence", status(evidence.result), commit(evidence.implementation_commit))),
    ...run.approvals.map((approval) => entry(nodes, approval.id, "approval of the change", status("approved"), `${commit(approval.commit)}, evidence ${approval.evidence}`)),
    ...run.rejections.map((rejection) => entry(nodes, rejection.id, "rejection", status("rejected"), commit(rejection.commit))),
    ...run.blockers.map((blocker) => entry(nodes, blocker.id, `blocker ${blocker.code}`, status(blocker.decision ?? "open"))),
    ...(run.merge_commit ? [entry(nodes, run.merge_commit, "merge commit on the default branch", status("merged"))] : []),
  ];
}

function taskPanel(nodes, task) {
  const approvals = task.approvals.map((approval) =>
    entry(nodes, approval.id, "approval of the states", status(approval.current ? "current" : "stale")));
  return panel(`Task ${task.id}`,
    facts([["Status", status(task.status)], ["State", shown(task.state, short)], ["Tests state", shown(task.tests.state, short)],
           ["Acceptance tests", shown(task.tests.acceptance_tests.join(" ") || null)]]),
    el("ol", { class: "timeline" }, approvals, task.runs.flatMap((run) => runEntries(nodes, run))),
    task.approvals.length || task.runs.length ? "" : el("p", { class: "dim" }, "No record names this task yet."));
}

export function needs(selection) {
  return [`/v0/projects/${selection.project}/chains/${selection.requirement}`];
}

export function render(picture, selection, [envelope]) {
  const data = envelope.data, projectKey = selection.project;
  const nodes = data.graph && Object.fromEntries(data.graph.nodes.map((node) => [node.id, node]));
  const head = panel(`Chain of ${data.requirement.id}`,
    facts([["Project", el("a", { href: `#/projects/${projectKey}` }, data.project.id)],
           ["State", shown(data.requirement.state, short)], ["Default branch at", shown(data.commit, short)]]),
    next(envelope.next));
  if (!data.tasks.length) {
    return [head, panel("Tasks", el("p", {}, "No task names this requirement. Its tasks and their records appear here."))];
  }
  return [head, ...data.tasks.map((task) => taskPanel(nodes, task))];
}
