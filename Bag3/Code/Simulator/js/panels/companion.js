/**
 * Splat companions for <sim-room>: a game's `splat` file (room.splatSource,
 * SPLATS_LOCAL = 1) runs on one companion per Splat, each its own device on
 * the room's bus, as the icon displays are (js/panels/display.js).
 *
 * A companion boots its own Pyodide running py/companion_host.py, which
 * copies SplatCompanions/main.py's idle loop and runs the file as
 * play(nfc, leds, buz, accel, i2c, enow, batt, splats) against one simulated
 * Splat (py/shims/splat_hub.py). It is drawn as its Splat (a click presses
 * it) with the companion's 3 status lights under it, which show only its
 * 3-colour ID code (steady unpaired, breathing paired), never game output. Its prints go out as
 * companion-print events (detail: { text, mac }).
 *
 * room.splatCount companions (settings.splats, default 1) start for a game
 * with a splat file; the room unicasts start_game to each. A game without
 * one takes them away.
 *
 *   createCompanionPanel({ room })
 *     .sync(game, stale)   game = room.splatGame ({ slug, src }) or null
 *     .stop() / .restart() / .placeIn(el)
 *     .companions          the devices, in order
 *
 *   createCompanionDevice({ bus, clock, mac, label })
 *     .el, .mac, .splat, .ready, .prints, boot(), setGame(slug, src), press(down), destroy()
 */

import { PYODIDE_CDN } from "../../wand-sim.js";
import { hexToBytes, bytesToHex } from "../radio.js";
import { loadPyodideNoJspi } from "../pyboot.js";
import { createSplat } from "../splats.js";
import { createSplatToy } from "./splats.js";
import { ROOM_MAC } from "./display.js";

export const MAX_COMPANIONS = 4;

export function companionMac(i) {
  return `02:00:00:00:0e:${(i + 1).toString(16).padStart(2, "0")}`;
}

/** Files the companion's Pyodide needs, relative to the Simulator root. */
export const COMPANION_FILES = [
  "py/transform.py",
  "py/icon_host.py",
  "py/companion_host.py",
  "py/shims/sim_state.py",
  "py/shims/machine.py",
  "py/shims/neopixel.py",
  "py/shims/_thread.py",
  "py/shims/network.py",
  "py/shims/espnow.py",
  "py/shims/micropython.py",
  "py/shims/time_patch.py",
  "py/shims/splat_hub.py",
  "vendor/hubtype.txt",
  "vendor/lib/hubtype.py",
  "vendor/lib/splat_api.py",
  "vendor/lib/brightness.py",
  "vendor/lib/leds.py",
  "vendor/lib/espnow_manager.py",
];

function simUrl(rel) {
  return new URL(`../../${rel}`, import.meta.url).href;
}

export const COMPANION_STYLE = `
/* The Splats stand in the wand's row of devices, wrapping with it. */
.companion-shelf { display: contents; }
.companion-dev { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.companion-lights { display: flex; gap: 6px; }
.companion-lights i { width: 14px; height: 14px; border-radius: 50%; background: #2a272f; }
.companion-lights.paired i { animation: companion-breathe 2.4s ease-in-out infinite; }
@keyframes companion-breathe { 0%, 100% { opacity: 1; } 50% { opacity: .35; } }
.companion-status { max-width: 170px; font: 400 16px/20px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; text-align: center; }
.companion-status:empty { display: none; }
.aw-grid .splat-toy, :host([advanced]) .splat-toy { width: 134px; height: 134px; }
`;

/** ID colour name -> CSS colour (the app's swatches, ChatBroadcast/js/distribute.js). */
export const ID_SWATCH = { RED: "#e02020", ORANGE: "#f07a10", YELLOW: "#e8d000", LIME: "#7fd400",
  GREEN: "#16b84a", TEAL: "#10b8a0", CYAN: "#18b8f0", BLUE: "#2050f0", PURPLE: "#7a30e0",
  MAGENTA: "#c020c0", PINK: "#f07ab0", WHITE: "#f4f4f4" };

