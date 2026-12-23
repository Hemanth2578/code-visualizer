import { getAlgorithms, runCode } from "./api.js";
import {
  aliasesOf,
  analyze,
  bindingLabel,
  bindingOptions,
  cellPointers,
  chooseBinding,
  decodeBinding,
  describeSize,
  encodeBinding,
  lastWrittenPath,
  pointerIndex,
  pointerNames,
  resolveValue,
} from "./binding.js";
import { createEditor } from "./editor.js";
import { Player } from "./player.js";
import { renderArrayView } from "./views/array.js";
import { renderGenericView, renderVars, stepHeadline } from "./views/generic.js";
import { graphRoles, renderGraphView } from "./views/graph.js";
import { renderRecursionView } from "./views/recursion.js";
import { renderTableView } from "./views/table.js";
import { renderTreeView } from "./views/tree.js";

const SAMPLE_CODE = `arr = [5, 2, 9, 1, 7]
n = len(arr)
for i in range(n):
    for j in range(n - 1 - i):
        if arr[j] > arr[j + 1]:
            arr[j], arr[j + 1] = arr[j + 1], arr[j]
print(arr)
`;

const $ = (id) => document.getElementById(id);

const dom = {
  theme: $("theme-toggle"),
  run: $("run-btn"),
  status: $("run-status"),
  algorithm: $("algorithm"),
  algoNote: $("algo-note"),
  algoDisclaimer: $("algo-disclaimer"),
  confirm: $("confirm-dialog"),
  confirmBody: $("confirm-body"),
  errorBanner: $("error-banner"),
  truncBanner: $("trunc-banner"),
  start: $("btn-start"),
  prev: $("btn-prev"),
  play: $("btn-play"),
  playLabel: $("play-label"),
  next: $("btn-next"),
  end: $("btn-end"),
  scrubber: $("scrubber"),
  stepLabel: $("step-label"),
  speed: $("speed"),
  binding: $("binding"),
  view: $("view"),
  viewHead: $("view-head"),
  viewBody: $("view-body"),
  variables: $("panel-variables"),
  stack: $("panel-stack"),
  output: $("panel-output"),
  complexity: $("panel-complexity"),
};
const playerControls = [dom.start, dom.prev, dom.play, dom.next, dom.end, dom.scrubber];

const GENERIC = {
  view: "generic",
  name: null,
  names: [],
  pointers: [],
  cell: null,
  graphKind: null,
  graphLayout: null,
  roles: null,
};

let result = null; // last response from /api/run
let stale = false; // the code was edited after the last run
let runSource = ""; // the code that produced `result`
let algorithms = []; // catalog from /api/algorithms
let analysis = null; // what the last run's variables can feed
let loadedCode = SAMPLE_CODE; // the code the app last put in the editor, to tell user edits apart
let manual = null; // binding chosen by hand, or null for automatic
let active = GENERIC; // binding in use, with its aliases and index variables

const editor = createEditor($("code-input"), { initialCode: SAMPLE_CODE, onEdit: markStale });
const player = new Player(render);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function empty(container, text) {
  container.replaceChildren(el("p", "empty", text));
}

function showBanner(node, text) {
  node.textContent = text ?? "";
  node.hidden = !text;
}

function markStale() {
  if (!result || stale) return;
  stale = true;
  editor.setCurrentLine(null);
  editor.setErrorLine(null);
  dom.status.textContent = "Code changed since the last run. Run again to update the line highlight.";
}

function renderBanners() {
  const error = result?.error;
  if (error) {
    const where = error.line != null ? ` (line ${error.line})` : "";
    showBanner(dom.errorBanner, `${error.type}: ${error.message}${where}`);
  } else {
    showBanner(dom.errorBanner, null);
  }
  showBanner(
    dom.truncBanner,
    result?.truncated
      ? `Stopped recording at step ${result.events.length}. Shrink the input to see the whole run.`
      : null,
  );
  editor.setErrorLine(error && !stale ? error.line : null);
}

// ---------- What to draw ----------

