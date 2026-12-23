/**
 * <sim-room> — the one-screen simulator: a <wand-sim> plus the output
 * panels its game uses, all on one virtual ESP-NOW bus and one clock.
 *
 * The wand is always shown. Panels come from a registry and appear only when
 * `wants(capabilities)` says the loaded game uses them; capabilities are
 * py/runtime.py get_capabilities() (uses_display, uses_radio,
 * has_display_file, ...). Built in here: the icon displays
 * (js/panels/display.js), which are devices of their own that a game with
 * a display file wakes, and the other wands (js/panels/wands.js).
 * A game has no other wands unless its settings say it is for more than
 * one, or "+ Add a wand" adds one; each is a real <wand-sim> on the room's
 * bus once clicked.
 *
 * Attributes passed through to the inner <wand-sim>: game, autostart,
 * advanced.
 *
 * Properties:
 *   source         wand code instead of a vendored game (as <wand-sim>)
 *   displaySource  the display half (_icon.py text); null = look for a
 *                  vendored display file named after the game
 *   splatSource    the Splat companion half (_splat.py text, SPLATS_LOCAL = 1),
 *                  or null; settings.splats companions run it (js/panels/companion.js).
 *                  Set it before `source`, like displaySource.
 *   displayIcons   {name: icon file text | duty[768]} for the display game;
 *                  merged over the vendored game's icons. Setting it rewrites
 *                  the icon files, which is how an icon edit reaches a
 *                  running display.
 *
 * Every icon display gets start_game for a game with a display file. Its
 * prints leave as display-print events (detail: { text, mac }).
 *   bus, clock     the room's bus (js/bus.js) and clock (js/clock.js)
 *   wand           the inner <wand-sim>
 *   capabilities   the last capabilities, or null
 *   autostart, profile   passed to the inner <wand-sim>
 *   settings       the game's simulator settings, or null: { wands (how
 *                  many wands the game is for, 1..4, default 1), splats
 *                  (Splat companions for the splat file, 0..4, default 1) }.
 *
 * Methods passed to the inner <wand-sim>: start(), stop(), restart(),
 * showOverlay(), hideOverlay().
 *
 * Events: room-capabilities (detail: capabilities), and <wand-sim>'s own
 * events (FORWARDED below), re-dispatched from the room so a host page can
 * listen on the room itself.
 */

import "./wand-sim.js";
import { createBus, BROADCAST } from "./js/bus.js";
import { createClock } from "./js/clock.js";
import { hexToBytes } from "./js/radio.js";
import { createDisplaysPanel, DISPLAY_STYLE, ROOM_MAC } from "./js/panels/display.js";
import { SPLAT_STYLE } from "./js/panels/splats.js";
import { createCompanionPanel, COMPANION_STYLE } from "./js/panels/companion.js";
import { createWandsPanel, WANDS_STYLE } from "./js/panels/wands.js";
import { DEVICE_STYLE } from "./js/panels/minimize.js";
import { attachWand } from "./js/pyboot.js";

export const WAND_MAC = "02:00:00:00:0a:01";
export { ROOM_MAC };

const PASS_ATTRS = ["game", "autostart", "advanced"];

/** <wand-sim> events the room re-dispatches (they do not leave its shadow root). */
const FORWARDED = ["sim-ready", "sim-loaded", "sim-frame", "sim-print", "sim-error",
  "sim-stopped", "sim-ended", "sim-overlay-action", "sim-enow-sent", "sim-log"];

function simUrl(rel) {
  return new URL(rel, import.meta.url).href;
}

const PANELS = new Map();

class SimRoom extends HTMLElement {
  /**
   * Register an output panel.
   *   id       unique name
   *   slot     "panels" (beside the wand), "strip" (below it) or "top" (above it)
 *   bare     no box border or background
   *   title    heading shown above the panel; null = none, and no padding
   *            (the panel draws its own header)
   *   wants    (capabilities, room) => bool: whether to show it
   *   create   (room, mountEl) => instance; called once, on first show
   *   update   optional (instance, capabilities, room) => void|Promise,
   *            called on every load while shown
   *   hide     optional (instance, room) => void|Promise
   */
  static registerPanel(id, spec) {
    if (PANELS.has(id)) throw new Error(`panel already registered: ${id}`);
    if (typeof spec.wants !== "function" || typeof spec.create !== "function") {
      throw new TypeError(`panel ${id} needs wants() and create()`);
    }
    PANELS.set(id, { slot: "panels", title: id, ...spec });
  }

