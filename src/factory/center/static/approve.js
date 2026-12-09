// Approve and Reject while a session is open (FR-174, the second step of RC-005). Loaded by the page of the
// local server only, never by a public snapshot. This module decides nothing: it shows what the core would sign, and after
// the human confirmed, it sends the identifier of the run and, for a rejection, the reason the human typed; nothing else.
// The core checks the policy, the grant, its time, its count and, for an approval, the evidence of exactly the head commit
// in a process of its own, and signs with the session key or refuses. A rejection is signed in a session like an approval
// and counts toward the same limit (RC-005, O-8 as the human corrected it on 6 Dec 2026).

import { answered, forget, get } from "/data.js";          // the decision itself is sent here, see post()
import { command, el, facts, setDecisionControl, short, shown } from "/shared.js";
import { parse } from "/state.js";

const TOKEN = document.querySelector('meta[name="factory-token"]').content;
const REASON_LENGTH = 500;                                 // characters of the reason of a rejection, as the core allows
const LABEL = { approve: "Approve", reject: "Reject" };
const RECORD = { approve: "approval", reject: "rejection" };
const PLAIN = {
  no_session: "No session is open.", change_refused: "Refused by the core.", reason_missing: "A reason is needed.",
  reason_too_long: "The reason is too long.", decision_not_from_this_page: "Not from this page.", decision_rate_reached: "Limit reached.",
  core_not_answered: "The core did not answer.", server_unreachable: "The local server cannot be reached.",
};
const dialog = el("dialog", { class: "decide", "aria-label": "Confirm a decision" });
document.body.append(dialog);

// The one request: the run in the path, the token of the page; a rejection carries its reason as JSON and nothing else.
async function post(run, decision, reason) {
  const headers = { "X-Factory-Token": TOKEN, ...(decision === "reject" ? { "Content-Type": "application/json" } : {}) };
  try {
    const response = await fetch(`/v0/changes/${run}/${decision}`,
      { method: "POST", headers, ...(decision === "reject" ? { body: JSON.stringify({ reason }) } : {}) });
    return await response.json();
  } catch (problem) {
    return { outcome: "environment", data: {}, next: { action: "start factory serve again" },
             error: { code: "server_unreachable", text: `the local server did not answer: ${problem.message}` } };
  }
}

// The head commit of the run, as the workflow of its project delivers it; "not available" if it does not.
function headOf(item, picture) {
  const tasks = (picture.workflows[item.project]?.requirements ?? []).flatMap((requirement) => requirement.tasks);
  return tasks.flatMap((task) => task.runs).find((run) => run.run === item.run)?.implementation_commit;
}

function policyOf(session) {
  if (!session.policy) return el("span", { class: "not-available" }, "not available: the head of the default branch holds another policy");
  const tasks = session.policy.tasks === "all" ? "all tasks" : session.policy.tasks.join(", ");
  return [shown(session.policy.hash, short), ` — ${tasks}, at most ${session.policy.max_hours} h and ${session.policy.max_approvals} decisions`];
}

// What would be signed, as the answers deliver it. The core reads all of it again; nothing of this dialog but the reason is sent.
function whatIsSigned(item, picture, session, decision) {
  // the inbox names the command of an approval; the one of a rejection is the same command with its verb and the reason
  const equivalent = decision === "approve" ? item.command : `${item.command.replace("approve change", "reject")} --reason "<why>"`;
  return facts([
    ["Task", shown(item.task)], ["Run", shown(item.run)], ["Head commit", shown(headOf(item, picture))],
    ["Evidence", shown(item.record)], ["Session", shown(session.session)], ["Valid until (UTC)", shown(session.valid_until)],
    ["Decisions left", shown(session.approvals_left)], ["Policy", policyOf(session)], ["Equivalent command", command(equivalent)],
  ]);
}

// The reason of a rejection: plain text the human types, required, at most REASON_LENGTH characters; the core checks it again.
function reasonField() {
  const field = el("textarea", { rows: "3", maxlength: String(REASON_LENGTH), required: "", "aria-label": "Reason of the rejection",
                                 placeholder: "Why you reject the change; stored in the record as you type it" });
  return el("label", { class: "reason" }, `Reason (required, at most ${REASON_LENGTH} characters)`, field);
}