function selectedAlgorithm() {
  return algorithms.find((a) => a.id === dom.algorithm.value) ?? null;
}

function describe(binding) {
  if (!binding.name) return { ...GENERIC, view: binding.view };
  const names = aliasesOf(result.events, binding.name);
  const variable = analysis.vars.get(binding.name);
  const isGraph = binding.view === "graph";
  return {
    view: binding.view,
    name: binding.name,
    names,
    pointers: binding.view === "array" ? pointerNames(runSource, names) : [],
    cell: binding.view === "table" ? cellPointers(runSource, names) : null,
    graphKind: isGraph ? variable.graph : null,
    graphLayout: isGraph ? variable.last : null,
    roles: isGraph ? graphRoles(runSource, names) : null,
  };
}

/** Recompute the binding after a run, an algorithm change or a manual choice. */
function updateBinding() {
  dom.viewBody.replaceChildren();
  if (!analysis) {
    active = GENERIC;
    dom.binding.replaceChildren(new Option("Run the code first", ""));
    dom.binding.disabled = true;
    renderComplexityTab();
    return;
  }
  const auto = chooseBinding(analysis, selectedAlgorithm(), runSource);
  const options = bindingOptions(analysis);
  if (manual && !options.some((o) => encodeBinding(o) === encodeBinding(manual))) manual = null;
  active = describe(manual ?? auto);
  dom.binding.replaceChildren(
    new Option(`Auto: ${bindingLabel(auto)}`, "auto"),
    ...options.map((o) => new Option(bindingLabel(o), encodeBinding(o))),
  );
  dom.binding.value = manual ? encodeBinding(manual) : "auto";
  dom.binding.disabled = false;
  renderComplexityTab();
}

function currentCell(events, index) {
  const event = events[index];
  if (active.cell) {
    const col = pointerIndex(event, active.cell.col);
    if (active.cell.row) {
      const row = pointerIndex(event, active.cell.row);
      if (row !== null && col !== null) return [row, col];
    } else if (col !== null) {
      return [col];
    }
  }
  return lastWrittenPath(events, index, active.names);
}

function renderActiveView(events, index) {
  const event = events[index];
  dom.view.dataset.view = active.view;
  dom.view.dataset.variable = active.name ?? "";

  if (active.view === "recursion") {
    renderRecursionView(dom.viewBody, {
      events,
      index,
      funcs: analysis.recursive,
      onJump: (step) => player.jump(step),
    });
    return;
  }
  if (active.view === "generic") {
    renderGenericView(dom.viewBody, events, index);
    return;
  }

  const { value, changes, stale } = boundValue(events, index);
  if (active.view === "tree") {
    renderTreeView(dom.viewBody, { name: active.name, names: active.names, value, stale, event });
  } else if (active.view === "graph") {
    // Minimum spanning trees are on undirected graphs, however the edges are stored.
    const undirected = ["prim", "kruskal"].includes(dom.algorithm.value);
    renderGraphView(dom.viewBody, {
      name: active.name,
      value,
      stale,
      kind: active.graphKind,
      layout: active.graphLayout,
      roles: active.roles,
      event,
      undirected,
    });
  } else if (active.view === "array") {
    const pointers = stale
      ? []
      : active.pointers
          .map((name) => ({ name, index: pointerIndex(event, name) }))
          .filter((pointer) => pointer.index !== null);
    renderArrayView(dom.viewBody, {
      events,
      index,
      name: active.name,
      names: active.names,
      value,
      changes,
      stale,
      pointers,
    });
  } else {
    renderTableView(dom.viewBody, {
      name: active.name,
      value,
      changes,
      stale,
      cell: stale ? null : currentCell(events, index),
    });
  }
}

/**
 * The bound list, dict or object at a step. It may be visible under another name in the current
 * frame. When it is not visible at all, the most recent earlier state is
 * returned with `stale: true`, so a step always draws the same thing whichever
 * direction the player came from.
 */
