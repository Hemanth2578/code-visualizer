// Recursion view: the tree of calls to the functions that recurse, built from
// call and return events. Calls appear as the run reaches them; the active
// call is highlighted and finished calls show their return value.

import { formatValue } from "./generic.js";

const SVG = "http://www.w3.org/2000/svg";
const NODE_W = 96;
const NODE_H = 28;
const GAP_X = 10;
const GAP_Y = 46;
const PAD = 22;
const LABEL_CHARS = 13;
const FULL_TREE_LIMIT = 500;

const trees = new WeakMap(); // events -> {key, nodes, roots}
const states = new WeakMap(); // container -> drawing kept between steps

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const key in attrs) node.setAttribute(key, attrs[key]);
  if (text !== undefined) node.textContent = text;
  return node;
}

const clip = (text, max) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

/** Calls to the given functions, as a forest in call order. */
export function buildCallTree(events, funcs) {
  const key = [...funcs].sort().join(",");
  const cached = trees.get(events);
  if (cached && cached.key === key) return cached;

  const nodes = [];
  const roots = [];
  const open = [];
  events.forEach((event, step) => {
    if (!funcs.has(event.func)) return;
    if (event.kind === "call") {
      const parent = open[open.length - 1] ?? null;
      const args = Object.values(event.locals).map(formatValue).join(", ");
      const node = {
        id: nodes.length,
        label: `${event.func}(${args})`,
        enter: step,
        exit: null,
        ret: undefined,
        parent,
        children: [],
        depth: open.length,
      };
      nodes.push(node);
      (parent ? parent.children : roots).push(node);
      open.push(node);
    } else if (event.kind === "return" && open.length) {
      const node = open.pop();
      node.exit = step;
      node.ret = event.return_value;
    }
  });
  const tree = { key, nodes, roots };
  trees.set(events, tree);
  return tree;
}

/** Tidy layout: leaves left to right, each parent centred over its children. */
function layout(roots, childrenOf) {
  const position = new Map();
  let nextLeaf = 0;
  let maxDepth = 0;
  const place = (node, depth) => {
    const children = childrenOf(node);
    let x;
    if (children.length === 0) x = nextLeaf++;
    else {
      const xs = children.map((child) => place(child, depth + 1));
      x = (xs[0] + xs[xs.length - 1]) / 2;
    }
    position.set(node, { x: PAD + x * (NODE_W + GAP_X), y: PAD + depth * (NODE_H + GAP_Y) });
    if (depth > maxDepth) maxDepth = depth;
    return x;
  };
  for (const root of roots) place(root, 0);
  return {
    position,
    width: PAD * 2 + Math.max(1, nextLeaf) * (NODE_W + GAP_X) - GAP_X,
    height: PAD * 2 + (maxDepth + 1) * NODE_H + maxDepth * GAP_Y,
  };
}

function draw(state, roots, childrenOf, onJump) {
  const { position, width, height } = layout(roots, childrenOf);
  const edges = svg("g");
  const boxes = svg("g");
  state.parts = new Map();
  const add = (node) => {
    const { x, y } = position.get(node);
    const group = svg("g", { transform: `translate(${x},${y})`, tabindex: "0", role: "button" });
    group.append(svg("title", {}, node.label));
    group.append(svg("rect", { width: NODE_W, height: NODE_H, rx: 6 }));
    group.append(svg("text", { x: NODE_W / 2, y: NODE_H / 2 + 4, "text-anchor": "middle" }, clip(node.label, LABEL_CHARS)));
    group.addEventListener("click", () => onJump(node.enter));
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter") onJump(node.enter);
    });
    boxes.append(group);
    const part = { group, edge: null, ret: null, state: "" };
    if (node.parent && position.has(node.parent)) {
      const from = position.get(node.parent);
      const x1 = from.x + NODE_W / 2;
      const y1 = from.y + NODE_H;
      const x2 = x + NODE_W / 2;
      part.edge = svg("line", { x1, y1, x2, y2: y, class: "edge" });
      part.ret = svg("text", { x: (x1 + x2) / 2, y: (y1 + y) / 2 + 4, "text-anchor": "middle", class: "ret" });
      edges.append(part.edge, part.ret);
    } else {
      // A top-level call has no edge: its return value goes above the box.
      part.ret = svg("text", { x: x + NODE_W / 2, y: y - 6, "text-anchor": "middle", class: "ret" });
      edges.append(part.ret);
    }
    state.parts.set(node, part);
    for (const child of childrenOf(node)) add(child);
  };
  for (const root of roots) add(root);
  state.svg.setAttribute("width", width);
  state.svg.setAttribute("height", height);
  state.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  state.svg.replaceChildren(edges, boxes);
}

function build(container) {
  const root = document.createElement("div");
  root.className = "recursion-view";
  const note = document.createElement("p");
  note.className = "view-note";
  const scroll = document.createElement("div");
  scroll.className = "tree-scroll";
  const drawing = svg("svg", { class: "call-tree" });
  scroll.append(drawing);
  root.append(note, scroll);
  container.replaceChildren(root);
  const state = { root, note, svg: drawing, tree: null, parts: new Map(), current: null };
  states.set(container, state);
  return state;
}

function update(state, index) {
  let current = null;
  for (const [node, part] of state.parts) {
    let next;
    if (node.enter > index) next = "future";
    else if (node.exit !== null && node.exit < index) next = "done";
    else {
      next = "open";
      if (!current || node.enter > current.enter) current = node;
    }
    part.next = next;
  }
  for (const [node, part] of state.parts) {
    const className = node === current ? "rnode current" : `rnode ${part.next}`;
    if (className !== part.state) {
      part.group.setAttribute("class", className);
      part.state = className;
    }
    if (part.edge) part.edge.style.display = part.next === "future" ? "none" : "";
    const returned = node.exit !== null && node.exit <= index;
    const text = returned ? `↑ ${clip(formatValue(node.ret ?? null), 12)}` : "";
    if (text !== part.retText) {
      part.ret.textContent = text;
      part.retText = text;
    }
  }
  if (current && current !== state.current) {
    state.parts.get(current).group.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  state.current = current;
}

/** ctx: { events, index, funcs: Set of recursive function names, onJump(step) } */
export function renderRecursionView(container, ctx) {
  let state = states.get(container);
  if (!state || container.firstElementChild !== state.root) state = build(container);

  const tree = buildCallTree(ctx.events, ctx.funcs);
  if (tree.nodes.length <= FULL_TREE_LIMIT) {
    if (state.tree !== tree) {
      draw(state, tree.roots, (node) => node.children, ctx.onJump);
      state.tree = tree;
      state.current = null;
      state.note.textContent = "";
    }
    update(state, ctx.index);
    return;
  }

  // Large tree: draw only the active call path and the direct children of each call on it.
  const started = (node) => node.enter <= ctx.index;
  let active = null;
  for (const node of tree.nodes) {
    if (!started(node)) break;
    if (node.exit === null || node.exit >= ctx.index) active = node;
  }
  const onPath = new Set();
  for (let node = active; node; node = node.parent) onPath.add(node);
  const childrenOf = (node) => (onPath.has(node) ? node.children.filter(started) : []);
  draw(state, tree.roots.filter(started), childrenOf, ctx.onJump);
  state.tree = null;
  state.current = null;
  state.note.textContent = `${tree.nodes.length} calls: showing the active call path and the calls made from it.`;
  update(state, ctx.index);
}
