// What every screen shares: fetching a resource, and the few elements that show a value.
// Nothing here decides anything: a value is shown as the resource gives it, or as "not available".

// In a public snapshot (`factory export --public`) the answers are part of the page: nothing is fetched, nothing is live.
export const snapshot = globalThis.FACTORY_EXPORT;

export async function fetchResource(path) {
  if (snapshot) {
    return snapshot[path.split("?")[0]] ?? { outcome: "usage", data: {}, next: null, derived: { source: "export" },
                                              error: { code: "not_in_the_snapshot", text: `this snapshot holds no answer for ${path}` } };
  }
  try {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    return await response.json();
  } catch (problem) {
    return { outcome: "environment", data: {}, next: { command: "factory serve" }, derived: {},
             error: { code: "server_unreachable", text: `the local server did not answer: ${problem.message}` } };
  }
}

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

// The colour of a word the core uses for an outcome, as the terminal colours it. The word is always shown.
const TONES = {
  ok: ["green", "passed", "verified", "merged", "approved", "completed", "success", "current", "implemented", "retry"],
  attention: ["yellow", "open", "pending", "stale", "not approved", "agent", "verification", "ready_for_review",
              "needs_decision", "ready_to_merge", "ended", "closed"],
  blocked: ["red", "failed", "failure", "rejected", "interrupted", "abandon"],
};

export function status(word, label = word) {
  if (word === undefined) return el("span", { class: "status unknown" }, "not available");
  if (word === "-") return shown(null);                                 // the table of runs writes "none" as a dash
  const last = String(word).replace(/\)$/, "").split(/[ (]/).pop();      // "EV-… passed", "BLK-… turn_limit (open)"
  const tone = Object.keys(TONES).find((name) => TONES[name].includes(word) || TONES[name].includes(last)) ?? "unknown";
  return el("span", { class: `status ${tone}` }, label);
}

const LIGHT_WORDS = { green: "ok", yellow: "attention", red: "blocked", grey: "unknown" };

// The traffic light of a project: shape, word and the reason the core gives. Without a light: "not available".
export function light(value) {
  if (!value) return status(undefined);
  const node = status(value.colour, LIGHT_WORDS[value.colour] ?? value.colour);
  node.title = `${value.rule}: ${value.text}`;
  return node;
}

export function command(text) {
  if (!text) return el("span", { class: "dim" }, "–");
  if (snapshot) return el("code", {}, text);       // a public snapshot shows a command as text only
  const copy = el("button", { type: "button", "aria-label": `Copy the command ${text}` }, "Copy");
  copy.addEventListener("click", () => navigator.clipboard.writeText(text));
  return el("span", { class: "command" }, el("code", {}, text), copy);
}

export function next(step) {
  if (!step) return el("p", { class: "dim" }, "Next: nothing waits for you.");
  return el("p", {}, "Next: ", step.command ? command(step.command) : step.action);
}

export function table(headers, rows) {
  return el("table", {},
    el("thead", {}, el("tr", {}, headers.map((header) => el("th", { scope: "col" }, header)))),
    el("tbody", {}, rows.map((cells) => el("tr", {}, cells.map((cell) => el("td", {}, cell))))));
}

export function facts(pairs) {
  return el("dl", { class: "facts" }, pairs.map(([name, value]) => [el("dt", {}, name), el("dd", {}, value)]));
}
