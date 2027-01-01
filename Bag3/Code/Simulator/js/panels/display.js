/**
 * Icon displays for <sim-room>: 16x16 icon displays standing beside the wand
 * (wand-sim's "ctrl" slot), each its own device on the room's bus.
 *
 * While there is no display, simple mode shows "Click to Add Display" in its
 * place (not in a preview, see wand-sim.js). Clicking it, "+ Add a display", or loading a game with a display
 * file, adds one: it boots its own Pyodide running
 * py/icon_host.py, which copies IconDisplay/main.py's idle loop and runs the
 * display game against a simulated Matrix. Frames come back as the logical
 * 768-byte src plus intensity and are drawn as 16x16 square cells.
 * Each display has its own MAC, so it hears the wand's
 * broadcasts and its replies reach the wand. Its prints go out as
 * display-print events (detail: { text, mac }).
 *
 * A game with a display file wakes every display, adding one if there are
 * none, and the room unicasts start_game to each. A game without one takes
 * away the displays it added and sends stop to the rest. The x on each takes
 * it away; the all-wands overlay adds more (up to MAX_DISPLAYS).
 *
 *   createDisplaysPanel({ mount, room })
 *     .sync(game, stale)   the room loaded a game; game = room.displayGame
 *     .setIcons(slug, icons)
 *     .stop() / .restart()  the room paused / restarted: stop or start the display game
 *     .placeIn(el)         move the displays into el (the all-wands dialog), or back with null
 *     .add()               add a display and start it
 *     .refresh()           the mode or the game's Splats changed
 *     .displays, .full     the devices, in order; whether there are MAX_DISPLAYS
 *
 *   createDisplayDevice({ bus, clock, mac, onLive })
 *     .el, .live, .ready, .lastFrameHex, .prints, setSmall(), wake(), setGame(), setIcons(), destroy()
 */

import { PYODIDE_CDN } from "../../wand-sim.js";
import { hexToBytes, bytesToHex } from "../radio.js";
import { loadPyodideNoJspi } from "../pyboot.js";
import { icon } from "../icons.js";
import { deviceHead } from "./minimize.js";

const W = 16;

export const MAX_DISPLAYS = 4;

/** The teacher/hub side: who tells a display to start the game. */
export const ROOM_MAC = "02:00:00:00:00:fe";

export function displayMac(i) {
  return `02:00:00:00:0d:${(i + 1).toString(16).padStart(2, "0")}`;
}

/** Files the display's Pyodide needs, relative to the Simulator root. */
export const DISPLAY_FILES = [
  "py/transform.py",
  "py/icon_host.py",
  "py/shims/sim_state.py",
  "py/shims/machine.py",
  "py/shims/neopixel.py",
  "py/shims/_thread.py",
  "py/shims/network.py",
  "py/shims/espnow.py",
  "py/shims/micropython.py",
  "py/shims/time_patch.py",
  "vendor/display/lib/icon_store.py",
  "vendor/display/lib/display_tags.py",
  "vendor/display/lib/shapes.py",
  "vendor/display/lib/draw16.py",
  "vendor/display/lib/chart16.py",
  "vendor/display/lib/espnow_manager.py",
];

function simUrl(rel) {
  return new URL(`../../${rel}`, import.meta.url).href;
}

const PAUSED_PICTURE = new URL("../../../ChatBroadcast/assets/characters/icon-display-full-color.png", import.meta.url).href;

