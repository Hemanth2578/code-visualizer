// Table view: a grid for a list of lists, or one row for a flat list.
// Cells written at the current step flash; the current cell is outlined.

import { formatValue } from "./generic.js";

const states = new WeakMap(); // container -> DOM kept between steps

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function build(container) {
  const root = el("div", "table-view");
  const note = el("p", "view-note");
  const scroll = el("div", "grid-scroll");
  const table = el("table", "grid");
  scroll.append(table);
  root.append(note, scroll);
  container.replaceChildren(root);
  const state = { root, note, table, shape: "", cells: [], marked: [] };
  states.set(container, state);
  return state;
}

const isList = (x) => x !== null && typeof x === "object" && x.t === "list";

function rebuild(state, rows, columns, twoD) {
  const head = el("tr");
  head.append(el("th", "corner"));
  for (let c = 0; c < columns; c++) head.append(el("th", "", String(c)));
  const body = [head];
  state.cells = rows.map((_, r) => {
    const tr = el("tr");
    tr.append(el("th", "", twoD ? String(r) : ""));
    const cells = [];
    for (let c = 0; c < columns; c++) {
      const td = el("td");
      tr.append(td);
      cells.push(td);
    }
    body.push(tr);
    return cells;
  });
  state.table.replaceChildren(...body);
  state.marked = [];
}

/**
 * ctx: { name, value, changes, stale, cell }
 * `value` is the bound list to draw, or undefined when it does not exist yet.
 * `stale` means the list is not visible at this step and `value` is its last state.
 * `cell` is the current cell as [row, col] (or [col] for a flat list), or null.
 */
export function renderTableView(container, ctx) {
  let state = states.get(container);
  if (!state || container.firstElementChild !== state.root) state = build(container);

  const { value } = ctx;
  state.root.classList.toggle("out-of-scope", ctx.stale);
  if (!value) {
    state.table.replaceChildren();
    state.shape = "";
    state.cells = [];
    state.marked = [];
    state.note.textContent = `${ctx.name} does not exist yet at this step.`;
    return;
  }

  const twoD = value.v.length > 0 && value.v.every(isList);
  const rows = twoD ? value.v.map((row) => row.v) : [value.v];
  const columns = rows.reduce((max, row) => Math.max(max, row.length), 0);
  const shape = `${twoD}:${rows.length}x${columns}`;
  if (shape !== state.shape) {
    rebuild(state, rows, columns, twoD);
    state.shape = shape;
  }

  const hiddenRows = twoD ? value.len - rows.length : 0;
  const hiddenColumns = twoD ? Math.max(0, ...value.v.map((row) => row.len - row.v.length)) : value.len - value.v.length;
  const notes = [];
  if (hiddenRows > 0) notes.push(`${hiddenRows} more rows`);
  if (hiddenColumns > 0) notes.push(`${hiddenColumns} more columns`);
  if (ctx.stale) state.note.textContent = `${ctx.name} is not in scope at this step. Showing its last state.`;
  else state.note.textContent = notes.length ? `Not shown: ${notes.join(", ")}.` : "";

  for (const td of state.marked) {
    td.classList.remove("written", "current");
    if (td.classList.length === 0) td.removeAttribute("class");
  }
  state.marked = [];

  rows.forEach((row, r) => {
    const cells = state.cells[r];
    for (let c = 0; c < columns; c++) {
      const text = c < row.length ? formatValue(row[c]) : "";
      if (cells[c].textContent !== text) cells[c].textContent = text;
    }
  });

  const mark = (r, c, className) => {
    const td = state.cells[r]?.[c];
    if (!td) return null;
    td.classList.add(className);
    state.marked.push(td);
    return td;
  };

  for (const path of ctx.changes) {
    if (!twoD) mark(0, path[0], "written");
    else if (path.length === 2) mark(path[0], path[1], "written");
    else for (let c = 0; c < columns; c++) mark(path[0], c, "written");
  }

  if (ctx.cell) {
    const [r, c] = twoD ? ctx.cell : [0, ctx.cell[ctx.cell.length - 1]];
    const td = c === undefined ? null : mark(r, c, "current");
    if (td) td.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}