function boundValue(events, index) {
  const find = (event) => {
    for (const name of active.names) {
      const value = resolveValue(event, name);
      if (value === undefined) continue;
      const isContainer = value !== null && ["list", "deque", "dict", "obj"].includes(value.t);
      return isContainer ? value : undefined;
    }
    return undefined;
  };
  const event = events[index];
  const value = find(event);
  if (value) {
    const name = active.names.find((n) => event.changes[n]);
    return { value, changes: name ? event.changes[name] : [], stale: false };
  }
  const stop = Math.max(0, index - 5000);
  for (let k = index - 1; k >= stop; k--) {
    const earlier = find(events[k]);
    if (earlier) return { value: earlier, changes: [], stale: true };
  }
  return { value: undefined, changes: [], stale: true };
}

// ---------- Tabs ----------

function renderVariablesTab(event) {
  const sections = [];
  const addScope = (title, vars) => {
    const body = el("div");
    renderVars(body, vars, null);
    sections.push(el("h3", "scope", title), body);
  };
  addScope(event.globals ? `Locals of ${event.func}` : "Globals", event.locals);
  if (event.globals) addScope("Globals", event.globals);
  dom.variables.replaceChildren(...sections);
}

function renderStackTab(event) {
  const list = el("ol", "stack");
  const frames = [...event.stack].reverse();
  frames.forEach((frame, i) => {
    list.append(el("li", i === 0 ? "current" : "", `${frame.func} · line ${frame.line}`));
  });
  const hidden = event.depth + 1 - frames.length;
  if (hidden > 0) list.append(el("li", "empty", `… ${hidden} outer frames not shown`));
  dom.stack.replaceChildren(list);
}

function renderOutputTab(event, isLast) {
  const text = isLast ? result.stdout : result.stdout.slice(0, event.stdout_len);
  if (!text) {
    empty(dom.output, "No output yet.");
    return;
  }
  dom.output.replaceChildren(el("pre", "output", text));
}

function keyValueTable(rows) {
  const table = el("table", "kv");
  for (const [label, value] of rows) {
    const row = el("tr");
    row.append(el("th", "", label), el("td", "", value));
    table.append(row);
  }
  return table;
}

/**
 * The Complexity tab: the selected algorithm's reference complexity, and the
 * counters of the last run. It depends on the run, the algorithm and the
 * binding, not on the current step.
 */
function renderComplexityTab() {
  const algorithm = selectedAlgorithm();
  const parts = [];

  if (algorithm) {
    parts.push(
      el("h3", "scope", `Reference: ${algorithm.name}`),
      keyValueTable([
        ["Best time", algorithm.time.best],
        ["Average time", algorithm.time.average],
        ["Worst time", algorithm.time.worst],
        ["Space", algorithm.space],
      ]),
      el("p", "tab-note", algorithm.note),
      el(
        "p",
        "tab-note",
        `These are the known complexities of ${algorithm.name}. They are not measured from your code.`,
      ),
    );
  }

  parts.push(el("h3", "scope", "This run"));
  if (!result || result.events.length === 0) {
    parts.push(el("p", "empty", result ? "No steps were recorded." : "Run the code to see its counters."));
  } else {
    const { stats } = result;
    const size = active.name ? describeSize(analysis.vars.get(active.name), active.view) : null;
    const number = (n) => n.toLocaleString("en-US");
    parts.push(
      keyValueTable([
        ["n for this run", size ? size.text : "Not available: no variable is bound to the view"],
        ["Lines executed", number(stats.lines_executed)],
        ["Function calls", number(stats.function_calls)],
        ["Max recursion depth", number(stats.max_recursion_depth)],
        ["Array writes", number(stats.array_writes)],
        [
          "Peak memory",
          stats.peak_memory_kb === null ? "Not available: the run was stopped" : `${number(stats.peak_memory_kb)} KB`,
        ],
        ["Wall time", `${number(stats.wall_time_ms)} ms`],
      ]),
    );
    if (size) {
      parts.push(el("p", "tab-note", "n is the size of the variable bound to the view, at the end of the run."));
    }
    if (result.truncated) {
      parts.push(
        el(
          "p",
          "tab-note warn",
          `Recording stopped at step ${result.events.length}, so the counters cover only the recorded part of the run.`,
        ),
      );
    }
  }

  if (!algorithm) {
    parts.push(
      el("p", "tab-note", "Select an algorithm next to Run to see its reference time and space complexity here."),
    );
  }
  dom.complexity.replaceChildren(...parts);
}