export const DISPLAY_STYLE = `
/* The displays stand in the wand's row of devices, wrapping with it. */
.display-shelf { display: contents; }
.display-dev { isolation: isolate; display: flex; flex-direction: column; align-items: center; gap: 12px; max-width: 100%; }
.display-body { --u: 1px; position: relative; flex: none; width: calc(242 * var(--u)); height: calc(324 * var(--u)); max-width: 100%;
  margin-top: calc(20 * var(--u)); padding: calc(23 * var(--u)) calc(18 * var(--u)) 0; box-sizing: border-box;
  border-radius: calc(68 * var(--u)); background: #fff; border: 3px solid #c9dbea; box-shadow: 0 12px 14px rgba(43,37,35,.12); }
/* The hanging loops, behind the body. */
.display-lug { position: absolute; z-index: -1; top: calc(-30 * var(--u)); left: calc(19 * var(--u)); width: calc(48 * var(--u)); height: calc(48 * var(--u));
  border-radius: 50%; background: #4fd4ba; display: flex; align-items: center; justify-content: center; }
.display-lug + .display-lug { left: auto; right: calc(19 * var(--u)); }
.display-lug::before { content: ""; width: calc(11 * var(--u)); height: calc(11 * var(--u)); border-radius: 50%; background: #eaf2f9;
  border: calc(5 * var(--u)) solid #3bb39c; }
.display-screen { overflow: hidden; border-radius: 4px; background: #1d1b20; }
.display-screen canvas { display: block; }
.display-knob { position: absolute; left: calc(34 * var(--u)); top: calc(248 * var(--u)); width: calc(42 * var(--u)); height: calc(42 * var(--u));
  border-radius: 50%; background: #4fd4ba; display: flex; align-items: center; justify-content: center; }
.display-knob::before { content: ""; width: calc(14 * var(--u)); height: calc(14 * var(--u)); border-radius: 50%; background: #3fb070;
  border: calc(5 * var(--u)) solid #2b2523; }
.display-speaker { position: absolute; left: calc(130 * var(--u)); top: calc(233 * var(--u)); width: calc(72 * var(--u)); height: calc(72 * var(--u)); }
.display-dev .rm { position: absolute; z-index: 2; right: -18px; top: -14px; width: 40px; height: 40px;
  border: 2px solid #3a3330; color: #2b2523; }
.display-status { max-width: 242px; font: 400 16px/20px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; text-align: center; }
.display-status:empty { display: none; }
.display-dev.small .display-body { --u: .7355px; padding-inline: 12px; }
.display-dev.min .display-body, .display-dev.min .display-status { display: none; }
.add-display { flex: none; box-sizing: border-box; width: 236px; height: 236px; padding: 0; border-radius: 34px;
  background: #fff; border: 3px dashed #c9dbea; color: #5aaee8; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
  font: 600 52px/1 'Fredoka', 'Nunito', system-ui, sans-serif; transition: transform .3s cubic-bezier(.3,1.7,.5,1); }
.add-display b { font: 800 15px/18px 'Nunito', system-ui, sans-serif; color: #2b2523; }
.add-display img { display: none; width: 102px; height: 153px; object-fit: contain; }
.add-display:hover { transform: translateY(-2px); }
.add-display:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }
.add-display[hidden] { display: none; }
wand-sim[overlay="paused"] .add-display img { display: block; }
wand-sim[overlay="paused"] .add-display span { display: none; }
@media (prefers-reduced-motion: reduce) {
  .add-display { transition: none; }
  .add-display:hover { transform: none; }
}
`;

// LED duty -> screen color, from IconEditor/webapp/js/pipeline/ledGamut.js
// (ledSwatchHex): WS2812B primaries as XYZ, clipped to sRGB. Same colors as the icon editor.
const LED_PRIM = [[0.7006, 0.2993, 400], [0.0743, 0.8338, 1150], [0.1241, 0.0578, 250]]
  .map(([x, y, Iv]) => [(x / y) * Iv, Iv, ((1 - x - y) / y) * Iv]);
const LED_Y = LED_PRIM.reduce((t, p) => t + p[1], 0);
// White-balanced like ledSwatchHex: the measured white (185,255,150) lands on the
// datasheet neutral (255,171,93). See Stations/IconDisplay/README.md "Measured white".
const LED_BALANCE = [255 / 185, 171 / 255, 93 / 150];
function ledScreenRgb(duty) {
  const [X, Y, Z] = [0, 1, 2].map((i) => duty.reduce((t, c, j) => t + (c * LED_BALANCE[j] / 255) * LED_PRIM[j][i], 0) / LED_Y);
  return [
    3.2406 * X - 1.5372 * Y - 0.4986 * Z,
    -0.9689 * X + 1.8758 * Y + 0.0415 * Z,
    0.0557 * X - 0.204 * Y + 1.057 * Z,
  ].map((c) => {
    const v = Math.max(0, Math.min(1, c));
    return Math.round((v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055) * 255);
  });
}

