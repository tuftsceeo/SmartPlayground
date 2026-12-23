/**
 * Simulator control panel.
 *
 * Simple mode is one centered column, as the design boards draw it: the
 * devices side by side (the wand on its pad, then whatever sim-room puts in
 * the "ctrl" slot), the pad's hint, Flip, Jump and Shake, the NFC tags, and
 * a row with the sound button and sim-room's "foot" slot.
 *
 * Advanced mode has two panes: the wand's pad with a live axis readout, a
 * status line and "Turn over" at the left; the toolbar (sound / start over),
 * the one-shot gestures, the "ctrl" slot and the advanced block at the
 * right. It is the host's `advanced` attribute. setAdvanced() moves the few
 * parts both modes share. The pad tilts the wand as you move over it and
 * presses its button when clicked. The panel draws no console, log or radio
 * readout; wand-sim reports those as events for the host to show.
 *
 * Controls stay filtered by the loaded game's capabilities
 * (py/runtime.py:get_capabilities()) so only inputs the game actually reads
 * are shown — a game that never checks for a shake doesn't offer a Shake
 * button. The pad and the wand's own button are the exception: they are the
 * wand itself, not an affordance the panel adds, so they are always live.
 */

import { icon } from "./icons.js";
import { labelMinButton } from "./panels/minimize.js";

const POSE_LABELS = {
  tip_up: "Upright",
  tip_down: "Upside Down",
  left_up: "Left Up",
  right_up: "Right Up",
  face_up: "Face Up",
  face_down: "Face Down",
};
const POSE_ORDER = ["tip_up", "tip_down", "left_up", "right_up", "face_up", "face_down"];

const MOVE_ORDER = ["jump", "shake", "flip"];
// "Spin" rather than "Flip" in the UI, per the artboard: what the player
// does is spin the wand over; `flip` stays the motion.js program name.
const MOVE_LABELS = { jump: "Jump", shake: "Shake", flip: "Spin" };
const MOVE_ICONS = { jump: "arrow-up", shake: "vibrate", flip: "shuffle" };

// ESP-NOW messages a game listens for, keyed by vendored game name. The
// simulator has no second wand, so these buttons stand in for one. `stop`
// and `start_game` are what the hub broadcasts and every game watches for;
// a raw payload is the game's own wire format.
const RADIO_COMMON = [
  { label: "stop", type: "stop" },
  { label: "start_game", type: "start_game" },
];
const RADIO_BY_GAME = {
  freeze_dance: [
    { label: "GO", type: "raw", data: "FD_GO" },
    { label: "FREEZE", type: "raw", data: "FD_FREEZE" },
    { label: "DANCE", type: "raw", data: "FD_DANCE" },
    { label: "RESET", type: "raw", data: "FD_RESET" },
  ],
  // A type that is JSON text goes out as that dict (sim_state.encode_panel_message).
  goalrace: [
    { label: "green won", type: '{"type": "winner", "team": "green"}' },
    { label: "blue won", type: '{"type": "winner", "team": "blue"}' },
  ],
};

/** Tag names drawn with a color swatch. */
const TAG_COLORS = {
  red: "#ff3b3b", orange: "#ff8a3d", yellow: "#ffd23f", green: "#22c35a",
  blue: "#3b5bff", purple: "#c03bff", pink: "#ff9cc6", white: "#ffffff",
};
const ROLE_TAGS = /^(code(maker|breaker)|player\w*|team\w*|x|o)$/;

/**
 * Sort tags into Roles, Tags (Controls and anything else) and Colors, in
 * that order.
 * @param {string[]} tags
 * @returns {{name: string, tags: string[]}[]}
 */
export function groupTags(tags) {
  const buckets = { Roles: [], Tags: [], Colors: [] };
  for (const t of tags) {
    const key = ROLE_TAGS.test(t) ? "Roles" : t in TAG_COLORS ? "Colors" : "Tags";
    buckets[key].push(t);
  }
  return Object.entries(buckets).filter(([, v]) => v.length).map(([name, list]) => ({ name, tags: list }));
}

// Pad coordinates run -100..100 on both axes; ±45 is where the artboard
// calls an orientation, matching the dashed circle it draws.
const PAD_RANGE = 230;
const PAD_THRESHOLD = 45;
// How long the pointer has to stop moving before the free-form tilt is
// quantized to the nearest named pose (see snapToPose).
const SETTLE_MS = 140;

const STATE_LABELS = {
  loading: "loading",
  ready: "ready",
  loaded: "loaded",
  running: "running",
  stopped: "stopped",
  error: "error",
};

/**
 * Which named orientation a pad position reads as (see js/motion.js's
 * setPadTilt). The dominant axis wins, and nothing within the threshold of
 * center counts as tilted: that's the wand upright, or upside down when
 * turned over.
 */