// ---------- Main render ----------

function render() {
  const events = result?.events ?? [];
  const hasSteps = events.length > 0;
  for (const control of playerControls) control.disabled = !hasSteps;
  dom.play.classList.toggle("is-playing", player.playing);
  dom.playLabel.textContent = player.playing ? "Pause" : "Play";

  // The scrubber's filled track follows this (see styles.css).
  const progress = events.length > 1 ? (player.index / (events.length - 1)) * 100 : 0;
  dom.scrubber.style.setProperty("--progress", `${hasSteps ? progress : 0}%`);

  if (!hasSteps) {
    dom.scrubber.max = 0;
    dom.scrubber.value = 0;
    dom.stepLabel.textContent = result ? "No steps recorded" : "No run yet";
    const hint = result ? "Nothing to step through." : "Press Run to trace the code.";
    dom.view.dataset.view = "";
    dom.view.dataset.variable = "";
    dom.viewHead.replaceChildren();
    empty(dom.viewBody, hint);
    empty(dom.variables, hint);
    empty(dom.stack, hint);
    if (result?.stdout) dom.output.replaceChildren(el("pre", "output", result.stdout));
    else empty(dom.output, hint);
    editor.setCurrentLine(null);
    return;
  }

  const index = player.index;
  const event = events[index];
  dom.scrubber.max = events.length - 1;
  dom.scrubber.value = index;
  dom.stepLabel.textContent = `Step ${index + 1} of ${events.length}`;
  if (!stale) editor.setCurrentLine(event.line);

  dom.viewHead.replaceChildren(stepHeadline(event));
  renderActiveView(events, index);
  renderVariablesTab(event);
  renderStackTab(event);
  renderOutputTab(event, index === events.length - 1);
}

async function run() {
  dom.run.disabled = true;
  dom.status.textContent = "Running…";
  const code = editor.getCode();
  try {
    result = await runCode(code);
    const { stats, events } = result;
    dom.status.textContent = `${events.length} steps · ${stats.wall_time_ms} ms`;
  } catch (error) {
    result = {
      events: [],
      stdout: "",
      truncated: false,
      error: { type: "Request failed", message: error.message, line: null },
    };
    dom.status.textContent = "";
  } finally {
    dom.run.disabled = false;
  }
  stale = false;
  runSource = code;
  analysis = result.events.length > 0 ? analyze(result.events) : null;
  manual = null;
  updateBinding();
  renderBanners();
  player.load(result.events.length);
}

async function loadAlgorithms() {
  try {
    algorithms = await getAlgorithms();
  } catch {
    dom.algorithm.disabled = true;
    dom.algorithm.title = "The algorithm catalog could not be loaded. The app still works without it.";
    return;
  }
  const groups = new Map();
  for (const algorithm of algorithms) {
    let group = groups.get(algorithm.category);
    if (!group) {
      group = document.createElement("optgroup");
      group.label = algorithm.category;
      groups.set(algorithm.category, group);
    }
    group.append(new Option(algorithm.name, algorithm.id));
  }
  dom.algorithm.append(...groups.values());
  applyAlgorithmFromUrl();
}

/** Open /?algorithm=<id>, the link on each algorithm page, with that algorithm selected. */
function applyAlgorithmFromUrl() {
  const id = new URLSearchParams(location.search).get("algorithm");
  if (!id || !algorithms.some((algorithm) => algorithm.id === id)) return;
  dom.algorithm.value = id;
  onAlgorithmChange();
}

/**
 * Ask before replacing the user's code. Resolves true only for "Replace".
 * Escape, a click on the backdrop and "Keep my code" all resolve false.
 */