/** 16x16 flat square cells of `cell` px with gaps on the dark screen, colored
 * as the icon editor shows them; unlit cells stay visible. */
function drawSquares(canvas, pixels, cell) {
  const gap = 2, margin = cell > 7 ? 5 : 3, sharp = 2;
  const size = W * (cell + gap) - gap + 2 * margin;
  canvas.width = canvas.height = size * sharp;
  canvas.style.width = canvas.style.height = `${size}px`;
  const ctx = canvas.getContext("2d");
  ctx.scale(sharp, sharp);
  pixels.forEach((px, i) => {
    ctx.fillStyle = px.some(Boolean) ? `rgb(${ledScreenRgb(px).join(",")})` : "#2a272f";
    ctx.beginPath();
    ctx.roundRect(margin + (i % W) * (cell + gap), margin + Math.floor(i / W) * (cell + gap), cell, cell, 2);
    ctx.fill();
  });
}

export function createDisplayDevice({ bus, clock, mac, onLive }) {
  const el = document.createElement("div");
  el.className = "display-dev";
  el.dataset.mac = mac;
  const body = document.createElement("div");
  body.className = "display-body";
  body.innerHTML = `<span class="display-lug"></span><span class="display-lug"></span>
    <div class="display-screen" role="img" aria-label="Icon display"><canvas data-el="display-canvas"></canvas></div>
    <span class="display-knob"></span>
    <svg class="display-speaker" viewBox="0 0 72 72" fill="none" stroke="#ff9a55" stroke-width="3.4" stroke-linecap="round" aria-hidden="true">
      <path d="M57.0 61.8A33.2 33.2 0 0 1 15.0 61.8M10.2 57.0A33.2 33.2 0 0 1 10.2 15.0M15.0 10.2A33.2 33.2 0 0 1 57.0 10.2M61.8 15.0A33.2 33.2 0 0 1 61.8 57.0"/>
      <path d="M51.8 56.6A26 26 0 0 1 20.2 56.6M15.4 51.8A26 26 0 0 1 15.4 20.2M20.2 15.4A26 26 0 0 1 51.8 15.4M56.6 20.2A26 26 0 0 1 56.6 51.8"/>
      <path d="M46.6 51.4A18.7 18.7 0 0 1 25.4 51.4M20.6 46.6A18.7 18.7 0 0 1 20.6 25.4M25.4 20.6A18.7 18.7 0 0 1 46.6 20.6M51.4 25.4A18.7 18.7 0 0 1 51.4 46.6"/>
    </svg>`;
  const canvas = body.querySelector("canvas");
  const statusEl = document.createElement("div");
  statusEl.className = "display-status";
  statusEl.setAttribute("aria-live", "polite");
  el.append(deviceHead(el, "Icon display"), body, statusEl);

  let pixels = new Array(W * W).fill([0, 0, 0]);
  let small = false;
  let py = null;
  let host = null;
  let booting = null;
  let detach = null;
  let ready = false;
  let lastFrameHex = "";
  const printLog = [];

  function setStatus(text) {
    statusEl.textContent = text;
  }

  function draw() {
    drawSquares(canvas, pixels, small ? 7 : 10);
  }
  draw();

  function showFrame(srcHex) {
    lastFrameHex = srcHex;
    const bytes = hexToBytes(srcHex);
    pixels = [];
    for (let i = 0; i < bytes.length; i += 3) pixels.push([bytes[i], bytes[i + 1], bytes[i + 2]]);
    draw();
  }

  async function boot() {
    if (!window.loadPyodide) {
      await new Promise((resolve, reject) => {
        const s = document.createElement("script");
        s.src = PYODIDE_CDN + "pyodide.js";
        s.onload = resolve;
        s.onerror = () => reject(new Error("Failed to load pyodide.js"));
        document.head.appendChild(s);
      });
    }
    py = await loadPyodideNoJspi(window.loadPyodide, { indexURL: PYODIDE_CDN });
    const texts = await Promise.all(DISPLAY_FILES.map(async (rel) => {
      const res = await fetch(simUrl(rel), { cache: "no-cache" });
      if (!res.ok) throw new Error(`fetch ${rel}: ${res.status}`);
      return [rel, await res.text()];
    }));
    for (const [rel, text] of texts) {
      const path = "/sim/" + rel;
      py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
      py.FS.writeFile(path, text);
    }
    py.globals.set("_disp_frame", (hex, _intensity) => showFrame(String(hex)));
    py.globals.set("_disp_print", (line) => {
      printLog.push(String(line));
      if (printLog.length > 400) printLog.splice(0, printLog.length - 400);
      el.dispatchEvent(new CustomEvent("display-print", { detail: { text: String(line), mac }, bubbles: true, composed: true }));
    });
    py.globals.set("_disp_tx", (src, dst, hex) => {
      const payload = hexToBytes(String(hex));
      bus.send(String(src), String(dst), payload);
      return String(dst) === "ff:ff:ff:ff:ff:ff" || bus.macs().includes(String(dst)) ? 1 : 0;
    });
    py.globals.set("_disp_now", () => clock.nowMs());
    await py.runPythonAsync(`
import sys
sys.path.insert(0, "/sim/py")
from icon_host import get_host
_host = get_host()
_host.set_frame_callback(_disp_frame)
_host.set_print_callback(_disp_print)
_host.bootstrap(workdir="/sim/display_fs", mac=${JSON.stringify(mac)})
import time_patch
time_patch.set_clock_source(_disp_now)
_host.sim_state.set_radio_tx(_disp_tx)
`);
    host = py.globals.get("_host");
    const simState = py.pyimport("sim_state");
    detach = bus.attach(mac, (src, payload) => simState.deliver_enow(src, bytesToHex(payload)));
    // Assigned, not returned: a returned Task becomes a JS promise that
    // only settles when the idle loop ends.
    await py.runPythonAsync("_disp_task = await _host.start()");
    ready = true;
    el.dataset.ready = "1";
    setStatus("");
  }

  /** Start the display (once). */
  async function wake() {
    if (!booting) {
      setStatus("starting the display…");
      booting = boot().catch((err) => {
        setStatus(`display failed to start: ${err.message || err}`);
        el.dataset.error = String(err.message || err);
        throw err;
      });
      booting.then(() => onLive?.(), () => {});
    }
    return booting;
  }

  return {
    el,
    mac,
    get live() { return !!booting; },
    get ready() { return ready; },
    get lastFrameHex() { return lastFrameHex; },
    get prints() { return printLog.slice(); },
    wake,

    /** The size for the all-wands dialog and advanced mode's narrow pane. */
    setSmall(v) {
      if (small === v) return;
      small = v;
      el.classList.toggle("small", v);
      draw();
    },

    /** Install the display game and its icons ({name: file text | duty[768]}). */
    async setGame(slug, src, icons = {}) {
      await wake();
      py.globals.set("_disp_slug", slug);
      py.globals.set("_disp_src", src);
      py.globals.set("_disp_icons", py.toPy(icons));
      await py.runPythonAsync("_host.set_game(_disp_slug, _disp_src)\n_host.set_icons(_disp_slug, _disp_icons)");
    },

    /** Rewrite a game's icons; the next draw reads the new files. */
    async setIcons(slug, icons) {
      if (!ready) return;
      py.globals.set("_disp_slug", slug);
      py.globals.set("_disp_icons", py.toPy(icons));
      await py.runPythonAsync("_host.set_icons(_disp_slug, _disp_icons)");
    },

    async destroy() {
      el.remove();
      if (detach) detach();
      detach = null;
      if (py && host) await py.runPythonAsync("await _host.stop()");
    },
  };
}

