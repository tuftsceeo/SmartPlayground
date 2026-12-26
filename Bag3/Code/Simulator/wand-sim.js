/**
 * <wand-sim> — embeddable wand game simulator (Pyodide + shadow DOM).
 *
 * The wand on its tilt/press pad with its controls (js/controls.js), and four
 * pop-ups. In simple mode the element is not a containing block, so a pop-up
 * covers the host's nearest positioned ancestor rather than only the panel.
 *
 * Attributes/props: game, autostart, controls, source, muted, advanced
 * (shows the axis readout, the custom tag / radio message drawer and the
 * hardware dials; off by default). The panel draws no console or log: every
 * line goes out as a sim-log event for the host to show.
 *
 * Attributes the element or <sim-room> sets for styling: overlay (the pop-up
 * showing), paired and splats (an icon display or Splats stand beside the
 * wand), small and minimized (in a card of the all-wands dialog), preview (the
 * host page sizes the wand itself: a padded card that keeps its pop-ups).
 *
 * Events:
 *   sim-ready, sim-frame, sim-print, sim-stopped, sim-ended (play() returned)
 *   sim-log — detail.text: one console line (the game's prints, scanned
 *     tags, heard radio messages, library traces)
 *   sim-loaded — detail.capabilities is get_capabilities() for the game
 *     just loaded; fired before autostart starts it
 *   sim-error — detail.phase is one of "boot" / "load" / "run"
 *   sim-overlay-action — detail is { kind, action }, fired when a button on
 *     one of the overlays is pressed (see showOverlay below)
 *   sim-enow-sent — detail is { kind, data, mac }, fired when the running
 *     game transmits over ESP-NOW.
 */

import { createRenderer, dutyRgbToCss, WAND_STYLE } from "./js/renderer.js";
import { getAccel, setPadTilt, setPose, fireMove, cancelMove } from "./js/motion.js";
import { createAudio } from "./js/audio.js";
import { createControls, CONTROLS_STYLE } from "./js/controls.js";
import { DEVICE_STYLE } from "./js/panels/minimize.js";
import { icon } from "./js/icons.js";
import { bootWand, wireCallbacks, loadPyodideNoJspi } from "./js/pyboot.js";
import { mergeProfile } from "./js/tag_groups.js";

const PYODIDE_VERSION = "0.27.0";
const PYODIDE_CDN = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

/** The character pictures ChatBroadcast/ holds, beside this folder. */
const PICTURES = "../ChatBroadcast/assets/characters/";

/**
 * The four pop-ups. The `banner` one sits at the bottom with no scrim; the
 * rest are centered cards over a scrim. Of the button styles, "ghost" is
 * outlined, "link" is text only and the others are the main action, which is
 * drawn first wherever it is in the list.
 */
const OVERLAYS = {
  "game-over": {
    picture: { file: "wands-and-hub-with-trophy.png", width: 214, height: 180 },
    title: "Game over", message: "the stop card ended the round",
    buttons: [
      { action: "play-again", label: "Play again →", style: "pink" },
      { action: "close", label: "Close", style: "ghost" },
    ],
  },
  "cant-simulate": {
    picture: { file: "wand-confused-by-tangle.png", width: 191, height: 140 },
    title: "Can't simulate",
    message: "this game is a bit too tricky for the practice window — send it to the chat first so we can check the code for bugs before you try it on your wand",
    buttons: [
      { action: "debug-in-chat", label: "Check it in chat first →", style: "pink" },
      { action: "send-to-box", label: "Send to teacher hub anyway", style: "ghost" },
      { action: "close", label: "Got it", style: "link" },
    ],
  },
  welcome: {
    picture: { file: "three-wands-jumping-in-window.png", width: 218, height: 150 },
    title: "Welcome", message: "chat an idea, or load a saved game",
    buttons: [
      { action: "start-chat", label: "Start a chat →", style: "pink" },
      { action: "load-saved", label: "Load saved code", style: "ghost" },
    ],
  },
  paused: {
    banner: true,
    title: "Simulation paused", message: "play it to start again",
    buttons: [{ action: "play-it", label: "Play it →", style: "pink" }],
  },
};