export function detectPose(ax, ay, inverted) {
  if (Math.abs(ay) >= Math.abs(ax)) {
    if (ay <= -PAD_THRESHOLD) return "face_up";
    if (ay >= PAD_THRESHOLD) return "face_down";
  } else {
    if (ax >= PAD_THRESHOLD) return inverted ? "left_up" : "right_up";
    if (ax <= -PAD_THRESHOLD) return inverted ? "right_up" : "left_up";
  }
  return inverted ? "tip_down" : "tip_up";
}

/** The shake slider's word for its value. */
function shakeLabel(v) {
  return v < 35 ? "Gentle" : v < 70 ? "Strong" : "Intense";
}

export const CONTROLS_STYLE = `
/* The hidden attribute has to beat the layout rules below, which all set
   display on the same elements that get hidden/shown by capability. */
[hidden] { display: none !important; }

.wand-controls { flex: 1; min-height: 0; display: flex; flex-wrap: wrap; align-items: stretch; width: 100%; }

/* ── Left pane: the wand and its pad ─────────────────────────────────── */
.sim-pane-wand {
  flex: 0 0 clamp(220px, 60%, 360px); min-width: 0;
  display: flex; flex-direction: column; gap: 6px;
  padding: 14px 0 14px 14px; box-sizing: border-box;
}
.pad-hint { font: 400 16px/20px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; }
/* Once the pad has been used the hint goes, but keeps its place, so the wand
   does not move under the pointer. */
.pad-hint.used { visibility: hidden; }
.axis-row { display: flex; flex-wrap: wrap; gap: 6px 12px; }
.axis { display: flex; align-items: center; gap: 5px; }
.axis-name { font: 700 10px ui-monospace, monospace; color: #8b859a; }
.axis-track { position: relative; width: 44px; height: 6px; border-radius: 3px; background: #e8e6f0; }
.axis-fill { position: absolute; top: 0; bottom: 0; background: #22c3a6; border-radius: 3px; transition: all .12s; }
.axis-val { font: 700 10px ui-monospace, monospace; color: #5b5468; width: 30px; text-align: right; }

.devices { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 40px; }
/* Above its neighbors: a wand turned on its side is wider than its column. */
.wand-col { position: relative; z-index: 1; display: flex; flex-direction: column; align-items: center; gap: 12px; min-width: 0; }
.pad { position: relative; touch-action: none; cursor: pointer; }
.pad.is-pressed { cursor: grabbing; }
.pad-guide { position: absolute; inset: 0; pointer-events: none; }
.pad-ring {
  position: absolute; left: 50%; top: 50%; transform: translate(-50%,-50%);
  width: 118px; height: 118px; border-radius: 50%; border: 1.5px dashed #c9dbea;
}
.pad-wand { pointer-events: none; }
/* Re-enabled on the wand itself so its drawn button stays clickable
   through the pad's pointer handling. */
.pad-wand .wand-body { pointer-events: auto; }
/* Things the host puts beside the drawn wand: a row along the pad's bottom edge. */
.pad-extras {
  position: absolute; left: 0; right: 0; bottom: 8px;
  display: flex; justify-content: center; pointer-events: none;
}

.pad-foot { display: flex; gap: 10px; align-items: flex-start; justify-content: space-between; }
.status { flex: 1 1 auto; display: flex; gap: 6px; align-items: center; font: 700 11px 'Nunito', system-ui, sans-serif; color: #5b5468; min-width: 0; }
.status-dot { width: 7px; height: 7px; border-radius: 50%; background: #22c3a6; flex: none; transition: background .2s; }
.status-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.status.is-loading .status-dot { background: #ffd23f; animation: status-pulse 1s ease-in-out infinite; }
.status.is-error { color: #b3261e; }
.status.is-error .status-dot { background: #b3261e; }
.status.is-stopped .status-dot { background: #c2b8d6; }
@keyframes status-pulse { 50% { opacity: .35 } }

/* ── Right pane: the controls ────────────────────────────────────────── */
.sim-pane-ctrl {
  flex: 1; min-width: 160px;
  display: flex; flex-direction: column; gap: 9px;
  padding: 14px 16px 14px 10px; box-sizing: border-box;
}
.ctrl-toolbar { display: flex; align-items: center; justify-content: flex-end; gap: 4px; }
.icon-btn {
  width: 44px; height: 44px; padding: 0; border-radius: 999px;
  border: 1.5px solid #c9dbea; background: #fff; color: #17527f; cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center;
}
.icon-btn:disabled { opacity: .7; cursor: not-allowed; }

/* Stacked icon-over-label button — Flip, Jump, Shake, Spin, Turn over. */
.btn-stack {
  width: 84px; height: 68px; padding: 0; border-radius: 20px;
  border: 1.5px solid #c9dbea; background: #fff; color: #2b2523;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
  font: 800 13px/16px 'Nunito', system-ui, sans-serif; cursor: pointer;
}
.btn-stack svg { color: #17527f; }
.btn-stack.is-active { background: #e8f4fd; border-color: #17527f; }
.icon-btn, .btn-stack, .tag-tile { transition: transform .3s cubic-bezier(.3,1.7,.5,1), background .2s; }
.icon-btn:hover:not(:disabled), .btn-stack:hover, .tag-tile:hover { transform: translateY(-2px); }
.tag-tile:active { transform: scale(.94); }
.icon-btn:focus-visible, .btn-stack:focus-visible, .tag-tile:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }
@media (prefers-reduced-motion: reduce) {
  .icon-btn, .btn-stack, .tag-tile { transition: none; }
  .icon-btn:hover:not(:disabled), .btn-stack:hover, .tag-tile:hover, .tag-tile:active { transform: none; }
}
/* Fixed width: the status text beside it changes on every orientation
   change, and a flexible button turned that into the whole row
   resizing. 84px fits "Turn over" on one line. */
.pad-foot .btn-stack { flex: 0 0 84px; }

.move-grid { display: flex; gap: 7px; margin-top: 12px; }
.move-grid > .btn-stack { flex: 1 1 0; min-width: 0; }
.shake-strength { display: flex; align-items: center; gap: 8px; min-width: 0; }
.shake-strength input[type=range] { flex: 1 1 auto; min-width: 40px; }
.shake-strength > span:first-child { font: 700 11px 'Nunito', system-ui, sans-serif; color: #231f2e; flex: none; }
.shake-val { font: 700 10px 'Nunito', system-ui, sans-serif; color: #5b5468; width: 38px; text-align: right; flex: none; }

.field-row { display: flex; gap: 6px; }
.field-row.divided { border-top: 1px solid #f4f2fa; padding-top: 9px; }
.field {
  flex: 1; min-width: 0; padding: 8px 11px; border-radius: 12px;
  border: 1.5px solid #e8e6f0; background: #fafafd; color: #231f2e;
  font: 600 11.5px 'Nunito', system-ui, sans-serif;
}
.field:focus { border-color: #ef4d92; box-shadow: 0 0 0 3px rgba(233,78,155,.14); background: #fff; outline: none; }
.btn-pink, .btn-purple {
  padding: 0 13px; border-radius: 12px; border: none; color: #fff;
  font: 800 11px 'Nunito', system-ui, sans-serif; cursor: pointer; flex: none;
}
.btn-pink { background: linear-gradient(135deg, #ef4d92, #d13a7c); }
.btn-purple { background: linear-gradient(135deg, #6c4cd1, #4f36a3); }

.zero-state { font: 400 16px/20px 'Patrick Hand', 'Nunito', system-ui, sans-serif; color: #5f5753; text-align: center; }

/* ── Advanced ────────────────────────────────────────────────────────── */
.adv-block { display: flex; flex-direction: column; gap: 6px; margin-top: auto; }
.uses-row { font: 700 11px ui-monospace, monospace; color: #c2b8d6; }
.drawer-toggle {
  width: 100%; display: flex; justify-content: space-between; align-items: center;
  background: none; border: 0; padding: 2px 0; color: #8b859a;
  font: 800 11px 'Nunito', system-ui, sans-serif; cursor: pointer;
  border-top: 1px solid #f4f2fa;
}
.drawer-toggle:hover { color: #6c4cd1; }
.drawer-body { display: flex; flex-direction: column; gap: 7px; padding: 8px 0 0; }
.dial-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.dial-row label { font: 700 11px 'Nunito', system-ui, sans-serif; color: #8b859a; display: flex; gap: 6px; align-items: center; }
.dial-row input[type=range] { width: 84px; }
.ctrl-btn {
  font: 700 11px 'Nunito', system-ui, sans-serif; padding: 6px 11px;
  border-radius: 12px; border: 1.5px solid #e8e6f0; background: #fff;
  color: #5b5468; cursor: pointer; transition: all .15s;
}
.ctrl-btn:hover { border-color: #6c4cd1; color: #6c4cd1; }
.adv-status { font: 700 11px ui-monospace, monospace; color: #8b859a; }

/* ESP-NOW: buttons that fake what a caller would broadcast. */
.radio-block { display: flex; flex-direction: column; gap: 4px; border-top: 1px solid #f4f2fa; padding-top: 7px; }
.radio-label { font: 800 10px 'Nunito', system-ui, sans-serif; letter-spacing: .06em; color: #c2b8d6; }
.radio-row { display: flex; flex-wrap: wrap; gap: 5px; }
.radio-btn {
  padding: 5px 10px; border-radius: 20px; border: 1.5px solid #e8e6f0;
  background: #f2eefc; color: #6c4cd1; cursor: pointer;
  font: 700 10.5px ui-monospace, monospace; transition: all .15s;
}
.radio-btn:hover { border-color: #6c4cd1; background: #e9e2fb; }

input[type=range] { accent-color: #ef4d92; }

/* One column once the shell is too narrow for two panes — ChatBroadcast's
   preview column is user-resizable down past this. */
@container wand-sim (max-width: 420px) {
  .sim-pane-wand { flex: 1 1 100%; padding: 14px 14px 0; }
  .sim-pane-ctrl { flex: 1 1 100%; padding: 9px 14px 14px; }
}

/* NFC tags: one chip per tag the game reads, grouped Roles, Controls and
   other tags, then Colors. Tapping one touches it to the wand. */
.tag-tray {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px;
  padding: 10px 14px; border-radius: 20px; background: #fff; border: 1.5px solid #c9dbea;
}
.tray-label {
  height: 26px; padding: 0 12px; border-radius: 999px; background: #e8f4fd; color: #17527f;
  display: flex; align-items: center;
  font: 800 12px/14px 'Nunito', system-ui, sans-serif; letter-spacing: .06em; text-transform: uppercase;
}
.tray-sep { width: 1.5px; height: 28px; background: #c9dbea; }
.tag-tile {
  height: 40px; padding: 0 14px; border-radius: 12px; background: #fff; color: #2b2523;
  border: 1.5px solid #c9dbea; box-shadow: 0 3px 0 #c9dbea;
  display: flex; align-items: center; gap: 8px;
  font: 800 14px/16px 'Nunito', system-ui, sans-serif; cursor: pointer;
}
.tag-tile svg { color: #17527f; flex: none; }
.tag-tile .swatch { width: 18px; height: 18px; border-radius: 4px; border: 2px solid #3a3330; flex: none; }

/* Name pill and Minimize, above a device drawn beside others. sim-room's
   DEVICE_STYLE (js/panels/minimize.js) draws the other devices' the same. The
   wand's shows while an icon display stands beside it (host attribute
   "paired"). */
.wand-label { display: none; }
:host([paired]:not([small])) .wand-label { display: flex; }
:host([paired]:not([small])) .wand-min .pad { display: none; }

/* ── Simple mode ─────────────────────────────────────────────────────── */
.wand-actions, .sim-foot { display: none; flex-wrap: wrap; justify-content: center; }
.simple .wand-actions { display: flex; gap: 12px; }
.simple .sim-foot { display: flex; gap: 10px; }
.simple .wand-actions:not(:has(> :not([hidden]))) { display: none; }
.simple .sim-pane-wand { flex: 1 1 100%; align-items: center; gap: 18px; padding: 0; }
.simple .sim-pane-ctrl, .simple .pad-foot { display: none; }
/* Drawn smaller beside other devices: an icon display, then Splats ("splats"),
   then in the all-wands dialog ("small"). */
:host(:not([advanced])) { --art: var(--wand-art-width, 236px); }
:host([paired]:not([advanced])) { --art: var(--wand-art-width, 212.4px); }
:host([splats]:not([advanced])) { --art: var(--wand-art-width, 177px); }
:host([paired]) .simple .devices { gap: 56px; }
:host([splats]) .simple .devices { gap: 36px; }
:host([paired]) .simple .pad-hint, :host([splats]) .simple .pad-hint, :host([overlay]) .simple .pad-hint { display: none; }

/* In a card of the all-wands dialog: the boards draw only the wand there, so
   its controls take the wand's width under it. */
:host([small]:not([advanced])) { --art: 129.8px; }
:host([small]) .simple .sim-pane-wand { gap: 10px; }
:host([small]) .simple .pad-hint, :host([small]) .simple .sim-foot { display: none; }
:host([small]) .simple :is(.wand-actions, .tag-tray, .zero-state) { width: 0; min-width: 100%; box-sizing: border-box; }
:host([small]) .simple .wand-actions { gap: 6px; flex-wrap: nowrap; }
:host([small]) .simple .btn-stack { flex: 1 1 0; width: auto; min-width: 0; height: 40px; border-radius: 12px; gap: 0; font-size: 11px; line-height: 13px; }
:host([small]) .simple .btn-stack svg { width: 16px; height: 16px; }
:host([small]) .simple .tag-tray { padding: 8px; gap: 6px; border-radius: 16px; }
:host([small]) .simple .tray-label { flex: 1 1 100%; justify-content: center; }
:host([small]) .simple .tray-sep { flex: 1 1 100%; width: auto; height: 1.5px; }
:host([small]) .simple .tag-tile { height: 32px; padding: 0 8px; gap: 5px; font-size: 12px; border-radius: 10px; }

/* ── Advanced mode ───────────────────────────────────────────────────────
   A square pad. The wand turns about its center through every pose, so it
   stays inside at one fixed size only if its diagonal does: 46% of the pad's
   width leaves a margin for the face-up/down perspective. */
:host([advanced]) .wand-col, :host([advanced]) .devices { align-self: stretch; }
:host([advanced]) .wand-col { flex: 1 1 auto; align-items: stretch; }
:host([advanced]) .wand-label { justify-content: center; }
:host([advanced]) .pad { aspect-ratio: 1; container-type: inline-size; }
:host([advanced]) .pad-wand { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; }
:host([advanced]) .wand-case { --art: 46cqi; }
`;