export function createDisplaysPanel({ mount, room }) {
  // The displays stand beside the wand (wand-sim's "ctrl" slot).
  const shelf = document.createElement("div");
  shelf.className = "display-shelf";
  shelf.slot = "ctrl";
  room.wand.appendChild(shelf);

  const addBtn = document.createElement("button");
  addBtn.type = "button";
  addBtn.className = "add-display";
  addBtn.innerHTML = `<span>?</span><img src="${PAUSED_PICTURE}" alt=""><b>Click to Add Display</b>`;
  addBtn.addEventListener("click", () => {
    addAwake()?.dev.el.querySelector(".rm").focus();
  });
  shelf.appendChild(addBtn);

  /** [{ dev, auto }] in order; auto = added for the game, taken away after it. */
  let list = [];
  let game = null;
  let placedIn = null;

  function send(mac, msg) {
    room.bus.send(ROOM_MAC, mac, new TextEncoder().encode(JSON.stringify(msg)));
  }

  /** What the Box/teacher does on device: tell the display which game to
   * run. Unicast, so the wand does not take it as a force-switch. */
  /** Install the display game and start it. `d.starting` marks a start
   * in progress, so the display's own wake-up (onLive) does not send a
   * second start_game: the display game treats any start_game while it
   * runs as a stop and restarts. */
  async function startOn(d, g, stale) {
    d.starting = true;
    try {
      await d.dev.setGame(g.slug, g.src, g.icons);
    } finally {
      d.starting = false;
    }
    if (stale?.() || !list.includes(d)) return;
    send(d.dev.mac, { type: "start_game", name: g.slug });
  }

  function draw() {
    room.panel("wands")?.redraw();
    const advanced = room.hasAttribute("advanced");
    addBtn.hidden = advanced || list.length > 0 || !!room.splatGame || room.wand.hasAttribute("preview");
    for (const d of list) d.dev.setSmall(advanced || !!placedIn);
    // The wand is named while a display stands beside it.
    room.wand.toggleAttribute("paired", !placedIn && list.length > 0);
  }

  function freeMac() {
    for (let i = 0; ; i++) {
      const mac = displayMac(i);
      if (!list.some((d) => d.dev.mac === mac)) return mac;
    }
  }

  function wrap(d) {
    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "dev-btn rm";
    rm.setAttribute("aria-label", "Take this display away");
    rm.innerHTML = icon("close");
    rm.addEventListener("click", () => {
      remove(d);
      if (!addBtn.hidden) addBtn.focus();
    });
    d.dev.el.querySelector(".display-body").appendChild(rm);
  }

  function add(auto) {
    if (list.length >= MAX_DISPLAYS) return null;
    const d = { auto };
    d.dev = createDisplayDevice({
      bus: room.bus, clock: room.clock, mac: freeMac(),
      // Woken by a click while a display game is loaded: it joins that game.
      // A wake started by startOn is left to startOn.
      onLive: () => {
        if (game && list.includes(d) && !d.starting) startOn(d, game).catch((err) => console.error("icon display", err));
      },
    });
    wrap(d);
    list.push(d);
    place(d);
    draw();
    return d;
  }

  function remove(d) {
    list = list.filter((x) => x !== d);
    d.dev.destroy().catch((err) => console.error("icon display stop", err));
    draw();
  }

  function place(d) {
    (placedIn || shelf).appendChild(d.dev.el);
  }

  /** A display that starts at once, or null when there are MAX_DISPLAYS. */
  function addAwake() {
    const d = add(false);
    d?.dev.wake().catch((err) => console.error("icon display start", err));
    return d;
  }

  draw();
  return {
    get displays() { return list.map((d) => d.dev); },
    get full() { return list.length >= MAX_DISPLAYS; },
    /** "+ Add a display". */
    add: () => { addAwake(); },
    refresh: draw,

    async sync(g, stale) {
      game = g;
      shelf.classList.toggle("in-game", !!g);
      draw();
      if (!g) {
        for (const d of list.filter((x) => x.auto)) remove(d);
        for (const d of list) if (d.dev.ready) send(d.dev.mac, { type: "stop" });
        return;
      }
      if (!list.length) add(true);
      await Promise.all(list.map((d) => startOn(d, g, stale)));
    },

    async setIcons(slug, icons) {
      await Promise.all(list.map((d) => d.dev.setIcons(slug, icons)));
    },

    /** The room paused (room.stop): every running display stops its game. */
    stop() {
      for (const d of list) if (d.dev.ready) send(d.dev.mac, { type: "stop" });
    },

    /** The room restarted: every display starts the loaded display game again. */
    restart() {
      if (!game) return;
      for (const d of list) {
        if (d.dev.ready) send(d.dev.mac, { type: "start_game", name: game.slug });
      }
    },

    placeIn(el) {
      placedIn = el;
      for (const d of list) place(d);
      draw();
    },
  };
}