const SHELL_STYLE = `
:host {
  /* As tall as its content; --wand-min-height can set a floor. */
  display: flex;
  flex-direction: column;
  min-height: var(--wand-min-height, 0);
  font-family: var(--wand-font, 'Nunito', ui-sans-serif, system-ui, sans-serif);
  color: var(--wand-fg, #2b2523);
  background: var(--wand-bg, #ffffff);
  border-radius: var(--wand-radius, 24px);
  box-shadow: var(--wand-shadow, 0 12px 14px rgba(43,37,35,.12));
  box-sizing: border-box;
}
/* The container is .wrap, not the host, so that a pop-up covers what the page
   around the wand gives it in this mode too. */
:host([advanced]) .wrap { container: wand-sim / inline-size; overflow: hidden; }
/* A minimized wand is out of the way; its pop-ups still cover the dialog. */
:host([small][minimized]) { min-height: 0; }
:host([small][minimized]) .wrap { display: none; }
:host([preview]:not([small], [advanced])) { position: relative; padding: 24px; }
/* Room for the tallest pop-up. */
:host([preview][overlay]:not([small], [advanced], [overlay="paused"])) { min-height: 620px; }
/* --sim-zoom draws the devices smaller on a phone (ChatBroadcast), but not the
   pop-ups or the all-wands dialog. */
:host(:not([small])) .wrap { zoom: var(--sim-zoom, 1); }
/* :host's box-sizing doesn't inherit into the shadow tree (box-sizing
   isn't an inherited property), so every bordered element below would size
   as content-box by default — a border adding to, rather than eating into,
   its declared width. */
*, *::before, *::after { box-sizing: border-box; }

.wrap { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; }

/* ── Overlays ────────────────────────────────────────────────────────── */
.ov-scrim { position: absolute; inset: 0; z-index: 8; background: var(--ov-scrim, rgba(29,27,32,.42)); }
.ov-card {
  position: absolute; inset: 0; margin: auto; z-index: 9;
  width: 420px; max-width: calc(100% - 48px); height: fit-content; max-height: calc(100% - 48px); overflow: auto;
  padding: 30px; border-radius: 34px; background: #fff; border: 2px solid #3a3330; box-shadow: 0 8px 0 #3a3330;
  display: flex; flex-direction: column; align-items: center; gap: 14px; text-align: center;
  animation: ov-pop .45s cubic-bezier(.3,1.6,.5,1) both;
}
.ov-card img { flex: none; object-fit: contain; }
.ov-title { margin: 0; font: 600 28px/34px 'Fredoka', 'Nunito', system-ui, sans-serif; }
.ov-sub { margin: 0; font: 400 20px/26px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; }
.ov-actions { align-self: stretch; display: flex; flex-direction: column; gap: 8px; padding-top: 6px; }
.ov-btn {
  flex: none; display: flex; align-items: center; justify-content: center;
  min-height: 52px; padding: 0 24px; border-radius: 999px; cursor: pointer; color: #2b2523;
  background: #4fd4ba; border: 2px solid #3a3330; box-shadow: 0 4px 0 #3a3330;
  font: 800 16px/20px 'Nunito', system-ui, sans-serif;
  transition: transform .3s cubic-bezier(.3,1.7,.5,1), box-shadow .2s;
}
.ov-btn.ghost { padding: 0 22px; background: #fff; border-color: #c9dbea; box-shadow: none; }
.ov-btn.link { min-height: 44px; padding: 0 12px; background: none; border: 0; box-shadow: none; color: #1f6ea8; font-size: 15px; }
.ov-btn:hover { transform: translateY(-2px); }
.ov-btn:not(.ghost, .link):hover { box-shadow: 0 7px 0 #3a3330; }
.ov-btn:not(.ghost, .link):active { transform: translateY(4px); box-shadow: 0 0 0 #3a3330; }
.ov-btn:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }
.ov-card.is-banner {
  inset: auto 24px 24px; width: fit-content; max-width: none; margin: 0 auto; overflow: visible;
  padding: 12px 12px 12px 14px; border-radius: 999px; box-shadow: 0 4px 0 #3a3330;
  flex-direction: row; text-align: left;
}
.ov-card:not(.is-banner) .ov-copy { display: contents; }
.is-banner .ov-icon { display: flex; padding: 8px; border-radius: 50%; background: #4fd4ba; color: #fff; }
.is-banner .ov-title { font: 800 16px/20px 'Nunito', system-ui, sans-serif; }
.is-banner .ov-sub { font-size: 16px; line-height: 18px; }
.is-banner .ov-actions { padding: 0; }
.is-banner .ov-btn { min-height: 44px; font-size: 15px; white-space: nowrap; }
/* On a phone the practice window is too short to hold a card. */
@media (max-width: 768px) {
  .ov-scrim, .ov-card:not(.is-banner) { position: fixed; }
}
@media (min-width: 769px) {
  :host([preview]:not([small], [advanced])) .ov-scrim { border-radius: inherit; }
}
@keyframes ov-pop { from { opacity: 0; transform: translateY(16px) scale(.96) } }
@media (prefers-reduced-motion: reduce) {
  .ov-card { animation: none; }
  .ov-btn { transition: none; }
  .ov-btn:hover, .ov-btn:not(.ghost, .link):active { transform: none; }
}
`;

