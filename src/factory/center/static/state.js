// Application state: what the address selects, and the few things this browser remembers.
// No data of the core lives here; a selection only names identifiers.

export const TITLES = { mission: "Mission Control", projects: "Projects", workflows: "Workflows", plans: "Plans", decisions: "Decisions",
                        evidence: "Evidence", activity: "Activity", agents: "Agents", costs: "Costs" };
export const SCREENS = Object.keys(TITLES);                 // the entries of the navigation, in their order
const KEYS = { tasks: "task", stages: "stage", runs: "run", records: "record", agents: "agent", chains: "requirement" };

// "#/projects/x/tasks/TASK-0001/runs/RUN-…" -> { screen, project, task, run, … }. Every selection has one address.
export function parse(hash) {
  const [path, query] = hash.replace(/^#\/?/, "").split("?");
  const parts = path.split("/").filter(Boolean).map(decodeURIComponent);
  const selection = { screen: "mission", query: query ?? "" };
  let at = 0;
  if (parts[0] === "projects") {
    selection.screen = parts[1] ? "project" : "projects";
    if (parts[1]) selection.project = parts[1];
    at = 2;
  }
  if (parts[at] === "inbox") parts[at] = "decisions";                   // the name of the screen in command center v0
  if (parts[at] === "graph") selection.tab = parts[at++];
  else if (SCREENS.includes(parts[at])) selection.screen = parts[at++];
  for (; at < parts.length; at += 2) {
    if (!KEYS[parts[at]] || !parts[at + 1]) return { screen: "unknown", query: "" };
    selection[KEYS[parts[at]]] = parts[at + 1];
  }
  if (selection.screen === "project" && selection.requirement) selection.screen = "chain";
  else if (selection.screen === "project" && (selection.task || selection.run)) selection.screen = "workflows";
  return selection;
}

// The address of a selection, with `change` applied to it.
export function link(selection, change = {}) {
  const to = { ...selection, ...change };
  let path = to.project ? `projects/${to.project}/` : "";
  if (to.screen === "chain") return `#/${path}chains/${to.requirement}`;
  if (to.screen === "project") path += to.tab ? `${to.tab}/` : "";
  else if (to.screen !== "mission") path += `${to.screen}/`;
  for (const [word, key] of Object.entries(KEYS)) {
    if (key !== "requirement" && to[key]) path += `${word}/${encodeURIComponent(to[key])}/`;
  }
  return `#/${path.replace(/\/$/, "")}${to.query ? `?${to.query}` : ""}`;
}

// The address of a screen with nothing selected on it, for the project that is selected now.
export function screenLink(selection, screen) {
  return link({ screen, project: screen === "projects" ? undefined : selection.project, query: selection.query });
}

// Whether a thing with these identifiers (an event, a run, a waiting item) is what the selection names.
export function isSelected(selection, thing) {
  if (selection.record) return thing.record === selection.record;
  if (selection.stage) return thing.task === selection.task && thing.stage === selection.stage;
  if (selection.run) return thing.run === selection.run;
  return Boolean(selection.task) && thing.task === selection.task && (!selection.project || !thing.project || thing.project === selection.project);
}

// Whether a thing belongs to the project the selection names; without a selected project everything does.
export function inProject(selection) {
  return (thing) => !selection.project || (thing.project?.id ?? thing.project) === selection.project;
}

// The browser's storage may be switched off; then nothing is remembered and the page says so.
function stored(store, key) {
  try {
    return globalThis[store].getItem(key);
  } catch {
    return null;
  }
}

function keep(store, key, value) {
  try {
    globalThis[store].setItem(key, value);
    return true;
  } catch {
    return false;
  }
}

// A choice of how the page looks. It holds for this page also when the browser keeps nothing.
const chosen = {};

export function preference(name, value) {
  if (value !== undefined) {
    chosen[name] = value;
    keep("localStorage", `factory.center.${name}`, value);
  }
  return chosen[name] ?? stored("localStorage", `factory.center.${name}`);
}

// The time this browser opened the center before this visit. A reload within the same tab keeps it, so that
// "since your last visit" does not empty itself; `remembered` is false if the browser keeps nothing.
let visit;

export function lastVisit(now = new Date().toISOString()) {
  if (visit) return visit;
  const since = stored("sessionStorage", "factory.center.since") ?? stored("localStorage", "factory.center.lastVisit");
  keep("sessionStorage", "factory.center.since", since ?? "");
  visit = { since: since || null, remembered: keep("localStorage", "factory.center.lastVisit", now) };
  return visit;
}
