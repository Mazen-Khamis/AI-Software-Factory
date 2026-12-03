// Inbox: everything that waits for the human, each with its reason and the command that resolves it.

import { command, el, next, panel, shown, table } from "/shared.js";

const KINDS = { approve_states: "states to approve", approve_change: "change to approve", blocker: "blocker",
                merge: "ready to merge", open_run: "open run" };

export function render(data, envelope) {
  if (!data.items.length) {
    return [panel("Inbox",
      el("p", {}, "Nothing waits for you. States to approve, changes to approve, blockers, changes ready to merge and "
                + "open runs appear here."),
      next(envelope.next))];
  }
  return [panel(`Inbox (${data.count})`,
    table(["Waits", "Project", "Task", "Run", "Reason", "Since", "Decision by", "Command to run in a terminal"],
      data.items.map((item) => [
        KINDS[item.kind] ?? item.kind,
        item.project ? el("a", { href: `#/projects/${item.project}` }, item.project) : shown(undefined),
        shown(item.task),
        shown(item.run),
        item.reason,
        shown(item.since),
        shown(item.decision_by),
        command(item.command),
      ])),
    next(envelope.next))];
}
