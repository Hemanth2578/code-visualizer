// Tree view: objects linked by left/right are drawn as a binary tree, objects
// linked by next as a chain. A node is marked when another variable in the
// current step (node, cur, ...) holds that same node.

import { isObj } from "../binding.js";
import { formatValue } from "./generic.js";

const SVG = "http://www.w3.org/2000/svg";
const LABEL_KEYS = ["val", "value", "key", "data", "item"];
const RADIUS = 18;
const STEP_X = 46;
const STEP_Y = 64;
const CHAIN_X = 78;
const PAD = 26;
const MATCH_LIMIT = 300; // above this many nodes, variables are not matched to nodes

const states = new WeakMap(); // container -> DOM kept between steps

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const key in attrs) node.setAttribute(key, attrs[key]);
  if (text !== undefined) node.textContent = text;
  return node;
}

function el(tag, className) {
  const node = document.createElement(tag);
  node.className = className;
  return node;
}

function labelOf(snapshot) {
  for (const key of LABEL_KEYS) {
    if (Object.hasOwn(snapshot.v, key)) return formatValue(snapshot.v[key]);
  }
  for (const key in snapshot.v) {
    const value = snapshot.v[key];
    if (value === null || typeof value !== "object" || value.t === "num") return formatValue(value);
  }
  return snapshot.cls;
}

/** A drawable node for a snapshot: a real object, or a stub for a cut-off or cyclic link. */
function model(snapshot) {
  if (isObj(snapshot)) return { snapshot, label: labelOf(snapshot), stub: false, vars: [] };
  if (snapshot !== null && typeof snapshot === "object") {
    return { snapshot, label: snapshot.t === "cycle" ? "↺" : "…", stub: true, vars: [] };
  }
  return null;
}

function build(container) {
  const root = el("div", "tree-view");
  const note = el("p", "view-note");
  const scroll = el("div", "tree-scroll");
  const drawing = svg("svg", { class: "linked" });
  scroll.append(drawing);
  root.append(note, scroll);
  container.replaceChildren(root);
  const state = { root, note, svg: drawing };
  states.set(container, state);
  return state;
}

/** Which other variables in this step hold exactly this node. */
function markVariables(nodes, event, boundNames) {
  if (nodes.length > MATCH_LIMIT) return;
  const holders = new Map(); // serialized node -> variable names
  for (const scope of [event.locals, event.globals]) {
    if (!scope) continue;
    for (const name in scope) {
      if (boundNames.includes(name) || !isObj(scope[name])) continue;
      const key = JSON.stringify(scope[name]);
      const names = holders.get(key);
      if (!names) holders.set(key, [name]);
      else if (!names.includes(name)) names.push(name);
    }
  }
  if (holders.size === 0) return;
  for (const node of nodes) {
    if (node.stub) continue;
    const names = holders.get(JSON.stringify(node.snapshot));
    if (names) node.vars = names;
  }
}

function drawNode(layer, node) {
  const marked = node.vars.length > 0;
  const group = svg("g", {
    class: node.stub ? "tnode stub" : marked ? "tnode current" : "tnode",
    transform: `translate(${node.x},${node.y})`,
  });
  group.append(svg("title", {}, marked ? `${node.label} (${node.vars.join(", ")})` : node.label));
  group.append(svg("circle", { r: RADIUS }));
  group.append(
    svg("text", { y: 4, "text-anchor": "middle" }, node.label.length > 5 ? `${node.label.slice(0, 4)}…` : node.label),
  );
  layer.append(group);
  if (marked) {
    layer.append(svg("text", { x: node.x, y: node.y + RADIUS + 14, "text-anchor": "middle", class: "tvar" }, node.vars.join(", ")));
  }
}

