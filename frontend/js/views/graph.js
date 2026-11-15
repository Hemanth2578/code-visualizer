// Graph view: nodes on a circle, drawn from an adjacency structure or an edge
// list. Node colours come from the run's own variables:
//   current   the variable the code uses to subscript the graph (graph[node])
//   next      the loop variable over a node's neighbours (for nxt in graph[node])
//   frontier  a queue, stack or heap variable
//   visited   a visited or seen variable
// Distances are shown next to nodes when a dist variable exists.

import { idKey, isScalar, isSeq, neighborId, numberOf, resolveValue, subscriptIdents } from "../binding.js";
import { formatValue } from "./generic.js";

const SVG = "http://www.w3.org/2000/svg";
const VISITED = ["visited", "seen", "explored", "done", "used", "in_mst", "in_tree"];
const FRONTIER = ["queue", "q", "stack", "heap", "pq", "frontier", "dq"];
const DISTANCES = ["dist", "distance", "distances", "cost"];
const CHOSEN = ["mst", "tree_edges"];
const LEGEND = [
  ["current", "current"],
  ["next", "neighbour being examined"],
  ["frontier", "in the queue, stack or heap"],
  ["visited", "visited"],
];

const states = new WeakMap(); // container -> DOM kept between steps

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const key in attrs) node.setAttribute(key, attrs[key]);
  if (text !== undefined) node.textContent = text;
  return node;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** Which variables play which part, read once from the code. */
export function graphRoles(source, names) {
  const alt = names.join("|");
  const next = new Set();
  const neighbourLoop = new RegExp(`for\\s+([A-Za-z_]\\w*)(?:\\s*,\\s*[A-Za-z_]\\w*)*\\s+in\\s+(?:${alt})\\s*\\[`, "g");
  for (const [, variable] of source.matchAll(neighbourLoop)) next.add(variable);
  const edge = [];
  const edgeLoop = new RegExp(
    `for\\s+([A-Za-z_]\\w*)\\s*,\\s*([A-Za-z_]\\w*)(?:\\s*,\\s*[A-Za-z_]\\w*)?\\s+in\\s+[^:\\n]*\\b(?:${alt})\\b`,
    "g",
  );
  for (const [, from, to] of source.matchAll(edgeLoop)) edge.push([from, to]);
  return { current: [...subscriptIdents(source, names)], next: [...next], edge };
}

/** Nodes and edges of an adjacency dict, a list of neighbour lists, or an edge list. */
function readGraph(value, kind) {
  const nodes = new Map(); // key -> label
  const edges = [];
  const add = (id) => {
    const key = idKey(id);
    if (!nodes.has(key)) nodes.set(key, typeof id === "string" ? id : formatValue(id));
    return key;
  };
  const weight = (x) => (x === undefined ? null : formatValue(x));
  if (kind === "edges") {
    const rows = value.v;
    const ids = rows.flatMap((row) => [row.v[0], row.v[1]]);
    if (ids.every((id) => numberOf(id) !== null)) {
      for (const id of [...new Set(ids.map(numberOf))].sort((a, b) => a - b)) add(id);
    }
    for (const row of rows) edges.push({ a: add(row.v[0]), b: add(row.v[1]), w: weight(row.v[2]) });
  } else if (value.t === "dict") {
    for (const [key] of value.v) add(key);
    for (const [key, neighbors] of value.v) {
      for (const n of neighbors.v) {
        edges.push({ a: idKey(key), b: add(neighborId(n)), w: isScalar(n) ? null : weight(n.v[1]) });
      }
    }
  } else {
    value.v.forEach((_, i) => add(i));
    value.v.forEach((neighbors, i) => {
      for (const n of neighbors.v) {
        edges.push({ a: idKey(i), b: add(neighborId(n)), w: isScalar(n) ? null : weight(n.v[1]) });
      }
    });
  }
  return { nodes, edges };
}

const truthy = (x) => !(x === false || x === 0 || x === null);

