// What the drawings share: making SVG elements, and zoom, pan and fit for a drawing.

import { el } from "/shared.js";

const SVG = "http://www.w3.org/2000/svg";
const LEAST = 0.4, MOST = 4, STEP = 1.25;

export function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children.flat(Infinity));
  return node;
}

// Makes `content` (a group of `drawing`) zoomable and pannable and returns the controls for it.
// `view` keeps scale and place between two drawings of the same thing: Ctrl+wheel and the buttons zoom, a drag pans.
export function zoomable(drawing, content, view) {
  Object.assign(view, { scale: view.scale ?? 1, x: view.x ?? 0, y: view.y ?? 0 });
  const apply = () => content.setAttribute("transform", `translate(${view.x} ${view.y}) scale(${view.scale})`);
  const zoom = (factor) => {
    view.scale = Math.min(MOST, Math.max(LEAST, view.scale * factor));
    apply();
  };
  const fit = () => {
    Object.assign(view, { scale: 1, x: 0, y: 0 });
    apply();
  };
  let grip = null;
  drawing.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;                    // the plain wheel scrolls the page
    event.preventDefault();
    zoom(event.deltaY < 0 ? STEP : 1 / STEP);
  });
  drawing.addEventListener("pointerdown", (event) => {
    if (!event.target.closest("a, [role=button]")) grip = { x: event.clientX - view.x, y: event.clientY - view.y };
  });
  drawing.addEventListener("pointermove", (event) => {
    if (!grip) return;
    Object.assign(view, { x: event.clientX - grip.x, y: event.clientY - grip.y });
    apply();
  });
  for (const end of ["pointerup", "pointerleave"]) drawing.addEventListener(end, () => { grip = null; });
  apply();
  const button = (label, name, act) => {
    const made = el("button", { type: "button", "aria-label": name, title: name }, label);
    made.addEventListener("click", act);
    return made;
  };
  return el("span", { class: "tools" }, button("−", "Zoom out", () => zoom(1 / STEP)), button("+", "Zoom in", () => zoom(STEP)),
    button("Fit", "Fit the drawing to the panel", fit));
}
