// Workflows: per project the canvas of its tasks. Selecting a stage, a task or a blocker moves the address; the inspector follows.

import { el, panel } from "/shared.js";
import { inProject } from "/state.js";
import { canvas, GLYPHS } from "/viz/workflow.js";

const views = {};                                 // zoom and place of each project's canvas, kept while the page is open
let only = "";                                    // the state the canvases are filtered by; "" shows every task

function stateFilter(redraw) {
  const choice = el("select", { "aria-label": "Show the tasks that have a stage in this state" },
    el("option", { value: "" }, "all tasks"),
    Object.keys(GLYPHS).map((state) => el("option", { value: state }, `tasks with a stage that is ${state}`)));
  choice.value = only;
  choice.addEventListener("change", () => {
    only = choice.value;
    redraw();
  });
  return choice;
}

function workflowPanel(project, data, selection) {
  if (!data) return panel(`Workflows of ${project}`, el("p", { class: "not-available" }, "not available: the workflow of this project did not answer"));
  if (!data.requirements.some((requirement) => requirement.tasks.length)) {
    return panel(`Workflows of ${project}`, el("p", { class: "dim" }, "No task yet. A task appears here with its seven stages once it is on the default branch."),
      data.unreadable.map((text) => el("p", { role: "alert" }, text)));
  }
  const holder = el("div", { class: "canvas" }), tools = el("span", {});
  const draw = () => {
    const made = canvas(project, data, selection, only, views[project] ??= {});
    holder.replaceChildren(made ? made.drawing : el("p", { class: "dim" }, `No task of ${project} has a stage that is ${only}.`));
    tools.replaceChildren(made ? made.tools : "");
  };
  draw();
  return panel(`Workflows of ${project}`,
    el("p", { class: "toolbar" }, stateFilter(draw), tools,
      el("span", { class: "dim" }, Object.entries(GLYPHS).map(([state, glyph]) => `${glyph} ${state}`).join("   "))),
    holder,
    el("p", { class: "dim" }, "Each row is a task, its stages from left to right; a blocker hangs under the stage it stopped. Select a stage: "
                              + "the inspector shows its records, what failed and the next command. Ctrl+wheel zooms, a drag moves."),
    data.unreadable.map((text) => el("p", { role: "alert" }, text)));
}

export function render(picture, selection) {
  const ids = picture.overview.projects.filter(inProject(selection)).map((entry) => entry.project.id);
  if (!ids.length) return [panel("Workflows", el("p", { class: "dim" }, "No project to show, so no workflow."))];
  return ids.map((id) => workflowPanel(id, picture.workflows[id], selection));
}
