// The graph of the code on the project screen: read from the resource `graph`, drawn as SVG by hand.
// The layout decides nothing: each community of the file is a round cluster, the clusters are set in rows.

import { get } from "/data.js";
import { el, facts, panel, short, shown } from "/shared.js";

const SVG = "http://www.w3.org/2000/svg";
const WIDTH = 1200;
const GOLDEN_ANGLE = 2.39996;                    // spreads the nodes of a cluster evenly on a spiral
const SPACING = 7;

function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// Where each node is drawn: clusters by community, largest first, left to right in rows.
function layout(nodes) {
  const clusters = new Map();
  for (const node of nodes) {
    const key = node.community ?? "none";
    if (!clusters.has(key)) clusters.set(key, []);
    clusters.get(key).push(node);
  }
  const places = new Map();
  let x = 0, y = 0, rowHeight = 0;
  for (const members of [...clusters.values()].sort((a, b) => b.length - a.length)) {
    const radius = SPACING * Math.sqrt(members.length) + SPACING;
    if (x + 2 * radius > WIDTH && x > 0) {
      x = 0;
      y += rowHeight;
      rowHeight = 0;
    }
    members.forEach((node, index) => {
      const distance = SPACING * Math.sqrt(index);
      places.set(node.id, [x + radius + distance * Math.cos(index * GOLDEN_ANGLE),
                           y + radius + distance * Math.sin(index * GOLDEN_ANGLE)]);
    });
    x += 2 * radius;
    rowHeight = Math.max(rowHeight, 2 * radius);
  }
  return { places, height: y + rowHeight };
}

function drawing(data) {
  const { places, height } = layout(data.nodes);
  const lines = data.links.filter((link) => places.has(link.source) && places.has(link.target)).map((link) => {
    const [x1, y1] = places.get(link.source), [x2, y2] = places.get(link.target);
    return svg("line", { x1, y1, x2, y2, class: `link ${link.provenance.toLowerCase()}` });
  });
  const dots = data.nodes.map((node) => {
    const [cx, cy] = places.get(node.id);
    return svg("circle", { cx, cy, r: 2.5, class: `node kind-${node.kind === "code" ? "code" : "other"}`, tabindex: 0 },
      svg("title", {}, `${node.label} (${node.kind}${node.file ? `, ${node.file}` : ""})`));
  });
  return svg("svg", { viewBox: `0 0 ${WIDTH} ${Math.ceil(height)}`, class: "code-graph", role: "img",
                      "aria-label": `Graph of the code: ${data.nodes.length} nodes, ${data.links.length} links` }, ...lines, ...dots);
}

function content(envelope) {
  if (envelope.outcome !== "done" && envelope.outcome !== "nothing_to_do") {
    return [el("p", { role: "alert" }, "The graph could not be shown: ", envelope.error?.text ?? "no reason given")];
  }
  const data = envelope.data;
  if (!data.available) {
    return [el("p", {}, "No graph of the code yet. It appears here when the project folder holds a graph file of Graphify."),
            el("p", {}, "To make one, run outside the factory: ", el("code", {}, envelope.next?.action ?? "graphify extract . --code-only"))];
  }
  const count = (provenance) => data.links.filter((link) => link.provenance === provenance).length;
  return [
    drawing(data),
    el("p", { class: "dim" }, "Each dot is a node; hover or focus shows its name and kind. Filled dots are code, hollow dots are other kinds. "
                              + "Dashed lines are inferred links."),
    facts([["Nodes / links", shown(`${data.nodes.length} / ${data.links.length}${data.truncated ? " (more exist; the answer was cut)" : ""}`)],
           ["Links by provenance", shown(`extracted ${count("EXTRACTED")}, inferred ${count("INFERRED")}, ambiguous ${count("AMBIGUOUS")}`)],
           ["Tool", shown(`${data.origin.tool} ${data.origin.version} ${data.origin.options.join(" ")}`)],
           ["Model calls", shown(data.origin.model_calls ? "yes" : "none")],
           ["Made", shown(data.origin.generated_at)], ["From commit", shown(data.origin.commit, short)]]),
  ];
}

// The panel, shown at once with a loading line and filled when the resource has answered.
export function codeGraph(projectId) {
  const made = panel("Code graph", el("p", { class: "loading dim", role: "status" }, "Loading the graph…"));
  get(`/v0/projects/${projectId}/graph`).then((envelope) => {
    made.replaceChildren(made.firstChild, ...content(envelope));
  });
  return made;
}