  static get observedAttributes() { return PASS_ATTRS; }

  constructor() {
    super();
    this._root = this.attachShadow({ mode: "open" });
    this.clock = createClock();
    this.bus = createBus({ clock: this.clock });
    this.capabilities = null;
    this._source = null;
    this._displaySource = null;
    this._splatSource = null;
    this._displayIcons = null;
    this._panels = new Map(); // id -> { spec, box, instance }
    this._manifest = null;
    this._loadSeq = 0;
    this._profile = null;
    this._autostart = null;
    this._settings = null;
  }

  get settings() { return this._settings; }
  set settings(v) {
    this._settings = v || null;
  }

  /** Wands the loaded game is for, this one included. */
  get gameWands() {
    const n = this._settings?.wands;
    return Number.isInteger(n) && n >= 1 ? n : 1;
  }

  /** Splat companions for the splat file (settings.splats, default 1). */
  get splatCount() {
    const n = this._settings?.splats;
    return Number.isInteger(n) && n >= 0 ? Math.min(n, 4) : 1;
  }

  get autostart() { return this.wand ? this.wand.autostart : !!this._autostart; }
  set autostart(v) {
    this._autostart = !!v;
    if (this.wand) this.wand.autostart = !!v;
  }

  get profile() { return this._profile; }
  set profile(v) {
    this._profile = v || null;
    if (this.wand) this.wand.profile = this._profile;
  }

  get game() { return this.wand ? this.wand.game : this.getAttribute("game"); }
  set game(v) { this.setAttribute("game", v); }

  get pyodide() { return this.wand ? this.wand.pyodide : null; }

  start() { return this.wand?.start(); }
  /** Stop every device: this wand, the other wands and the icon displays
   * (the host's idle pause calls this). */
  stop() {
    this.panel("wands")?.stop();
    this.panel("displays")?.stop?.();
    this.panel("splats")?.stop?.();
    return this.wand?.stop();
  }
  showOverlay(kind, opts) { return this.wand?.showOverlay(kind, opts); }
  hideOverlay() { return this.wand?.hideOverlay(); }

  get source() { return this._source; }
  set source(v) {
    this._source = v;
    if (this.wand) this.wand.source = v;
    this.panel("wands")?.pushSource();
  }

  get displaySource() { return this._displaySource; }
  set displaySource(v) {
    this._displaySource = v || null;
    if (this.capabilities) this._refresh();
  }

  get splatSource() { return this._splatSource; }
  set splatSource(v) {
    this._splatSource = v || null;
    if (this.capabilities) this._refresh();
  }

  get displayIcons() { return this._displayIcons; }
  set displayIcons(v) {
    this._displayIcons = v || null;
    const d = this.panel("displays");
    if (d && this._displaySlug && v) {
      d.setIcons(this._displaySlug, v).catch((err) => console.error("display icons", err));
    }
  }

  /** A shown panel's instance, or undefined. */
  panel(id) { return this._panels.get(id)?.instance; }