const STYLE = SHELL_STYLE + DEVICE_STYLE + WAND_STYLE + CONTROLS_STYLE;

/**
 * A Python bytes literal for `str`, hex-escaped throughout so nothing in
 * the text can terminate the literal or be re-interpreted as an escape.
 * ESP-NOW payloads are compared as bytes on the wire (freeze_dance.py's
 * MSG_GO is `b"FD_GO"`), so a str would never compare equal.
 */
function pyBytes(str) {
  let out = 'b"';
  for (const ch of String(str)) {
    for (const byte of new TextEncoder().encode(ch)) {
      out += "\\x" + byte.toString(16).padStart(2, "0");
    }
  }
  return out + '"';
}

function assetUrl(rel) {
  return new URL(rel, import.meta.url).href;
}

/**
 * The Python files in js/pyboot.js FILE_LIST are one unit with this file: the bootstrap
 * calls sim_state functions by name, so a stale copy of any of them breaks
 * boot outright (an old sim_state.py against a new wand-sim.js raises
 * `no attribute 'set_error_callback'`). A plain static server sends no
 * Cache-Control, which leaves the browser free to heuristically cache the
 * .py files while revalidating this module — exactly that skew. "no-cache"
 * forces revalidation; it still takes a 304, so it stays cheap.
 */
async function fetchText(rel) {
  const res = await fetch(assetUrl(rel), { cache: "no-cache" });
  if (!res.ok) throw new Error(`fetch ${rel}: ${res.status}`);
  return res.text();
}

// Frequency -> color for the speaker. Not melody-specific: melody.py,
// sound.py, and nfc_sound.py all share this exact table (vendor/lib/
// buzzer.py's NOTE_FREQ paired with vendor/lib/leds.py's RED/ORANGE/...).
// Games whose beeps aren't musical notes (jump, rainbow, ...) fall back to
// gold rather than a mismatched note color.
const NOTE_COLOR_HZ = [
  [262, [130, 0, 0]],     // RED
  [294, [120, 40, 0]],    // ORANGE
  [330, [110, 120, 0]],   // YELLOW
  [349, [0, 230, 0]],     // GREEN
  [392, [0, 20, 255]],    // BLUE
  [440, [50, 0, 250]],    // PURPLE
  [494, [200, 80, 120]],  // PINK
  [523, [140, 150, 150]], // WHITE
];
const SPEAKER_FALLBACK_RGB = [255, 210, 63]; // gold
const NOTE_MATCH_TOLERANCE_HZ = 15;

