// Decides what to draw: which view, and which variable it is bound to.
// Pure functions over the event list; no DOM access.
//
// With no algorithm selected:
//   1. linked objects (left/right or next)    -> tree (the largest structure)
//   2. otherwise an adjacency structure       -> graph
//      (a dict of neighbour lists, or a list of neighbour lists that the code
//      loops over as `for x in name[...]`)
//   3. otherwise a rectangular list of lists  -> table
//   4. otherwise a list of numbers            -> array (the one with the most writes)
//   5. otherwise, if a function calls itself  -> recursion
//   6. otherwise                              -> generic
// With an algorithm selected: the catalog entry's view, bound to the first of
// its hinted variable names that fits, falling back to the rules above.

const DEFAULT_POINTERS = ["i", "j", "lo", "hi", "mid", "l", "r"];
const SUBSCRIPT = /([A-Za-z_]\w*)\s*\[([^\[\]]*)\]/g;
const IDENT = /[A-Za-z_]\w*/g;
const SEQUENCES = new Set(["list", "tuple", "set", "deque"]);

const isObject = (x) => x !== null && typeof x === "object";
const isList = (x) => isObject(x) && x.t === "list";
const isListLike = (x) => isObject(x) && (x.t === "list" || x.t === "deque");
const isDict = (x) => isObject(x) && x.t === "dict";
export const isObj = (x) => isObject(x) && x.t === "obj";
const LINKS = ["left", "right", "next"];

/** How many objects a linked structure holds, following left, right and next. */
export function countLinked(root) {
  let count = 0;
  const pending = [root];
  while (pending.length) {
    const node = pending.pop();
    if (!isObj(node)) continue;
    count++;
    for (const link of LINKS) if (Object.hasOwn(node.v, link)) pending.push(node.v[link]);
  }
  return count;
}
export const isSeq = (x) => isObject(x) && SEQUENCES.has(x.t);
export const isScalar = (x) => !isObject(x) || x.t === "num";