function result(envelope, decision) {
  if (answered(envelope)) {
    const data = envelope.data;
    const record = RECORD[decision];
    const written = data.written ? `${record} ${data.record} written, signed by the core with the session key`
                                 : `${record} ${data.record} existed already; nothing was written`;
    const closed = decision === "reject" && data.written ? "; the pull request is closed" : "";
    return el("div", { class: "result", role: "status" },
      el("p", {}, el("strong", {}, decision === "approve" ? "Approved: " : "Rejected: "), `${written}${closed}.`),
      envelope.next?.command ? el("p", {}, "Next: ", command(envelope.next.command)) : "");
  }
  const error = envelope.error ?? { code: "no_error_given", text: "the server gave no reason" };
  const word = PLAIN[error.code] ?? (envelope.outcome === "refused" ? "Refused by the core." : "The core could not run.");
  return el("div", { class: "result refused", role: "alert" },
    el("p", {}, el("strong", {}, `${word} `), `${error.text.replace(/\.$/, "")}.`),
    envelope.next?.command ? el("p", {}, "Command to run: ", command(envelope.next.command)) : "",
    envelope.next?.action ? el("p", {}, `What you can do: ${envelope.next.action}.`) : "");
}

function open(item, picture, session, decision) {
  const cancel = el("button", { type: "button", autofocus: "" }, "Cancel");
  const confirm = el("button", { type: "button", class: `decide-${decision}` }, `${LABEL[decision]} the change`);
  const actions = el("div", { class: "actions" }, cancel, confirm);
  const reason = decision === "reject" ? reasonField() : "";
  const typed = () => reason.querySelector("textarea").value.trim();
  const explained = decision === "approve"
    ? "The core reads the policy, the session, its time, its count and the evidence of exactly this head commit again, and signs "
      + "with the session key. Only the identifier of the run is sent; nothing of this dialog is."
    : "The core reads the policy, the session, its time and its count again, and signs the rejection with the session key; the "
      + "reason is a field of the record, as you typed it. Only the identifier of the run and the reason are sent. The pull "
      + "request is closed, and a rejection is not taken back.";
  dialog.replaceChildren(el("h2", {}, `${LABEL[decision]} the change of ${item.task}?`), whatIsSigned(item, picture, session, decision),
    reason, el("p", { class: "dim" }, explained), actions);
  if (reason) {
    confirm.disabled = true;
    reason.addEventListener("input", () => { confirm.disabled = typed() === ""; });
  }
  cancel.addEventListener("click", () => dialog.close());
  confirm.addEventListener("click", async () => {
    confirm.disabled = true;
    cancel.disabled = true;
    const envelope = await post(item.run, decision, reason ? typed() : undefined);
    ["/v0/inbox", "/v0/overview", `/v0/projects/${item.project}/session`, `/v0/projects/${item.project}`, `/v0/projects/${item.project}/workflow`].forEach(forget);
    const close = el("button", { type: "button", autofocus: "" }, "Close");
    close.addEventListener("click", () => dialog.close());
    actions.replaceChildren(close);
    actions.before(result(envelope, decision));
    close.focus();
  });
  dialog.showModal();
}

// The control of an item that waits: the command as text, and, while a session is open, the two buttons beside it (IR-021).
function control(item, picture) {
  const place = el("span", { class: "decide-control" }, command(item.command));
  if (item.kind !== "approve_change" || !item.run) return place;
  const query = parse(location.hash).query;
  get(`/v0/projects/${item.project}/session${query ? `?${query}` : ""}`).then((envelope) => {     // the session of the item's project (SR-050)
    if (!answered(envelope) || !envelope.data.open) return;
    document.getElementById("mode").textContent = "session open";
    place.prepend(...["approve", "reject"].map((decision) => {
      const button = el("button", { type: "button", class: `decide-${decision}`, "aria-label": `${LABEL[decision]} the change of ${item.task}` }, LABEL[decision]);
      button.addEventListener("click", () => open(item, picture, envelope.data, decision));
      return button;
    }));
  });
  return place;
}

dialog.addEventListener("close", () => window.dispatchEvent(new HashChangeEvent("hashchange")));     // draw again: the records may have moved
setDecisionControl(control);
