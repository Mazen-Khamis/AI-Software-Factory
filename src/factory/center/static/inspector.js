// The inspector: what the address selects, with identifiers in full. It shows fields of the answers and nothing of its own.

import { snapshot } from "/data.js";
import { command, decide, duration, el, facts, pick, short, shown, status, when } from "/shared.js";
import { isSelected, link } from "/state.js";
import { LABELS } from "/viz/workflow.js";

const WAITS = { approve_states: "states to approve", approve_change: "a change to approve", blocker: "a blocker to decide",
                merge: "a change ready to merge", open_run: "an open run" };
const NOTHING = { task: undefined, stage: undefined, run: undefined, record: undefined, agent: undefined };
const usd = (value) => value.toFixed(4);

let askTab;                                               // set by the module of the assistant, which a public snapshot does not load
let tab = "details";                                      // which tab is open; kept for this page, not in the address

export function setAskTab(module) {
  askTab = module;
}

// What the screen Costs asks for besides the picture: the use of the assistant, where there is one.
export function assistantNeeds() {
  return askTab ? [askTab.about] : [];
}

function tabs(redraw) {
  const button = (name, label) => {
    const made = el("button", { type: "button", role: "tab", "aria-selected": String(tab === name) }, label);
    made.addEventListener("click", () => {
      tab = name;
      redraw();
      document.querySelector("#inspector [role='tab'][aria-selected='true']")?.focus();      // the new button of the same tab
    });
    return made;
  };
  return el("div", { class: "tabs", role: "tablist" }, button("details", "Details"), askTab ? button("ask", askTab.label) : []);
}

function block(title, ...children) {
  return el("section", { class: "block" }, el("h3", {}, title), ...children);
}

function list(parts, none) {
  return parts.length ? parts.map((part) => el("div", {}, part)) : el("span", { class: "dim" }, none);
}

// The task of a workflow that the selection names, with its project and its requirement.
function find(picture, named) {
  for (const [project, data] of Object.entries(picture.workflows)) {
    if (named.project && named.project !== project) continue;
    for (const requirement of data.requirements) {
      const task = requirement.tasks.find((entry) => entry.id === named.task || entry.runs.some((run) => run.run === named.run));
      if (task) return { project, requirement, task };
    }
  }
  return undefined;
}

// What waits for the human on the selected thing: the reason, the record it rests on, the command and the key it needs.
function decision(item, key, selection, picture) {
  return block(`Waits for you: ${WAITS[item.kind] ?? item.kind}`, facts([
    ["Reason", item.reason],
    ["Rests on", pick(selection, { project: item.project, task: item.task, run: item.run ?? undefined, record: item.record }, item.record)],
    ["Decision by", shown(item.decision_by)], ["Key it needs", shown(key)],
    ...(snapshot ? [] : [["Command", decide(item, picture)]]),
  ]));
}

// A stage of the workflow: its state and reason, its records, its evidence, what failed at it, and the next command.
function stage(found, entry, selection) {
  const to = (record) => pick(selection, { project: found.project, record }, record);
  const events = found.task.runs.flatMap((run) => run.trace).filter((event) => entry.records.includes(event.record));
  const failures = found.task.blockers.filter((blocker) => blocker.stage === entry.id);
  return block(`Stage: ${LABELS[entry.id] ?? entry.id}`, facts([
    ["State", status(entry.state)], ["Why", entry.text],
    ["Records", list(entry.records.map(to), "none: the stage is derived from the default branch or not reached")],
    ["Evidence", list(events.filter((event) => event.kind === "evidence").map((event) => [status(event.text), " ", to(event.record)]),
      "no evidence record at this stage")],
    ["Failures", list(failures.map((blocker) => [status(blocker.decision ?? "open", `${blocker.code} (${blocker.decision ?? "open"})`), " ",
                                                 blocker.text, " ", to(blocker.record)]), "none")],
    ...(snapshot ? [] : [["Next command", command(entry.command)], ["Key it needs", shown(entry.key)]]),
  ]));
}

function record(event, selection) {
  const to = (change, label) => pick(selection, { project: event.project, task: event.task, ...change }, label);
  return block("Record", facts([
    ["Identifier", shown(event.record)], ["What", status(event.text)], ["Kind", shown(event.kind)], ["When (UTC)", shown(event.at, when)],
    ["Project", shown(event.project)], ["Task", to({ run: undefined, record: undefined, stage: undefined }, event.task)],
    ["Run", to({ run: event.run ?? undefined, record: undefined, stage: undefined }, event.run)],
    ["Stage", to({ stage: event.stage ?? undefined, run: undefined, record: undefined }, event.stage && (LABELS[event.stage] ?? event.stage))],
  ]));
}

// The trace of a run: its records in the order they were written, each a link that selects it and lights its stage.
function trace(events, project, selection) {
  if (!events.length) return el("p", { class: "dim" }, "No record names it.");
  return el("ol", { class: "trace" }, events.map((event) => el("li", isSelected(selection, event) ? { class: "selected" } : {},
    shown(event.at, when), " ", status(event.text), " ",
    pick(selection, { project, task: event.task, run: event.run ?? undefined, record: event.record, stage: undefined }, event.record))));
}

