// Mission Control: what needs the human, what is happening, what was completed, what it cost.
// Every status and every number is a field of the overview; a missing one is shown as "not available".

import { answered } from "/data.js";
import { command, commandHeader, el, eventTable, facts, light, next, panel, pick, short, shown, table, when } from "/shared.js";
import { inProject, lastVisit, link } from "/state.js";

const usd = (value) => value.toFixed(2);
const COST = "Estimated cost (USD): estimated, not billed";

function needsYou(list, selection) {
  if (!list) return el("p", { class: "not-available" }, "not available: the list of what waits is not delivered; the status of each project is below");
  if (!list.length) return el("p", { class: "dim" }, "Nothing waits for you and nothing is blocked.");
  return table(["Status", "Project", "Why", "Records", commandHeader], list.map((item) => [
    light(item), pick(selection, { screen: "project", project: item.project }, item.project), item.text,
    item.records.map((record) => [pick(selection, { screen: "activity", project: item.project, record }, record), " "]),
    command(item.command),
  ]));
}

// The latest change that is merged, with what proves it: what an idle factory has to show.
function latestCompleted(entry, selection) {
  const done = entry.latest_completed, project = entry.project.id;
  if (done === undefined) return el("p", { class: "not-available" }, `${project}: the latest completed work is not available`);
  if (done === null) return el("p", { class: "dim" }, `${project}: no change is merged yet. The first merged change appears here with its evidence.`);
  const to = (change, label) => pick(selection, { screen: "workflows", project, task: done.task, ...change }, label);
  return facts([
    ["Latest completed work", [project, " ", to({}, done.task)]], ["Run", to({ run: done.run }, done.run)],
    ["Evidence that passed", done.evidence.map((record) => [to({ run: done.run, record }, record), " "])],
    ["Approval of the change", done.approvals.map((record) => [to({ run: done.run, record }, record), " "])],
    ["Merge commit", shown(done.merge_commit, short)],
    [COST, done.estimated_cost_usd === null ? "not reported by the run" : shown(done.estimated_cost_usd, usd)],
  ]);
}

// What the General Manager proposes (RC-017, proposed): ranked, each with the fact the core found, the reason of its model,
// the evidence and the command the core prepared. Nothing here runs or dismisses anything: dismissing is a command too.
function proposals(envelope, selection) {
  if (!envelope) return null;
  if (!answered(envelope)) {
    return panel("General Manager", el("p", { class: "not-available" }, `not available: ${envelope.error?.text ?? "the proposals were not answered"}`));
  }
  const data = envelope.data, listed = data.proposals.filter(inProject(selection));
  const lastRun = data.last_run ? `Last run ${data.last_run.run} at ${when(data.last_run.created)} UTC: ${data.last_run.outcome}.`
                                : "The General Manager has not run yet.";
  if (!listed.length) return panel("General Manager", el("p", { class: "dim" }, `${lastRun} No open proposal.`), next(envelope.next));
  const evidence = (proposal) => proposal.evidence.map((item) =>
    [item.kind === "folder" ? el("code", {}, item.ref) : pick(selection, { screen: "activity", project: item.project, record: item.ref }, item.ref), " "]);
  return panel("General Manager", el("p", { class: "dim" }, lastRun),
    table(["Rank", "Project", "What waits", "Since (UTC)", "Fact and reason", "Evidence", commandHeader, "To dismiss"], listed.map((proposal) => [
      String(proposal.rank), proposal.project ? pick(selection, { screen: "project", project: proposal.project }, proposal.project) : "portfolio",
      proposal.kind, proposal.since ? when(proposal.since) : "–", el("span", {}, el("strong", {}, proposal.fact), el("br"), proposal.reason),
      evidence(proposal), command(proposal.command), command(`factory gm dismiss ${proposal.id}`),
    ])));
}

function happeningNow(entries, selection) {
  const busy = entries.filter((entry) => entry.runs.open > 0);
  if (!busy.length) return [el("p", {}, "The factory is idle: no run is open. The latest completed work is below, with its evidence.")];
  return busy.map((entry) => el("p", {}, `${entry.project.id}: ${entry.runs.open} of ${entry.runs.total} runs open. `,
    el("a", { href: link({ screen: "workflows", project: entry.project.id, query: selection.query }) }, "Open its workflows")));
}

function metrics(entries, selection) {
  return table(["Project", "Status", "Decisions waiting", "Runs recorded / open", "Changes merged",
                "Verification passed / failed / not executable", COST, "Runs without estimate"],
    entries.map((entry) => {
      const sums = entry.summary, results = sums?.evidence;
      return [
        pick(selection, { screen: "project", project: entry.project.id }, entry.project.id), light(entry.light),
        shown(sums?.decisions_waiting),
        shown(`${entry.runs.total} / ${entry.runs.open}`), shown(entry.runs.merged),
        shown(results && `${results.passed} / ${results.failed} / ${results["not executable"]}`),
        shown(sums?.use.estimated_cost_usd, usd), shown(sums?.use.runs_without_estimate),
      ];
    }));
}

function sinceLastVisit(events, selection) {
  const visit = lastVisit();
  if (!visit.since && !visit.remembered) {
    return [el("p", { class: "not-available" }, "not available: this browser keeps no time of the last visit")];
  }
  if (!visit.since) {
    return [el("p", { class: "dim" }, "This is the first visit from this browser. From the next visit on, the records added in between are listed here.")];
  }
  if (!events) return [eventTable(selection, events)];
  const added = events.filter((event) => event.at > visit.since);
  return [el("p", {}, `${added.length} records were added since ${when(visit.since.slice(0, 19) + "Z")} UTC.`),
          added.length ? eventTable(selection, added) : ""];
}

export function render(picture, selection) {
  const data = picture.overview;
  const entries = data.projects.filter(inProject(selection));
  if (!entries.length) {
    return [panel("Mission Control",
      el("p", {}, "No project to show. A project appears here when the server is started for one."), next(picture.envelope.next))];
  }
  const waiting = data.exceptions?.filter(inProject(selection)), step = picture.envelope.next;
  // The next step of the core is one of the commands of the table, or nothing: it is shown once, not a second time below.
  const said = waiting && (step ? waiting.some((item) => item.command === step.command) : !waiting.length);
  return [
    panel("Needs you", needsYou(waiting, selection), said ? "" : next(step)),
    proposals(picture.proposals, selection) ?? "",
    panel("Happening now", happeningNow(entries, selection)),
    panel("Completed, verification and cost", ...entries.map((entry) => latestCompleted(entry, selection)), metrics(entries, selection)),
    panel("Since your last visit", sinceLastVisit(data.activity?.events.filter(inProject(selection)), selection)),
  ];
}
