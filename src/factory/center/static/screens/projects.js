// Projects: every project of this server with its traffic light.

import { el, light, panel, pick, shown, table, when } from "/shared.js";

export function render(picture, selection) {
  const entries = picture.overview.projects;
  if (!entries.length) {
    return [panel("Projects", el("p", {}, "No project to show. A project appears here when the server is started for one."))];
  }
  return [panel(`Projects (${entries.length})`,
    table(["Project", "Status", "Why", "Repository", "Confidentiality", "Waiting", "Last record (UTC)"], entries.map((entry) => [
      pick(selection, { screen: "project", project: entry.project.id }, entry.project.id), light(entry.light),
      entry.light?.text ?? shown(undefined), shown(entry.project.repository), shown(entry.project.confidentiality),
      shown(entry.waiting), entry.last_activity ? shown(entry.last_activity.at, when) : shown(entry.last_activity),
    ])))];
}