function speakerColorForFreq(freq) {
  let best = SPEAKER_FALLBACK_RGB;
  let bestDist = Infinity;
  for (const [hz, rgb] of NOTE_COLOR_HZ) {
    const d = Math.abs(hz - freq);
    if (d < bestDist) {
      bestDist = d;
      best = d <= NOTE_MATCH_TOLERANCE_HZ ? rgb : SPEAKER_FALLBACK_RGB;
    }
  }
  return dutyRgbToCss(best, 1);
}

// How often the advanced axis readout is refreshed. The motion loop itself
// runs every frame (the Python side needs that); redrawing three bars at
// 60Hz is just churn.
const AXIS_REFRESH_MS = 100;


class WandSim extends HTMLElement {
  static get observedAttributes() {
    return ["game", "autostart", "controls", "advanced"];
  }

  constructor() {
    super();
    this._root = this.attachShadow({ mode: "open" });
    this._pyodide = null;
    this._ready = false;
    this._source = null;
    this._raf = 0;
    this._audio = null;
    this._renderer = null;
    this._controls = null;
    this._lastAxisPush = 0;
    this._openOverlay = null;
  }

  /** Touch an NFC tag to the wand, as a tag chip under the wand does. */
  tapTag(cmd) {
    this._logLine(`tag "${cmd}"`);
    this._runPython(`sim_state.tap_nfc(${JSON.stringify(cmd)})`);
  }

  get game() { return this.getAttribute("game") || "jump"; }
  set game(v) { this.setAttribute("game", v); }

  get autostart() { return this.hasAttribute("autostart"); }
  set autostart(v) { v ? this.setAttribute("autostart", "") : this.removeAttribute("autostart"); }

  // Gates the axis readout, the custom tag / radio message drawer and the
  // hardware dials — off by default so a teacher-facing embed
  // doesn't show technical dials unless the host app opts in.
  get advanced() { return this.hasAttribute("advanced"); }
  set advanced(v) { v ? this.setAttribute("advanced", "") : this.removeAttribute("advanced"); }

  get muted() { return this._audio ? this._audio.isMuted() : false; }
  set muted(v) {
    this._audio?.setMuted(!!v);
    this._controls?.setMuted(!!v);
  }

  /** Per-game teacher copy (button kind / motion vocabulary / hint) for
   * a game loaded from `source`. py/runtime.py's _TEACHER_TABLE is keyed
   * by vendored module name, so source-loaded code always falls back to
   * "show every control" — which is why a custom melody.py shows the whole
   * pose-and-move wall instead of just its note tags. A host that knows
   * what its own example needs supplies that here; the tag list and
   * battery flag still come from the loaded module itself.
   * Shape: { button: "tap"|"hold"|"none", motion: [...], hint: "",
   *   tagGroups: [["caller", "player"], ["go"]], resetTag: "melody" } — the
   *   last two: js/tag_groups.js. */
  get profile() { return this._profile; }
  set profile(v) {
    this._profile = v || null;
    if (this._ready) this._applyCapabilities();
  }

  /** The wand's Pyodide, once sim-ready has fired (null before). Hosts
   * such as <sim-room> use it to attach the radio to a bus. */
  get pyodide() { return this._ready ? this._pyodide : null; }

  get source() { return this._source; }
  set source(v) {
    this._source = v;
    if (this._ready) this._loadAndMaybeStart();
  }

  connectedCallback() {
    // A move to another parent (sim-room's all-wands overlay) reconnects
    // within the same task: keep running rather than boot again.
    if (this._live) return;
    this._live = true;
    this._renderShell();
    this._boot();
  }

  disconnectedCallback() {
    queueMicrotask(() => {
      if (this.isConnected || !this._live) return;
      this._live = false;
      cancelAnimationFrame(this._raf);
      this._audio?.dispose();
      this._renderer?.dispose();
      this._controls?.dispose();
      this._runPython("await stop()").catch(() => {});
    });
  }