/** Node keys named by a collection: a set or list of ids, a list of flags per node, or a dict of flags. */
function keysIn(value, nodeCount) {
  const keys = new Set();
  if (value === undefined || value === null || typeof value !== "object") return keys;
  if (value.t === "dict") {
    for (const [key, flag] of value.v) if (isScalar(key) && truthy(flag)) keys.add(idKey(key));
  } else if (isSeq(value)) {
    const items = value.v;
    const flags =
      value.t === "list" &&
      items.length === nodeCount &&
      items.every((x) => typeof x === "boolean" || x === 0 || x === 1);
    if (flags) items.forEach((x, i) => truthy(x) && keys.add(idKey(i)));
    else {
      for (const x of items) {
        // Heap entries are tuples with the node last, as in (distance, node).
        const id = isScalar(x) ? x : isSeq(x) && x.v.length ? x.v[x.v.length - 1] : undefined;
        if (id !== undefined && id !== null && isScalar(id)) keys.add(idKey(id));
      }
    }
  }
  return keys;
}

function firstDefined(event, names) {
  for (const name of names) {
    const value = resolveValue(event, name);
    if (value !== undefined) return value;
  }
  return undefined;
}

function nodeVariable(event, names, nodes) {
  for (const name of names) {
    const value = resolveValue(event, name);
    if (value === undefined || value === null || typeof value === "boolean" || !isScalar(value)) continue;
    const key = idKey(value);
    if (nodes.has(key)) return key;
  }
  return null;
}

function distances(event) {
  const labels = new Map();
  const value = firstDefined(event, DISTANCES);
  if (value === undefined || value === null || typeof value !== "object") return labels;
  if (value.t === "dict") for (const [key, d] of value.v) labels.set(idKey(key), formatValue(d));
  else if (value.t === "list") value.v.forEach((d, i) => labels.set(idKey(i), formatValue(d)));
  return labels;
}

function build(container) {
  const root = el("div", "graph-view");
  const note = el("p", "view-note");
  const scroll = el("div", "graph-scroll");
  const drawing = svg("svg", { class: "graph" });
  scroll.append(drawing);
  const legend = el("div", "legend");
  for (const [className, text] of LEGEND) {
    const item = el("span", "legend-item");
    item.append(el("span", `swatch ${className}`), text);
    legend.append(item);
  }
  root.append(note, scroll, legend);
  container.replaceChildren(root);
  const state = { root, note, svg: drawing };
  states.set(container, state);
  return state;
}

