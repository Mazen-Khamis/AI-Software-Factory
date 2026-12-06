// Components: the few elements that show a value. Nothing here fetches and nothing here decides:
// a value is shown as the resource gives it, or as "not available".

import { snapshot } from "/data.js";
import { isSelected, link } from "/state.js";

export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children.flat(Infinity));
  return node;
}

export function panel(title, ...children) {
  return el("section", { class: "panel" }, el("h2", {}, title), ...children);
}

// A value of a resource. A field the resource lacks is "not available"; a field that says "none" (null) is a dash.
export function shown(value, format = String) {
  if (value === undefined) return el("span", { class: "not-available" }, "not available");
  if (value === null) return el("span", { class: "dim" }, "–");
  return el("span", { class: "mono" }, format(value));
}

export function short(text) {
  if (text.startsWith("sha256:")) return text.slice(0, 19) + "…";
  return /^[0-9a-f]{40}$/.test(text) ? text.slice(0, 7) : text;
}

// "RUN-20261202T140733Z-a81c27" -> "RUN…a81c27": what fits a table; the inspector shows the full value.
export function brief(identifier) {
  const parts = String(identifier).split("-");
  return parts.length === 3 && parts[1].length === 16 ? `${parts[0]}…${parts[2]}` : short(String(identifier));
}

export function when(time) {
  return time.replace("T", " ").replace(/:\d\dZ$/, "");
}

// The colour of a word the core uses for an outcome, as the terminal colours it. The word is always shown.
const TONES = {
  ok: ["green", "passed", "verified", "merged", "approved", "completed", "success", "current", "implemented", "retry"],
  attention: ["yellow", "open", "pending", "stale", "not approved", "agent", "verification", "ready_for_review",
              "needs_decision", "ready_to_merge", "ended", "closed", "active", "waiting"],
  blocked: ["red", "failed", "failure", "rejected", "interrupted", "abandon", "blocked", "not executable"],
};

export function tone(word) {
  const last = String(word).replace(/\)$/, "").split(/[ (]/).pop();      // "EV-… passed", "BLK-… turn_limit (open)"
  const names = Object.keys(TONES);
  return names.find((name) => TONES[name].includes(word)) ?? names.find((name) => TONES[name].includes(last)) ?? "unknown";
}

export function status(word, label = word) {
  if (word === undefined) return el("span", { class: "status unknown" }, "not available");
  if (word === "-") return shown(null);                                 // the table of runs writes "none" as a dash
  return el("span", { class: `status ${tone(word)}` }, label);
}

const LIGHT_WORDS = { green: "ok", yellow: "attention", red: "blocked", grey: "unknown" };

// The traffic light of a project: shape, word and the reason the core gives. Without a light: "not available".
export function light(value) {
  if (!value) return status(undefined);
  const node = status(value.colour, LIGHT_WORDS[value.colour] ?? value.colour);
  node.title = `${value.rule}: ${value.text}`;
  return node;
}

// A command is text to copy, never a control that runs it. A public snapshot holds no command at all.
export const commandHeader = snapshot ? null : "Command to run in a terminal";

export function command(text) {
  if (!text) return el("span", { class: "dim" }, "–");
  const copy = el("button", { type: "button", "aria-label": `Copy the command ${text}` }, "Copy");
  copy.addEventListener("click", () => navigator.clipboard.writeText(text));
  return el("span", { class: "command" }, el("code", {}, text), copy);
}

// How an item that waits is resolved: the command as text. approve.js, which a public snapshot never loads, sets a control
// that adds Approve and Reject beside it while a session is open (FR-174, proposed); the command stays (IR-021).
let decisionControl = null;

export function setDecisionControl(make) {
  decisionControl = make;
}

export function decide(item, picture) {
  return decisionControl ? decisionControl(item, picture) : command(item.command);
}

export function next(step) {
  if (snapshot) return "";
  if (!step) return el("p", { class: "dim" }, "Next: nothing waits for you.");
  return el("p", {}, "Next: ", step.command ? command(step.command) : step.action);
}

// A table. A column whose header is null is left out; `chosen` says which row the selection names.
export function table(headers, rows, chosen = () => false) {
  const keep = (cells) => cells.filter((_, index) => headers[index] !== null);
  return el("table", {},
    el("thead", {}, el("tr", {}, keep(headers).map((header) => el("th", { scope: "col" }, header)))),
    el("tbody", {}, rows.map((cells, index) =>
      el("tr", chosen(index) ? { class: "selected", "aria-selected": "true" } : {}, keep(cells).map((cell) => el("td", {}, cell))))));
}

export function facts(pairs) {
  return el("dl", { class: "facts" }, pairs.map(([name, value]) => [el("dt", {}, name), el("dd", {}, value)]));
}

export function duration(seconds) {
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

// The use of a project as `factory use` gives it: one row per access and model, then the sum. An estimate, never a bill.
export function useTable(use) {
  if (!use) return [el("p", { class: "not-available" }, "not available: the use of this project is not delivered")];
  if (!use.rows.length) return [el("p", { class: "dim" }, "No run record yet, so no use to show.")];
  const usd = (value) => value.toFixed(4);
  const tokens = (row, kind) => shown(`${row.lower_bound.includes(kind) ? "≥ " : ""}${row.tokens[kind]}`);
  return [
    table(["Access", "Model", "Runs", "Use unknown", "Input", "Output", "Cache written", "Cache read", "Estimated cost (USD)", "Without estimate"],
      use.rows.map((row) => [shown(row.access), shown(row.model), shown(row.runs), shown(row.unknown_runs), tokens(row, "input"),
                             tokens(row, "output"), tokens(row, "cache_creation"), tokens(row, "cache_read"),
                             shown(row.estimated_cost_usd, usd), shown(row.cost_unknown_runs)])),
    el("p", {}, `Sum over ${use.runs} runs: `, shown(use.estimated_cost_usd, usd), ` USD, estimated, not billed; ${use.runs_without_estimate} runs gave no estimate.`),
  ];
}

// A link that selects something: an identifier, shortened, with its full value as the title.
export function pick(selection, change, label) {
  if (label === null || label === undefined) return shown(label);
  return el("a", { href: link(selection, change), class: "mono", title: label }, brief(label));
}

// A table of events, newest first, with the row the selection names marked.
export function eventTable(selection, events, empty) {
  if (!events) return el("p", { class: "not-available" }, "not available: the records are not delivered as events here");
  if (!events.length) return el("p", { class: "dim" }, empty);
  const rows = [...events].reverse();
  return table(["When (UTC)", "Project", "What", "Record", "Task", "Run"], rows.map((event) => [
    shown(event.at, when), shown(event.project), status(event.text),
    pick(selection, { project: event.project, task: event.task, run: event.run, record: event.record }, event.record),
    pick(selection, { project: event.project, task: event.task, run: undefined, record: undefined }, event.task),
    pick(selection, { project: event.project, task: event.task, run: event.run, record: undefined }, event.run),
  ]), (index) => isSelected(selection, rows[index]));
}