export function createControls(container, handlers = {}) {
  const root = container;
  root.classList.add("wand-controls");
  root.innerHTML = `
    <div class="sim-pane-wand">
      <div class="axis-row" data-el="axes" data-adv hidden></div>
      <div class="devices" data-el="devices">
        <div class="wand-col">
          <div class="wand-label dev-head">
            <span class="dev-name">Wand</span>
            <button type="button" class="dev-btn" data-act="minimize">${icon("minimize")}</button>
          </div>
          <div class="pad" data-el="pad" title="Move to tilt · click to press the button">
            <div class="pad-guide" data-adv hidden><span class="pad-ring"></span></div>
            <div class="pad-wand" data-el="wand"></div>
            <div class="pad-extras"><slot name="pad"></slot></div>
          </div>
        </div>
      </div>
      <div class="pad-hint" data-el="pad-hint"></div>
      <div class="wand-actions" data-el="wand-actions">
        <button type="button" class="btn-stack" data-act="turn-over" title="Turn the wand upside down">${icon("flip", 20)}Flip</button>
        <button type="button" class="btn-stack" data-move="jump" title="Toss the wand up">${icon("arrow-up", 20)}Jump</button>
        <button type="button" class="btn-stack" data-move="shake" title="Shake it back and forth">${icon("shake", 20)}Shake</button>
      </div>
      <div class="tag-tray" data-el="tag-tray" hidden></div>
      <div class="sim-foot" data-el="foot"><slot name="foot"></slot></div>
      <div class="pad-foot">
        <div class="status" data-el="status">
          <span class="status-dot"></span><span class="status-text" data-el="status-text"></span>
        </div>
        <button type="button" class="btn-stack" data-act="face-flip"
                title="Turn the wand upside down">${icon("flip", 20)}Turn over</button>
      </div>
    </div>

    <div class="sim-pane-ctrl">
      <div class="ctrl-toolbar" data-el="toolbar">
        <button type="button" class="icon-btn" data-act="mute" aria-pressed="false"></button>
        <button type="button" class="icon-btn" data-act="restart"
                title="Start over">${icon("mop-sparkles", 18)}</button>
      </div>

      <div class="move-grid" data-el="move-grid" hidden>
        <button type="button" class="btn-stack" data-move="jump" title="Toss the wand up">${icon("arrow-up", 20)}Jump</button>
        <button type="button" class="btn-stack" data-move="flip" title="Spin it over once">${icon("shuffle", 20)}Spin</button>
        <button type="button" class="btn-stack" data-move="shake" title="Shake it back and forth">${icon("shake", 20)}Shake</button>
      </div>

      <label class="shake-strength" data-el="shake-row" hidden>
        <span>Shake</span>
        <input type="range" min="5" max="100" value="60" data-act="shake" title="Shake strength">
        <span class="shake-val" data-el="shake-val">Strong</span>
      </label>

      <slot name="ctrl" data-el="ctrl-slot"></slot>

      <div class="zero-state" data-el="zero-state" hidden>
        this game has no player controls — just watch it play
      </div>

      <div class="adv-block" data-adv hidden>
        <div class="uses-row" data-el="uses" hidden></div>

        <button type="button" class="drawer-toggle" data-act="drawer-msg">
          Custom tag or radio message<span data-el="caret-msg">▼</span>
        </button>
        <div class="drawer-body" data-el="drawer-msg" hidden>
          <div class="field-row">
            <input class="field" data-act="free-tag-input2" placeholder="type any tag word">
            <button type="button" class="btn-pink" data-act="free-tag-send2">Scan</button>
          </div>
          <div class="field-row">
            <input class="field" data-act="enow-input" placeholder="message from another wand">
            <button type="button" class="btn-purple" data-act="enow-send">Send</button>
          </div>

          <div class="radio-block">
            <div class="radio-label">Heard from the caller</div>
            <div class="radio-row" data-el="enow-recv"></div>
          </div>
        </div>

        <button type="button" class="drawer-toggle" data-act="drawer-dials">
          Hardware dials<span data-el="caret-dials">▼</span>
        </button>
        <div class="drawer-body" data-el="drawer-dials" hidden>
          <div class="dial-row">
            <label>Battery <input type="range" data-act="battery" min="0" max="100" value="85"></label>
            <label>Ambient lux <input type="range" data-act="lux" min="10" max="20000" value="500"></label>
          </div>
          <div class="dial-row">
            <span class="adv-status">Buzzer: <span data-el="adv-buzzer">off</span></span>
            <span class="adv-status">Motor: <span data-el="adv-motor">off</span></span>
          </div>
        </div>
      </div>
    </div>
  `;

  const q = (sel) => root.querySelector(sel);
  const el = {
    padHint: q('[data-el="pad-hint"]'),
    axes: q('[data-el="axes"]'),
    pad: q('[data-el="pad"]'),
    wand: q('[data-el="wand"]'),
    status: q('[data-el="status"]'),
    statusText: q('[data-el="status-text"]'),
    moveGrid: q('[data-el="move-grid"]'),
    shakeRow: q('[data-el="shake-row"]'),
    shakeVal: q('[data-el="shake-val"]'),
    tagTray: q('[data-el="tag-tray"]'),
    zeroState: q('[data-el="zero-state"]'),
    ctrlSlot: q('[data-el="ctrl-slot"]'),
    devices: q('[data-el="devices"]'),
    toolbar: q('[data-el="toolbar"]'),
    foot: q('[data-el="foot"]'),
    uses: q('[data-el="uses"]'),
    enowRecv: q('[data-el="enow-recv"]'),
    advBuzzer: q('[data-el="adv-buzzer"]'),
    advMotor: q('[data-el="adv-motor"]'),
  };
  const muteBtn = q('[data-act="mute"]');
  const restartBtn = q('[data-act="restart"]');
  const shakeRange = q('[data-act="shake"]');

  const timers = {};
  let muted = false;
  let advanced = false;
  let inverted = false;
  let pressed = false;
  let touched = false;
  // A game that never reads the accelerometer gets a wand that stays upright.
  let locked = false;
  let padX = 0;
  let padY = 0;
  let pose = "tip_up";
  let runKind = "loading";
  let runText = "loading";

  // ── Status line + pad hint ──────────────────────────────────────────
  function renderStatus() {
    el.status.className = `status is-${runKind}`;
    // An error's message gets the whole line: which way the wand is facing
    // is not what someone reading a failure needs to know.
    el.statusText.textContent = runKind === "error"
      ? runText
      : `${POSE_LABELS[pose] || pose} — ${runText}`;
    el.status.title = el.statusText.textContent;
  }
  /** Shown until the pointer first enters the pad, then not again until a
   * game loads. */
  function renderPadHint() {
    el.padHint.classList.toggle("used", touched);
    el.padHint.textContent = locked ? "Click to press the button" : "Move to tilt · click to press the button";
  }

  /** kind: loading | ready | loaded | running | stopped | error. `text`
   * overrides the short label — an error's real message must stay visible
   * rather than collapse to the word "error". */
  function setRunState(kind, text) {
    runKind = kind;
    runText = text || STATE_LABELS[kind] || kind;
    renderStatus();
  }

  function setPoseDisplay(name) {
    pose = name;
    renderStatus();
  }

  // ── Pad: tilt while moving, snap to a named pose on settle ──────────
  //
  // The free-form tilt gives the wand something continuous to follow, but
  // a normalized in-between vector sits under the thresholds an
  // orientation-reading game tests (simpleicecream.py's scoop, say). So
  // once the pointer stops, the tilt is quantized to whichever pose the
  // pad position reads as, which lands the exact gravity vector from
  // motion.js's POSES table.
  function snapToPose() {
    const name = detectPose(padX, padY, inverted);
    setPoseDisplay(name);
    handlers.onPose?.(name);
  }

  function padFromEvent(e) {
    const r = el.pad.getBoundingClientRect();
    if (!r.width || !r.height) return;
    padX = Math.max(-100, Math.min(100, Math.round(((e.clientX - r.left) / r.width - 0.5) * PAD_RANGE)));
    padY = Math.max(-100, Math.min(100, Math.round(((e.clientY - r.top) / r.height - 0.5) * PAD_RANGE)));
    if (locked) return;
    setPoseDisplay(detectPose(padX, padY, inverted));
    handlers.onTilt?.(padX / 100, padY / 100, inverted);
    clearTimeout(timers.settle);
    timers.settle = setTimeout(snapToPose, SETTLE_MS);
  }

  el.pad.addEventListener("pointerenter", () => {
    touched = true;
    renderPadHint();
  });
  el.pad.addEventListener("pointermove", padFromEvent);
  el.pad.addEventListener("pointerdown", (e) => {
    // The whole pad presses the button, the drawn wand included — but the
    // drawn button itself has its own handler (see js/renderer.js), so
    // skip only that one element rather than the whole wand, which would
    // leave its case and LED panel as a dead zone.
    if (e.target.classList?.contains("wand-btn")) return;
    padFromEvent(e);
    pressed = true;
    el.pad.classList.add("is-pressed");
    renderPadHint();
    handlers.onButton?.(true);
  });
  const padRelease = () => {
    if (!pressed) return;
    pressed = false;
    el.pad.classList.remove("is-pressed");
    handlers.onButton?.(false);
  };
  el.pad.addEventListener("pointerup", padRelease);
  el.pad.addEventListener("pointercancel", padRelease);
  // Letting go of the wand: it drifts back to upright (upside down when
  // turned over).
  el.pad.addEventListener("pointerleave", () => {
    padRelease();
    clearTimeout(timers.settle);
    if (locked) return;
    padX = 0;
    padY = 0;
    handlers.onTilt?.(0, 0, inverted, true);
    snapToPose();
  });

  /** Live accelerometer readout — real sampled values, not pad position. */
  function setAxes(a) {
    if (el.axes.hidden) return;
    const bar = (name, val) => {
      const v = Math.round(val * 100);
      const left = v < 0 ? 50 + v / 2 : 50;
      return `<div class="axis"><span class="axis-name">${name}</span>` +
        `<div class="axis-track"><div class="axis-fill" style="left:${left}%;width:${Math.abs(v) / 2}%"></div></div>` +
        `<span class="axis-val">${v > 0 ? "+" : ""}${v}</span></div>`;
    };
    el.axes.innerHTML = bar("X", a.x) + bar("Y", a.y) + bar("Z", a.z);
  }

  // ── Toolbar ─────────────────────────────────────────────────────────
  function applyMuteVisual() {
    muteBtn.classList.toggle("is-active", !muted);
    muteBtn.setAttribute("aria-pressed", String(!muted));
    const label = muted ? "Turn the simulator's sound on" : "Turn the simulator's sound off";
    muteBtn.setAttribute("aria-label", label);
    muteBtn.title = label;
    muteBtn.innerHTML = icon(muted ? "musicOff" : "music");
  }
  muteBtn.addEventListener("click", () => {
    muted = !muted;
    applyMuteVisual();
    handlers.onMute?.(muted);
  });
  function setMuted(v) {
    muted = !!v;
    applyMuteVisual();
  }
  applyMuteVisual();

  /** Driven from the host's `advanced` attribute. */
  function setAdvanced(v) {
    advanced = !!v;
    root.classList.toggle("simple", !advanced);
    for (const node of root.querySelectorAll("[data-adv]")) node.hidden = !advanced;
    // The parts both modes show, in each one's place.
    (advanced ? el.toolbar : el.foot).prepend(muteBtn);
    if (advanced) el.shakeRow.after(el.ctrlSlot, el.zeroState);
    else {
      el.devices.append(el.ctrlSlot);
      el.tagTray.before(el.zeroState);
    }
  }

  const minBtn = q('[data-act="minimize"]');
  function setWandMin(on) {
    root.classList.toggle("wand-min", on);
    labelMinButton(minBtn, on);
  }
  minBtn.addEventListener("click", () => setWandMin(!root.classList.contains("wand-min")));
  setWandMin(false);

  // Restart always means the same thing (this game, from the top) whether
  // it's mid-run, finished or errored, so it needs no play/pause state.
  restartBtn.addEventListener("click", () => handlers.onRestart?.());
  function setRestartEnabled(v) { restartBtn.disabled = !v; }
  setRestartEnabled(false);

  // ── Turn over ───────────────────────────────────────────────────────
  const faceBtn = q('[data-act="face-flip"]');
  faceBtn.addEventListener("click", () => {
    inverted = !inverted;
    faceBtn.classList.toggle("is-active", inverted);
    const name = detectPose(padX, padY, inverted);
    setPoseDisplay(name);
    handlers.onFaceFlip?.(inverted, name);
  });

  // ── Flip (simple mode): the same as Turn over ───────────────────────
  const turnBtn = q('[data-act="turn-over"]');
  turnBtn.addEventListener("click", () => {
    faceBtn.click();
    turnBtn.classList.toggle("is-active", inverted);
  });

  // ── Moves ───────────────────────────────────────────────────────────
  for (const b of root.querySelectorAll("[data-move]")) {
    b.addEventListener("click", () => {
      const kind = b.dataset.move;
      const opts = kind === "shake" ? { intensity: Number(shakeRange.value) / 100 } : undefined;
      handlers.onMove?.(kind, opts);
    });
  }
  shakeRange.addEventListener("input", () => { el.shakeVal.textContent = shakeLabel(shakeRange.value); });

  // ── Tags ────────────────────────────────────────────────────────────
  function renderTags(tags) {
    const tray = el.tagTray;
    tray.textContent = "";
    tray.hidden = tags.length === 0;
    if (!tags.length) return;
    const label = document.createElement("div");
    label.className = "tray-label";
    label.textContent = "NFC tags";
    tray.appendChild(label);
    groupTags(tags).forEach((group, i) => {
      if (i > 0) {
        const sep = document.createElement("div");
        sep.className = "tray-sep";
        tray.appendChild(sep);
      }
      for (const cmd of group.tags) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "tag-tile";
        b.title = "Touch this tag to the wand";
        const color = TAG_COLORS[cmd];
        b.innerHTML = color
          ? `<span class="swatch" style="background:${color}"></span>`
          : icon("tag", 16);
        b.append(cmd);
        b.addEventListener("click", () => handlers.onNfc?.(cmd));
        tray.appendChild(b);
      }
    });
  }

  // Any tag word, from the advanced drawer.
  {
    const input = q('[data-act="free-tag-input2"]');
    const send = () => {
      const cmd = input.value.trim().toLowerCase();
      if (!cmd) return;
      handlers.onNfc?.(cmd);
    };
    q('[data-act="free-tag-send2"]').addEventListener("click", send);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") send(); });
  }

  const enowInput = q('[data-act="enow-input"]');
  const sendEnow = () => {
    const msg = enowInput.value.trim();
    if (!msg) return;
    // No payload: a bare word w goes out as {"type": w}, the shape of the
    // hub's messages (stop / start_game); JSON text goes out as is.
    handlers.onEnow?.(msg);
  };
  q('[data-act="enow-send"]').addEventListener("click", sendEnow);
  enowInput.addEventListener("keydown", (e) => { if (e.key === "Enter") sendEnow(); });

  // ── Advanced drawers ────────────────────────────────────────────────
  for (const key of ["msg", "dials"]) {
    const toggle = q(`[data-act="drawer-${key}"]`);
    const body = q(`[data-el="drawer-${key}"]`);
    const caret = q(`[data-el="caret-${key}"]`);
    toggle.addEventListener("click", () => {
      body.hidden = !body.hidden;
      caret.textContent = body.hidden ? "▼" : "▲";
    });
  }

  q('[data-act="battery"]').addEventListener("input", (e) => handlers.onBattery?.(Number(e.target.value)));
  q('[data-act="lux"]').addEventListener("input", (e) => handlers.onLux?.(Number(e.target.value)));

  // The raw Hz / on-off detail lives in the advanced drawer rather than on
  // the wand, which shows the same state as color and a BUZZ badge.
  function setBuzzerStatus(text) { el.advBuzzer.textContent = text; }
  function setMotorStatus(text) { el.advMotor.textContent = text; }

  // ── ESP-NOW ─────────────────────────────────────────────────────────
  function renderRadio(gameName) {
    const msgs = (RADIO_BY_GAME[gameName] || []).concat(RADIO_COMMON);
    el.enowRecv.innerHTML = "";
    for (const m of msgs) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "radio-btn";
      b.textContent = m.label;
      b.title = m.data
        ? `Receive ${m.data} as if a caller broadcast it`
        : `Receive a ${m.label} message`;
      // A start_game names a game on the wire ({"type": "start_game",
      // "name": ...}); without one espnow_manager classifies it as raw.
      // The loaded game's own name is the one that exercises its exit path.
      const data = m.type === "start_game" && m.data == null ? gameName || undefined : m.data;
      b.addEventListener("click", () => handlers.onEnow?.(m.type, data));
      el.enowRecv.appendChild(b);
    }
  }

  // ── Capability-driven layout ────────────────────────────────────────
  function setCapabilities(caps) {
    const motion = new Set(caps?.motion || []);
    const poseNames = POSE_ORDER.filter((n) => motion.has(n));
    const moveNames = MOVE_ORDER.filter((n) => motion.has(n));
    const buttonKind = caps?.button || "none";
    const tags = caps?.nfcTags || [];

    const uses = [];
    if (poseNames.length) uses.push("orientation");
    if (moveNames.length) uses.push("motion");
    if (buttonKind !== "none") uses.push(buttonKind === "hold" ? "hold button" : "button");
    if (tags.length) uses.push("tags");
    el.uses.textContent = uses.length ? "Uses: " + uses.join(", ") : "";
    el.uses.hidden = uses.length === 0;

    faceBtn.hidden = !motion.has("tip_down");

    locked = poseNames.length === 0 && moveNames.length === 0;
    renderPadHint();
    if (locked) {
      // Locked upright: drop any tilt or turn-over left from the last game.
      padX = 0;
      padY = 0;
      if (inverted) {
        inverted = false;
        faceBtn.classList.remove("is-active");
        turnBtn.classList.remove("is-active");
        handlers.onFaceFlip?.(false, "tip_up");
      }
      handlers.onTilt?.(0, 0, false, true);
      snapToPose();
    }

    for (const b of root.querySelectorAll("[data-move]")) b.hidden = !motion.has(b.dataset.move);
    el.moveGrid.hidden = moveNames.length === 0;
    el.shakeRow.hidden = !motion.has("shake");

    turnBtn.hidden = faceBtn.hidden;

    renderTags(tags);

    renderRadio(caps?.game);

    el.zeroState.hidden = !(poseNames.length === 0 && moveNames.length === 0 &&
      buttonKind === "none" && tags.length === 0);
  }

  /** A freshly-picked-up wand is upright. */
  function resetPose() {
    touched = false;
    renderPadHint();
    inverted = false;
    faceBtn.classList.remove("is-active");
    turnBtn.classList.remove("is-active");
    padX = 0;
    padY = 0;
    setPoseDisplay("tip_up");
  }

  function dispose() {
    Object.keys(timers).forEach((k) => clearTimeout(timers[k]));
  }

  renderStatus();
  renderPadHint();

  return {
    setCapabilities, setMuted, setRestartEnabled, resetPose,
    setBuzzerStatus, setMotorStatus, setAdvanced, setRunState, setAxes,
    dispose, wandHost: el.wand, root,
  };
}
