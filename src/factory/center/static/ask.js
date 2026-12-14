// The tab Ask of the inspector: a question for the assistant, its answers and the view it moves to (FR-170, proposed).
// The conversation lives in this module only, so a reload clears it. This is the one request of the frontend that has a
// body; it can only ask (IR-027). A public snapshot does not load this module.

import { forget, get } from "/data.js";                  // the question itself is sent here, see post()
import { setAskTab } from "/inspector.js";
import { command, el } from "/shared.js";
import { link, parse } from "/state.js";

const IDENTIFIER = /\b(REQ-\d{4}|TASK-\d{4}|[A-Z]{2,4}-\d{8}T\d{6}Z-[0-9a-f]{6})\b/g;
const SENT_ALONG = 8, SENT_CHARACTERS = 1200;             // of the conversation, so that a question stays under the server's limit
const PLAIN = {
  assistant_not_configured: "Not configured.", assistant_project_not_open: "Not for this project.",
  assistant_project_unknown: "Not for this project.", ask_rate_reached: "Limit reached.", provider_limit: "Limit reached.",
  provider_unreachable: "The model provider cannot be reached.", provider_refused_key: "The model provider refused the key.",
  assistant_gave_no_answer: "Refused.", assistant_too_many_steps: "Stopped.", server_unreachable: "The local server cannot be reached.",
};

const conversation = [];                                  // { role, text }: sent along with the next question
const log = el("div", { class: "ask-log", role: "log", "aria-label": "Conversation with the assistant" });
const running = el("p", { class: "dim", role: "status" });
const input = el("input", { type: "text", maxlength: "2000", placeholder: "Ask about this project", "aria-label": "Question for the assistant" });
const send = el("button", { type: "button" }, "Ask");
function prepareChange() {
  const task = el("input", { placeholder: "TASK-0001", "aria-label": "New task ID" });
  const goal = el("textarea", { maxlength: "4000", "aria-label": "Change request", placeholder: "Describe the change" });
  const result = el("div", { role: "status" });
  function update() {
    const valid = /^TASK-\d{4}$/.test(task.value) && goal.value.trim() && !/[‘’‚‛\0]/.test(goal.value);
    result.replaceChildren(valid ? command("factory intent " + task.value + " '" + goal.value.replaceAll("'", "''") + "'")
      : "Enter a task ID and a change request. Use straight quotes.");
  }
  const dismiss = el("button", { type: "button" }, "Dismiss");
  dismiss.addEventListener("click", () => { task.value = goal.value = ""; update(); });
  task.addEventListener("input", update);
  goal.addEventListener("input", update);
  update();
  return el("details", {}, el("summary", {}, "Prepare a change"),
    el("p", {}, "Run in PowerShell in your project. Nothing is sent here."), task, goal, result, dismiss);
}

const node = el("section", { class: "ask" },
  el("p", { class: "dim" }, "The assistant reads, summarises, explains and moves the view. It cannot approve, sign or change anything. "
    + "Your question and the data it reads for it go to the model provider. Enter sends; a reload clears the conversation."),
  prepareChange(), log, running, el("div", { class: "ask-input" }, input, send));
let checked = false;

// Where an identifier in an answer leads: a requirement to its chain, a task or a run to the workflow, a record to the activity.
function target(identifier, project) {
  const query = parse(location.hash).query;
  if (identifier.startsWith("REQ-")) return project ? link({ screen: "chain", project, requirement: identifier, query }) : null;
  if (identifier.startsWith("TASK-")) return link({ screen: "workflows", project, task: identifier, query });
  if (identifier.startsWith("RUN-")) return link({ screen: "workflows", project, run: identifier, query });
  return link({ screen: "activity", project, record: identifier, query });
}

function linked(text, project) {
  const parts = [];
  let at = 0;
  for (const found of text.matchAll(IDENTIFIER)) {
    const href = target(found[0], project ?? undefined);
    parts.push(text.slice(at, found.index), href ? el("a", { href, class: "mono" }, found[0]) : found[0]);
    at = found.index + found[0].length;
  }
  return [...parts, text.slice(at)];
}

function say(kind, label, ...children) {
  const line = el("p", { class: `ask-${kind}`, ...(kind === "error" ? { role: "alert" } : {}) }, el("strong", {}, label), " ", ...children);
  log.append(line);
  line.scrollIntoView({ block: "nearest" });
}

function fail(envelope) {
  const error = envelope.error ?? { code: "no_error_given", text: "the server gave no reason" };
  say("error", PLAIN[error.code] ?? "No answer.", error.text, envelope.next?.action ? `. What you can do: ${envelope.next.action}.` : ".");
}

async function post(question) {
  const sent = conversation.slice(-SENT_ALONG).map((entry) => ({ role: entry.role, text: entry.text.slice(0, SENT_CHARACTERS) }));
  try {
    const response = await fetch("/v0/ask", {
      method: "POST", headers: { "Content-Type": "application/json", "X-Factory-Ask": "1" },
      body: JSON.stringify({ question, conversation: sent, view: location.hash.split("?")[0] || "#/" }),
    });
    return await response.json();
  } catch (problem) {
    return { outcome: "environment", next: { action: "start factory serve again" },
             error: { code: "server_unreachable", text: `the local server did not answer: ${problem.message}` } };
  }
}

async function ask() {
  const question = input.value.trim();
  if (!question || send.disabled) return;
  say("you", "You:", question);
  input.value = "";
  send.disabled = true;
  running.textContent = "The assistant is reading…";
  const envelope = await post(question);
  send.disabled = false;
  running.textContent = "";
  if (envelope.outcome !== "done") return fail(envelope);
  const { answer, navigate, usage, project, cut } = envelope.data;
  conversation.push({ role: "user", text: question }, { role: "assistant", text: answer });
  say("assistant", "Assistant:", linked(answer, project), cut ? " (cut: the answer was longer than one answer may be)" : "");
  if (navigate) {
    const query = parse(location.hash).query;
    location.hash = navigate + (query ? `?${query}` : "");
    say("note", "Moved:", "the view is now ", el("span", { class: "mono" }, navigate), ".");
  }
  say("note", "Use, estimated:", `${usage.input_tokens} input and ${usage.output_tokens} output tokens, model ${usage.model}`,
    usage.logged ? "." : "; not kept in the log.");
  forget("/v0/assistant");
  input.focus();
}

// Without a key the tab says so and takes no question; nothing else of the command center changes.
async function check() {
  const about = await get("/v0/assistant");
  if (about.outcome !== "done" || about.data.configured) return;
  input.disabled = true;
  send.disabled = true;
  say("error", PLAIN.assistant_not_configured, `To set the assistant up: ${about.data.setup}.`);
}

export function render() {
  if (!checked) check();
  checked = true;
  return node;
}

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter") ask();
});
send.addEventListener("click", ask);
setAskTab({ label: "Ask", about: "/v0/assistant", render });