function drawTree(state, rootSnapshot, event, boundNames) {
  const nodes = [];
  const links = [];
  let column = 0;
  let maxDepth = 0;
  // In-order placement: a left child sits left of its parent, a right child right of it.
  const place = (snapshot, depth, parent) => {
    const node = model(snapshot);
    if (!node) return;
    if (!node.stub) place(snapshot.v.left ?? null, depth + 1, node);
    node.x = PAD + column++ * STEP_X;
    node.y = PAD + depth * STEP_Y;
    if (depth > maxDepth) maxDepth = depth;
    nodes.push(node);
    if (parent) links.push([parent, node]);
    if (!node.stub) place(snapshot.v.right ?? null, depth + 1, node);
  };
  place(rootSnapshot, 0, null);
  markVariables(nodes, event, boundNames);

  const edgeLayer = svg("g");
  const nodeLayer = svg("g");
  for (const [parent, child] of links) {
    edgeLayer.append(svg("line", { x1: parent.x, y1: parent.y, x2: child.x, y2: child.y, class: "tedge" }));
  }
  for (const node of nodes) drawNode(nodeLayer, node);
  const width = PAD * 2 + Math.max(0, column - 1) * STEP_X;
  const height = PAD * 2 + maxDepth * STEP_Y + 18;
  state.svg.setAttribute("width", width);
  state.svg.setAttribute("height", height);
  state.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  state.svg.replaceChildren(edgeLayer, nodeLayer);
}

function drawChain(state, head, event, boundNames) {
  const nodes = [];
  for (let snapshot = head; ; snapshot = snapshot.v.next ?? null) {
    const node = model(snapshot);
    if (!node) break;
    node.x = PAD + nodes.length * CHAIN_X;
    node.y = PAD;
    nodes.push(node);
    if (node.stub) break;
  }
  markVariables(nodes, event, boundNames);

  const defs = svg("defs");
  const arrow = svg("marker", { id: "cv-link-arrow", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto" });
  arrow.append(svg("path", { d: "M0 0L10 5L0 10z", class: "cv-arrow" }));
  defs.append(arrow);
  const edgeLayer = svg("g");
  const nodeLayer = svg("g");
  nodes.forEach((node, i) => {
    const last = i === nodes.length - 1;
    if (!last || !node.stub) {
      edgeLayer.append(
        svg("line", {
          x1: node.x + RADIUS,
          y1: node.y,
          x2: node.x + CHAIN_X - RADIUS - (last ? 14 : 2),
          y2: node.y,
          class: "tedge",
          "marker-end": "url(#cv-link-arrow)",
        }),
      );
    }
    drawNode(nodeLayer, node);
  });
  const end = nodes[nodes.length - 1];
  if (!end.stub) {
    nodeLayer.append(svg("text", { x: end.x + CHAIN_X - 8, y: end.y + 4, "text-anchor": "middle", class: "tnull" }, "None"));
  }
  const width = PAD * 2 + nodes.length * CHAIN_X;
  const height = PAD * 2 + 22;
  state.svg.setAttribute("width", width);
  state.svg.setAttribute("height", height);
  state.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  state.svg.replaceChildren(defs, edgeLayer, nodeLayer);
}

/**
 * ctx: { name, names, value, stale, event }
 * `value` is the bound root or head to draw, or undefined when it does not exist yet.
 */
export function renderTreeView(container, ctx) {
  let state = states.get(container);
  if (!state || container.firstElementChild !== state.root) state = build(container);

  state.root.className = ctx.stale ? "tree-view out-of-scope" : "tree-view";
  if (!isObj(ctx.value)) {
    state.svg.replaceChildren();
    state.svg.setAttribute("width", 0);
    state.svg.setAttribute("height", 0);
    state.svg.removeAttribute("viewBox");
    state.note.textContent = `${ctx.name} is empty or does not exist yet at this step.`;
    return;
  }
  state.note.textContent = ctx.stale ? `${ctx.name} is not in scope at this step. Showing its last state.` : "";

  const isTree = Object.hasOwn(ctx.value.v, "left") || Object.hasOwn(ctx.value.v, "right");
  if (isTree) drawTree(state, ctx.value, ctx.event, ctx.names);
  else drawChain(state, ctx.value, ctx.event, ctx.names);
}
