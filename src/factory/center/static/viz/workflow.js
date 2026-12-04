// The workflow canvas: per task the stages of the work, left to right, tasks grouped by requirement. Hand-written SVG.
// It draws what the resource `workflow` says: the state of a stage is a field of the answer and is never worked out here.

import { link } from "/state.js";
import { svg, zoomable } from "/viz/svg.js";

export const LABELS = { requirement: "Requirement", task_and_tests: "Task and tests", approval_of_states: "Approval of states",
                        agent_run: "Agent run", verification: "Verification", change_approval: "Change approval", merge: "Merge" };
// A state is always a shape and a word; the colour only repeats them.
export const GLYPHS = { completed: "●", active: "▲", waiting: "○", blocked: "■", failed: "✕", "not yet supported": "◌" };
const TONE = { completed: "ok", active: "attention", waiting: "unknown", blocked: "blocked", failed: "blocked" };
const WIDTH = 124, HEIGHT = 40, GAP = 16, LEFT = 84, HEAD = 30, ROW = 62, BLOCKER = 22, STATEMENT = 110;

function cut(text, most) {
  return text.length > most ? text.slice(0, most - 1) + "…" : text;
}

// The stages a selection lights up: the selected stage, or the stages of the selected run or record, as its trace names them.
function lit(task, selection) {
  if (selection.task !== task.id) return new Set();
  if (selection.stage) return new Set([selection.stage]);
  if (!selection.run && !selection.record) return new Set();
  const events = task.runs.filter((run) => !selection.run || run.run === selection.run).flatMap((run) => run.trace);
  const named = task.stages.filter((stage) => stage.records.includes(selection.record)).map((stage) => stage.id);
  return new Set([...named, ...events.filter((event) => !selection.record || event.record === selection.record).map((event) => event.stage)]);
}

function stageNode(project, task, stage, index, top, chosen, selection) {
  const x = LEFT + index * (WIDTH + GAP), state = stage.state;
  const to = link(selection, { screen: "workflows", project, task: task.id, stage: stage.id, run: undefined, record: undefined });
  const node = svg("a", { href: to, class: `stage ${TONE[state] ?? "unknown"} is-${state.replaceAll(" ", "-")}${chosen ? " selected" : ""}` },
    svg("title", {}, `${LABELS[stage.id] ?? stage.id}: ${state}. ${stage.text}`),
    svg("rect", { x, y: top, width: WIDTH, height: HEIGHT, rx: 4 }),
    svg("text", { x: x + 8, y: top + 16, class: "label" }, LABELS[stage.id] ?? stage.id),
    svg("text", { x: x + 8, y: top + 32, class: "state" }, `${GLYPHS[state] ?? "?"} ${state}`),
    stage.command ? svg("text", { x: x + WIDTH, y: top - 4, class: "needs-you" }, "needs you ▼") : "");
  const flow = index ? svg("line", { x1: x - GAP, y1: top + HEIGHT / 2, x2: x, y2: top + HEIGHT / 2, class: "flow" }) : "";
  return [flow, node];
}

// The failure path of a task: each blocker hangs under the stage it stopped.
function blockerNodes(project, task, order, top, selection) {
  return task.blockers.map((blocker) => {
    const x = LEFT + order.indexOf(blocker.stage) * (WIDTH + GAP);
    const to = link(selection, { screen: "workflows", project, task: task.id, stage: blocker.stage, run: blocker.run ?? undefined,
                                 record: blocker.record });
    return [svg("line", { x1: x + 16, y1: top + HEIGHT, x2: x + 16, y2: top + HEIGHT + 6, class: "flow failure" }),
            svg("a", { href: to, class: `blocker${blocker.decision ? "" : " open"}${selection.record === blocker.record ? " selected" : ""}` },
              svg("title", {}, `${blocker.record}: ${blocker.text}`),
              svg("rect", { x, y: top + HEIGHT + 6, width: WIDTH, height: 16, rx: 2 }),
              svg("text", { x: x + 6, y: top + HEIGHT + 18 }, cut(`■ ${blocker.decision ?? "open"}: ${blocker.code}`, 22)))];
  });
}

// `only`: draw only the tasks that have a stage in this state; "" draws all. Returns the drawing and its controls, or null if nothing is left.
export function canvas(project, data, selection, only, view) {
  const content = svg("g", {});
  let top = 0;
  for (const requirement of data.requirements) {
    const tasks = requirement.tasks.filter((task) => !only || task.stages.some((stage) => stage.state === only));
    if (!tasks.length) continue;
    content.append(svg("text", { x: 0, y: top + 18, class: "group" }, svg("title", {}, requirement.statement),
      `${requirement.id}  ${cut(requirement.statement, STATEMENT)}`));
    top += HEAD;
    for (const task of tasks) {
      const marks = lit(task, selection), height = ROW + (task.blockers.length ? BLOCKER : 0);
      if (selection.task === task.id) content.append(svg("rect", { x: 0, y: top - 6, width: LEFT + 7 * (WIDTH + GAP), height: height - 4, class: "chosen-row" }));
      content.append(svg("a", { href: link(selection, { screen: "workflows", project, task: task.id, stage: undefined, run: undefined, record: undefined }),
                                class: "task" }, svg("title", {}, `${task.id}: ${task.status}`),
        svg("text", { x: 0, y: top + 16, class: "label" }, task.id), svg("text", { x: 0, y: top + 32, class: "state" }, task.status)));
      task.stages.forEach((stage, index) => content.append(...stageNode(project, task, stage, index, top, marks.has(stage.id), selection)));
      content.append(...blockerNodes(project, task, data.stages, top, selection).flat());
      top += height;
    }
  }
  if (!top) return null;
  const drawing = svg("svg", { viewBox: `0 0 ${LEFT + 7 * WIDTH + 6 * GAP} ${top}`, class: "workflow", role: "group",
                               "aria-label": `Workflows of ${project}: each row a task, its stages from left to right` }, content);
  return { drawing, tools: zoomable(drawing, content, view) };
}
