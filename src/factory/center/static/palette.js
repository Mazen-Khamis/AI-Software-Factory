// The palette (Ctrl+K): jump to a screen, project, requirement, task, run or record, or copy a command that waits.

import { snapshot } from "/data.js";
import { el } from "/shared.js";
import { link, screenLink, SCREENS, TITLES } from "/state.js";

const MOST = 12;                                  // how many matches are listed

// Everything one can jump to, from the answers the shell already holds.
export function entries(picture, selection) {
  const list = SCREENS.map((screen) => ({ kind: "screen", label: TITLES[screen], href: screenLink(selection, screen) }));
  for (const { project } of picture.overview.projects) {
    const id = project.id, data = picture.projects[id] ?? {};
    list.push({ kind: "project", label: id, detail: project.repository ?? "", href: link({ screen: "project", project: id }) });
    for (const requirement of data.requirements ?? []) {
      list.push({ kind: "requirement", label: requirement.id, detail: `${id}: ${requirement.statement}`,
                  href: link({ screen: "chain", project: id, requirement: requirement.id }) });
      for (const task of requirement.tasks) {
        list.push({ kind: "task", label: task.id, detail: `${id}, ${requirement.id}, ${task.status}`,
                    href: link({ screen: "workflows", project: id, task: task.id }) });
      }
    }
    for (const run of data.runs ?? []) {
      list.push({ kind: "run", label: run.run, detail: `${id}, ${run.task}, ${run.outcome}`,
                  href: link({ screen: "workflows", project: id, task: run.task, run: run.run }) });
    }
  }
  for (const [project, data] of Object.entries(picture.workflows)) {
    for (const agent of data.agents) {
      list.push({ kind: "agent", label: agent.id, detail: `${project}, ${agent.role}`, href: link({ screen: "agents", project, agent: agent.id }) });
    }
  }
  for (const event of picture.overview.activity?.events ?? []) {
    list.push({ kind: "record", label: event.record, detail: `${event.project}: ${event.text}`,
                href: link({ screen: "activity", project: event.project, task: event.task, run: event.run, record: event.record }) });
  }
  for (const item of snapshot ? [] : picture.inbox?.items ?? []) {
    if (item.command) list.push({ kind: "copy command", label: item.command, detail: `${item.project}, ${item.task}`, copy: item.command });
  }
  return list;
}

export function matches(list, text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  return list.filter((entry) => words.every((word) => `${entry.kind} ${entry.label} ${entry.detail ?? ""}`.toLowerCase().includes(word)));
}

export function open(dialog, list) {
  const input = el("input", { type: "search", placeholder: "Jump to a project, requirement, task, run or record, or copy a command",
                              "aria-label": "Jump to a project, requirement, task, run or record, or copy a command" });
  const results = el("ul", { role: "listbox" });
  let found = [], at = 0;
  const choose = (entry) => {
    if (!entry) return;
    if (entry.copy) navigator.clipboard.writeText(entry.copy);
    else location.hash = entry.href;
    dialog.close();
  };
  const draw = () => {
    found = matches(list, input.value).slice(0, MOST);
    at = Math.min(at, Math.max(found.length - 1, 0));
    results.replaceChildren(...found.map((entry, index) => {
      const row = el("li", { role: "option", "aria-selected": String(index === at) },
        el("span", { class: "dim" }, entry.kind), " ", el("span", { class: "mono" }, entry.label), " ", el("span", { class: "dim" }, entry.detail ?? ""));
      row.addEventListener("click", () => choose(entry));
      return row;
    }), ...(found.length ? [] : [el("li", { class: "dim" }, "Nothing matches.")]));
  };
  input.addEventListener("input", () => {
    at = 0;
    draw();
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") choose(found[at]);
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    at = (at + (event.key === "ArrowDown" ? 1 : found.length - 1)) % Math.max(found.length, 1);
    draw();
    event.preventDefault();
  });
  dialog.replaceChildren(input, results, el("p", { class: "dim" }, "Up and down move, Enter opens or copies, Esc closes."));
  draw();
  dialog.showModal();
}