  attributeChangedCallback(name) {
    if (name === "advanced") this._controls?.setAdvanced(this.advanced);
    if (!this._ready) return;
    if (name === "game") this._loadAndMaybeStart();
  }

  _renderShell() {
    this._root.innerHTML = "";
    const style = document.createElement("style");
    style.textContent = STYLE;
    this._root.appendChild(style);

    const wrap = document.createElement("div");
    wrap.className = "wrap";
    wrap.innerHTML = `
      <div data-el="controls"></div>
    `;
    this._root.appendChild(wrap);


    this._audio = createAudio({
      // Fires well after boot (only once a real PWM/motor write happens),
      // so referencing this._controls here is safe even though controls
      // isn't created until a few lines below this.
      onBuzzerChange: (on, freq) => this._controls?.setBuzzerStatus(on ? `${freq} Hz` : "off"),
      onMotorChange: (on) => {
        this._controls?.setMotorStatus(on ? "on" : "off");
        this._renderer?.setMotor(on);
      },
    });
    // Unlock audio directly from a real pointer event — see unlock()'s
    // docstring in audio.js for why this can't just happen from setPwm().
    wrap.addEventListener("pointerdown", () => this._audio.unlock());

    this._controls = createControls(wrap.querySelector('[data-el="controls"]'), {
      onButton: (down) => this._setButton(down),
      onPose: (name) => { setPose(name); this._pushAccel(); },
      onMove: (kind, opts) => {
        const ms = fireMove(kind, opts);
        this._renderer.playGesture(kind, ms);
        this._pushAccel();
      },
      onTilt: (x, y, inverted, slow) => {
        setPadTilt(x, y, inverted);
        this._renderer.setTilt3d(x * 100, y * 100, slow);
        this._pushAccel();
      },
      onFaceFlip: (down, pose) => {
        setPose(pose);
        this._renderer.setFaceDown(down);
        this._pushAccel();
      },
      onMute: (m) => this._audio.setMuted(m),
      onRestart: () => this.restart(),
      onBattery: (soc) => this._runPython(`sim_state.set_battery(soc=${soc})`),
      onLux: (lux) => this._runPython(`sim_state.set_ambient_lux(${lux})`),
      onNfc: (cmd) => this.tapTag(cmd),
      onEnow: (msgType, data) => {
        this._logLine(data ? `heard ${msgType} "${data}"` : `heard "${msgType}"`);
        const args = data == null
          ? JSON.stringify(msgType)
          : `${JSON.stringify(msgType)}, ${pyBytes(data)}`;
        this._runPython(`sim_state.enqueue_enow(${args})`);
      },
    });

    // The wand lives inside the control panel's pad, so the renderer
    // mounts into the host the panel hands back.
    this._renderer = createRenderer(this._controls.wandHost, {
      onButtonTap: (down) => this._setButton(down),
    });

    this._controls.setAdvanced(this.advanced);
    this._setStatus("loading", "loading…");
  }

  /**
   * Status is one line under the wand: which way the wand is facing, then
   * the run state. An error's real message replaces the state word rather
   * than collapsing to "error", so a real failure surfaces rather than
   * waiting on someone to hover.
   */
  _setStatus(kind, text) {
    this._controls?.setRunState(kind, text);
  }

  _logLine(text) {
    this.dispatchEvent(new CustomEvent("sim-log", { detail: { text } }));
  }

  // ── Overlays ────────────────────────────────────────────────────────