function marker(id) {
  const m = svg("marker", { id, viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" });
  m.append(svg("path", { d: "M0 0L10 5L0 10z", class: id }));
  return m;
}

/**
 * ctx: { name, value, stale, kind, layout, event, roles, undirected }
 * `value` is the bound graph to draw, or undefined when it does not exist yet.
 * `layout` is the graph's final value, so nodes keep their place for the whole run.
 */
export function renderGraphView(container, ctx) {
  let state = states.get(container);
  if (!state || container.firstElementChild !== state.root) state = build(container);

  state.root.className = ctx.stale ? "graph-view out-of-scope" : "graph-view";
  if (!ctx.value) {
    state.svg.replaceChildren();
    state.svg.removeAttribute("viewBox");
    state.note.textContent = `${ctx.name} does not exist yet at this step.`;
    return;
  }
  state.note.textContent = ctx.stale ? `${ctx.name} is not in scope at this step. Showing its last state.` : "";

  const { nodes: placed } = readGraph(ctx.layout ?? ctx.value, ctx.kind);
  const { nodes, edges } = readGraph(ctx.value, ctx.kind);
  for (const [key, label] of nodes) if (!placed.has(key)) placed.set(key, label);

  // Layout: evenly spaced on a circle, first node at the top.
  const count = placed.size;
  const radius = Math.max(70, Math.min(230, count * 24));
  const nodeRadius = count > 24 ? 11 : 17;
  const margin = nodeRadius + 34;
  const size = 2 * (radius + margin);
  const centre = size / 2;
  const position = new Map();
  [...placed.keys()].forEach((key, i) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * i) / count;
    position.set(key, { x: centre + radius * Math.cos(angle), y: centre + radius * Math.sin(angle), angle });
  });

  // What the run's variables say about each node at this step.
  const event = ctx.event;
  const live = !ctx.stale;
  const visited = live ? keysIn(firstDefined(event, VISITED), count) : new Set();
  const frontier = live ? keysIn(firstDefined(event, FRONTIER), count) : new Set();
  const labels = live ? distances(event) : new Map();
  let current = null;
  let next = null;
  if (live && ctx.kind === "edges") {
    for (const [from, to] of ctx.roles.edge) {
      const a = nodeVariable(event, [from], nodes);
      const b = nodeVariable(event, [to], nodes);
      if (a !== null && b !== null) {
        current = a;
        next = b;
        break;
      }
    }
  } else if (live) {
    current = nodeVariable(event, ctx.roles.current, nodes);
    next = current === null ? null : nodeVariable(event, ctx.roles.next, nodes);
    if (next === current) next = null;
  }
  const chosen = new Set();
  const picked = live ? firstDefined(event, CHOSEN) : undefined;
  if (isSeq(picked)) {
    for (const row of picked.v) {
      if (isSeq(row) && row.v.length >= 2) {
        chosen.add(`${idKey(row.v[0])}|${idKey(row.v[1])}`);
        chosen.add(`${idKey(row.v[1])}|${idKey(row.v[0])}`);
      }
    }
  }

  // An adjacency structure where every edge has its mirror image is undirected.
  const present = new Set(edges.map((e) => `${e.a}|${e.b}|${e.w}`));
  const undirected =
    ctx.undirected || (ctx.kind === "adj" && edges.length > 0 && edges.every((e) => present.has(`${e.b}|${e.a}|${e.w}`)));

  const edgeLayer = svg("g");
  const labelLayer = svg("g");
  const nodeLayer = svg("g");
  const drawn = new Set();
  for (const edge of edges) {
    if (edge.a === edge.b) continue;
    const pair = undirected && edge.a > edge.b ? `${edge.b}|${edge.a}` : `${edge.a}|${edge.b}`;
    if (drawn.has(pair)) continue;
    drawn.add(pair);
    const from = position.get(edge.a);
    const to = position.get(edge.b);
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const length = Math.hypot(dx, dy) || 1;
    const ux = dx / length;
    const uy = dy / length;
    const active =
      current !== null && next !== null && ((edge.a === current && edge.b === next) || (undirected && edge.a === next && edge.b === current));
    const kind = active ? "active" : chosen.has(`${edge.a}|${edge.b}`) ? "chosen" : "";
    const line = svg("line", {
      x1: from.x + ux * nodeRadius,
      y1: from.y + uy * nodeRadius,
      x2: to.x - ux * (nodeRadius + (undirected ? 0 : 2)),
      y2: to.y - uy * (nodeRadius + (undirected ? 0 : 2)),
      class: kind ? `gedge ${kind}` : "gedge",
    });
    if (!undirected) line.setAttribute("marker-end", `url(#cv-arrow${kind ? `-${kind}` : ""})`);
    edgeLayer.append(line);
    if (edge.w !== null) {
      const t = undirected ? 0.5 : 0.36;
      labelLayer.append(
        svg("text", { x: from.x + dx * t, y: from.y + dy * t + 4, "text-anchor": "middle", class: "gweight" }, edge.w),
      );
    }
  }

  for (const [key, label] of placed) {
    if (!nodes.has(key)) continue;
    const { x, y, angle } = position.get(key);
    const role =
      key === current ? "current" : key === next ? "next" : frontier.has(key) ? "frontier" : visited.has(key) ? "visited" : "";
    const group = svg("g", { class: role ? `gnode ${role}` : "gnode", transform: `translate(${x},${y})` });
    group.append(svg("title", {}, role ? `${label}: ${role}` : label));
    group.append(svg("circle", { r: nodeRadius }));
    group.append(svg("text", { y: 5, "text-anchor": "middle" }, label.length > 4 ? `${label.slice(0, 3)}…` : label));
    nodeLayer.append(group);
    if (labels.has(key)) {
      const out = nodeRadius + 15;
      labelLayer.append(
        svg(
          "text",
          { x: x + out * Math.cos(angle), y: y + out * Math.sin(angle) + 4, "text-anchor": "middle", class: "gdist" },
          labels.get(key),
        ),
      );
    }
  }

  const defs = svg("defs");
  defs.append(marker("cv-arrow"), marker("cv-arrow-active"), marker("cv-arrow-chosen"));
  // No fixed size: the drawing scales to fit the view through its viewBox.
  state.svg.setAttribute("viewBox", `0 0 ${size} ${size}`);
  state.svg.replaceChildren(defs, edgeLayer, labelLayer, nodeLayer);
}
