// The bottom panel: the timeline of the records, the history of the verification, durations and counts, cost and use.
// Every number is a field of the overview; a chart is drawn only when there is something to draw.

import { duration, el, eventTable, facts, shown, useTable } from "/shared.js";
import { inProject, preference } from "/state.js";
import { distinctTimes, timeline } from "/viz/timeline.js";

const TABS = { timeline: "Timeline", verification: "Verification history", counts: "Durations and counts", cost: "Cost and use" };

function chart(view, selection) {
  const events = view.overview.activity?.events.filter(inProject(selection));
  if (!events) return [eventTable(selection, events)];
  if (distinctTimes(events) < 2) {
    return [el("p", { class: "dim" }, `No chart: a timeline needs records at two different times, and there ${events.length === 1 ? "is 1 record" : `are ${events.length} records`}.`)];
  }
  const runs = Object.entries(view.workflows).filter(([project]) => inProject(selection)({ project }))
    .flatMap(([, data]) => data.requirements.flatMap((requirement) => requirement.tasks.flatMap((task) => task.runs)));
  return [timeline(events, runs, selection),
          el("p", { class: "dim" }, "Each mark is a record at its time, in the lane of its stage; a square is a failure or a blocker, a bar is a run from its start to its end.")];
}

function counts(entry) {
  const sums = entry.summary;
  if (!sums) return [el("h3", {}, entry.project.id), el("p", { class: "not-available" }, "not available: the sums of this project are not delivered")];
  const lasted = sums.run_seconds, results = sums.evidence;
  return [el("h3", {}, entry.project.id), facts([
    ["Records by kind", shown(sums.records && Object.entries(sums.records).map(([kind, count]) => `${kind} ${count}`).join(", "))],
    ["Runs recorded / open / merged", shown(`${entry.runs.total} / ${entry.runs.open} / ${entry.runs.merged}`)],
    ["Verification passed / failed / not executable", shown(`${results.passed} / ${results.failed} / ${results["not executable"]}`)],
    ["Runs with a recorded start and end", shown(lasted?.runs)],
    ["Time of these runs: total", shown(lasted?.total, duration)],
    ["shortest / longest", lasted?.runs ? shown(`${duration(lasted.shortest)} / ${duration(lasted.longest)}`) : "no run has a recorded duration yet"],
  ])];
}

// `redraw` draws the panel again after another tab was chosen.
export function render(view, selection, redraw) {
  const current = TABS[preference("bottomTab")] ? preference("bottomTab") : "timeline";
  const tabs = el("div", { class: "tabs", role: "tablist", "aria-label": "Parts of the bottom panel" }, Object.entries(TABS).map(([name, label]) => {
    const tab = el("button", { type: "button", role: "tab", "aria-selected": String(name === current) }, label);
    tab.addEventListener("click", () => {
      preference("bottomTab", name);
      redraw();
    });
    return tab;
  }));
  const entries = view.overview.projects.filter(inProject(selection));
  const nothing = el("p", { class: "dim" }, "No project to show.");
  const evidence = view.overview.activity?.events.filter(inProject(selection)).filter((event) => event.kind === "evidence");
  const content = {
    timeline: () => chart(view, selection),
    verification: () => [eventTable(selection, evidence, "No verification yet. Each evidence record appears here with its result.")],
    counts: () => (entries.length ? entries.flatMap(counts) : [nothing]),
    cost: () => (entries.length ? entries.flatMap((entry) => [el("h3", {}, entry.project.id), ...useTable(entry.summary?.use)]) : [nothing]),
  };
  return [tabs, ...content[current]()];
}
