// Approve and Reject while a session is open (FR-174, proposed with the second step of RC-005). Loaded by the page of the
// local server only, never by a public snapshot. This module decides nothing: it shows what the core would sign, and after
// the human confirmed, it sends the identifier of the run and nothing else. The core checks the policy, the grant, its time,
// its count and the evidence of exactly the head commit in a process of its own, and signs with the session key or refuses.
// A rejection is refused by the core in every case and answered with the command for the terminal (RC-005, O-8).

import { answered, forget, get } from "/data.js";          // the decision itself is sent here, see post()
import { command, el, facts, setDecisionControl, short, shown } from "/shared.js";
import { parse } from "/state.js";

const TOKEN = document.querySelector('meta[name="factory-token"]').content;
const LABEL = { approve: "Approve", reject: "Reject" };
const PLAIN = {
  no_session: "No session is open.", rejection_needs_the_human_key: "A rejection needs the human key.",
  change_refused: "Refused by the core.", decision_not_from_this_page: "Not from this page.", decision_rate_reached: "Limit reached.",
  core_not_answered: "The core did not answer.", server_unreachable: "The local server cannot be reached.",
};
const dialog = el("dialog", { class: "decide", "aria-label": "Confirm a decision" });
document.body.append(dialog);

async function post(run, decision) {
  try {
    const response = await fetch(`/v0/changes/${run}/${decision}`, { method: "POST", headers: { "X-Factory-Token": TOKEN } });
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
  return [shown(session.policy.hash, short), ` — ${tasks}, at most ${session.policy.max_hours} h and ${session.policy.max_approvals} approvals`];
}

// What would be signed, as the answers deliver it. The core reads all of it again; nothing of this dialog is sent.
function whatIsSigned(item, picture, session) {
  return facts([
    ["Task", shown(item.task)], ["Run", shown(item.run)], ["Head commit", shown(headOf(item, picture))],
    ["Evidence", shown(item.record)], ["Session", shown(session.session)], ["Valid until (UTC)", shown(session.valid_until)],
    ["Approvals left", shown(session.approvals_left)], ["Policy", policyOf(session)], ["Equivalent command", command(item.command)],
  ]);
}

function result(envelope, decision) {
  if (answered(envelope)) {
    const data = envelope.data;
    const written = data.written ? `approval ${data.record} written` : `approval ${data.record} existed already; nothing was written`;
    return el("div", { class: "result", role: "status" }, el("p", {}, el("strong", {}, "Approved: "), `${written}, signed by the core with the session key.`),
      envelope.next?.command ? el("p", {}, "Next: ", command(envelope.next.command)) : "");
  }
  const error = envelope.error ?? { code: "no_error_given", text: "the server gave no reason" };
  const note = decision === "reject" && error.code === "rejection_needs_the_human_key" ? " Run it in a terminal, with the passphrase." : "";
  const word = PLAIN[error.code] ?? (envelope.outcome === "refused" ? "Refused by the core." : "The core could not run.");
  return el("div", { class: "result refused", role: "alert" },
    el("p", {}, el("strong", {}, `${word} `), `${error.text.replace(/\.$/, "")}.${note}`),
    envelope.next?.command ? el("p", {}, "Command to run: ", command(envelope.next.command)) : "",
    envelope.next?.action ? el("p", {}, `What you can do: ${envelope.next.action}.`) : "");
}

function open(item, picture, session, decision) {
  const cancel = el("button", { type: "button", autofocus: "" }, "Cancel");
  const confirm = el("button", { type: "button", class: `decide-${decision}` }, `${LABEL[decision]} the change`);
  const actions = el("div", { class: "actions" }, cancel, confirm);
  const explained = decision === "approve"
    ? "The core reads the policy, the session, its time, its count and the evidence of exactly this head commit again, and signs "
      + "with the session key. Only the identifier of the run is sent; nothing of this dialog is."
    : "A rejection is signed with the human key and the passphrase, in a terminal, never in a session (RC-005, O-8). The core "
      + "will refuse this click and name the command.";
  dialog.replaceChildren(el("h2", {}, `${LABEL[decision]} the change of ${item.task}?`), whatIsSigned(item, picture, session),
    el("p", { class: "dim" }, explained), actions);
  cancel.addEventListener("click", () => dialog.close());
  confirm.addEventListener("click", async () => {
    confirm.disabled = true;
    cancel.disabled = true;
    const envelope = await post(item.run, decision);
    ["/v0/inbox", "/v0/overview", "/v0/session", `/v0/projects/${item.project}`, `/v0/projects/${item.project}/workflow`].forEach(forget);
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
  get(`/v0/session${query ? `?${query}` : ""}`).then((envelope) => {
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