  connectedCallback() {
    if (this.wand) return;
    this._root.innerHTML = `
      <style>
        :host { display: block; }
        .room { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; justify-content: center; }
        .wand { flex: 0 1 500px; min-width: 0; }
        .wand wand-sim { width: 100%; }
        /* Simple mode is one column, all of it inside wand-sim. */
        :host(:not([advanced])) .wand { flex: 1 1 100%; }
        .panels { display: flex; flex-direction: column; gap: 16px; flex: 1 1 240px; min-width: 0; }
        :host([advanced]) .panels:not(:has(.box:not([hidden]))) { display: none; }
        .strip { display: flex; flex-direction: column; gap: 12px; margin-top: 16px; }
        .box { background: #fff; border: 1.5px solid #c9dbea; border-radius: 16px; padding: 14px 16px;
          color: #2b2523; font-family: 'Nunito', system-ui, sans-serif; }
        .box.flush { padding: 0; }
        .box[hidden], .box:empty { display: none; }
        .top { display: flex; justify-content: center; }
        .top:not(:has(.box:not([hidden]))) { display: none; }
        :host(:not([advanced])) .top { display: block; }
        :host(:not([advanced])) .strip { display: none; }
        .box.bare { background: none; border: 0; border-radius: 0; padding: 0; margin-bottom: 12px; }
        :host(:not([advanced])) .box.bare { margin: 0; }
        .box-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; margin: 0 0 12px; }
        .box-head h3 { font: 800 15px 'Nunito', system-ui, sans-serif; margin: 0; }
        ${DEVICE_STYLE}
        ${DISPLAY_STYLE}
        ${SPLAT_STYLE}
        ${COMPANION_STYLE}
        ${WANDS_STYLE}
      </style>
      <div class="top" data-slot="top"></div>
      <div class="room">
        <div class="wand" data-slot="wand"></div>
        <div class="panels" data-slot="panels"></div>
      </div>
      <div class="strip" data-slot="strip"></div>`;
    const wand = document.createElement("wand-sim");
    for (const a of PASS_ATTRS) {
      if (this.hasAttribute(a)) wand.setAttribute(a, this.getAttribute(a));
    }
    if (this._source) wand.source = this._source;
    if (this._profile) wand.profile = this._profile;
    if (this._autostart !== null) wand.autostart = this._autostart;
    // A host page that sizes the wand itself shows a preview, not a workspace.
    wand.toggleAttribute("preview", !!getComputedStyle(this).getPropertyValue("--wand-art-width").trim());
    this.wand = wand;
    for (const type of FORWARDED) {
      wand.addEventListener(type, (e) => {
        this.dispatchEvent(new CustomEvent(type, { detail: e.detail }));
      });
    }
    wand.addEventListener("sim-ready", () => this._attachWand());
    wand.addEventListener("sim-loaded", () => {
      this._refresh().catch((err) => console.error("sim-room refresh", err));
    });
    this._root.querySelector('[data-slot="wand"]').appendChild(wand);
  }

  attributeChangedCallback(name, _old, value) {
    if (!this.wand) return;
    if (value === null) this.wand.removeAttribute(name);
    else this.wand.setAttribute(name, value);
    if (name === "game") this.panel("wands")?.pushSource();
    if (name === "advanced") {
      if (this._panels.get("wands")?.box.hidden === false) this.panel("wands").placeButton();
      this.panel("displays")?.refresh();
    }
  }

  restart() {
    this.panel("wands")?.restart();
    this.panel("displays")?.restart?.();
    this.panel("splats")?.restart?.();
    return this.wand?.restart();
  }

  /** Move the room's <wand-sim> into `card` (the all-wands overlay), or back with null. */
  placeWand(card) {
    const home = this._root.querySelector('[data-slot="wand"]');
    const to = card || home;
    if (this.wand.parentNode !== to) to.appendChild(this.wand);
    this.wand.toggleAttribute("small", !!card);
  }

  /** Put the wand on the bus and the room clock (runs before its game loads). */
  _attachWand() {
    const py = this.wand.pyodide;
    attachWand(py, { bus: this.bus, clock: this.clock, mac: WAND_MAC, tx: (s, d, h) => this._tx(s, d, h) });
  }

  /** Bus send from a Python device; returns the ACK count espnow.send uses. */
  _tx(src, dst, hex) {
    this.bus.send(src, dst, hexToBytes(hex));
    return dst === BROADCAST || this.bus.macs().includes(dst) ? 1 : 0;
  }

  async _manifestFiles() {
    if (!this._manifest) {
      const res = await fetch(simUrl("vendor/MANIFEST.json"), { cache: "no-cache" });
      if (!res.ok) throw new Error(`fetch vendor/MANIFEST.json: ${res.status}`);
      this._manifest = Object.keys((await res.json()).files);
    }
    return this._manifest;
  }

  _gameSlug() {
    return this._source ? "custom" : this.wand.game.replace(/\.py$/, "");
  }

  /** {slug, src, icons} for the loaded game's display half, or null. */
  async _resolveDisplay() {
    const slug = this._gameSlug();
    if (this._displaySource) {
      return { slug, src: this._displaySource, icons: { ...(this._displayIcons || {}) } };
    }
    if (this._source) return null;
    const files = await this._manifestFiles();
    const rel = `display/games/${slug}.py`;
    if (!files.includes(rel)) return null;
    const fetchText = async (r) => {
      const res = await fetch(simUrl(`vendor/${r}`), { cache: "no-cache" });
      if (!res.ok) throw new Error(`fetch vendor/${r}: ${res.status}`);
      return res.text();
    };
    const iconPrefix = `display/games/${slug}_icons/`;
    const icons = {};
    for (const f of files.filter((f) => f.startsWith(iconPrefix))) {
      icons[f.slice(iconPrefix.length, -3)] = await fetchText(f);
    }
    return { slug, src: await fetchText(rel), icons: { ...icons, ...(this._displayIcons || {}) } };
  }