/** The numeric value of a serialized number, or null. Booleans are not numbers. */
export function numberOf(x) {
  if (typeof x === "number") return x;
  if (isObject(x) && x.t === "num") {
    const n = Number(x.v);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

/** A stable key for a graph node id, so 1 and "1" stay distinct. */
export function idKey(x) {
  return typeof x === "string" ? `s${x}` : `n${numberOf(x)}`;
}

/** A neighbour entry is a node id, or a (node id, weight) pair. */
const isPair = (x) => isSeq(x) && x.v.length === 2 && isScalar(x.v[0]) && isScalar(x.v[1]);
const isNeighbors = (x) => isSeq(x) && x.v.every((n) => isScalar(n) || isPair(n));
export const neighborId = (x) => (isScalar(x) ? x : x.v[0]);
const isEdge = (x) => isSeq(x) && (x.v.length === 2 || x.v.length === 3) && x.v.every(isScalar);

/** A variable's value at one step: the current frame's locals, then the globals. */
export function resolveValue(event, name) {
  if (Object.hasOwn(event.locals, name)) return event.locals[name];
  if (event.globals && Object.hasOwn(event.globals, name)) return event.globals[name];
  return undefined;
}

function classify(vars, name, value, step) {
  // None says nothing about what a name will hold: `root = None` comes before the tree.
  if (value === null) return;
  let v = vars.get(name);
  if (!v) {
    v = {
      name,
      firstStep: step,
      writes: 0,
      kind: null, // "list" (also a deque), "dict" or "obj"
      valid: true, // false once the name holds anything else
      nonEmpty: false,
      scalars: true, // list of scalars
      numeric: true, // list of numbers
      grid: true, // rectangular list of lists of scalars
      rows: true, // list of lists of scalars, of any lengths
      adj: true, // neighbour lists per node
      edges: true, // list of (u, v) or (u, v, w)
      linked: true, // object with left/right or next
      last: null,
      graph: null, // "adj", "edges" or null; set at the end of the pass
    };
    vars.set(name, v);
  }
  if (!v.valid) return;
  const kind = isListLike(value) ? "list" : isDict(value) ? "dict" : isObj(value) ? "obj" : null;
  if (kind === null || (v.kind !== null && v.kind !== kind)) {
    v.valid = false;
    return;
  }
  v.kind = kind;
  v.last = value;
  if (kind === "obj") {
    v.nonEmpty = true;
    if (v.linked && !LINKS.some((link) => Object.hasOwn(value.v, link))) v.linked = false;
    return;
  }
  const items = value.v;
  if (items.length === 0) return;
  v.nonEmpty = true;

  if (kind === "dict") {
    if (v.adj && !items.every(([key, neighbors]) => isScalar(key) && isNeighbors(neighbors))) v.adj = false;
    return;
  }

  if (v.scalars) {
    for (const x of items) {
      if (!isScalar(x)) {
        v.scalars = false;
        v.numeric = false;
        break;
      }
      if (v.numeric && numberOf(x) === null) v.numeric = false;
    }
  }
  if (v.grid) {
    const width = isList(items[0]) ? items[0].v.length : 0;
    if (width === 0) v.grid = false;
    else {
      for (const row of items) {
        if (!isList(row) || row.v.length !== width || !row.v.every(isScalar)) {
          v.grid = false;
          break;
        }
      }
    }
  }
  if (v.rows && !items.every((row) => isList(row) && row.v.every(isScalar))) v.rows = false;
  if (v.adj && !items.every((row) => isList(row) && isNeighbors(row))) v.adj = false;
  if (v.edges && !items.every(isEdge)) v.edges = false;
}

/** Whether a variable describes a graph, judged on its final value. */
function graphKind(v) {
  if (!v.valid || !v.nonEmpty) return null;
  const items = v.last.v;
  if (v.kind === "dict") {
    if (!v.adj) return null;
    const keys = new Set(items.map(([key]) => idKey(key)));
    const closed = items.every(([, neighbors]) => neighbors.v.every((n) => keys.has(idKey(neighborId(n)))));
    return closed ? "adj" : null;
  }
  if (v.adj && !v.grid && !v.scalars) {
    const count = v.last.len;
    const valid = (n) => {
      const id = numberOf(neighborId(n));
      return Number.isInteger(id) && id >= 0 && id < count;
    };
    if (items.every((row) => row.v.every(valid))) return "adj";
  }
  return v.edges ? "edges" : null;
}

/** One pass over a run: what each variable can feed, and which functions recurse. */
export function analyze(events) {
  const vars = new Map();
  const recursive = new Set();
  events.forEach((event, step) => {
    for (const name in event.locals) classify(vars, name, event.locals[name], step);
    if (event.globals) for (const name in event.globals) classify(vars, name, event.globals[name], step);
    for (const name in event.changes) {
      const v = vars.get(name);
      if (v) v.writes += event.changes[name].length;
    }
    if (event.kind === "call") {
      let depth = 0;
      for (const frame of event.stack) if (frame.func === event.func) depth++;
      if (depth > 1) recursive.add(event.func);
    }
  });
  for (const v of vars.values()) v.graph = graphKind(v);
  return { vars, recursive };
}

const usable = (v) => v.valid && v.nonEmpty;
const canArray = (v) => usable(v) && v.kind === "list" && v.scalars;
const canTable = (v) => usable(v) && v.kind === "list" && (v.grid || v.scalars || v.rows);
const canGraph = (v) => usable(v) && v.graph !== null;
const canTree = (v) => usable(v) && v.kind === "obj" && v.linked;
const FITS = { array: canArray, table: canTable, graph: canGraph, tree: canTree };

function best(candidates) {
  return candidates.sort((a, b) => b.writes - a.writes || a.firstStep - b.firstStep)[0];
}

function autoBinding({ vars, recursive }, source) {
  const all = [...vars.values()];
  const trees = all
    .filter(canTree)
    .map((v) => ({ v, size: countLinked(v.last) }))
    .sort((a, b) => b.size - a.size || a.v.firstStep - b.v.firstStep);
  if (trees.length) return { view: "tree", name: trees[0].v.name };
  const loopsOver = (name) => new RegExp(`\\bin\\s+${name}\\s*\\[`).test(source);
  const graph = best(all.filter((v) => canGraph(v) && v.graph === "adj" && (v.kind === "dict" || loopsOver(v.name))));
  if (graph) return { view: "graph", name: graph.name };
  const grid = best(all.filter((v) => usable(v) && v.kind === "list" && v.grid));
  if (grid) return { view: "table", name: grid.name };
  const numbers = best(all.filter((v) => canArray(v) && v.numeric));
  if (numbers) return { view: "array", name: numbers.name };
  if (recursive.size > 0) return { view: "recursion", name: null };
  return { view: "generic", name: null };
}

/** The binding to use when the user has not chosen one by hand. */
export function chooseBinding(analysis, algorithm, source) {
  const auto = autoBinding(analysis, source);
  if (!algorithm) return auto;
  if (algorithm.view === "recursion") {
    return analysis.recursive.size > 0 ? { view: "recursion", name: null } : auto;
  }
  const fits = FITS[algorithm.view];
  for (const hint of algorithm.var_hints) {
    const v = analysis.vars.get(hint);
    if (v && fits(v)) return { view: algorithm.view, name: hint };
  }
  // No hinted name exists: keep the automatic variable, drawn the way the
  // algorithm asks when it can be (a 1D DP list as a one-row table).
  if (auto.name && algorithm.view === "table" && auto.view === "array") {
    return { view: "table", name: auto.name };
  }
  return auto;
}

/** Every binding that is valid for this run, for the manual override. */
export function bindingOptions({ vars, recursive }) {
  const options = [];
  for (const v of [...vars.values()].sort((a, b) => a.firstStep - b.firstStep)) {
    if (canTree(v)) options.push({ view: "tree", name: v.name });
    if (canGraph(v)) options.push({ view: "graph", name: v.name });
    if (canArray(v)) options.push({ view: "array", name: v.name });
    if (canTable(v)) options.push({ view: "table", name: v.name });
  }
  if (recursive.size > 0) options.push({ view: "recursion", name: null });
  options.push({ view: "generic", name: null });
  return options;
}

export function bindingLabel({ view, name }) {
  if (view === "generic") return "Generic view";
  if (view === "recursion") return "Recursion tree";
  return `${name} as ${view}`;
}

/**
 * The size of the bound variable at the end of the run, as { n, text }, or null
 * when nothing is bound. This is the "n" to compare the run's counters against.
 */
export function describeSize(variable, view) {
  if (!variable || !variable.last) return null;
  const { name, last } = variable;
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  if (variable.kind === "obj") {
    const n = countLinked(last);
    return { n, text: `${plural(n, "node")} in ${name}` };
  }
  if (view === "graph" && variable.graph) {
    let nodes;
    let edges;
    if (variable.graph === "edges") {
      edges = last.len;
      nodes = new Set(last.v.flatMap((row) => [idKey(row.v[0]), idKey(row.v[1])])).size;
    } else {
      nodes = last.len;
      const lists = variable.kind === "dict" ? last.v.map(([, neighbors]) => neighbors) : last.v;
      edges = lists.reduce((sum, neighbors) => sum + neighbors.len, 0);
    }
    return { n: nodes, text: `${plural(nodes, "node")} and ${plural(edges, "edge")} in ${name}` };
  }
  if (variable.kind === "list" && variable.grid) {
    const rows = last.len;
    const cols = last.v[0].len;
    return { n: rows * cols, text: `${rows} × ${cols} = ${rows * cols} cells in ${name}` };
  }
  return { n: last.len, text: `len(${name}) = ${last.len}` };
}

export const encodeBinding = ({ view, name }) => (name ? `${view}:${name}` : view);

export function decodeBinding(text) {
  const at = text.indexOf(":");
  return at < 0 ? { view: text, name: null } : { view: text.slice(0, at), name: text.slice(at + 1) };
}

/**
 * Other names for the same list: a function parameter it was passed as, or a
 * global it is also visible through. The bound name comes first.
 */
export function aliasesOf(events, name) {
  const names = new Set([name]);
  for (const event of events) {
    const mine = event.changes[name];
    if (mine) {
      const key = JSON.stringify(mine);
      for (const other in event.changes) {
        if (!names.has(other) && JSON.stringify(event.changes[other]) === key) names.add(other);
      }
    }
    if (event.kind === "call" && event.globals && Object.hasOwn(event.globals, name)) {
      const target = event.globals[name];
      if (!isList(target)) continue;
      let key = null;
      for (const local in event.locals) {
        const value = event.locals[local];
        if (names.has(local) || !isList(value) || value.len !== target.len) continue;
        key ??= JSON.stringify(target);
        if (JSON.stringify(value) === key) names.add(local);
      }
    }
  }
  return [...names];
}

function subscripts(source) {
  const used = new Map(); // variable -> identifiers that appear inside its brackets
  for (const [, variable, inner] of source.matchAll(SUBSCRIPT)) {
    let set = used.get(variable);
    if (!set) used.set(variable, (set = new Set()));
    for (const ident of inner.match(IDENT) ?? []) set.add(ident);
  }
  return used;
}

/** Identifiers the code uses to subscript any of the given names. */
export function subscriptIdents(source, names) {
  const out = new Set();
  for (const [variable, idents] of subscripts(source)) {
    if (names.includes(variable)) for (const ident of idents) out.add(ident);
  }
  return out;
}

/**
 * Index variables to mark on an array: every identifier the code uses to
 * subscript the bound list, plus the conventional names (i, j, lo, hi, mid,
 * l, r) unless the code only uses them to subscript a different list.
 */
export function pointerNames(source, names) {
  const mine = new Set();
  const elsewhere = new Set();
  for (const [variable, idents] of subscripts(source)) {
    const target = names.includes(variable) ? mine : elsewhere;
    for (const ident of idents) target.add(ident);
  }
  const out = new Set(mine);
  for (const name of DEFAULT_POINTERS) if (!elsewhere.has(name) || mine.has(name)) out.add(name);
  for (const name of names) out.delete(name);
  return [...out];
}

function mostCommon(counts) {
  let top = null;
  for (const [key, count] of counts) if (!top || count > top[1]) top = [key, count];
  return top ? top[0] : null;
}

/** The variables that index the bound table in the code: {row, col}, {col} for a 1D list, or null. */
export function cellPointers(source, names) {
  const pairs = new Map();
  const singles = new Map();
  for (const name of names) {
    const cell = new RegExp(`\\b${name}\\s*\\[\\s*([A-Za-z_]\\w*)\\s*\\]\\s*\\[\\s*([A-Za-z_]\\w*)\\s*\\]`, "g");
    for (const [, row, col] of source.matchAll(cell)) {
      const key = `${row},${col}`;
      pairs.set(key, (pairs.get(key) ?? 0) + 1);
    }
    const single = new RegExp(`\\b${name}\\s*\\[\\s*([A-Za-z_]\\w*)\\s*\\](?!\\s*\\[)`, "g");
    for (const [, col] of source.matchAll(single)) singles.set(col, (singles.get(col) ?? 0) + 1);
  }
  const pair = mostCommon(pairs);
  if (pair) {
    const [row, col] = pair.split(",");
    return { row, col };
  }
  const col = mostCommon(singles);
  return col ? { col } : null;
}

/** An index variable's value at one step, or null when it is not an integer. */
export function pointerIndex(event, name) {
  const value = resolveValue(event, name);
  return Number.isInteger(value) ? value : null;
}

/** The most recent index path written to the bound list at or before `index`. */
export function lastWrittenPath(events, index, names) {
  const stop = Math.max(0, index - 5000);
  for (let k = index; k >= stop; k--) {
    for (const name of names) {
      const paths = events[k].changes[name];
      if (paths && paths.length) return paths[paths.length - 1];
    }
  }
  return null;
}