  /**
   * Show one of the pop-ups.
   *
   * kind: "game-over" | "cant-simulate" | "welcome" | "paused"
   * opts.title / opts.message override the built-in copy (the auto-shown
   *   "cant-simulate" uses this to say which phase failed).
   * opts.buttons overrides the button row, as
   *   [{ action, label, style: "ghost"|"link"|"pink"|"teal" }].
   *
   * Every button dispatches `sim-overlay-action` with { kind, action } and
   * then closes the overlay; a host that wants it to stay open can call
   * showOverlay again from its listener.
   */
  showOverlay(kind, opts = {}) {
    const spec = OVERLAYS[kind];
    if (!spec) throw new Error(`wand-sim: no overlay named "${kind}"`);
    this.hideOverlay();

    const title = opts.title != null ? opts.title : spec.title;
    const message = opts.message != null ? opts.message : spec.message;
    // The main action leads, then the outlined ones, then the text ones.
    const rank = (b) => ["ghost", "link"].indexOf(b.style || "ghost");
    const buttons = [...(opts.buttons || spec.buttons)].sort((a, b) => rank(a) - rank(b));

    const frag = document.createDocumentFragment();
    let scrim = null;
    if (!spec.banner) {
      scrim = document.createElement("div");
      scrim.className = "ov-scrim";
      scrim.addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("sim-overlay-action", { detail: { kind, action: "close" } }));
        this.hideOverlay();
      });
      frag.appendChild(scrim);
    }

    const card = document.createElement("div");
    card.className = `ov-card${spec.banner ? " is-banner" : ""}`;
    card.setAttribute("role", spec.banner ? "status" : "dialog");
    if (!spec.banner) card.setAttribute("aria-modal", "true");
    const pic = spec.picture;
    card.innerHTML = `
      ${pic
    ? `<img src="${assetUrl(PICTURES + pic.file)}" alt="" width="${pic.width}" height="${pic.height}">`
    : `<span class="ov-icon">${icon("play")}</span>`}
      <div class="ov-copy">
        <h2 class="ov-title">${title}</h2>
        <p class="ov-sub">${message}</p>
      </div>
      <div class="ov-actions">
        ${buttons.map((b) => `<button type="button" class="ov-btn ${b.style || "ghost"}" data-action="${b.action}">${b.label}</button>`).join("")}
      </div>
    `;
    for (const b of card.querySelectorAll("[data-action]")) {
      b.addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("sim-overlay-action", {
          detail: { kind, action: b.dataset.action },
        }));
        this.hideOverlay();
      });
    }
    frag.appendChild(card);

    this._root.appendChild(frag);
    this._openOverlay = { kind, nodes: [scrim, card].filter(Boolean) };
    this.setAttribute("overlay", kind);
    // Focus the primary action so the pop-up is reachable by keyboard.
    if (!spec.banner && this._mayTakeFocus()) card.querySelector(".ov-btn")?.focus({ preventScroll: true });
  }

  /** A pop-up can open at any time (a slow load failing, a game ending), so
   * it takes the focus only from this simulator (the whole <sim-room> when
   * in one) or from nothing, and never while a pop-up of the page is open
   * (.overlay-view: ChatBroadcast's, not all marked aria-modal). Otherwise
   * Tab still reaches its buttons. */
  _mayTakeFocus() {
    let sim = this;
    while (sim.getRootNode().host) sim = sim.getRootNode().host;
    for (const el of document.querySelectorAll('[aria-modal="true"], .overlay-view')) {
      if (!el.contains(sim) && el.getClientRects().length) return false;
    }
    const active = document.activeElement;
    return !active || active === document.body || sim.matches(":focus-within");
  }

  /** Which overlay is showing, or null. */
  get overlay() { return this._openOverlay?.kind || null; }

  hideOverlay() {
    if (!this._openOverlay) return;
    for (const n of this._openOverlay.nodes) n.remove();
    this._openOverlay = null;
    this.removeAttribute("overlay");
  }

  async _boot() {
    try {
      await this._loadPyodide();
      await bootWand(this._pyodide, fetchText);

      // Wire JS callbacks into sim_state
      const self = this;
      const cb = {};
      cb.set_led_callback = (pixels) => {
        const arr = pixels.toJs ? pixels.toJs() : pixels;
        const flat = Array.from(arr).map((p) => {
          const t = p.toJs ? p.toJs() : p;
          return [t[0] | 0, t[1] | 0, t[2] | 0];
        });
        self._renderer.applyFrame(flat);
        self.dispatchEvent(new CustomEvent("sim-frame", { detail: { pixels: flat } }));
      };
      cb.set_pwm_callback = (f, d) => {
        self._audio.setPwm(f, d);
        const freq = Number(f) || 0;
        const on = freq > 20 && (Number(d) || 0) > 0;
        const color = on ? speakerColorForFreq(freq) : null;
        self._renderer.setSpeakerColor(color);
        // One expanding ring per note, in that note's own color — the
        // visible counterpart of a beep for anyone with sound off.
        if (on) self._renderer.ping(color);
      };
      cb.set_motor_callback = (on) => self._audio.setMotor(!!on);
      cb.set_print_callback = (t) => {
        const line = String(t);
        self._logLine(line);
        self.dispatchEvent(new CustomEvent("sim-print", { detail: { text: line } }));
      };
      // Diagnostic trace, not a failure — a library that wouldn't load, a
      // radio message going out. This used to be wired to sim-error, which
      // meant every ESP-NOW broadcast read as a crash to the host.
      cb.set_log_callback = (t) => {
        self._logLine(String(t));
      };
      // A traceback out of the running game goes through the same path as a
      // boot/load failure: the game is dead either way, and leaving only a
      // red status line behind is too quiet for something this final.
      cb.set_error_callback = (t) => {
        self._fail("run", String(t));
      };
      cb.set_end_callback = () => {
        self._setStatus("stopped", "game ended");
        self.showOverlay("game-over", { title: "Game ended", message: "the game finished" });
        self.dispatchEvent(new CustomEvent("sim-ended"));
      };
      cb.set_enow_sent_callback = (kind, data, mac) => {
        self.dispatchEvent(new CustomEvent("sim-enow-sent", {
          detail: { kind: String(kind), data: String(data || ""), mac: String(mac || "") },
        }));
      };
      await wireCallbacks(this._pyodide, cb);
      // Held once so per-frame accel/button pushes call methods directly
      // instead of recompiling a Python source string every tick.
      this._sim = this._pyodide.pyimport("sim_state");

      this._ready = true;
      this._setStatus("ready", "ready");
      this.dispatchEvent(new CustomEvent("sim-ready"));
      this._startMotionLoop();
      await this._loadAndMaybeStart();
    } catch (err) {
      console.error(err);
      this._fail("boot", err);
    }
  }

  /**
   * A failure surfaces three ways at once, because none of them alone is
   * enough: the status line (so it can't be missed), a `sim-error` event
   * (so the host can word it for its own audience) and the "Can't
   * simulate" overlay (so nobody sits watching a dead panel). The raw
   * message goes to the console too.
   */
  _fail(phase, err) {
    const message = err && err.message ? err.message : String(err);
    this._setStatus("error", message);
    // boot = Pyodide itself never came up, so there is no game to check in
    // the chat. load = it wouldn't compile; run = it crashed mid-play: the
    // pop-up's own copy covers both.
    this.showOverlay("cant-simulate", phase !== "boot" ? {} : {
      message: "the practice window isn't available right now — you can still send this game to your wand",
      buttons: [
        { action: "send-to-box", label: "Send to teacher hub →", style: "teal" },
        { action: "close", label: "Got it", style: "link" },
      ],
    });
    this.dispatchEvent(new CustomEvent("sim-error", { detail: { message: String(err), phase } }));
  }

  async _loadPyodide() {
    if (!window.loadPyodide) {
      await new Promise((resolve, reject) => {
        const s = document.createElement("script");
        s.src = PYODIDE_CDN + "pyodide.js";
        s.onload = resolve;
        s.onerror = () => reject(new Error("Failed to load pyodide.js"));
        document.head.appendChild(s);
      });
    }
    this._pyodide = await loadPyodideNoJspi(window.loadPyodide, { indexURL: PYODIDE_CDN });
  }

  async _runPython(code) {
    if (!this._pyodide) return;
    return this._pyodide.runPythonAsync(code);
  }

  _setButton(down) {
    if (this._sim) this._sim.set_button(!!down);
    this._renderer.setButtonDown(!!down);
  }

  _pushAccel() {
    if (!this._sim) return;
    const a = getAccel();
    this._sim.set_accel(a.x, a.y, a.z);
  }

  _startMotionLoop() {
    const loop = (t) => {
      if (this._ready) {
        this._pushAccel();
        if (t - this._lastAxisPush > AXIS_REFRESH_MS) {
          this._lastAxisPush = t;
          this._controls.setAxes(getAccel());
        }
      }
      this._raf = requestAnimationFrame(loop);
    };
    this._raf = requestAnimationFrame(loop);
  }

  /** Host-supplied profile keys win over the runtime's defaults; anything
   * it doesn't mention (nfcTags, battery) stays derived from the code. */
  _applyCapabilities() {
    if (!this._caps) return;
    // `game` lets the panel pick the ESP-NOW vocabulary this game listens
    // for; source-loaded code has no vendored name to match on.
    const base = { ...this._caps, game: this._source ? null : this.game };
    this._controls.setCapabilities(mergeProfile(base, this._profile));
  }

  async _loadAndMaybeStart() {
    if (!this._ready) return;
    this._setStatus("loading", "loading game…");
    this._controls.setRestartEnabled(false);
    try {
      await this._runPython("await stop()");

      // A freshly-picked-up wand starts at rest; don't carry a pose or an
      // in-flight gesture over from whatever the previous game left it in.
      cancelMove();
      setPose("tip_up");
      this._renderer.setFaceDown(false);
      this._renderer.setTilt3d(0, 0);
      this._controls.resetPose();
      this._pushAccel();

      const src = this._source;
      if (src) {
        // Pass source via a Python global to avoid escaping nightmares.
        this._pyodide.globals.set("_game_source", src);
        await this._runPython("load_game(_game_source)");
      } else {
        const name = this.game.replace(/\.py$/, "");
        await this._runPython(`load_game(${JSON.stringify(name)})`);
      }
      const caps = await this._pyodide.runPythonAsync("get_capabilities()");
      this._caps = caps.toJs ? caps.toJs({ dict_converter: Object.fromEntries }) : caps;
      this._applyCapabilities();
      this._setStatus("loaded", `loaded ${this._source ? "custom" : this.game}`);
      this._controls.setRestartEnabled(true);
      this.dispatchEvent(new CustomEvent("sim-loaded", { detail: { capabilities: this._caps } }));
      if (this.autostart) {
        await this.start();
      }
    } catch (err) {
      // A syntax error or unsupported import in generated/loaded source
      // throws here (compile or module-exec failure) — surface it as a
      // load-phase failure instead of an unhandled rejection, so the panel
      // doesn't get stuck on "loading game…".
      console.error(err);
      this._fail("load", err);
    }
  }

  async start() {
    if (!this._ready) return;
    this._setStatus("running", "running");
    await this._runPython("await start()");
  }

  async stop() {
    await this._runPython("await stop()");
    this._setStatus("stopped", "stopped");
    this.dispatchEvent(new CustomEvent("sim-stopped"));
  }

  /** Stop and restart the currently loaded game fresh (same game, new
   * instance state) — the "start over" affordance for the host page. */
  async restart() {
    if (!this._ready) return;
    this.hideOverlay();
    await this.stop();
    cancelMove();
    setPose("tip_up");
    this._renderer.setFaceDown(false);
    this._renderer.setTilt3d(0, 0);
    this._controls.resetPose();
    this._pushAccel();
    await this.start();
  }
}

customElements.define("wand-sim", WandSim);
export { WandSim, OVERLAYS, PYODIDE_CDN };
