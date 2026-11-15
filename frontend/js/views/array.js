// Array view: one bar per element, changed elements highlighted, swaps
// animated, and index variables drawn as markers under the bars.
// A list with non-numeric elements is drawn as labelled cells.

import { numberOf, resolveValue } from "../binding.js";
import { formatValue } from "./generic.js";

const HIDE_VALUES_ABOVE = 40;
const HIDE_INDICES_ABOVE = 60;
const SWAP_MS = 260;

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const states = new WeakMap(); // container -> DOM kept between steps
const ranges = new WeakMap(); // events -> Map(variable -> {lo, hi}) over the whole run

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function build(container) {
  const root = el("div", "array-view");
  const note = el("p", "view-note");
  const slots = el("div", "slots");
  root.append(note, slots);
  container.replaceChildren(root);
  const state = { root, note, slots, items: [], marked: [], lastIndex: -2, lastEvents: null, lastTime: 0, previous: null };
  states.set(container, state);
  return state;
}

function addSlot(state, position) {
  const slot = el("div", "slot");
  const body = el("div", "slot-body");
  const value = el("div", "val");
  const track = el("div", "track");
  const bar = el("div", "bar");
  track.append(bar);
  body.append(value, track);
  const index = el("div", "idx", String(position));
  const pointers = el("div", "ptrs");
  slot.append(body, index, pointers);
  state.slots.append(slot);
  state.items.push({ slot, body, value, bar, pointers, text: null, numeric: null });
}

/** The smallest and largest value the list holds at any step, so bars keep one scale for the run. */
function valueRange(events, names) {
  let perRun = ranges.get(events);
  if (!perRun) ranges.set(events, (perRun = new Map()));
  const key = names[0];
  let range = perRun.get(key);
  if (!range) {
    let lo = 0;
    let hi = 0;
    for (const event of events) {
      for (const name of names) {
        const value = resolveValue(event, name);
        if (!value || value.t !== "list") continue;
        for (const x of value.v) {
          const n = numberOf(x);
          if (n === null) continue;
          if (n < lo) lo = n;
          if (n > hi) hi = n;
        }
        break;
      }
    }
    range = { lo, hi };
    perRun.set(key, range);
  }
  return range;
}

function isSwap(previous, current, changes) {
  if (!previous || changes.length !== 2 || changes[0].length !== 1 || changes[1].length !== 1) return null;
  const [a, b] = [changes[0][0], changes[1][0]];
  if (a >= current.length || b >= current.length || a >= previous.length || b >= previous.length) return null;
  const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
  return same(previous[a], current[b]) && same(previous[b], current[a]) ? [a, b] : null;
}

/**
 * ctx: { events, index, name, names, value, changes, stale, pointers: [{name, index}] }
 * `value` is the bound list to draw, or undefined when it does not exist yet.
 * `stale` means the list is not visible at this step and `value` is its last state.
 */
export function renderArrayView(container, ctx) {
  let state = states.get(container);
  if (!state || container.firstElementChild !== state.root) state = build(container);

  const { value } = ctx;
  if (!value) {
    state.root.className = "array-view out-of-scope";
    while (state.items.length) state.items.pop().slot.remove();
    state.marked = [];
    state.note.textContent = `${ctx.name} does not exist yet at this step.`;
    state.previous = null;
    state.lastIndex = ctx.index;
    return;
  }

  const items = value.v;
  while (state.items.length < items.length) addSlot(state, state.items.length);
  while (state.items.length > items.length) state.items.pop().slot.remove();

  const numeric = items.length > 0 && items.every((x) => numberOf(x) !== null);
  state.root.className = [
    "array-view",
    ctx.stale && "out-of-scope",
    !numeric && "cells",
    items.length > HIDE_VALUES_ABOVE && "dense",
    items.length > HIDE_INDICES_ABOVE && "very-dense",
  ]
    .filter(Boolean)
    .join(" ");
  if (ctx.stale) {
    state.note.textContent = `${ctx.name} is not in scope at this step. Showing its last state.`;
  } else {
    state.note.textContent =
      value.len > items.length ? `Showing the first ${items.length} of ${value.len} elements.` : "";
  }

  const { lo, hi } = valueRange(ctx.events, ctx.names);
  const span = hi - lo || 1;

  // Touch only what differs from the previous drawing: most steps change at
  // most two elements, and a list can have 200 of them.
  items.forEach((x, i) => {
    const item = state.items[i];
    const text = formatValue(x);
    if (text === item.text && numeric === item.numeric) return;
    item.text = text;
    item.numeric = numeric;
    item.value.textContent = text;
    item.slot.title = `${ctx.name}[${i}] = ${text}`;
    if (numeric) {
      const n = numberOf(x);
      item.bar.style.bottom = `${((Math.min(n, 0) - lo) / span) * 100}%`;
      item.bar.style.height = `${(Math.abs(n) / span) * 100}%`;
      item.bar.className = n < 0 ? "bar negative" : "bar";
    }
  });

  for (const item of state.marked) {
    item.slot.className = "slot";
    item.pointers.replaceChildren();
  }
  state.marked = [];
  for (const path of ctx.changes) {
    const item = state.items[path[0]];
    if (!item) continue;
    item.slot.className = "slot changed";
    state.marked.push(item);
  }
  for (const pointer of ctx.pointers) {
    const item = state.items[pointer.index];
    if (!item) continue;
    item.pointers.append(el("span", "ptr", pointer.name));
    state.marked.push(item);
  }

  // Animate a swap only when stepping forward one step at a time, and slowly
  // enough for the animation to be seen (it is skipped at 4x playback).
  const now = performance.now();
  const steppedForward = state.lastEvents === ctx.events && state.lastIndex === ctx.index - 1;
  const unhurried = now - state.lastTime > SWAP_MS / 2;
  state.lastTime = now;
  const swap =
    steppedForward && unhurried && !reducedMotion.matches
      ? isSwap(state.previous, items, ctx.changes)
      : null;
  if (swap) {
    const [a, b] = swap;
    const dx = state.items[b].slot.offsetLeft - state.items[a].slot.offsetLeft;
    const options = { duration: SWAP_MS, easing: "ease-out" };
    state.items[a].body.animate([{ transform: `translateX(${dx}px)` }, { transform: "none" }], options);
    state.items[b].body.animate([{ transform: `translateX(${-dx}px)` }, { transform: "none" }], options);
  }

  state.previous = items;
  state.lastIndex = ctx.index;
  state.lastEvents = ctx.events;
}
