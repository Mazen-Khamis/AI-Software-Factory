// Decisions: everything that waits for the human, each with its reason and the command that resolves it; then, as an
// audit list, what the plans approved by themselves (grade 1; IR-032, proposed).

import { commandHeader, decide, el, next, panel, pick, shown, table, when } from "/shared.js";
import { inProject, isSelected } from "/state.js";
import { auditRows, auditTable, needs as plansOf } from "/screens/plans.js";

export const KINDS = { approve_states: "states to approve", approve_change: "change to approve", blocker: "blocker",
                       merge: "ready to merge", open_run: "open run" };

export const needs = plansOf;

function auditPanel(picture, selection, answers) {
  const ids = picture.overview.projects.filter(inProject(selection)).map((entry) => entry.project.id);
  const rows = ids.flatMap((id, index) => auditRows(id, answers[index]?.data?.plans ?? []));
  return panel("Approved by the plans, read it", auditTable(selection, rows));
}

export function render(picture, selection, answers) {
  if (!picture.inbox) return [panel("Decisions", el("p", { class: "not-available" }, "not available: the inbox did not answer"))];
  const items = picture.inbox.items.filter(inProject(selection));
  if (!items.length) {
    return [panel("Decisions",
      el("p", {}, "Nothing waits for you. States to approve, changes to approve, blockers, changes ready to merge and "
                + "open runs appear here."),
      next(picture.envelope.next)), auditPanel(picture, selection, answers)];
  }
  const to = (item, change, label) => pick(selection, { project: item.project, task: item.task, ...change }, label);
  return [panel(`Decisions (${items.length})`,
    table(["Waits", "Project", "Task", "Run", "Reason", "Since (UTC)", "Decision by", commandHeader],
      items.map((item) => [
        KINDS[item.kind] ?? item.kind, shown(item.project), to(item, { run: undefined, record: undefined }, item.task),
        to(item, { run: item.run, record: undefined }, item.run), item.reason,
        item.since ? shown(item.since, when) : shown(item.since), shown(item.decision_by), decide(item, picture),
      ]), (index) => isSelected(selection, items[index])),
    next(picture.envelope.next)), auditPanel(picture, selection, answers)];
}
