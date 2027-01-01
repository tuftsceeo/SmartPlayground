/**
 * Other wands for <sim-room>: the wands a game whose settings give
 * `wands` > 1 is played with beside the simulated one.
 * Shown in simple and advanced mode. Adding wands and displays happens only
 * in the overlay.
 *
 * The room sets a game up with `wands - 1` other wands from its
 * settings (none by default), and the overlay's "+ Add a wand" adds one, up to MAX_WANDS
 * in all, or the game's `wands` when that is more. Each card is named
 * Wand 1, Wand 2, ... and its wand has its own frame color.
 *
 * Each other wand is a real <wand-sim> running the room's game, on the
 * room's bus and clock with its own MAC. Each one boots its own Pyodide, so the
 * wands the settings call for wait as slots until the dialog opens, and
 * then all start; "+ Add a wand" starts one at once.
 *
 * "View Multiple Device Simulation" opens a near-full-screen <dialog> with every wand side
 * by side (drag a card by its name row to reorder them): the room's own wand is moved into it while it is open (a
 * <wand-sim> survives the move) and back when it closes. Live other wands
 * live in the dialog and are stopped while it is closed; opening and
 * closing it restart the game on every wand that is left running. The room's icon
 * displays (js/panels/display.js) move in after the wands the same way.
 *
 *   createWandsPanel({ mount, room })
 *     .setFor(n)         a game for n wands loaded: n - 1 slots, started when the dialog opens
 *     .pushSource()      the room's source or game changed; live wands reload
 *     .restart()         restart every live other wand
 *     .stop()            stop every live other wand
 *     .clear()           drop every other wand
 *     .redraw()          recount (the room's displays changed)
 *     .placeButton()     put the button that opens the dialog where the mode has it
 */

import { icon } from "../icons.js";
import { deviceHead, setMinimized } from "./minimize.js";
import { attachWand } from "../pyboot.js";

export const MAX_WANDS = 4;

/** Frame colors of Wand 1, Wand 2, ... in the dialog. */
const FRAMES = ["#5aaee8", "#4fd4ba", "#5f5753", "#ff9cc6"];

/** The other wands' MACs follow the room's wand (…:0a:01), so it leads a tie. */
function otherMac(i) {
  return `02:00:00:00:0a:${(i + 2).toString(16).padStart(2, "0")}`;
}

export const WANDS_STYLE = `
.wbtn { height: 44px; padding: 0 16px; border-radius: 999px; border: 1.5px solid #c9dbea; box-sizing: border-box;
  background: #fff; color: #2b2523; font: 800 14px/16px 'Nunito', system-ui, sans-serif; white-space: nowrap;
  cursor: pointer; display: flex; align-items: center; gap: 8px;
  transition: transform .3s cubic-bezier(.3,1.7,.5,1); }
.wbtn svg { flex: none; color: #1b7d6a; }
.wbtn:hover { transform: translateY(-2px); }
.wbtn:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }
.wbtn.sq { width: 44px; padding: 0; justify-content: center; }
.wbtn.sq svg { color: inherit; }
.wbtn[hidden] { display: none; }
@media (prefers-reduced-motion: reduce) {
  .wbtn { transition: none; }
  .wbtn:hover { transform: none; }
}

dialog.all-wands { position: fixed; inset: 30px; width: auto; height: auto; max-width: none; max-height: none;
  margin: 0; padding: 28px 32px; box-sizing: border-box; border: 2px solid #3a3330; border-radius: 34px;
  background: #f3f8fc; --behind: #f3f8fc; color: #2b2523; font-family: 'Nunito', system-ui, sans-serif; box-shadow: 0 8px 0 #3a3330; }
dialog.all-wands[open] { display: flex; flex-direction: column; gap: 22px; }
dialog.all-wands::backdrop { background: rgba(29,27,32,.42); }
/* The x stays at the top right when the rest wraps. */
.aw-head { position: relative; padding-right: 54px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.aw-head [data-el="close"] { position: absolute; top: 0; right: 0; }
.aw-head h2 { margin: 0 auto 0 0; font: 600 28px/34px 'Fredoka', 'Nunito', system-ui, sans-serif; }
@media (max-width: 900px) { .aw-head h2 { font-size: 20px; line-height: 26px; } }
/* The padding leaves room for the shadows of the devices inside the scroller. */
.aw-grid { flex: 1 1 auto; min-height: 0; overflow-y: auto; margin: -4px -30px -26px; padding: 4px 30px 26px;
  display: flex; flex-wrap: wrap; align-content: flex-start; align-items: flex-start; gap: 18px; }
.aw-grid .dev-head { cursor: grab; touch-action: none; user-select: none; }
/* Lets the card under the pointer be found while this one is dragged. */
.aw-grid > .dragging { opacity: .5; pointer-events: none; }
.wand-card { display: flex; flex-direction: column; align-items: center; gap: 10px; box-sizing: border-box;
  max-width: 100%; padding: 14px; border-radius: 24px; background: #fff; border: 1.5px solid #c9dbea; }
.wand-card .dev-head { gap: 6px; }
.wand-card .dev-name { height: 30px; padding: 0 12px; border: 0; background: #eaf2f9; font-size: 13px; line-height: 30px; }
.wand-card .dev-btn { width: 32px; height: 32px; }
.wand-card .dev-btn.rm { color: #2b2523; }
.wand-card .playing { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.wand-card wand-sim { --wand-bg: transparent; --wand-shadow: none; }
.wand-card.min { gap: 0; }
/* Pop-ups on several wands lie over each other; only the first dims. */
.wand-card:has(wand-sim[overlay]) ~ .wand-card { --ov-scrim: transparent; }
:host([advanced]) .wand-card { width: 372px; align-items: stretch; }
`;