  /** Re-read capabilities for the loaded game and show/hide panels. */
  async _refresh() {
    const seq = ++this._loadSeq;
    const display = await this._resolveDisplay();
    if (seq !== this._loadSeq) return;
    const py = this.wand.pyodide;
    const runtime = py.pyimport("runtime");
    runtime.set_display_source(display ? display.src : null);
    const capsProxy = runtime.get_capabilities();
    const caps = capsProxy.toJs({ dict_converter: Object.fromEntries });
    capsProxy.destroy();
    this.capabilities = caps;
    this._display = display;
    this._displaySlug = display ? display.slug : null;
    this._splatGame = this._splatSource ? { slug: display ? display.slug : this._gameSlug(), src: this._splatSource } : null;
    this.dispatchEvent(new CustomEvent("room-capabilities", { detail: caps }));
    // Show and hide every panel first: an update can take a while (the
    // display boots its own Pyodide), and a panel the new game does not use
    // must not linger meanwhile.
    const shownNow = [];
    for (const [id, spec] of PANELS) {
      const shown = !!spec.wants(caps, this);
      let entry = this._panels.get(id);
      if (shown && !entry) {
        const box = document.createElement("section");
        box.className = "box";
        box.dataset.panel = id;
        if (spec.bare) {
          box.classList.add("bare");
        } else if (spec.title) {
          box.innerHTML = `<div class="box-head"><h3></h3></div>`;
          box.querySelector("h3").textContent = spec.title;
        } else {
          box.classList.add("flush");
        }
        this._root.querySelector(`[data-slot="${spec.slot}"]`).appendChild(box);
        entry = { spec, box, instance: spec.create(this, box) };
        this._panels.set(id, entry);
      }
      if (!entry) continue;
      entry.box.hidden = !shown;
      shownNow.push([entry, shown]);
    }
    for (const [{ spec, instance }, shown] of shownNow) {
      if (seq !== this._loadSeq) return;
      if (shown && spec.update) await spec.update(instance, caps, this);
      if (!shown && spec.hide) await spec.hide(instance, this);
    }
  }

  /** What the room's display should run for the current game (or null). */
  get displayGame() { return this._display || null; }

  /** What the Splat companions should run ({ slug, src }), or null. */
  get splatGame() { return this._splatGame || null; }
}

// The one "View Multiple Device Simulation" button and its overlay with
// every wand and display side by side. Shown for a game that sends on the
// radio, has a display file, or is set for more than one wand.
SimRoom.registerPanel("wands", {
  slot: "top",
  bare: true,
  title: null,
  wants: (caps, room) => !!caps.uses_radio || !!caps.uses_display
    || !!caps.has_display_file || room.gameWands > 1 || !!room.splatSource,
  create: (room, box) => createWandsPanel({ mount: box, room }),
  update(panel, caps, room) {
    panel.placeButton();
    // Settings for a different number of wands start over with that many
    // wand slots. New code for the same number keeps the wands as they
    // are; live ones have already been handed the new code.
    if (room.gameWands !== panel.forWands) {
      panel.forWands = room.gameWands;
      panel.setFor(room.gameWands);
    }
  },
  hide(panel) {
    panel.hideButton();
    panel.forWands = null;
    panel.clear();
  },
});

// Icon displays stand beside the wand, each its own device on the bus.
// The panel is always
// there: displays come and go apart from the game, and sync() wakes them for a game with a display file.
// Registered last so a display booting does not hold up the other panels'
// updates.
SimRoom.registerPanel("displays", {
  slot: "strip",
  title: null,
  wants: () => true,
  create: (room, box) => createDisplaysPanel({ mount: box, room }),
  update(panel, caps, room) {
    const seq = room._loadSeq;
    return panel.sync(room.displayGame, () => seq !== room._loadSeq);
  },
});

// Splat companions, one per Splat, for a game with a splat file
// (room.splatSource); each its own device on the bus, like the displays.
SimRoom.registerPanel("splats", {
  slot: "strip",
  title: null,
  wants: () => true,
  create: (room) => createCompanionPanel({ room }),
  update(panel, caps, room) {
    const seq = room._loadSeq;
    return panel.sync(room.splatGame, () => seq !== room._loadSeq);
  },
});

customElements.define("sim-room", SimRoom);
export { SimRoom };
