// The graph of the code: read from the resource `graph`, aggregated by module (the file a node comes from), drawn as SVG by hand.
// A module is one circle; selecting it opens it and shows its nodes. The layout decides nothing: modules stand in rows, largest first.

import { el, facts, panel, short, shown } from "/shared.js";
import { svg, zoomable } from "/viz/svg.js";

const WIDTH = 1200, GOLDEN_ANGLE = 2.39996;       // the angle spreads the nodes of an open module evenly on a spiral
const SPACING = 7, MARGIN = 14, LABEL = 16, NO_FILE = "(no file)";
const opened = new Set();                         // the modules that are open, kept while the page is open
const view = {};

function byModule(nodes) {
  const groups = new Map();
  for (const node of nodes) {
    const name = node.file ?? NO_FILE;
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(node);
  }
  return [...groups].sort((a, b) => b[1].length - a[1].length);
}

// Where each module stands, and where the nodes of an open module stand inside it.
function layout(groups) {
  const centres = new Map(), places = new Map();
  let x = 0, y = 0, rowHeight = 0;
  for (const [name, members] of groups) {
    const radius = opened.has(name) ? SPACING * Math.sqrt(members.length) + SPACING : 6 + 2 * Math.sqrt(members.length);
    if (x + 2 * radius > WIDTH && x > 0) {
      x = 0;
      y += rowHeight;
      rowHeight = 0;
    }
    const centre = [x + radius + MARGIN, y + radius + MARGIN];
    centres.set(name, { centre, radius });
    members.forEach((node, index) => {
      const distance = SPACING * Math.sqrt(index);
      places.set(node.id, [centre[0] + distance * Math.cos(index * GOLDEN_ANGLE), centre[1] + distance * Math.sin(index * GOLDEN_ANGLE)]);
    });
    x += 2 * radius + 2 * MARGIN;
    rowHeight = Math.max(rowHeight, 2 * radius + 2 * MARGIN + LABEL);
  }
  return { centres, places, height: y + rowHeight };
}

// The links between two modules as one line, thicker for more; the links inside an open module one by one.
function lines(data, moduleOf, centres, places) {
  const between = new Map(), inside = [];
  for (const edge of data.links) {
    const from = moduleOf.get(edge.source), to = moduleOf.get(edge.target);
    if (from === undefined || to === undefined) continue;
    if (from === to) {
      if (opened.has(from)) inside.push(edge);
      continue;
    }
    const key = from < to ? `${from}\n${to}` : `${to}\n${from}`;
    const found = between.get(key) ?? { count: 0, extracted: true };
    between.set(key, { count: found.count + 1, extracted: found.extracted && edge.provenance === "EXTRACTED" });
  }
  const line = ([x1, y1], [x2, y2], more) => svg("line", { x1, y1, x2, y2, ...more });
  return [
    ...[...between].map(([key, found]) => {
      const [from, to] = key.split("\n");
      return line(centres.get(from).centre, centres.get(to).centre, { class: `link${found.extracted ? "" : " inferred"}`,
                                                                      "stroke-width": Math.min(4, 0.5 + Math.log2(found.count) / 2) });
    }),
    ...inside.map((edge) => line(places.get(edge.source), places.get(edge.target), { class: `link ${edge.provenance.toLowerCase()}` })),
  ];
}

function moduleNode(name, members, { centre, radius }, places, redraw) {
  const open = opened.has(name), base = name.split("/").pop();
  const node = svg("g", { class: `module${open ? " open" : ""}`, role: "button", tabindex: 0, "aria-expanded": String(open),
                          "aria-label": `${name}: ${members.length} nodes` },
    svg("title", {}, `${name}: ${members.length} nodes. Select to ${open ? "close" : "open"}.`),
    svg("circle", { cx: centre[0], cy: centre[1], r: radius }),
    open ? members.map((member) => {
      const [cx, cy] = places.get(member.id);
      return svg("circle", { cx, cy, r: 2.5, class: `node kind-${member.kind === "code" ? "code" : "other"}` },
        svg("title", {}, `${member.label} (${member.kind})`));
    }) : svg("text", { x: centre[0], y: centre[1] + 4, class: "count" }, String(members.length)),
    svg("text", { x: centre[0], y: centre[1] + radius + 12, class: "name" }, base.length > 18 ? base.slice(0, 17) + "…" : base));
  const flip = () => {
    if (!opened.delete(name)) opened.add(name);
    redraw();
  };
  node.addEventListener("click", flip);
  node.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") flip();
  });
  return node;
}

function drawing(data, redraw) {
  const groups = byModule(data.nodes);
  const moduleOf = new Map(data.nodes.map((node) => [node.id, node.file ?? NO_FILE]));
  const { centres, places, height } = layout(groups);
  const content = svg("g", {}, ...lines(data, moduleOf, centres, places),
    ...groups.map(([name, members]) => moduleNode(name, members, centres.get(name), places, redraw)));
  const made = svg("svg", { viewBox: `0 0 ${WIDTH} ${Math.ceil(height)}`, class: "code-graph", role: "group",
                            "aria-label": `Graph of the code: ${groups.length} modules, ${data.nodes.length} nodes, ${data.links.length} links` }, content);
  return [el("p", { class: "toolbar" }, zoomable(made, content, view),
            el("span", { class: "dim" }, `${groups.length} modules; ${opened.size} open`)), made];
}

function content(envelope, redraw) {
  const data = envelope.data;
  if (!data.available) {
    return [el("p", {}, "No graph of the code yet. It appears here when the project folder holds a graph file of Graphify."),
            envelope.next?.action ? el("p", {}, "To make one, run outside the factory: ", el("code", {}, envelope.next.action)) : ""];
  }
  const count = (provenance) => data.links.filter((edge) => edge.provenance === provenance).length;
  return [
    ...drawing(data, redraw),
    el("p", { class: "dim" }, "Each circle is a module: a source file, with the number of its nodes. A line joins two modules whose code is "
                              + "linked, thicker for more links, dashed if a link is inferred. Select a circle to open it and see its nodes."),
    facts([["Nodes / links", shown(`${data.nodes.length} / ${data.links.length}${data.truncated ? " (more exist; the answer was cut)" : ""}`)],
           ["Links by provenance", shown(`extracted ${count("EXTRACTED")}, inferred ${count("INFERRED")}, ambiguous ${count("AMBIGUOUS")}`)],
           ["Tool", shown(`${data.origin.tool} ${data.origin.version} ${data.origin.options.join(" ")}`)],
           ["Model calls", shown(data.origin.model_calls ? "yes" : "none")],
           ["Made", shown(data.origin.generated_at)], ["From commit", shown(data.origin.commit, short)]]),
  ];
}

// The panel for the answer of the resource `graph`. Opening a module draws the panel again in place.
export function codeGraph(envelope) {
  const made = panel("Code graph");
  const redraw = () => made.replaceChildren(made.firstChild, ...content(envelope, redraw));
  redraw();
  return made;
}
