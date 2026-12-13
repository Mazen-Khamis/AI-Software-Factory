// The shell: navigation, top bar, the screen the address names, the inspector and the bottom panel.
// It joins the modules and holds no rule of its own: data access is in data.js, the selection in state.js.

import { answered, get, listen, picture, snapshot } from "/data.js";
import { inProject, link, parse, preference, screenLink, SCREENS, TITLES } from "/state.js";
import { el, light, next, panel } from "/shared.js";
import * as bottom from "/bottom.js";
import * as inspector from "/inspector.js";
import * as palette from "/palette.js";
import * as mission from "/screens/mission.js";
import * as projects from "/screens/projects.js";
import * as project from "/screens/project.js";
import * as chain from "/screens/chain.js";
import * as decisions from "/screens/decisions.js";
import * as lists from "/screens/lists.js";
import * as workflows from "/screens/workflows.js";
import * as plans from "/screens/plans.js";

const MODULES = { mission, projects, project, chain, decisions, workflows, plans, evidence: { render: lists.evidence },
                  activity: { render: lists.activity }, agents: { render: lists.agents },
                  costs: { render: lists.costs, needs: inspector.assistantNeeds } };
const MOCK_CASES = ["normal", "warning", "empty", "partial", "error"];
const GLYPHS = { mission: "MC", projects: "PR", workflows: "WF", plans: "PL", decisions: "DE", evidence: "EV", activity: "AC", agents: "AG", costs: "CO" };

const byId = (id) => document.getElementById(id);
const screen = byId("screen");
let shown = { overview: { projects: [] }, projects: {}, workflows: {} };       // the answers the shell holds, for the palette
let turns = 0;                                                  // only the newest call of show() may draw

const options = new URLSearchParams(location.search);       // ?theme=dark|light forces a theme, ?live=off opens no event stream
if (["dark", "light"].includes(options.get("theme"))) document.documentElement.dataset.theme = options.get("theme");
for (const part of ["nav", "bottom"]) document.body.dataset[part] = preference(part) ?? "open";

function toggle(part) {
  document.body.dataset[part] = preference(part, document.body.dataset[part] === "open" ? "closed" : "open");
}

function showDerived(derived, selection) {
  const parts = [derived.source === "export" ? "public snapshot" : derived.source ?? "source not available",
                 derived.at ? `derived ${derived.at}` : "time not available"];
  const warnings = [];
  if (derived.stale) warnings.push("stale");
  if (derived.partial?.length) warnings.push(`partial: ${derived.partial.join(", ")} did not answer`);
  byId("derived").replaceChildren(parts.join(" · "), warnings.length ? " · " : "", el("strong", {}, warnings.join(" · ")));
  if (derived.source !== "mock") return [];
  // A convenience of the mock only: the other fixtures of what this screen shows.
  return [el("nav", { class: "cases", "aria-label": "Mock cases" }, "mock case:",
    MOCK_CASES.map((name) => el("a", { href: link(selection, { query: `case=${name}` }) }, name)))];
}

function errorPanel(envelope) {
  const error = envelope.error ?? { code: "no_error_given", text: "the server gave no reason" };
  return el("section", { class: "panel error", role: "alert" },
    el("h2", {}, `Could not show this (${envelope.outcome})`), el("p", {}, error.text, " ", el("code", {}, error.code)), next(envelope.next));
}

// Navigation, project switcher and the light of each project in scope: drawn again whenever the picture or the address moves.
function drawShell(view, selection) {
  const waiting = view.inbox?.items.filter(inProject(selection)).length;
  byId("nav").replaceChildren(...SCREENS.map((name) => {
    const current = name === selection.screen || (name === "projects" && ["project", "chain"].includes(selection.screen));
    return el("a", { href: screenLink(selection, name), title: TITLES[name], ...(current ? { "aria-current": "page" } : {}) },
      el("span", { class: "glyph mono", "aria-hidden": "true" }, GLYPHS[name]), el("span", { class: "label" }, TITLES[name]),
      name === "decisions" && waiting ? el("span", { class: "count mono" }, String(waiting)) : "");
  }));
  const entries = view.overview.projects;
  byId("project").replaceChildren(el("option", { value: "" }, `All projects (${entries.length})`),
    ...entries.map((entry) => el("option", { value: entry.project.id }, entry.project.id)));
  byId("project").value = entries.some((entry) => entry.project.id === selection.project) ? selection.project : "";
  byId("lights").replaceChildren(...entries.filter(inProject(selection)).map((entry) =>
    el("a", { href: link({ screen: "project", project: entry.project.id, query: selection.query }), title: entry.light?.text ?? "" },
      entry.project.id, " ", light(entry.light))));
}