export function createCompanionDevice({ bus, clock, mac, label = "Splat" }) {
  const el = document.createElement("div");
  el.className = "companion-dev";
  el.dataset.mac = mac;
  const statusEl = document.createElement("div");
  statusEl.className = "companion-status";
  statusEl.setAttribute("aria-live", "polite");
  const lights = document.createElement("div");
  lights.className = "companion-lights";
  lights.setAttribute("aria-label", "Companion status lights");
  lights.innerHTML = "<i></i><i></i><i></i>";

  let py = null;
  let splatHub = null;
  let splatMac = null;
  let detach = null;
  let ready = false;
  let booting = null;
  const printLog = [];

  const splat = createSplat({ mac, onChange: () => toy.refresh() });
  const toy = createSplatToy(splat, { label, onButton: (down) => press(down) });
  const head = document.createElement("div");
  head.className = "dev-head";
  head.innerHTML = `<span class="dev-name"></span>`;
  head.firstElementChild.textContent = label;
  el.append(head, toy.el, lights, statusEl);

  function press(down) {
    splat.setPressed(down);
    if (!splatHub) return;
    if (down) splatHub.press(splatMac);
    else splatHub.release(splatMac);
  }

  async function start() {
    statusEl.textContent = "starting the companion…";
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
    const texts = await Promise.all(COMPANION_FILES.map(async (rel) => {
      const res = await fetch(simUrl(rel), { cache: "no-cache" });
      if (!res.ok) throw new Error(`fetch ${rel}: ${res.status}`);
      return [rel, await res.text()];
    }));
    for (const [rel, text] of texts) {
      const path = "/sim/" + rel;
      py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
      py.FS.writeFile(path, text);
    }
    py.globals.set("_comp_write", (_mac, op, args) => {
      try {
        splat.applyWrite(String(op), JSON.parse(String(args)));
      } catch (err) {
        console.error("splat write", err);
      }
    });
    py.globals.set("_comp_status", (json) => {
      const { code, paired } = JSON.parse(String(json));
      code.forEach((name, i) => {
        const dot = lights.children[i];
        if (dot) dot.style.background = ID_SWATCH[name] || "";
      });
      lights.classList.toggle("paired", !!paired);
      lights.dataset.code = code.join(",");
      lights.setAttribute("aria-label", `Companion ID code: ${code.join(", ").toLowerCase()}${paired ? ", paired" : ""}`);
    });
    py.globals.set("_comp_print", (line) => {
      printLog.push(String(line));
      if (printLog.length > 400) printLog.splice(0, printLog.length - 400);
      el.dispatchEvent(new CustomEvent("companion-print", { detail: { text: String(line), mac }, bubbles: true, composed: true }));
    });
    py.globals.set("_comp_tx", (src, dst, hex) => {
      bus.send(String(src), String(dst), hexToBytes(String(hex)));
      return String(dst) === "ff:ff:ff:ff:ff:ff" || bus.macs().includes(String(dst)) ? 1 : 0;
    });
    py.globals.set("_comp_now", () => clock.nowMs());
    await py.runPythonAsync(`
import sys
sys.path.insert(0, "/sim/py")
from companion_host import get_host
_host = get_host()
_host.set_print_callback(_comp_print)
_host.set_status_callback(_comp_status)
_host.bootstrap(workdir="/sim/companion_fs", mac=${JSON.stringify(mac)})
import splat_hub
splat_hub.set_write_callback(_comp_write)
import time_patch
time_patch.set_clock_source(_comp_now)
_host.sim_state.set_radio_tx(_comp_tx)
`);
    splatHub = py.pyimport("splat_hub");
    splatMac = String(py.globals.get("_host").splat_mac);
    const simState = py.pyimport("sim_state");
    detach = bus.attach(mac, (src, payload) => simState.deliver_enow(src, bytesToHex(payload)));
    await py.runPythonAsync("_comp_task = await _host.start()");
    ready = true;
    el.dataset.ready = "1";
    statusEl.textContent = "";
  }

  function boot() {
    if (!booting) {
      booting = start().catch((err) => {
        statusEl.textContent = `companion failed to start: ${err.message || err}`;
        el.dataset.error = String(err.message || err);
        throw err;
      });
    }
    return booting;
  }

  return {
    el,
    mac,
    splat,
    get ready() { return ready; },
    get prints() { return printLog.slice(); },
    boot,
    press,

    async setGame(slug, src) {
      await boot();
      py.globals.set("_comp_slug", slug);
      py.globals.set("_comp_src", src);
      await py.runPythonAsync("_host.set_game(_comp_slug, _comp_src)");
    },

    async destroy() {
      el.remove();
      if (detach) detach();
      detach = null;
      if (py && ready) await py.runPythonAsync("await _host.stop()");
    },
  };
}

export function createCompanionPanel({ room }) {
  // The companions stand beside the wand, after the displays.
  const shelf = document.createElement("div");
  shelf.className = "companion-shelf";
  shelf.slot = "ctrl";
  room.wand.appendChild(shelf);

  /** [{ dev }] in order. */
  let list = [];
  let game = null;
  let placedIn = null;

  function send(mac, msg) {
    room.bus.send(ROOM_MAC, mac, new TextEncoder().encode(JSON.stringify(msg)));
  }

  /** Install the splat file and tell the companion to run it (unicast,
   * so the wand does not take it as a force-switch). */
  async function startOn(d, g, stale) {
    await d.dev.setGame(g.slug, g.src);
    if (stale?.() || !list.includes(d)) return;
    send(d.dev.mac, { type: "start_game", name: g.slug });
  }

  function place(d) {
    (placedIn || shelf).appendChild(d.dev.el);
  }

  function add() {
    const i = list.length;
    const d = {};
    d.dev = createCompanionDevice({ bus: room.bus, clock: room.clock, mac: companionMac(i), label: `Splat ${i + 1}` });
    list.push(d);
    place(d);
    return d;
  }

  function remove(d) {
    list = list.filter((x) => x !== d);
    d.dev.destroy().catch((err) => console.error("splat companion stop", err));
  }

  /** The wand is drawn smaller while Splats stand beside it. */
  function markSplats() {
    room.wand.toggleAttribute("splats", !placedIn && list.length > 0);
  }

  function redraw() {
    room.panel("wands")?.redraw?.();
    room.panel("displays")?.refresh();
    markSplats();
  }

  return {
    get companions() { return list.map((d) => d.dev); },

    async sync(g, stale) {
      game = g;
      const want = g ? Math.min(MAX_COMPANIONS, room.splatCount) : 0;
      while (list.length > want) remove(list[list.length - 1]);
      while (list.length < want) add();
      redraw();
      if (g) await Promise.all(list.map((d) => startOn(d, g, stale)));
    },

    stop() {
      for (const d of list) if (d.dev.ready) send(d.dev.mac, { type: "stop" });
    },

    restart() {
      if (!game) return;
      for (const d of list) if (d.dev.ready) send(d.dev.mac, { type: "start_game", name: game.slug });
    },

    placeIn(el) {
      placedIn = el;
      for (const d of list) place(d);
      markSplats();
    },
  };
}
