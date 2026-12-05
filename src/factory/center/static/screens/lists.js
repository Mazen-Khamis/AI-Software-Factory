// The screens that are one list of what the records say: evidence, activity, costs, and the agents.

import { duration, el, eventTable, panel, pick, shown, status, table, useTable } from "/shared.js";
import { inProject } from "/state.js";

function events(picture, selection) {
  return picture.overview.activity?.events.filter(inProject(selection));
}

export function evidence(picture, selection) {
  const found = events(picture, selection)?.filter((event) => event.kind === "evidence");
  return [panel("Evidence: the results of the independent verification",
    eventTable(selection, found, "No evidence yet. A record appears here when a verification of a run has ended."))];
}

export function activity(picture, selection) {
  const found = events(picture, selection), total = picture.overview.activity?.total;
  return [panel("Activity: every record, newest first",
    found && total > picture.overview.activity.events.length ? el("p", { class: "dim" }, `The latest ${found.length} of ${total} records.`) : "",
    eventTable(selection, found, "No record yet. Every approval, run, verification, blocker and decision appears here."))];
}

// The use of the assistant as the local server kept it: per model, with an estimate only where the list price is known.
function assistantUse(about) {
  if (!about) return [];
  const use = about.data.use;
  let content = el("p", { class: "dim" }, "No question was asked yet, so no use to show.");
  if (!use) content = el("p", { class: "not-available" }, "not available: this server keeps no log of the assistant's use");
  else if (use.rows.length) {
    content = table(["Model", "Questions", "Input", "Output", "Estimated cost (USD)"], use.rows.map((row) => [
      shown(row.model), shown(row.questions), shown(row.input_tokens), shown(row.output_tokens),
      row.estimated_cost_usd === null ? "no estimate: the price of this model is not known here" : shown(row.estimated_cost_usd, (value) => value.toFixed(6))]));
  }
  return [panel("Assistant, estimated", content, el("p", { class: "dim" },
    "Tokens of the questions put to the assistant, counted by this server from the answers of the model provider, with the list price "
    + "of the default model. Not billed here: the bill is the provider's. Apart from the use of the runs above."))];
}

export function costs(picture, selection, answers = []) {
  const entries = picture.overview.projects.filter(inProject(selection));
  if (!entries.length) return [panel("Costs", el("p", { class: "dim" }, "No project to show, so no use and no cost."))];
  return [
    ...entries.map((entry) => panel(`Use and cost of ${entry.project.id}`, useTable(entry.summary?.use))),
    panel("What these numbers are", el("p", { class: "dim" },
      "Estimated, not billed: the use the factory observed in its own run records, with the estimate of the agent's tool. "
      + "It is no price of a provider and no payment. A run that reported nothing is unknown, never zero; ≥ marks a lower bound.")),
    ...assistantUse(answers[0]),
  ];
}

// Only the agents the records name: the coding agent of each run record, the verification of each evidence record.
export function agents(picture, selection) {
  const ids = picture.overview.projects.filter(inProject(selection)).map((entry) => entry.project.id);
  if (!ids.length) return [panel("Agents", el("p", { class: "dim" }, "No project to show, so no agent."))];
  return ids.map((project) => {
    const found = picture.workflows[project]?.agents;
    if (!found) return panel(`Agents of ${project}`, el("p", { class: "not-available" }, "not available: the workflow of this project did not answer"));
    if (!found.length) {
      return panel(`Agents of ${project}`, el("p", { class: "dim" }, "No agent yet. An agent appears here with the first run record or evidence record that names it."));
    }
    const counts = (agent) => Object.entries(agent.outcomes).map(([word, count]) => [status(word, `${count} ${word}`), " "]);
    return panel(`Agents of ${project}`, table(["Agent", "Role", "Version", "Models as recorded", "Runs", "Evidence records", "Outcomes", "Time worked"],
      found.map((agent) => [pick(selection, { project, agent: agent.id }, agent.id), agent.role, shown(agent.version),
                            shown(agent.models.join(", ") || null), shown(agent.runs.length), shown(agent.evidence.length), counts(agent),
                            shown(agent.duration_seconds, duration)]), (index) => found[index].id === selection.agent));
  });
}