// The inspector is drawn again on a click on one of its tabs. What has the focus keeps it: a question that is being typed.
function drawInspector(view, selection) {
  const focused = document.activeElement;
  byId("inspector").replaceChildren(...inspector.render(view, selection, () => drawInspector(view, selection)));
  if (focused?.isConnected && focused !== document.activeElement) focused.focus();
}

function drawBottom(view, selection) {
  byId("bottom-content").replaceChildren(...bottom.render(view, selection, () => drawBottom(view, selection)));
}

// `quiet`: the screen was shown before and is only brought up to date, without the loading line and without moving the focus.
async function show(quiet = false) {
  const turn = ++turns, selection = parse(location.hash), tail = selection.query ? `?${selection.query}` : "";
  if (!quiet) screen.replaceChildren(el("p", { class: "loading dim", role: "status" }, "Loading…"));
  const raw = await picture(selection.query);
  const module = MODULES[selection.screen];
  const ids = answered(raw.overview) ? raw.overview.data.projects.map((entry) => entry.project.id) : [];       // what a screen may need per project
  const answers = module && answered(raw.overview) ? await Promise.all((module.needs?.(selection, ids) ?? []).map((path) => get(path + tail))) : [];
  if (turn !== turns) return;
  const cases = showDerived(raw.overview.derived ?? {}, selection);
  const read = (envelope) => (answered(envelope) ? envelope.data : undefined);
  const each = (envelopes) => Object.fromEntries(Object.entries(envelopes).filter(([, envelope]) => answered(envelope))
    .map(([id, envelope]) => [id, envelope.data]));
  const view = { envelope: raw.overview, overview: read(raw.overview) ?? { projects: [] }, inbox: read(raw.inbox),
                 projects: each(raw.projects), workflows: each(raw.workflows) };
  shown = view;
  drawShell(view, selection);
  drawBottom(view, selection);
  drawInspector(view, selection);
  const failed = [raw.overview, ...answers].find((envelope) => !answered(envelope));
  let content = [panel("No such screen", el("p", {}, el("a", { href: "#/" }, "Open Mission Control")))];
  if (failed) content = [errorPanel(failed)];
  else if (module) content = module.render(view, selection, answers);
  screen.replaceChildren(...content, ...cases);
  if (!quiet) screen.focus({ preventScroll: true });
}

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    palette.open(byId("palette"), palette.entries(shown, parse(location.hash)));
    return;
  }
  if (event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement || event.ctrlKey || event.metaKey || event.altKey) return;
  if (SCREENS[Number(event.key) - 1]) location.hash = screenLink(parse(location.hash), SCREENS[Number(event.key) - 1]);
  if (event.key === "[") toggle("nav");
  if (event.key === "b") toggle("bottom");
  if (event.key === "?") byId("help").showModal();
});
byId("nav-toggle").addEventListener("click", () => toggle("nav"));
byId("bottom-toggle").addEventListener("click", () => toggle("bottom"));
byId("palette-open").addEventListener("click", () => palette.open(byId("palette"), palette.entries(shown, parse(location.hash))));
byId("project").addEventListener("change", (event) => {
  const selection = parse(location.hash);
  const screenName = ["project", "chain"].includes(selection.screen) ? (event.target.value ? "project" : "projects") : selection.screen;
  location.hash = link({ screen: screenName, project: event.target.value || undefined, query: selection.query });
});

window.addEventListener("hashchange", () => show());
show();
if (!snapshot && options.get("live") !== "off") listen(() => show(true));
