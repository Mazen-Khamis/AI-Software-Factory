// The timeline: every record as a mark at its time, one lane per stage of the work, the runs as bars. Hand-written SVG.
// Times, stages and words are fields of the events; nothing is worked out here but where a time lies on the axis.

import { tone, when } from "/shared.js";
import { isSelected, link } from "/state.js";
import { svg } from "/viz/svg.js";
import { LABELS } from "/viz/workflow.js";

const WIDTH = 900, LEFT = 124, RIGHT = 12, LANE = 20, AXIS = 22;
const LANES = ["approval_of_states", "agent_run", "verification", "change_approval", "merge"];

// How many of the events lie at different times: a chart needs two.
export function distinctTimes(events) {
  return new Set(events.map((event) => event.at)).size;
}

// `runs`: the runs with a recorded start and end, drawn as bars in the lane of the agent.
export function timeline(events, runs, selection) {
  const ordered = [...events].sort((a, b) => a.at.localeCompare(b.at));        // the order of time, whatever order they came in
  const from = ordered[0].at, until = ordered[ordered.length - 1].at;
  const first = Date.parse(from), span = Date.parse(until) - first;
  const x = (time) => LEFT + (Date.parse(time) - first) / span * (WIDTH - LEFT - RIGHT);
  const y = (stage) => LANES.indexOf(stage) * LANE + LANE / 2;
  const lanes = LANES.map((stage, index) => [
    svg("text", { x: 0, y: index * LANE + 14, class: "lane" }, LABELS[stage]),
    svg("line", { x1: LEFT, y1: index * LANE + LANE / 2, x2: WIDTH - RIGHT, y2: index * LANE + LANE / 2, class: "rail" })]);
  const bars = runs.filter((run) => run.started && run.ended && Date.parse(run.started) >= first && Date.parse(run.ended) <= first + span)
    .map((run) => svg("rect", { x: x(run.started), y: y("agent_run") - 3, width: Math.max(2, x(run.ended) - x(run.started)), height: 6, class: "run-bar" },
      svg("title", {}, `${run.run}: ${when(run.started)} to ${when(run.ended)} UTC`)));
  const marks = events.filter((event) => LANES.includes(event.stage)).map((event) => {
    const chosen = isSelected(selection, event) ? " selected" : "", cx = x(event.at), cy = y(event.stage);
    const to = link(selection, { project: event.project, task: event.task ?? undefined, run: event.run ?? undefined, record: event.record,
                                 stage: undefined });
    const shape = tone(event.text) === "blocked" ? svg("rect", { x: cx - 4, y: cy - 4, width: 8, height: 8 }) : svg("circle", { cx, cy, r: 4 });
    return svg("a", { href: to, class: `mark ${tone(event.text)}${chosen}` },
      svg("title", {}, `${when(event.at)} UTC  ${event.text}  ${event.record}`), shape);
  });
  const bottom = LANES.length * LANE + 14;
  return svg("svg", { viewBox: `0 0 ${WIDTH} ${LANES.length * LANE + AXIS}`, class: "timeline-chart", role: "group",
                      "aria-label": `Timeline of ${events.length} records, from ${when(from)} to ${when(until)} UTC` },
    ...lanes.flat(), ...bars, ...marks,
    svg("text", { x: LEFT, y: bottom, class: "lane" }, `${when(from)} UTC`),
    svg("text", { x: WIDTH - RIGHT, y: bottom, class: "lane end" }, `${when(until)} UTC`));
}
