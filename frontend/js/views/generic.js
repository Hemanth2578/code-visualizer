// Generic view: variables as a table, with values that changed since the
// previous step highlighted. Also exports the value formatting other panels use.
//
// Values arrive in the wire format documented in backend/app/tracer/serialize.py.

function formatItems(node) {
  const parts = node.v.map(formatValue);
  if (node.len > node.v.length) parts.push(`… +${node.len - node.v.length} more`);
  return parts.join(", ");
}

/** Python-like text for a serialized value. */
export function formatValue(value) {
  if (value === null) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  if (typeof value === "number") return String(value);
  if (typeof value === "string") return JSON.stringify(value);
  switch (value.t) {
    case "num":
      return value.v;
    case "list":
      return `[${formatItems(value)}]`;
    case "tuple":
      return `(${formatItems(value)}${value.len === 1 ? "," : ""})`;
    case "set":
      return value.len === 0 ? "set()" : `{${formatItems(value)}}`;
    case "deque":
      return `deque([${formatItems(value)}])`;
    case "dict": {
      const parts = value.v.map(([k, v]) => `${formatValue(k)}: ${formatValue(v)}`);
      if (value.len > value.v.length) parts.push(`… +${value.len - value.v.length} more`);
      const body = `{${parts.join(", ")}}`;
      return value.cls === "dict" ? body : `${value.cls}(${body})`;
    }
    case "obj": {
      const attrs = Object.entries(value.v).map(([k, v]) => `${k}=${formatValue(v)}`);
      return `${value.cls}(${attrs.join(", ")})`;
    }
    case "more":
      return `<${value.cls} …>`;
    case "cycle":
      return `<cycle: ${value.cls}>`;
    case "ref":
      return value.repr ?? `<${value.cls}>`;
    default:
      return "?";
  }
}

export function typeLabel(value) {
  if (value === null) return "None";
  if (typeof value === "boolean") return "bool";
  if (typeof value === "number") return "int";
  if (typeof value === "string") return "str";
  switch (value.t) {
    case "num":
      return /^-?\d+$/.test(value.v) || value.v.startsWith("<int") ? "int" : "float";
    case "list":
    case "tuple":
    case "set":
    case "deque":
      return `${value.t}[${value.len}]`;
    case "dict":
      return `${value.cls}[${value.len}]`;
    default:
      return value.cls;
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * Render a variables table into `container`.
 * `previous` is the same scope at the previous step, or null to skip highlighting.
 */
export function renderVars(container, vars, previous, emptyText = "No variables yet.") {
  container.replaceChildren();
  const names = Object.keys(vars);
  if (names.length === 0) {
    container.append(el("p", "empty", emptyText));
    return;
  }
  const table = el("table", "vars");
  const head = el("tr");
  head.append(el("th", "", "Name"), el("th", "", "Type"), el("th", "", "Value"));
  table.append(head);
  for (const name of names) {
    const value = vars[name];
    const row = el("tr");
    const changed =
      previous !== null &&
      (!(name in previous) || JSON.stringify(previous[name]) !== JSON.stringify(value));
    if (changed) {
      row.className = "changed";
      row.title = "Changed at this step";
    }
    row.append(
      el("td", "name", name),
      el("td", "type", typeLabel(value)),
      el("td", "value", formatValue(value)),
    );
    table.append(row);
  }
  container.append(table);
}

/**
 * The previous event in the same function call as events[index], or null when
 * events[index] is the first step of that call.
 */
export function previousInFrame(events, index) {
  const depth = events[index].depth;
  for (let j = index - 1; j >= 0; j--) {
    if (events[j].depth < depth) return null;
    if (events[j].depth === depth) return events[j];
  }
  return null;
}

const KIND_LABEL = { call: "call", line: "line", return: "return", exception: "exception" };

/** Headline for a step: the event kind, the function and the line. */
export function stepHeadline(event) {
  const headline = el("p", "step-headline");
  headline.append(el("span", `kind kind-${event.kind}`, KIND_LABEL[event.kind] ?? event.kind));
  let text = `${event.func} · line ${event.line}`;
  if (event.kind === "return") text += ` · returned ${formatValue(event.return_value ?? null)}`;
  if (event.kind === "exception" && event.exc) text += ` · raised ${event.exc.type}: ${event.exc.message}`;
  headline.append(text);
  return headline;
}

/** The active view when no specialized view applies: the current frame's variables. */
export function renderGenericView(container, events, index) {
  const previous = previousInFrame(events, index);
  renderVars(
    container,
    events[index].locals,
    previous ? previous.locals : null,
    "No variables in this frame yet.",
  );
}
