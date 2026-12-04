// The shell: which screen the address names, its resource, and the states every screen has
// (loading, error, and the line that says what the picture was derived from).

import { el, fetchResource, next, panel, snapshot } from "/shared.js";
import * as overview from "/screens/overview.js";
import * as project from "/screens/project.js";
import * as inbox from "/screens/inbox.js";
import * as chain from "/screens/chain.js";

const ROUTES = [
  [/^\/$/, "overview", overview, () => "/v0/overview"],
  [/^\/inbox$/, "inbox", inbox, () => "/v0/inbox"],
  [/^\/projects\/([\w.-]+)$/, "project", project, (id) => `/v0/projects/${id}`],
  [/^\/projects\/([\w.-]+)\/chains\/(REQ-\d{4})$/, "chain", chain, (id, requirement) => `/v0/projects/${id}/chains/${requirement}`],
];
const MOCK_CASES = ["normal", "warning", "empty", "partial", "error"];

const screen = document.getElementById("screen");
const derivedLine = document.getElementById("derived");
const help = document.getElementById("help");

const options = new URLSearchParams(location.search);       // ?theme=dark|light forces a theme, ?live=off opens no event stream
if (["dark", "light"].includes(options.get("theme"))) document.documentElement.dataset.theme = options.get("theme");

function showDerived(derived, hashPath) {
  const parts = [derived.source === "export" ? "public snapshot" : derived.source ?? "source not available", derived.at ? `derived ${derived.at}` : "time not available"];
  const warnings = [];
  if (derived.stale) warnings.push("stale");
  if (derived.partial?.length) warnings.push(`partial: ${derived.partial.join(", ")} did not answer`);
  derivedLine.replaceChildren(parts.join(" · "), warnings.length ? " · " : "", el("strong", {}, warnings.join(" · ")));
  if (derived.source !== "mock") return null;
  // A convenience of the mock only: the other fixtures of this screen.
  return el("nav", { class: "cases", "aria-label": "Mock cases" }, "mock case:",
    MOCK_CASES.map((name) => el("a", { href: `#${hashPath}?case=${name}` }, name)));
}

function errorPanel(envelope) {
  const error = envelope.error ?? { code: "no_error_given", text: "the server gave no reason" };
  return el("section", { class: "panel error", role: "alert" },
    el("h2", {}, `Could not show this screen (${envelope.outcome})`),
    el("p", {}, error.text, " ", el("code", {}, error.code)),
    next(envelope.next));
}

// `quiet`: the screen was shown before and is only brought up to date, without the loading line and without moving the focus.
async function show(quiet = false) {
  const [hashPath, query] = (location.hash.slice(1) || "/").split("?");
  const route = ROUTES.find(([pattern]) => pattern.test(hashPath));
  if (!route) {
    screen.replaceChildren(panel("No such screen", el("p", {}, el("a", { href: "#/" }, "Open the overview"))));
    return;
  }
  const [pattern, name, module, resourcePath] = route;
  const parameters = hashPath.match(pattern).slice(1);
  for (const link of document.querySelectorAll("nav a[data-screen]")) {
    if (link.dataset.screen === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (!quiet) screen.replaceChildren(el("p", { class: "loading dim", role: "status" }, `Loading ${name}…`));
  const envelope = await fetchResource(resourcePath(...parameters) + (query ? `?${query}` : ""));
  const cases = showDerived(envelope.derived ?? {}, hashPath);
  const answered = envelope.outcome === "done" || envelope.outcome === "nothing_to_do";
  const content = answered ? module.render(envelope.data, envelope, ...parameters) : [errorPanel(envelope)];
  screen.replaceChildren(...content, ...(cases ? [cases] : []));
  if (!quiet) screen.focus({ preventScroll: true });
}

document.addEventListener("keydown", (event) => {
  if (event.target instanceof HTMLInputElement || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "1") location.hash = "#/";
  if (event.key === "2") location.hash = "#/inbox";
  if (event.key === "?") help.showModal();
});
// Live updates: an event carries no state, it only says "fetch again". The browser reconnects by itself;
// after a lost connection the picture may be old, so it is fetched again when the stream is back.
function listen() {
  const stream = new EventSource("/v0/events");
  let lost = false;
  stream.onmessage = () => show(true);
  stream.onerror = () => { lost = true; };
  stream.onopen = () => {
    if (lost) show(true);
    lost = false;
  };
}

window.addEventListener("hashchange", () => show());
show();
if (!snapshot && options.get("live") !== "off") listen();