function run(entry, project, selection) {
  const time = (value) => (value ? shown(value, when) : shown(value));
  return block("Run", facts([
    ["Identifier", shown(entry.run)], ["Outcome", status(entry.outcome)], ["Phase", status(entry.phase, entry.phase.replaceAll("_", " "))],
    ["Agent", entry.agent ? shown(`${entry.agent.name} ${entry.agent.version}`) : shown(entry.agent)], ["Adapter", shown(entry.adapter)],
    ["Model requested", shown(entry.model_requested)], ["Model as recorded", shown(entry.model_reported)],
    ["Started (UTC)", time(entry.started)], ["Ended (UTC)", time(entry.ended)], ["Duration", shown(entry.duration_seconds, duration)],
    ["Reason of its end", entry.reason ? `${entry.reason.code}: ${entry.reason.text}` : shown(entry.reason)],
    ["Limits", shown(`${entry.limits.time_minutes} min, ${entry.limits.turns} turns`)],
    ["Tokens", entry.tokens ? shown(Object.entries(entry.tokens).map(([kind, count]) => `${kind} ${count}`).join(", ")) : "not reported"],
    ["Estimated cost (USD), not billed", entry.estimated_cost_usd === null ? "not reported" : shown(entry.estimated_cost_usd, usd)],
    ["Head", shown(entry.implementation_commit, short)], ["Merge commit", shown(entry.merge_commit, short)],
    ["Work order", pick(selection, { project, record: entry.work_order }, entry.work_order)],
  ]), el("h4", {}, "Trace of records"), trace(entry.trace, project, selection));
}

function task(found, selection) {
  const { project, requirement, task: entry } = found;
  return block("Task", facts([
    ["Identifier", shown(entry.id)], ["Status", status(entry.status)],
    ["Requirement", el("a", { class: "mono", href: link({ screen: "chain", project, requirement: requirement.id }) }, requirement.id)],
    ["Statement", requirement.statement],
    ["Runs", list(entry.runs.map((one) => [pick(selection, { project, task: entry.id, run: one.run, record: undefined, stage: undefined }, one.run),
                                           " ", status(one.outcome)]), "no run yet")],
  ]), el("h4", {}, "Stages"), el("ol", { class: "trace" }, entry.stages.map((one) => el("li", {},
    el("a", { href: link(selection, { project, task: entry.id, stage: one.id, run: undefined, record: undefined }) }, LABELS[one.id] ?? one.id),
    " ", status(one.state)))));
}

// An agent the records name, with the runs or the evidence records that name it.
function agent(found, project, data, selection) {
  const taskOf = (run) => data.requirements.flatMap((requirement) => requirement.tasks).find((entry) => entry.runs.some((one) => one.run === run));
  return block("Agent", facts([
    ["Identifier", shown(found.id)], ["Role", found.role], ["Version", shown(found.version)],
    ["Models as recorded", shown(found.models.join(", ") || null)],
    ["Outcomes", list(Object.entries(found.outcomes).map(([word, count]) => status(word, `${count} ${word}`)), "none")],
    ["Time worked", shown(found.duration_seconds, duration)],
    ["Runs", list(found.runs.map((run) => pick(selection, { screen: "workflows", project, task: taskOf(run)?.id, run, agent: undefined }, run)),
      "none")],
    ["Evidence records", list(found.evidence.map((id) => pick(selection, { screen: "evidence", project, record: id, agent: undefined }, id)), "none")],
  ]));
}

function agentBlocks(picture, selection) {
  return Object.entries(picture.workflows).filter(([project]) => !selection.project || project === selection.project)
    .flatMap(([project, data]) => data.agents.filter((found) => found.id === selection.agent).map((found) => agent(found, project, data, selection)));
}

// `redraw` draws the inspector again, after a click on a tab.
export function render(picture, selection, redraw) {
  const head = tabs(redraw);
  if (tab === "ask" && askTab) return [head, askTab.render()];
  const clear = el("p", {}, el("a", { href: link(selection, NOTHING) }, "Clear the selection"));
  if (selection.agent) return [head, ...agentBlocks(picture, selection), clear];
  if (!selection.task && !selection.run && !selection.record) {
    return [head, el("p", { class: "dim" }, "Nothing is selected. Select a task, a stage, a run, a record, a decision or an agent; its "
                                             + "details, its trace of records and what waits on it appear here.")];
  }
  const inScope = (thing) => !selection.project || !thing.project || thing.project === selection.project;
  const chosen = (picture.overview?.activity?.events ?? []).filter(inScope).find((event) => event.record === selection.record);
  const named = { project: selection.project, task: selection.task ?? chosen?.task, run: selection.run ?? chosen?.run };
  const found = find(picture, named);
  const stageEntry = found?.task.stages.find((entry) => entry.id === selection.stage);
  // A stage shows its own command; otherwise what waits on the selected thing comes first.
  const blocks = stageEntry ? [stage(found, stageEntry, selection)]
    : (picture.inbox?.items ?? []).filter((item) => inScope(item) && isSelected(selection, item)).map((item) =>
      decision(item, found?.task.stages.find((entry) => entry.command && entry.command === item.command)?.key, selection, picture));
  if (selection.record) blocks.push(chosen ? record(chosen, selection) : block("Record", facts([["Identifier", shown(selection.record)]]),
    el("p", { class: "not-available" }, "not available: the latest records of the overview do not hold it")));
  const runEntry = found?.task.runs.find((entry) => entry.run === named.run);
  if (runEntry) blocks.push(run(runEntry, found.project, selection));
  else if (named.run) blocks.push(block("Run", facts([["Identifier", shown(named.run)]]),
    el("p", { class: "not-available" }, "not available: the workflow of the project does not hold this run")));
  if (found && !runEntry && !stageEntry) blocks.push(task(found, selection));
  return [head, ...blocks, clear];
}
