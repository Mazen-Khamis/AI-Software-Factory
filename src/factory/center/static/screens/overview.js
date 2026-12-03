// Overview: what needs the human first, then every project with its traffic light.

import { command, el, light, next, panel, shown, table } from "/shared.js";

function exceptions(list) {
  if (!list) return el("p", { class: "not-available" }, "not available: the list across projects is not delivered yet; the status of each project is below");
  if (!list.length) return el("p", { class: "dim" }, "Nothing waits for you and nothing is blocked.");
  return table(["Status", "Project", "Why", "Since", "Records", "Command to run in a terminal"], list.map((item) => [
    light(item),
    el("a", { href: `#/projects/${item.project}` }, item.project),
    item.text,
    shown(item.since),
    shown(item.records.join(" ")),
    command(item.command),
  ]));
}

function projectRow(entry) {
  const runs = entry.runs;
  return [
    el("a", { href: `#/projects/${entry.project.id}`, class: "mono" }, entry.project.id),
    light(entry.light),
    entry.light?.text ?? shown(undefined),
    shown(entry.waiting),
    runs ? el("span", { class: "mono" }, `${runs.total} / ${runs.open} / ${runs.merged}`) : shown(undefined),
    entry.last_activity ? shown(entry.last_activity.at) : shown(entry.last_activity),
    shown(entry.estimated_cost_usd),
  ];
}

export function render(data, envelope) {
  if (!data.projects.length) {
    return [panel("Overview",
      el("p", {}, "No project to show. A project appears here when the server is started for one."),
      next(envelope.next))];
  }
  return [
    panel("Needs you first", exceptions(data.exceptions), next(envelope.next)),
    panel(`Projects (${data.totals.projects}), ${data.totals.waiting} waiting`,
      table(["Project", "Status", "Why", "Waiting", "Runs total / open / merged", "Last activity", "Estimated cost (USD), not billed"],
        data.projects.map(projectRow)),
      el("p", {}, el("a", { href: "#/inbox" }, "Open the inbox"))),
  ];
}
