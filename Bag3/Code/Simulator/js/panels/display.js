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
/* Drawn at 242x352; everything in it scales with its width. */
.display-body { position: relative; flex: none; width: 242px; aspect-ratio: 242 / 352; max-width: 100%; }
.display-art { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 4px 0 #3a3330); }
.display-screen { position: absolute; left: 10.74%; top: 16.76%; width: 78.51%; }
.display-screen canvas { display: block; width: 100%; }
.display-dev .rm { position: absolute; z-index: 2; right: -22px; top: 8px; width: 40px; height: 40px;
  border: 2px solid #3a3330; color: #2b2523; }
.display-status { max-width: 242px; font: 400 16px/20px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; text-align: center; }
.display-status:empty { display: none; }
.display-dev.small .display-body { width: 178px; }
.aw-grid .display-dev .display-body { width: 150px; }
:is(.display-dev.small, .aw-grid .display-dev) .rm { right: -12px; }
.display-dev.min .display-body, .display-dev.min .display-status { display: none; }
.add-display { flex: none; box-sizing: border-box; width: 236px; height: 236px; padding: 0; border-radius: 34px;
  background: #fff; border: 3px dashed #c9dbea; color: #5aaee8; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
  font: 600 52px/1 'Fredoka', 'Nunito', system-ui, sans-serif; transition: transform .3s cubic-bezier(.3,1.7,.5,1); }
.add-display b { font: 800 15px/18px 'Nunito', system-ui, sans-serif; color: #2b2523; }
.add-display img { display: none; width: 102px; height: 153px; object-fit: contain; filter: grayscale(1); }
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

/** The display's front (the CAD outline, 200 units wide): ears with their
 * holes, flat-shaded body, screen frame, NFC rings and button. */
const ear = (x) => `<circle cx="${x}" cy="20" r="18.2" fill="#4fd4ba" stroke="#3a3330" stroke-width="3.6"/>
      <path d="M${x + 9} 6.5A16.4 16.4 0 0 1 ${x + 9} 33.7A20 20 0 0 0 ${x + 9} 6.5Z" fill="#2fb39a"/>
      <circle cx="${x}" cy="20" r="6.2" stroke="#3a3330" stroke-width="3.2" style="fill: var(--behind, #eaf2f9)"/>`;
const DISPLAY_ART = `<svg class="display-art" viewBox="0 0 200 290.9" aria-hidden="true">
      ${ear(38)}${ear(162)}
      <rect x="1.8" y="24.4" width="196.4" height="264.4" rx="54.2" fill="#c9dbea"/>
      <path d="M56 26H144A48 54 0 0 1 190 80V226A50 54 0 0 1 140 281H56A54 54 0 0 1 3 228V80A54 54 0 0 1 56 26Z" fill="#fff"/>
      <rect x="1.8" y="24.4" width="196.4" height="264.4" rx="54.2" fill="none" stroke="#3a3330" stroke-width="3.6"/>
      <rect x="14.9" y="42.4" width="170.2" height="170.2" rx="9" fill="#1d1b20"/>
      <path d="M158.1 267.8A27.5 27.5 0 0 1 121.9 267.8M119.3 265.2A27.5 27.5 0 0 1 119.3 229.0M121.9 226.4A27.5 27.5 0 0 1 158.1 226.4M160.7 229.0A27.5 27.5 0 0 1 160.7 265.2M153.8 263.6A21.5 21.5 0 0 1 126.2 263.6M123.5 260.9A21.5 21.5 0 0 1 123.5 233.3M126.2 230.6A21.5 21.5 0 0 1 153.8 230.6M156.5 233.3A21.5 21.5 0 0 1 156.5 260.9M149.5 259.3A15.5 15.5 0 0 1 130.5 259.3M127.8 256.6A15.5 15.5 0 0 1 127.8 237.6M130.5 234.9A15.5 15.5 0 0 1 149.5 234.9M152.2 237.6A15.5 15.5 0 0 1 152.2 256.6" fill="none" stroke="#3a3330" stroke-width="3.8"/>
      <circle cx="48" cy="247.1" r="17.5" fill="#4fd4ba" stroke="#3a3330" stroke-width="3.6"/>
      <circle cx="48" cy="249" r="9.4" fill="#25784a" stroke="#3a3330" stroke-width="3.2"/>
      <circle cx="48" cy="246.4" r="8.4" fill="#3fb070" stroke="#3a3330" stroke-width="2.4"/>
      <path d="M43.6 245.2A5 5 0 0 1 47.4 241.8" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"/>
    </svg>`;

/** 16x16 flat square cells on the dark screen, colored as the icon editor
 * shows them; unlit cells stay visible. Drawn 190 wide (10px cells, 2px
 * gaps) and scaled to `size` px. */
function drawSquares(canvas, pixels, size) {
  const sharp = 2;
  canvas.width = canvas.height = Math.round(size * sharp);
  const ctx = canvas.getContext("2d");
  ctx.scale(canvas.width / 190, canvas.width / 190);
  pixels.forEach((px, i) => {
    ctx.fillStyle = px.some(Boolean) ? `rgb(${ledScreenRgb(px).join(",")})` : "#2a272f";
    ctx.beginPath();
    ctx.roundRect((i % W) * 12, Math.floor(i / W) * 12, 10, 10, 2);
    ctx.fill();
  });
}

export function createDisplayDevice({ bus, clock, mac, onLive }) {
  const el = document.createElement("div");
  el.className = "display-dev";
  el.dataset.mac = mac;
  const body = document.createElement("div");
  body.className = "display-body";
  body.innerHTML = `${DISPLAY_ART}
    <div class="display-screen" role="img" aria-label="Icon display"><canvas data-el="display-canvas"></canvas></div>`;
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
    drawSquares(canvas, pixels, small ? 140 : 190);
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