function confirmReplace(algorithm) {
  dom.confirmBody.textContent =
    `You have changed the code in the editor. Loading the ${algorithm.name} example will replace it, and your changes will be lost.`;
  return new Promise((resolve) => {
    const dialog = dom.confirm;
    dialog.returnValue = "";
    const onBackdrop = (event) => {
      if (event.target === dialog) dialog.close("keep");
    };
    dialog.addEventListener("click", onBackdrop);
    dialog.addEventListener(
      "close",
      () => {
        dialog.removeEventListener("click", onBackdrop);
        resolve(dialog.returnValue === "replace");
      },
      { once: true },
    );
    dialog.showModal();
  });
}

/** Put the algorithm's example in the editor and clear the previous run. */
async function loadExample(algorithm) {
  const code = algorithm.example;
  if (!code || code === editor.getCode()) return;
  // Do not throw away code the user wrote or changed without asking.
  if (editor.getCode() !== loadedCode && !(await confirmReplace(algorithm))) return;
  editor.setCode(code);
  loadedCode = code;
  result = null;
  analysis = null;
  stale = false;
  runSource = "";
  dom.status.textContent = "";
  player.load(0);
  renderBanners();
}

async function onAlgorithmChange() {
  const algorithm = selectedAlgorithm();
  showBanner(dom.algoNote, algorithm ? `${algorithm.name}: ${algorithm.note}` : null);
  dom.algoDisclaimer.hidden = !algorithm;
  if (algorithm) await loadExample(algorithm);
  manual = null;
  updateBinding();
  render();
}

function onBindingChange() {
  manual = dom.binding.value === "auto" ? null : decodeBinding(dom.binding.value);
  updateBinding();
  render();
}

function selectTab(name) {
  for (const tab of document.querySelectorAll(".tabs [role=tab]")) {
    const selected = tab.dataset.tab === name;
    tab.setAttribute("aria-selected", String(selected));
    $(tab.getAttribute("aria-controls")).hidden = !selected;
  }
}

// ---------- Theme ----------

// index.html sets data-theme before first paint, from the saved choice or the
// system setting. The button flips it and remembers the choice.
function showTheme() {
  const dark = document.documentElement.dataset.theme === "dark";
  dom.theme.setAttribute("aria-pressed", String(dark));
  dom.theme.title = dark ? "Switch to light mode" : "Switch to dark mode";
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem("cv-theme", next);
  } catch {
    // Storage is unavailable (private window): the choice lasts for this page only.
  }
  showTheme();
}

dom.theme.addEventListener("click", toggleTheme);
showTheme();

dom.run.addEventListener("click", run);
dom.algorithm.addEventListener("change", onAlgorithmChange);
dom.binding.addEventListener("change", onBindingChange);
dom.start.addEventListener("click", () => player.jump(0));
dom.prev.addEventListener("click", () => player.step(-1));
dom.play.addEventListener("click", () => player.toggle());
dom.next.addEventListener("click", () => player.step(1));
dom.end.addEventListener("click", () => player.jump(player.length - 1));
dom.scrubber.addEventListener("input", () => player.jump(Number(dom.scrubber.value)));
dom.speed.addEventListener("change", () => player.setSpeed(Number(dom.speed.value)));
for (const tab of document.querySelectorAll(".tabs [role=tab]")) {
  tab.addEventListener("click", () => selectTab(tab.dataset.tab));
}

// Space plays or pauses, Left and Right step. Typing in the editor and native
// behaviour of the slider and the menus are left alone.
document.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  const target = event.target;
  if (target.closest(".CodeMirror") || ["TEXTAREA", "INPUT", "SELECT"].includes(target.tagName)) return;
  if (event.key === " ") {
    event.preventDefault(); // also stops a focused button from being clicked
    player.toggle();
  } else if (event.key === "ArrowLeft") {
    event.preventDefault();
    player.step(-1);
  } else if (event.key === "ArrowRight") {
    event.preventDefault();
    player.step(1);
  }
});

if (!editor.highlightsLines) {
  dom.status.textContent = "The editor library could not be loaded, so line highlighting is off.";
}
loadAlgorithms();
render();