export function createWandsPanel({ mount, room }) {
  const openBtn = document.createElement("button");
  openBtn.type = "button";
  openBtn.className = "wbtn";
  openBtn.dataset.el = "open";
  openBtn.slot = "foot";
  openBtn.innerHTML = `${icon("wandDevice")}View Multiple Device Simulation`;
  openBtn.addEventListener("click", () => open());
  /** Simple mode has it under the wand, in <wand-sim>'s "foot" slot; it is
   * out of the way while that wand is in the dialog. */
  function placeButton() {
    if (room.hasAttribute("advanced")) mount.prepend(openBtn);
    else room.wand.appendChild(openBtn);
  }

  const dialog = document.createElement("dialog");
  dialog.className = "all-wands";
  dialog.setAttribute("aria-label", "All wands in this game");
  dialog.innerHTML = `<div class="aw-head">
      <h2 data-el="title"></h2>
      <button type="button" class="wbtn" data-el="add">+ Add a wand</button>
      <button type="button" class="wbtn" data-el="add-display">+ Add a display</button>
      <button type="button" class="wbtn sq" data-el="close" aria-label="Close">${icon("close", 18)}</button>
    </div>
    <div class="aw-grid" data-el="grid"></div>`;
  mount.appendChild(dialog);

  const $ = (root, el) => root.querySelector(`[data-el="${el}"]`);
  const grid = $(dialog, "grid");

  /** The room's own wand card; its <wand-sim> moves in while the dialog is open. */
  const mine = document.createElement("div");
  mine.className = "wand-card";
  mine.appendChild(deviceHead(mine, "Wand 1"));
  grid.appendChild(mine);

  /** [{ mac, card, el, link }] in order; el null = a slot not yet started. */
  let others = [];

  $(dialog, "add").addEventListener("click", () => add());
  $(dialog, "add-display").addEventListener("click", () => room.panel("displays")?.add());
  $(dialog, "close").addEventListener("click", () => dialog.close());

  // Drag a card by its name row to move it elsewhere in the grid. The card
  // goes before or after the card under the pointer, by which half of it
  // the pointer is over. Only the dragged card moves; the grid holds the
  // pointer, as a card loses it when it is moved.
  grid.addEventListener("pointerdown", (e) => {
    const bar = !e.target.closest("button") && e.target.closest(".dev-head");
    const card = bar && [...grid.children].find((c) => c.contains(bar));
    if (!card || e.button !== 0) return;
    e.preventDefault();
    grid.setPointerCapture(e.pointerId);
    card.classList.add("dragging");
    const root = grid.getRootNode();
    const move = (ev) => {
      const under = root.elementFromPoint(ev.clientX, ev.clientY);
      const hit = under && [...grid.children].find((c) => c !== card && c.contains(under));
      if (!hit) return;
      const r = hit.getBoundingClientRect();
      if (ev.clientX > r.left + r.width / 2) hit.after(card);
      else hit.before(card);
    };
    const end = () => {
      card.classList.remove("dragging");
      grid.removeEventListener("pointermove", move);
      grid.removeEventListener("pointerup", end);
      grid.removeEventListener("pointercancel", end);
    };
    grid.addEventListener("pointermove", move);
    grid.addEventListener("pointerup", end);
    grid.addEventListener("pointercancel", end);
  });
  // Opening and closing the dialog each restart the game on every wand.
  dialog.addEventListener("close", () => {
    room.placeWand(null);
    room.panel("displays")?.placeIn(null);
    room.panel("splats")?.placeIn?.(null);
    for (const o of others) o.el?.stop();
    room.wand?.restart();
  });

  function open() {
    room.placeWand(mine);
    setMinimized(mine, mine.classList.contains("min"));
    room.panel("displays")?.placeIn(grid);
    room.panel("splats")?.placeIn?.(grid);
    if (dialog.open) return;
    // The wands the game is set for start with the dialog.
    for (const o of others) if (!o.el) goLive(o);
    dialog.showModal();
    room.restart();
  }

  function draw() {
    const n = others.length;
    const full = n + 1 >= maxWands();
    $(dialog, "add").hidden = full;
    const displays = room.panel("displays");
    const k = displays ? displays.displays.length : 0;
    $(dialog, "add-display").hidden = !displays || displays.full;
    const shown = k === 0 ? "" : k === 1 ? "1 display" : `${k} displays`;
    $(dialog, "title").textContent = `${n + 1} wand${n ? "s" : ""}${shown ? ` and ${shown}` : ""} in this game`;
  }

  /** MAX_WANDS, or more when the game's settings ask for more wands. */
  function maxWands() {
    return Math.max(MAX_WANDS, room.gameWands);
  }

  function freeMac() {
    for (let i = 0; ; i++) {
      const mac = otherMac(i);
      if (!others.some((o) => o.mac === mac)) return mac;
    }
  }

  /**
   * Another wand. `live`: start it now ("+ Add a wand", or opening the
   * dialog); otherwise it is a slot that starts when the dialog opens, so a
   * game loading with the dialog closed boots no extra Pyodide.
   */
  function add(live = true) {
    if (others.length + 1 >= maxWands()) return;
    const o = { mac: freeMac(), card: document.createElement("div"), el: null };
    o.card.className = "wand-card";
    others.push(o);
    grid.appendChild(o.card);
    if (live) goLive(o);
    draw();
  }

  function remove(o) {
    stopLive(o);
    o.card.remove();
    others = others.filter((x) => x !== o);
    draw();
  }

  /** Draw a started wand's card (o.el set); slots are drawn by goLive. */
  function drawCard(o) {
    const name = `Wand ${others.indexOf(o) + 2}`;
    const head = deviceHead(o.card, name);
    head.insertAdjacentHTML("beforeend", `<span class="playing">Playing</span>`);
    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "dev-btn rm";
    rm.setAttribute("aria-label", `Remove ${name}`);
    rm.innerHTML = icon("close");
    rm.addEventListener("click", () => remove(o));
    head.appendChild(rm);
    o.el.style.setProperty("--wand-frame", FRAMES[(others.indexOf(o) + 1) % FRAMES.length]);
    o.card.replaceChildren(head, o.el);
    setMinimized(o.card, o.card.classList.contains("min"));
  }

  function loadInto(w) {
    if (room.source) w.source = room.source;
    else w.setAttribute("game", room.game);
  }

  function goLive(o) {
    if (o.el) return;
    const w = document.createElement("wand-sim");
    w.autostart = true;
    w.setAttribute("small", "");
    // A pop-up covers the dialog, so the room's wand answers for all of them.
    w.addEventListener("sim-overlay-action", (e) => {
      room.wand.dispatchEvent(new CustomEvent(e.type, { detail: e.detail }));
    });
    if (room.profile) w.profile = room.profile;
    o.el = w;
    w.addEventListener("sim-ready", () => {
      if (o.el !== w) return;
      o.link = attachWand(w.pyodide, { bus: room.bus, clock: room.clock, mac: o.mac, tx: (s, d, h) => room._tx(s, d, h) });
    });
    loadInto(w);
    drawCard(o);
  }

  function stopLive(o) {
    if (!o.el) return;
    o.link?.detach();
    o.el.remove();
    o.el = o.link = null;
  }

  function clear() {
    for (const o of others) {
      stopLive(o);
      o.card.remove();
    }
    others = [];
    if (dialog.open) dialog.close();
    draw();
  }

  // Every wand can end or fail at once; one answer closes all their pop-ups.
  room.wand.addEventListener("sim-overlay-action", (e) => {
    for (const w of [room.wand, ...others.map((o) => o.el)]) {
      if (w?.overlay === e.detail.kind) w.hideOverlay();
    }
  });

  draw();
  return {
    placeButton,
    /** The game has no use for the dialog: take its button away. */
    hideButton() { openBtn.remove(); },
    setFor(n) {
      clear();
      for (let i = 1; i < n; i++) add(false);
    },
    pushSource() {
      for (const o of others) if (o.el) loadInto(o.el);
    },
    restart() {
      for (const o of others) o.el?.restart();
    },
    stop() {
      for (const o of others) o.el?.stop();
    },
    clear,
    redraw: draw,
  };
}
