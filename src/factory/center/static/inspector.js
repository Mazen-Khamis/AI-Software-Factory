// The inspector: what the address selects, with identifiers in full. It shows fields of the answers and nothing of its own.

import { command, el, facts, pick, shown, status, when } from "/shared.js";
import { snapshot } from "/data.js";
import { isSelected, link } from "/state.js";

const WAITS = { approve_states: "states to approve", approve_change: "a change to approve", blocker: "a blocker to decide",
                merge: "a change ready to merge", open_run: "an open run" };
const NOTHING = { task: undefined, stage: undefined, run: undefined, record: undefined, agent: undefined };

function block(title, ...children) {
  return el("section", { class: "block" }, el("h3", {}, title), ...children);
}

// What waits for the human on the selected thing: the reason, the record it rests on, the command and the key it needs.
function decision(item, selection) {
  return block(`Waits for you: ${WAITS[item.kind] ?? item.kind}`, facts([
    ["Reason", item.reason],
    ["Rests on", pick(selection, { project: item.project, task: item.task, run: item.run, record: item.record }, item.record)],
    ["Decision by", shown(item.decision_by)], ["Key it needs", shown(item.key)],
    ...(snapshot ? [] : [["Command", command(item.command)]]),
  ]));
}

function record(event, selection) {
  const to = (change, label) => pick(selection, { project: event.project, task: event.task, ...change }, label);
  return block("Record", facts([
    ["Identifier", shown(event.record)], ["What", status(event.text)], ["Kind", shown(event.kind)], ["When (UTC)", shown(event.at, when)],
    ["Project", shown(event.project)], ["Task", to({ run: undefined, record: undefined, stage: undefined }, event.task)],
    ["Run", to({ run: event.run, record: undefined, stage: undefined }, event.run)], ["Stage", shown(event.stage)],
  ]));
}

// The trace of a run or a task: its records in the order of time, each a link that selects it.
function trace(events, selection) {
  if (!events.length) return el("p", { class: "dim" }, "No record names it.");
  return el("ol", { class: "trace" }, events.map((event) => el("li", isSelected(selection, event) && selection.record ? { class: "selected" } : {},
    shown(event.at, when), " ", status(event.text), " ",
    pick(selection, { project: event.project, task: event.task, run: event.run, record: event.record }, event.record))));
}

function run(id, row, events, selection) {
  return block("Run", facts([
    ["Identifier", shown(id)], ["Task", shown(row?.task ?? events[0]?.task)], ["Outcome", status(row?.outcome)],
    ["Head", shown(row?.head)], ["Evidence", status(row?.evidence)], ["Approval", status(row?.approval)],
    ["Blocker", status(row?.blocker)],
  ]), el("h4", {}, "Trace of records"), trace(events, selection));
}

function task(id, found, events, selection) {
  return block("Task", facts([
    ["Identifier", shown(id)], ["Status", status(found?.task.status)],
    ["Requirement", found ? el("a", { class: "mono", href: link({ screen: "chain", project: found.project, requirement: found.requirement.id }) },
      found.requirement.id) : shown(undefined)],
    ["Statement", found?.requirement.statement ?? shown(undefined)], ["Runs", shown(found?.task.runs)],
    ["Latest run", pick(selection, { run: found?.task.latest_run, record: undefined }, found?.task.latest_run)],
  ]), el("h4", {}, "Trace of records"), trace(events, selection));
}

function taskOf(picture, selection) {
  for (const [project, data] of Object.entries(picture.projects)) {
    if (selection.project && selection.project !== project) continue;
    for (const requirement of data.requirements ?? []) {
      const found = requirement.tasks.find((entry) => entry.id === selection.task);
      if (found) return { project, requirement, task: found };
    }
  }
  return undefined;
}

export function render(picture, selection) {
  const tabs = el("div", { class: "tabs", role: "tablist" },
    el("button", { type: "button", role: "tab", "aria-selected": "true" }, "Details"),
    el("button", { type: "button", role: "tab", disabled: "" }, "Ask: comes with the assistant"));
  if (!selection.task && !selection.run && !selection.record) {
    return [tabs, el("p", { class: "dim" }, "Nothing is selected. Select a task, a run, a record or a decision; its details, its "
                                             + "trace of records and what waits on it appear here.")];
  }
  const inScope = (thing) => !selection.project || !thing.project || thing.project === selection.project;
  const events = (picture.overview?.activity?.events ?? []).filter(inScope);
  const blocks = (picture.inbox?.items ?? []).filter((item) => inScope(item) && isSelected(selection, item))
    .map((item) => decision(item, selection));
  const chosen = events.find((event) => event.record === selection.record);
  if (selection.record) blocks.push(chosen ? record(chosen, selection) : block("Record", facts([["Identifier", shown(selection.record)]]),
    el("p", { class: "not-available" }, "not available: the latest records of the overview do not hold it")));
  const runId = selection.run ?? chosen?.run;
  if (runId) {
    const rows = Object.values(picture.projects).flatMap((data) => data.runs ?? []);
    blocks.push(run(runId, rows.find((row) => row.run === runId), events.filter((event) => event.run === runId), selection));
  } else if (selection.task) {
    blocks.push(task(selection.task, taskOf(picture, selection), events.filter((event) => event.task === selection.task), selection));
  }
  return [tabs, ...blocks, el("p", {}, el("a", { href: link(selection, NOTHING) }, "Clear the selection"))];
}
