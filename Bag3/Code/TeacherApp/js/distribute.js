/**
 * distribute.js — "Distribute code" overlay for the teacher hub (Broadcast Box or Dial).
 *
 * After a send, the Dial scans for nearby wands and stations
 * (`fleet.scan` → `status_report` … `status_done`), the user picks devices,
 * and `fleet.distribute` has the Dial push a getcode to each one, staggered.
 * Per-device results arrive as `dist_progress`, then `dist_done`.
 * Wire contract: BroadcastDial/README.md "Fleet commands".
 *
 * Wands and icon displays hold at most three custom games (lib/game_slots.py)
 * and report them as status_report `g`: [[slug, mode], ...], with `role`.
 * If a selected device is full and lacks this game, the teacher picks a slot
 * (1 = oldest, as `g` is ordered); fleet.distribute carries `replace` as
 * {mac: slug in that slot} so each full device drops its own game there.
 *
 * Classroom claim (docs_and_design/2026-12-01-joint-plan.md §9): each report
 * may carry `cls`, the HOST_ID of the controller the device is claimed by.
 * Rows sit under Mine (cls = this controller's identity host_id), Not
 * assigned (no cls) or Other controller (view only). Nickname, shape and
 * colour (`nk`, `sh`, `co`) live on the device and are set with fleet.set.
 *
 * DistributeState holds the rows and is DOM-free (tools/distribute_test.mjs);
 * DistributeOverlay paints it into #distribute-overlay.
 */

import { iconSvg } from "./icons.js";
import { gameIconThumb } from "./ledicons/thumb5.js";
import { SHAPES5 } from "./ledicons/shapes5.js";

/** Simple mode is every mode but advanced; the body class is set by app.js. */
const isSimple = () => !document.body.classList.contains("ui-advanced");

/** status_report `kind` (sender's HUB_TYPE) → label prefix and name. Others are X. */
const KINDS = {
  wand: { prefix: "W", name: "Wand" },
  icon_display: { prefix: "D", name: "Icon display" },
  splat_companion: { prefix: "S", name: "Splat companion" },
  splat_mini: { prefix: "S", name: "Splat companion" }, // early MiniSplatCompanion HUB_TYPE
  paper_remote: { prefix: "R", name: "Paper remote" },  // M5Paper Remote; gets game names, not code
};

/** Paper remote "Push games": at most this many slugs, each at most PUSH_SLUG_MAX letters. */
export const PUSH_MAX = 8;
export const PUSH_SLUG_MAX = 16;

/** A typed game slug for Push games: lower case, letters/digits/_/- only, at most 16.
 *  live: while typing, keep edge spaces (as _) so a space between words survives. */
export function cleanSlug(text, live = false) {
  const t = String(text || "");
  return (live ? t : t.trim()).toLowerCase().replace(/\s+/g, "_")
    .replace(/[^a-z0-9_-]/g, "").slice(0, PUSH_SLUG_MAX);
}

/** Headings, in order. Other controller's devices are view only. */
export const GROUPS = [
  { key: "mine", title: "Mine" },
  { key: "free", title: "Not assigned" },
  { key: "other", title: "Other controller", note: "Tap tag to claim" },
];

/**
 * Oldest device firmware `v` (MAJOR.MINOR.PATCH) that is current; a lower or
 * missing `v` shows "Needs update". Joint-plan firmware reports 0.2.0 or later.
 */
export const MIN_DEVICE_VERSION = "0.2.0";

/** Choices in the edit pop-up: every leds.py SHAPE_* (without SHAPE_) and colour names. */
export const ID_SHAPES = Object.keys(SHAPES5).map((k) => k.slice(6))
  .sort((a, b) => (a.length === 1) - (b.length === 1));   // pictures first, then digits and letters
export const ID_COLORS = ["RED", "ORANGE", "YELLOW", "LIME", "GREEN", "TEAL", "CYAN", "BLUE",
  "PURPLE", "MAGENTA", "PINK", "WHITE"];

/**
 * A Splat companion's 3-colour ID code from its address, as its 3 lights and
 * its paired Splat show it (message-format.md, "Splat companion ID code").
 */
export const ID_CODE_COLORS = ["RED", "YELLOW", "GREEN", "CYAN", "BLUE", "PURPLE", "WHITE", "PINK"];
export function companionCode(mac) {
  const b = String(mac || "").split(/[:-]/).map((h) => parseInt(h, 16) || 0);
  const n = ID_CODE_COLORS.length;
  let v = ((b.at(-3) << 16) | (b.at(-2) << 8) | b.at(-1)) >> 2;   // ESP32 MACs end in a multiple of 4
  const i1 = v % n; v = Math.floor(v / n);
  let i2 = v % n; v = Math.floor(v / n);
  let i3 = v % n;
  if (i2 === i1) i2 = (i2 + 1) % n;
  if (i3 === i2) i3 = (i3 + 1) % n;
  return [i1, i2, i3].map((i) => ID_CODE_COLORS[i]);
}

/** Nickname as the device stores it: A–Z and 0–9, up to 8. */
export function cleanNick(s) {
  return String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
}

/** True when `v` is missing or below MIN_DEVICE_VERSION (dotted numbers). */
export function versionOld(v, min = MIN_DEVICE_VERSION) {
  if (!v) return true;
  if (!min) return false;
  const a = String(v).split(".").map((n) => parseInt(n, 10) || 0);
  const b = String(min).split(".").map((n) => parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) < (b[i] || 0);
  }
  return false;
}

/** Custom games a wand or icon display keeps (lib/game_slots.py MAX). */
export const SLOT_MAX = 3;
/** Above this many games on the controller, suggest a clean-up. */
export const CONTROLLER_GAMES_NOTE = 10;

/** status_report `g` mode letter → short label ("" for an ordinary game). */
export const MODE_LABEL = { s: "solo", h: "host game", l: "lobby", o: "", x: "won't load" };

const LIVE_WAIT_MS = 30000;
const CHECK_WAIT_MS = 15000;   // longer than a scan
const LIVE_POLL_MS = 500;

/** "W-85F06C" style label: kind letter + last 6 hex digits of the MAC. */
export function deviceLabel(mac, kind) {
  const prefix = KINDS[kind]?.prefix || "X";
  const clean = String(mac || "").replace(/:/g, "").toUpperCase();
  return `${prefix}-${clean.slice(-6)}`;
}

/** False for a device type this app has never heard of. */
export const knownKind = (kind) => Object.hasOwn(KINDS, kind ?? "");

export function kindName(kind) {
  return knownKind(kind) ? KINDS[kind].name : "Unknown device";
}

/** RSSI (dBm) → 0..3 bars, -1 unknown. Same thresholds as the M5Paper Remote. */
export function signalLevel(rssi) {
  if (rssi == null) return -1;
  if (rssi >= -55) return 3;
  if (rssi >= -68) return 2;
  if (rssi >= -80) return 1;
  return 0;
}

const norm = (mac) => String(mac || "").replace(/:/g, "").toUpperCase();

/** The retired per-browser nicknames; removed when the overlay is built. */
const OLD_NICK_KEY = "chatbroadcast.deviceNicknames";

/** The device's own nickname, else its label. */
export function displayName(row) {
  return row?.nk || deviceLabel(row?.mac, row?.kind);
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/**
 * What to call a set of rows: "wands" when every kind is wand, "stations"
 * when every kind is known and not a wand, otherwise "devices".
 * @param {{kind: string|null}[]} rows
 */
export function deviceNoun(rows) {
  if (!rows.length) return "devices";
  if (rows.every((r) => r.kind === "wand")) return "wands";
  if (rows.every((r) => r.kind && r.kind !== "wand")) return "stations";
  return "devices";
}

export class DistributeState {
  /**
   * kinds: status_report kinds (roles.js hubtype) the game has code for, or
   * null when unknown (a game picked from the controller's list). A device
   * of another kind starts unselected; only an override may select it.
   */
  /** hostId: this controller's identity host_id (null: unknown, so any cls is Other). */
  constructor(kinds = null, hostId = null) {
    this.kinds = kinds ? new Set(kinds) : null;
    this.hostId = hostId ? String(hostId).toLowerCase() : null;
    // {mac, kind, battery, rssi, role, games, cls, nk, sh, co, r, v, heard, selected, status, why}
    this.rows = [];
    this.scanning = false;
    this.running = false;
    this.done = 0;
    this.total = 0;
  }

  _row(mac) {
    return this.rows.find((r) => norm(r.mac) === norm(mac));
  }

  /** "mine", "free" (no cls: unassigned or old firmware) or "other". */
  group(row) {
    if (!row?.cls) return "free";
    return this.hostId && String(row.cls).toLowerCase() === this.hostId ? "mine" : "other";
  }

  /** GROUPS with their rows (from `rows`, default all), empty headings left out. */
  grouped(rows = this.rows) {
    return GROUPS.map((g) => ({ ...g, rows: rows.filter((r) => this.group(r) === g.key) }))
      .filter((g) => g.rows.length);
  }

  /** "Needs update": no `v` or an old one. Shown only; the device can still get code.
   *  A paper remote has its own version line, so it is never flagged. */
  outdated(row) {
    if (row?.kind === "paper_remote") return false;
    return versionOld(row?.v);
  }

  /** Rows heard in the current or last scan, and all rows kept from earlier scans. */
  counts() {
    return { heard: this.rows.filter((r) => r.heard).length, total: this.rows.length };
  }

  /**
   * True for a wand or icon display whose status_report has no `g`: firmware
   * from before game slots. Its pull reports ok when the file lands, but the
   * game then fails to start on it (red X), so it needs reflashing first.
   */
  needsUpdate(row) {
    return (row?.kind === "wand" || row?.kind === "icon_display") && !Array.isArray(row.games);
  }

  /** True when the game has code for this row's kind (or kinds are unknown). A paper remote never runs code. */
  fits(row) {
    if (row?.kind === "paper_remote") return false;
    return !this.kinds || this.kinds.has(row?.kind);
  }

  /** A scan keeps the rows it already has (merged), marked not heard until they reply. */
  startScan() {
    for (const r of this.rows) {
      r.heard = false;
      r.status = "";
      r.why = null;
    }
    this.scanning = true;
    this.done = 0;
    this.total = 0;
  }

  /**
   * Add or refresh a row from a status_report. New rows start selected only
   * when they are under Mine (claimed by this controller). A report is the device's whole config, so
   * a missing cls/nk/sh/co/r/v means it has none.
   */
  upsertReport(obj) {
    if (!obj?.mac) return;
    const cfg = {
      cls: obj.cls || null, nk: obj.nk || null, sh: obj.sh || null, co: obj.co || null,
      r: obj.r || null, v: obj.v || null, heard: true, at: Date.now(),
      gm: Array.isArray(obj.gm) ? obj.gm : null,   // paper remote: its pushed game names
    };
    const row = this._row(obj.mac);
    if (row) {
      Object.assign(row, {
        kind: obj.kind ?? row.kind, battery: obj.battery, rssi: obj.rssi,
        // Slot firmware (sends g) omits role when it is "player": missing = unset.
        role: obj.role ?? (Array.isArray(obj.g) ? null : row.role),
        games: Array.isArray(obj.g) ? obj.g : row.games,
      }, cfg);
      if (this.group(row) === "other" && !this.running) row.selected = false;
      return;
    }
    const kind = obj.kind ?? null;
    const games = Array.isArray(obj.g) ? obj.g : null;
    const added = {
      mac: obj.mac, kind, battery: obj.battery ?? null,
      rssi: obj.rssi ?? null, role: obj.role ?? null, games, ...cfg,
      status: "", why: null,
    };
    added.selected = knownKind(kind) && this.fits(added) && !this.needsUpdate(added) && this.group(added) === "mine";
    this.rows.push(added);
  }

  /** Apply a fleet.set the device acked; its status_report confirms it later. */
  applySet(mac, fields) {
    const row = this._row(mac);
    if (!row) return;
    for (const k of ["nk", "sh", "co"]) if (k in fields) row[k] = fields[k] || null;
    if (Array.isArray(fields.gm)) row.gm = fields.gm;
  }

  /** Selected Mine rows that hold `slug` (or just got it): fleet.start targets.
   *  A row whose send failed in this run is left out, even if it held an older copy. */
  startMacs(slug) {
    return this.rows.filter((r) => r.selected && this.group(r) === "mine" && r.status !== "failed"
      && (r.status === "done" || (Array.isArray(r.games) && r.games.some((e) => e[0] === slug))))
      .map((r) => r.mac);
  }

  /** Selected Mine rows: fleet.stop targets. */
  stopMacs() {
    return this.rows.filter((r) => r.selected && this.group(r) === "mine").map((r) => r.mac);
  }

  /** Selected rows whose slots are full and do not already hold `slug`. */
  fullRows(slug) {
    return this.rows.filter((r) => r.selected && Array.isArray(r.games)
      && r.games.length >= SLOT_MAX && !r.games.some((e) => e[0] === slug));
  }

  /**
   * The slots the teacher can clear: one entry per slot index held by any
   * full row, each with the games in it ({slug, mode, macs}, most widely
   * held first). Empty when no selected device is full.
   */
  slotOptions(slug) {
    const rows = this.fullRows(slug);
    const out = [];
    for (let i = 0; i < SLOT_MAX; i++) {
      const by = new Map();
      for (const r of rows) {
        const e = r.games[i];
        if (!e) continue;
        const g = by.get(e[0]) || { slug: e[0], mode: e[1], macs: [] };
        g.macs.push(r.mac);
        by.set(e[0], g);
      }
      if (by.size) {
        out.push({ index: i, games: [...by.values()]
          .sort((a, b) => b.macs.length - a.macs.length || a.slug.localeCompare(b.slug)) });
      }
    }
    return out;
  }

  /** fleet.distribute `replace` for slot i: {mac: slug} over the full rows. */
  replaceFor(slug, i) {
    const map = {};
    for (const r of this.fullRows(slug)) if (r.games[i]) map[r.mac] = r.games[i][0];
    return map;
  }

  endScan() {
    this.scanning = false;
  }

  /** override: allow selecting a device the game has no code for. */
  toggle(mac, on, override = false) {
    const row = this._row(mac);
    if (!row || this.running) return;
    if (on && this.group(row) === "other") return; // it drops our cls-labelled code_push
    if (on && !override && (!this.fits(row) || this.needsUpdate(row))) return;
    row.selected = on;
  }

  selectedMacs() {
    return this.rows.filter((r) => r.selected).map((r) => r.mac);
  }

  /** Mark the selection queued; returns the MACs to send. */
  startDistribute() {
    const macs = this.selectedMacs();
    for (const r of this.rows) {
      r.status = r.selected ? "queued" : "";
      r.why = null;
    }
    this.running = macs.length > 0;
    this.done = 0;
    this.total = macs.length;
    return macs;
  }

  /**
   * dist_progress: ok null = pushed, true = updated, false = failed.
   * ok from a device that needs updating only means the file landed, so it
   * counts as failed ("needs_update").
   */
  applyProgress(obj) {
    const row = this._row(obj?.mac);
    if (row) {
      const old = obj.ok === true && this.needsUpdate(row);
      row.status = obj.ok == null ? "pulling" : obj.ok && !old ? "done" : "failed";
      row.why = old ? "needs_update" : obj.ok === false ? obj.why || null : null;
    }
    if (typeof obj?.done === "number") this.done = obj.done;
    if (typeof obj?.total === "number") this.total = obj.total;
  }

  finish(obj) {
    if (typeof obj?.done === "number") this.done = obj.done;
    this.running = false;
  }

  /** Rows of this send with no result yet. */
  unsettled() {
    return this.rows.filter((r) => r.status === "queued" || r.status === "pulling");
  }

  /** True once a run has started and every queued row is done or failed. */
  allFinished() {
    const sent = this.rows.filter((r) => r.status);
    return !this.running && sent.length > 0
      && sent.every((r) => r.status === "done" || r.status === "failed");
  }

  /** The Dial refused or the link failed: unfinished rows fail with why. */
  abort(why) {
    for (const r of this.unsettled()) {
      r.status = "failed";
      r.why = why;
    }
    this.running = false;
  }
}

const STATUS_TEXT = {
  queued: "Waiting",
  pulling: "Getting it",
  done: "Ready",
  failed: "Failed",
};
const STATUS_GLYPH = { queued: "refresh", pulling: "refresh", done: "circle-check", failed: "warning" };

/** "Games 2 of 3: a (host game), b" for a card; "" if the device does not report slots. */
export function slotsText(games, slug) {
  if (!Array.isArray(games)) return "";
  const names = games.map(([g, m]) => (MODE_LABEL[m] ? `${g} (${MODE_LABEL[m]})` : g)
    + (g === slug ? " ✓" : ""));
  return `Games ${games.length} of ${SLOT_MAX}${names.length ? ": " + names.join(", ") : ""}`;
}

/** Why a device is greyed out: the game has no code for its kind. */
export function unfitText(kind, simple) {
  const what = kind ? `${kindName(kind).toLowerCase()} code` : "code for this device";
  return simple ? `This game has no ${what}.`
    : `This game has no ${what}; sending will fail.`;
}

/** Why a device is greyed out: firmware from before game slots. */
export const NEEDS_UPDATE_TEXT = "Needs a firmware update before it can get new games.";

/** Why a send to one device failed: dist_progress `why` in words. Any other code shows as it is. */
const WHY_TEXT = {
  needs_update: NEEDS_UPDATE_TEXT,
  no_ack: "It did not answer.",
  timeout: "It did not answer in time.",
  radio_off: "The teacher hub's radio went off.",
  cancelled: "The send was canceled.",
  not_seen: "It may not have the game. Send it again.",
  icons_unknown: "It has the game, but some icons may be missing. Send it again to be sure.",
};

/** A sent device's label. Nobody saw how a not_seen or icons_unknown send ended, so it is not called Failed. */
export function statusText(row) {
  if (row.why === "needs_update") return "Needs update";
  return row.why === "not_seen" || row.why === "icons_unknown" ? "Not sure" : STATUS_TEXT[row.status];
}

/** The public Flasher (README.md). It lists the versions and devices a person can pick. */
export const FLASHER_URL = "https://tuftsceeo.github.io/SmartPlayground/Flasher/";
let flasherLists = null;
/** Flasher's own VERSIONS and DEVICES, or null when its site can't be read. */
function loadFlasherLists() {
  flasherLists ||= import(`${FLASHER_URL}js/devices.js`).catch(() => { flasherLists = null; return null; });
  return flasherLists;
}

/**
 * What to pick in Flasher for a status_report kind, from Flasher's own lists:
 * {version: {label, ref}, device: {id, label, chip}}, or null when not known.
 * Only Bag3 firmware reports a kind, so where Flasher names a Bag3 version or
 * device, that is the one.
 */
export function flasherPicks(kind, lists) {
  const bag3 = (x) => /^Bag3\b/.test(x.label);
  const devices = (lists?.DEVICES || []).filter((d) => kind && (d.hubTypeValue === kind || d.hubTypeAlias === kind));
  const device = devices.find(bag3) || (devices.length === 1 ? devices[0] : null);
  const version = (lists?.VERSIONS || []).find(bag3);
  if (!device || !version) return null;
  return { version: { label: version.label, ref: version.ref },
    device: { id: device.id, label: device.label, chip: device.blurb?.match(/XIAO ESP32-\w+/)?.[0] || "" } };
}

/** Card icon for a status_report kind. */
function kindIcon(kind) {
  if (kind === "wand") return "wand";
  if (kind === "icon_display") return "iconDisplay";
  if (KINDS[kind]?.prefix === "S") return "companion";
  if (kind === "paper_remote") return "tablet";
  return "station";
}

/** Card icon: the device's ID shape in its ID colour when both are set. A Splat
 * companion always gets its own icon; its ID is the 3-colour code beside the name. */
export function rowIcon(r) {
  if (r.sh && r.co && KINDS[r.kind]?.prefix !== "S") return gameIconThumb({ shape: `SHAPE_${r.sh}`, color: r.co });
  return `<span class="dicon">${iconSvg(kindIcon(r.kind), { size: 22 })}</span>`;
}

/** LED colour name → a CSS colour for a swatch. */
function swatch(name) {
  return { RED: "#e02020", ORANGE: "#f07a10", YELLOW: "#e8d000", LIME: "#7fd400", GREEN: "#16b84a",
    TEAL: "#10b8a0", CYAN: "#18b8f0", BLUE: "#2050f0", PURPLE: "#7a30e0", MAGENTA: "#c020c0",
    PINK: "#f07ab0", WHITE: "#f4f4f4" }[name] || "#ccc";
}

/** The controls on a card. */
const CARD_ACTS = [".dist-check", "button.dist-badge", ".dist-push", ".dist-edit", ".dist-more", ".dist-find"];

/**
 * DOM controller. `app` supplies `device` (the BboxDeviceLink) and
 * `link.state`; `toast` reports errors. Status lines are short in simple
 * mode and full sentences in advanced mode.
 */
/** The controller refused a fleet.* because it is on a read/write card
 *  screen (radio off for NFC). See known_issues/2026-12-02-controller-card-mode-blocks-app.md. */
export function isNotServing(e) {
  return /^not_serving\b/.test(e?.message ?? "");
}

export const CARD_SCREEN_TEXT = "The teacher hub is on a card screen — press back on it.";

/** Send a fleet.* command; on not_serving, send card.exit once (back to home,
 *  radio on) and send it once more. Firmware without card.exit answers it with
 *  an error, and the second not_serving is what the caller sees. */
export async function leavingCardScreen(sendCmd, cmd, opts) {
  try {
    return await sendCmd(cmd, opts);
  } catch (e) {
    if (!isNotServing(e)) throw e;
  }
  try {
    await sendCmd({ cmd: "card.exit" });
  } catch (_) { /* older firmware: fall through to the retry */ }
  return await sendCmd(cmd, opts);
}

export const scanLeavingCardScreen = (sendCmd) => leavingCardScreen(sendCmd, { cmd: "fleet.scan" });

export class DistributeOverlay {
  constructor({ app, showOverlay, hideOverlay, toast }) {
    this.app = app;
    this.showOverlay = showOverlay;
    this.hideOverlay = hideOverlay;
    this.toast = toast;
    this.state = new DistributeState();
    this.slug = null;
    this.pretty = "";
    this.picking = false; // the replace picker is showing
    this.edit = null; // {mac, nk, sh, co}: the edit pop-up is showing
    this.push = null; // {mac, slugs: Set}: the paper remote "Push games" pop-up is showing
    this.expanded = new Set(); // norm MACs whose details are open
    this._back = null; // {mac, act} or an element: gets the focus when a pop-up closes
    this._top = 0; // how far the list is scrolled
    this._unsub = [];
    this.el = (id) => document.getElementById(id);
    try { localStorage.removeItem(OLD_NICK_KEY); } catch {}
    // Start: fleet.start to the chosen Mine devices that hold the game.
    const send = this.el("btn-dist-send");
    this.startBtn = document.createElement("button");
    this.startBtn.type = "button";
    this.startBtn.id = "btn-dist-start";
    this.startBtn.className = "btn-secondary btn-compact hidden";
    this.el("dist-run").append(this.startBtn);
    this.startBtn.addEventListener("click", () => this.start());
    // Stop: fleet.stop to the chosen Mine devices; their running game exits.
    this.stopBtn = document.createElement("button");
    this.stopBtn.type = "button";
    this.stopBtn.id = "btn-dist-stop";
    this.stopBtn.className = "btn-secondary btn-compact hidden";
    this.el("dist-run").append(this.stopBtn);
    this.stopBtn.addEventListener("click", () => this.stop());
    this.el("btn-dist-close-x").addEventListener("click", () => this.close());
    // Esc and a click on the backdrop close it the same way as X.
    const ov = this.el("distribute-overlay");
    ov.addEventListener("click", (e) => { if (e.target === ov) this.close(); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !ov.classList.contains("hidden") && !e.target?.closest?.("input")) this.close();
    });
    this.el("btn-dist-rescan").addEventListener("click", () => this.scan());
    send.addEventListener("click", () => {
      if (this.state.allFinished()) this.close();
      else this.distribute();
    });
    for (const id of ["btn-fw-close-x", "btn-fw-back"]) this.el(id).addEventListener("click", () => this.closeUpdate());
    this.el("dist-cards").addEventListener("click", (e) => this._onCardClick(e));
    this.el("dist-replace").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (this.push) {
        this._onPushClick(b);
        return;
      }
      if (this.edit) {
        this._onEditClick(b);
        return;
      }
      this.picking = false;
      if (b.dataset.slot) this.distribute(Number(b.dataset.slot));
      else this.render();
    });
  }

  /** This controller's HOST_ID from its identity, or null before identity arrives. */
  _hostId() {
    return this.device?.deviceInfo?.host_id ?? this.app.link?.deviceInfo?.host_id ?? null;
  }

  get device() {
    return this.app.device;
  }

  /** Open for `slug`; waits for the teacher hub to be back from its reboot, then scans. */
  /** kinds: device kinds the game has code for (null: unknown, no filter). */
  /** No slug: the Devices page (controller menu): the same list, no game send. */
  async open(slug, prettyName, kinds = null) {
    this.slug = slug;
    this.view = !slug;
    this._lost = false;
    this.el("distribute-overlay").querySelector(".overlay-card")?.classList.toggle("dist-view", this.view);
    this.el("dist-health").classList.toggle("hidden", !this.view);
    this.el("dist-foot").classList.toggle("hidden", !this.view);
    const rescan = this.el("btn-dist-rescan");
    if (this.view) this.el("dist-foot").append(rescan);
    else this.el("btn-dist-close-x").before(rescan);
    rescan.className = this.view ? "btn-secondary btn-compact" : "overlay-close-x dist-icon-btn";
    this.pretty = prettyName || "";
    this.state = new DistributeState(kinds, this._hostId());
    this.picking = false;
    this.edit = null;
    this.push = null;
    this._back = null;
    this._top = 0;
    // _boxGames is the list fetched before this send; count the new game too.
    const held = (this.app._boxGames || []).map((g) => g.slug);
    const n = held.length + (held.includes(slug) ? 0 : 1);
    const note = this.el("dist-note");
    note.textContent = n > CONTROLLER_GAMES_NOTE
      ? `The ${this.app.deviceShort?.() || "teacher hub"} holds ${n} games. You can delete old ones from its games list.` : "";
    note.classList.toggle("hidden", this.view || n <= CONTROLLER_GAMES_NOTE);
    this._setStatus(isSimple() ? "Reconnecting…" : "Waiting for the teacher hub to restart…");
    this.render();
    this.showOverlay("distribute-overlay");
    this._waiting = true;
    const live = await this._waitLive();
    this._waiting = false;
    if (!live) {
      this._lost = true;   // it looks again when the hub is back
      this._setStatus(isSimple() ? "Not connected."
        : "The teacher hub did not come back. Reconnect it, then press Refresh.");
      return;
    }
    await this.scan();
  }

  /** The hub went away (up = false) or came back. A send in progress fails; an open Devices page looks again. */
  linkChanged(up) {
    // Back from the restart on some other message: ask, or the send never ends here.
    if (up && this._restarted && this.state.running) this.device.nudgeIdentify().catch(() => {});
    if (!up && this.state.running) {
      this.state.abort("Not connected. Check the cable.");
      this._setStatus("Not connected.");
      this.render();
    }
    if (this._waiting || this.el("distribute-overlay").classList.contains("hidden")) return;   // open() is waiting for the hub itself
    // After a send its results stay on show; only a search is ended and repeated.
    if (!this.view && !this.state.scanning && !this._lost) return;
    if (!up) {
      this._lost = true;
      this.state.endScan();
      this._setStatus("Not connected.");
      this.render();
    } else if (this._lost) {
      this.scan();
    }
  }

  close() {
    try {
      // After the link drops, sendCmd throws; the overlay must still close.
      if (this.state.running && this.app.link?.state === "live") {
        this.device?.sendCmd({ cmd: "fleet.cancel" }).catch(() => {});
      }
      for (const off of this._unsub) off();
    } catch {
      // best effort
    } finally {
      this._unsub = [];
      this._listening = null;
      this.hideOverlay("distribute-overlay");
    }
  }

  async _waitLive() {
    const end = Date.now() + LIVE_WAIT_MS;
    while (Date.now() < end) {
      if (this.app.link?.state === "live" && this.device?.isRunning?.()) return true;
      await new Promise((r) => setTimeout(r, LIVE_POLL_MS));
    }
    return false;
  }

  _listen() {
    for (const off of this._unsub) off();
    const d = this.device;
    this._unsub = [
      d.on("status_report", (o) => {
        this.state.upsertReport(o);
        if (this.state.scanning) this._setStatus(`Looking… ${this.state.counts().heard} heard`);
        this.render();
      }),
      d.on("status_done", () => {
        this.state.endScan();
        if (this._checked && this.state.running) return this._checked();
        const rows = this.state.rows;
        const { heard, total } = this.state.counts();
        const one = deviceNoun(rows).replace(/s$/, "");
        // Partial: some devices from earlier scans did not answer this one.
        const part = heard < total ? `Heard ${heard} of ${total}. ` : "";
        if (this.view) {
          this._setStatus(rows.length ? `${part}${rows.length} found.` : "No devices found.");
        } else if (isSimple()) {
          this._setStatus(rows.length ? `${part}Tap a ${one} to choose it.` : "No devices found.");
        } else {
          this._setStatus(rows.length ? `${part}Pick the ${deviceNoun(rows)} to update.`
            : "No devices answered. Check they are on, then press Refresh.");
        }
        this.render();
      }),
      d.on("identity", (o) => {   // after a reconnect it can come later than the reports
        this.state.hostId = o.host_id ? String(o.host_id).toLowerCase() : null;
        this.render();
        // Back from the restart and no longer sending: its results are gone with it.
        if (this._restarted && this.state.running && !o.send_mode) this._checkSent();
      }),
      d.on("dist_progress", (o) => { this.state.applyProgress(o); this.render(); }),
      // The Dial restarts in the middle of a send and goes on with it (its send_mode.py).
      d.on("dist_restart", () => { this._restarted = true; this._setStatus("Still sending…"); }),
      d.on("dist_done", (o) => this._sendDone(o)),
    ];
  }

  _sendDone(o) {
    this.state.finish(o);
    this._setStatus(isSimple() ? ""
      : `${this._sentRows().filter((r) => r.status === "done").length} of ${o?.total ?? this.state.total} ${deviceNoun(this._sentRows())} updated.`);
    this.render();
  }

  /**
   * The send ended while this tab was hidden, so ask the devices which games
   * they hold. One that held this game before the send cannot tell the new
   * copy from the old one, and an icon display lists a game even when some
   * of its icons did not arrive.
   */
  async _checkSent() {
    this._restarted = false;
    const s = this.state;
    this._setStatus("Checking…");
    for (const r of s.rows) r.heard = false;
    const open = () => s.unsettled().some((r) => !r.heard && !this._had.has(r.mac));
    for (let i = 0; i < 2 && open(); i++) {   // a scan can miss a device
      const answered = new Promise((done) => {
        this._checked = done;
        setTimeout(done, CHECK_WAIT_MS);
      });
      try {
        await scanLeavingCardScreen((cmd) => this.device.sendCmd(cmd));
        await answered;
      } catch { /* a device nobody heard ends as not_seen */ }
      this._checked = null;
      if (!s.running || s !== this.state) return;   // the link went away, or the page was opened again
      for (const r of s.unsettled()) {
        if (!r.heard || this._had.has(r.mac) || !r.games?.some((e) => e[0] === this.slug)) continue;
        r.status = r.kind === "icon_display" ? "failed" : "done";
        if (r.kind === "icon_display") r.why = "icons_unknown";
      }
    }
    s.abort("not_seen");
    this._sendDone();
  }

  async scan() {
    if (this.state.running) return;
    this._lost = false;
    // Listeners go on the link in use now: a reconnect can replace it.
    if (this._listening !== this.device) {
      this._listen();
      this._listening = this.device;
    }
    this.state.hostId = this._hostId()?.toLowerCase() ?? null;
    this.state.startScan();
    this._setStatus(isSimple() ? "Looking…" : "Looking for wands and stations…");
    this.render();
    try {
      await scanLeavingCardScreen((cmd) => this.device.sendCmd(cmd));
    } catch (e) {
      if (this._lost) return;   // the cable came out: linkChanged() has said so
      this.state.endScan();
      this._setStatus(isNotServing(e) ? CARD_SCREEN_TEXT
        : isSimple() ? "Scan failed." : `Scan failed: ${e.message}`);
      this.toast(`Scan failed: ${e.message}`, true);
      this.render();
    }
  }

  /** slot: the slot index full devices clear; undefined asks first if one is needed. */
  async distribute(slot) {
    if (slot === undefined && this.state.slotOptions(this.slug).length) {
      this.picking = true;
      this._back = this.el("btn-dist-send");
      this.render();
      this.el("dist-replace").querySelector("button")?.focus();
      return;
    }
    const replace = slot === undefined ? null : this.state.replaceFor(this.slug, slot);
    const macs = this.state.startDistribute();
    if (!macs.length) return;
    this._restarted = false;
    this._had = new Set(this.state.rows.filter((r) => r.games?.some((e) => e[0] === this.slug)).map((r) => r.mac));
    this._setStatus(isSimple() ? "" : "Sending code…");
    this.render();
    const cmd = { cmd: "fleet.distribute", slug: this.slug, macs };
    if (replace && Object.keys(replace).length) cmd.replace = replace;
    try {
      await this.device.sendCmd(cmd);
    } catch (e) {
      this.state.abort(e.message);
      this._setStatus(isSimple() ? "Failed." : `Distribute failed: ${e.message}`);
      this.toast(`Distribute failed: ${e.message}`, true);
      this.render();
    }
  }

  /** fleet.start: the chosen Mine devices that hold the game start it. */
  async start() {
    const macs = this.state.startMacs(this.slug);
    if (!macs.length) return;
    try {
      const res = await this.device.sendCmd({ cmd: "fleet.start", slug: this.slug, macs },
        { timeoutMs: 5000 + 500 * macs.length });
      const n = Array.isArray(res?.acked) ? res.acked.length : macs.length;
      this._setStatus(`Started on ${n} of ${macs.length}.`);
    } catch (e) {
      this._setStatus(isSimple() ? "Start failed." : `Start failed: ${e.message}`);
      this.toast(`Start failed: ${e.message}`, true);
    }
  }

  /** fleet.stop: the chosen Mine devices stop their game. */
  async stop() {
    const macs = this.state.stopMacs();
    if (!macs.length) return;
    try {
      const res = await this.device.sendCmd({ cmd: "fleet.stop", macs },
        { timeoutMs: 5000 + 500 * macs.length });
      const n = Array.isArray(res?.acked) ? res.acked.length : macs.length;
      this._setStatus(`Stopped on ${n} of ${macs.length}.`);
    } catch (e) {
      this._setStatus(isSimple() ? "Stop failed." : `Stop failed: ${e.message}`);
      this.toast(`Stop failed: ${e.message}`, true);
    }
  }

  /** Rows in the current or last run. */
  _sentRows() {
    return this.state.rows.filter((r) => r.status);
  }

  _onCardClick(e) {
    if (this.picking || this.edit || this.push) return;
    const t = e.target;
    const card = t.closest(".dcard");
    const mac = card?.dataset.mac;
    if (!mac) return;
    const row = this.state._row(mac);
    const grp = this.state.group(row);
    if (t.closest(".dist-more")) {
      const k = norm(mac);
      if (this.expanded.has(k)) this.expanded.delete(k);
      else this.expanded.add(k);
      this.render();
    } else if (t.closest("button.dist-badge")) {
      this.openUpdate(row);
    } else if (t.closest(".dist-push") && grp !== "other") {
      this.openPush(row);
    } else if (grp === "other" || (this.view && !t.closest(".dist-find, .dist-edit"))) {
      // view only (another controller's device, or the Devices page)
    } else if (t.matches("input.dist-check")) {
      this.state.toggle(mac, t.checked, !isSimple());
      this.render();
    } else if (t.closest(".dist-find")) {
      this.device.sendCmd({ cmd: "fleet.find", mac })
        .catch((err) => this.toast(`Find failed: ${err.message}`, true));
    } else if (t.closest(".dist-edit") && grp === "mine") {
      this._back = { mac, act: ".dist-edit" };
      this.edit = { mac, nk: row.nk || "", sh: row.sh || "", co: row.co || "" };
      this.render();
      this.el("dist-replace").querySelector("input")?.focus();
    } else if (!t.closest("button, input")) {
      this.state.toggle(mac, !row?.selected, !isSimple());
      this.render();
    }
  }

  /** Paper remote "Push games": the controller's games, ticked if the remote has them. */
  async openPush(row) {
    if (!this.app._boxGames?.length && this.app.fetchBoxGames) {
      try { await this.app.fetchBoxGames(); } catch { /* list stays empty */ }
    }
    // extra: typed slugs and ones already on the remote but not on the controller.
    this.push = { mac: row.mac, slugs: new Set((row.gm || []).slice(0, PUSH_MAX)), extra: [...(row.gm || [])] };
    this._back = { mac: row.mac, act: ".dist-push" };
    this.render();
    this.el("dist-replace").querySelector("button:enabled, input")?.focus();
  }

  /** "Needs update" on a card: the pop-up that points to Flasher. The list stays as it is behind it. */
  async openUpdate(row) {
    const one = KINDS[row.kind] ? kindName(row.kind).toLowerCase() : "device";
    this._back = { mac: row.mac, act: "button.dist-badge" };
    this.el("fw-device-icon").innerHTML = iconSvg(kindIcon(row.kind), { size: 20 });
    const paint = (picks) => {
      this.el("fw-title").textContent = `${displayName(row)} needs a firmware update`;
      this.el("fw-text").textContent = `This ${one} is on older firmware`
        + `${this.state.needsUpdate(row) ? ", so it can't get new games yet" : ""}. Flasher updates it over USB.`
        + (picks ? " Pick the settings below when it opens." : "");
      this.el("fw-picks").classList.toggle("hidden", !picks);
      this.el("fw-version").textContent = picks?.version.label || "";
      this.el("fw-device").textContent = picks ? [picks.device.label, picks.device.chip].filter(Boolean).join(" · ") : "";
      this.el("fw-plug").textContent = `Plug the ${one} in with a USB cable, then press Connect in Flasher.`;
      this.el("btn-fw-back").textContent = `Back to ${deviceNoun(this.state.rows)}`;
      // Flasher does not read these yet; until it does, the person picks them.
      this.el("btn-fw-open").href = FLASHER_URL
        + (picks ? `?${new URLSearchParams({ version: picks.version.ref, device: picks.device.id })}` : "");
    };
    const forRow = this._back;
    paint(null);
    this.showOverlay("firmware-overlay");
    const picks = flasherPicks(row.kind, await loadFlasherLists());
    if (picks && this._back === forRow) paint(picks);
  }

  closeUpdate() {
    this.hideOverlay("firmware-overlay");
    this.render();
  }

  _onPushClick(b) {
    const p = this.push;
    if (b.dataset.slug != null) {
      if (p.slugs.has(b.dataset.slug)) p.slugs.delete(b.dataset.slug);
      else if (p.slugs.size < PUSH_MAX) p.slugs.add(b.dataset.slug);
      this.render();
    } else if (b.dataset.act === "add") {
      this._addTyped();
    } else if (b.dataset.act === "push") {
      this._sendPush();
    } else {
      this.push = null;
      this.render();
    }
  }

  /** Add the typed slug to the list, ticked if there is room. */
  _addTyped() {
    const p = this.push;
    const input = this.el("dist-replace").querySelector(".dist-push-input");
    const slug = cleanSlug(input?.value);
    if (!slug) return;
    if (!p.extra.includes(slug)) p.extra.push(slug);
    if (p.slugs.size < PUSH_MAX) p.slugs.add(slug);
    input.value = "";
    this.render();
    this.el("dist-replace").querySelector(".dist-push-input")?.focus();
  }

  /** fleet.set {mac, gm}: the remote shows one start button per slug. */
  async _sendPush() {
    const p = this.push;
    const row = this.state._row(p.mac);
    const gm = [...p.slugs].slice(0, PUSH_MAX);
    this.push = null;
    this.render();
    try {
      const res = await this.device.sendCmd({ cmd: "fleet.set", mac: p.mac, gm });
      if (res?.acked === false) {
        this.toast(`${displayName(row)} did not answer. Try again.`, true);
        return;
      }
      this.state.applySet(p.mac, { gm });
      this._setStatus(`Pushed ${gm.length} games.`);
      this.render();
    } catch (e) {
      this.toast(`Push failed: ${e.message}`, true);
    }
  }

  /** Push pop-up: one toggle per controller game; slugs over 16 letters can't go. */
  _renderPush() {
    const box = this.el("dist-replace");
    const top = box.querySelector(".dist-push-list")?.scrollTop || 0;
    const p = this.push;
    const row = this.state._row(p.mac);
    const games = (this.app._boxGames || []).map((g) => ({ slug: g.slug, name: g.name || g.slug }))
      .filter((g) => g.slug);
    for (const slug of p.extra) if (!games.some((g) => g.slug === slug)) games.push({ slug, name: slug });
    box.innerHTML = `<div class="dist-replace-head"><h3>Push games to ${esc(displayName(row))}</h3>`
      + `<p>Pick up to ${PUSH_MAX}.</p></div>`
      + `<div class="dist-replace-list dist-push-list">`
      + (games.length ? games.map((g) => {
        const long = g.slug.length > PUSH_SLUG_MAX;
        const on = p.slugs.has(g.slug);
        const full = !on && p.slugs.size >= PUSH_MAX;
        return `<button type="button" class="dist-push-opt${on ? " on" : ""}" data-slug="${esc(g.slug)}"`
          + `${long || full ? " disabled" : ""} title="${esc(g.slug)}">`
          + `${iconSvg(on ? "circle-check" : "circle", { size: 18, strokeWidth: 2 })}<span>${esc(g.name)}</span>`
          + (long ? `<small>Name too long</small>` : "") + `</button>`;
      }).join("") : `<p>No games on the controller.</p>`)
      + `</div>`
      + `<div class="dist-edit-row dist-push-add"><input type="text" class="dist-push-input" maxlength="${PUSH_SLUG_MAX}"`
      + ` placeholder="Other game name" aria-label="Other game name">`
      + `<button type="button" class="btn-secondary btn-compact" data-act="add">Add</button></div>`
      + `<div class="dist-edit-foot"><button type="button" class="btn-secondary btn-compact" data-act="cancel">Cancel</button>`
      + `<button type="button" class="btn-primary btn-compact" data-act="push">Push ${p.slugs.size}</button></div>`;
    box.querySelector(".dist-push-list").scrollTop = top;
  }

  /** Edit pop-up buttons: pick a shape or colour, Save or Cancel. */
  _onEditClick(b) {
    const ed = this.edit;
    const input = this.el("dist-replace").querySelector("input");
    if (input) ed.nk = cleanNick(input.value);
    if (b.dataset.shape != null) ed.sh = ed.sh === b.dataset.shape ? "" : b.dataset.shape;
    else if (b.dataset.color != null) ed.co = ed.co === b.dataset.color ? "" : b.dataset.color;
    else if (b.dataset.act === "save") return this._saveEdit();
    else this.edit = null;
    this.render();
  }

  /** fleet.set with the changed fields only; empty string clears on the device. */
  async _saveEdit() {
    const ed = this.edit;
    const row = this.state._row(ed.mac);
    this.edit = null;
    const fields = {};
    for (const k of ["nk", "sh", "co"]) if ((ed[k] || "") !== (row?.[k] || "")) fields[k] = ed[k] || "";
    this.render();
    if (!Object.keys(fields).length) return;
    try {
      const res = await this.device.sendCmd({ cmd: "fleet.set", mac: ed.mac, ...fields });
      if (res?.acked === false) {
        this.toast(`${displayName(row)} did not answer. Try again.`, true);
        return;
      }
      this.state.applySet(ed.mac, fields);
      this.render();
    } catch (e) {
      this.toast(`Save failed: ${e.message}`, true);
    }
  }

  _setStatus(text) {
    this.el("dist-status").textContent = text;
  }

  /** One card per device; only the chosen ones while sending and after. */
  _renderCards() {
    const s = this.state;
    const wrap = this.el("dist-cards");
    const busy = this.picking || !!this.edit || !!this.push;   // a question stands in the list's place
    const shown = !wrap.classList.contains("hidden");
    if (shown) this._top = wrap.scrollTop;
    // Every render makes new cards, so the focused control is found again.
    const on = document.activeElement;
    const focus = wrap.contains(on)
      ? { mac: on.closest(".dcard")?.dataset.mac, act: CARD_ACTS.find((a) => on.matches(a)) }
      : !busy && this.el("firmware-overlay").classList.contains("hidden") ? this._back : null;
    wrap.classList.toggle("hidden", busy);
    wrap.textContent = "";
    const rows = s.running || s.allFinished() ? this._sentRows() : s.rows;
    for (const g of s.grouped(rows)) {
      const head = document.createElement("div");
      head.className = "dist-group";
      head.innerHTML = `${esc(g.title)} (${g.rows.length})${g.note ? `<small>${esc(g.note)}</small>` : ""}`;
      wrap.appendChild(head);
      for (const r of g.rows) wrap.appendChild(this._card(r, g.key));
    }
    if (busy) return;
    wrap.scrollTop = this._top;
    if (focus?.act) wrap.querySelector(`.dcard[data-mac="${CSS.escape(focus.mac)}"] ${focus.act}`)?.focus({ preventScroll: true });
  }

  /** One device card; grp is "mine", "free" or "other" (view only). */
  _card(r, grp) {
    const s = this.state;
    const label = deviceLabel(r.mac, r.kind);
    const name = displayName(r);
    const sub = r.nk ? `${label} · ${kindName(r.kind)}` : kindName(r.kind);
    const other = grp === "other";
    const unfit = !this.view && !s.fits(r);   // Devices page: no game, nothing is unfit
    const old = s.needsUpdate(r);
    // Simple mode cannot pick a device the game has no code for, or one
    // whose firmware predates game slots. Nobody picks another controller's.
    const locked = other || ((unfit || old) && isSimple() && !r.selected);
    const card = document.createElement("div");
    card.className = `dcard${r.selected && !r.status && !this.view ? " sel" : ""}${r.status ? ` dist-${r.status}` : ""}`
      + `${(unfit || old) && !r.status ? " dist-unfit" : ""}${other ? " dist-other" : ""}`;
    card.dataset.mac = r.mac;
    let tail;
    if (r.status) {
      tail = `<span class="dstatus dstatus-${r.status}" title="${esc(r.why || "")}">`
        + `${iconSvg(STATUS_GLYPH[r.status], { size: 20 })}`
        + `${statusText(r)}</span>`;
    } else {
      const batt = r.battery == null ? "" : `<span class="dbatt" title="Battery">${r.battery}%</span>`;
      tail = batt + (other ? "" : `<button type="button" class="dist-find" title="Find Me" aria-label="Find Me ${esc(name)}">`
        + `${iconSvg("search", { size: 16 })}Find Me</button>`);
    }
    const open = this.expanded.has(norm(r.mac));
    const ctl = !r.cls ? "None" : grp === "mine" ? "This one" : r.cls;
    const details = open
      ? `<div class="dist-details"><span>Games</span><b>${esc(slotsText(r.games, this.slug).replace(/^Games /, "") || "Unknown")}</b>`
        + (r.r ? `<span>Playing</span><b>${esc(r.r)}</b>` : "")
        + `<span>Version</span><b>${esc(r.v || "Old")}</b>`
        + (r.at ? `<span>Last seen</span><b>${esc(new Date(r.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }))}</b>` : "")
        + `<span>Controller</span><b>${esc(ctl)}</b></div>` : "";
    const detail = r.status
      ? `<div class="dbar"><div class="dbar-fill dbar-${r.status}"></div></div>`
        + (r.why ? `<span class="dist-unfit-note">${esc(WHY_TEXT[r.why] || r.why)}</span>` : "")
      : `<span class="dsub">${esc(sub)}${r.role === "splat_host" ? " · Splat host" : ""} <span class="dist-sig dist-sig-${signalLevel(r.rssi)}" role="img" aria-label="Signal ${Math.max(signalLevel(r.rssi), 0)} of 3" title="${r.rssi ?? "?"} dBm"><i></i><i></i><i></i></span></span>`
        + (unfit ? `<span class="dist-unfit-note">${esc(unfitText(r.kind, isSimple()))}</span>`
          : old ? `<span class="dist-unfit-note">${esc(NEEDS_UPDATE_TEXT)}</span>` : "")
        + details;
    const badges = (s.outdated(r) ? `<button type="button" class="dist-badge" title="Update this ${KINDS[r.kind] ? kindName(r.kind).toLowerCase() : "device"} in Flasher"`
      + ` aria-label="Needs update: ${esc(name)}">Needs update${iconSvg("chevronRight", { size: 12, strokeWidth: 2.6 })}</button>` : "")
      + (r.heard === false ? `<span class="dist-badge quiet">Not heard</span>` : "");
    const acts = r.status ? "" : (r.kind === "paper_remote" && grp !== "other"
      ? `<button type="button" class="dist-icon-act dist-push" title="Push games" aria-label="Push games to ${esc(name)}">${iconSvg("send", { size: 18 })}</button>` : "")
      + (grp === "mine"
      ? `<button type="button" class="dist-icon-act dist-edit" title="Edit" aria-label="Edit ${esc(name)}">${iconSvg("pencil", { size: 18 })}</button>` : "")
      + `<button type="button" class="dist-icon-act dist-more" title="Details" aria-label="Details for ${esc(name)}" aria-expanded="${open}">`
      + `${iconSvg("chevronDown", { size: 18 })}</button>`;
    card.innerHTML =
      `<input type="checkbox" class="dist-check" ${r.selected ? "checked" : ""} ${r.status ? "hidden" : ""} ${locked ? "disabled" : ""} aria-label="Send to ${esc(name)}">`
      + rowIcon(r)
      + `<div class="dname"><div class="dname-row"><b title="${esc(r.mac)}">${esc(name)}</b>`
      + (r.kind === "splat_companion" ? `<span class="dist-code" title="ID code: ${companionCode(r.mac).join(", ").toLowerCase()}">`
        + companionCode(r.mac).map((c) => `<i style="background:${swatch(c)}"></i>`).join("") + "</span>" : "")
      + `${badges}${acts}</div>`
      + `${detail}</div>${tail}`;
    return card;
  }

  /** Edit pop-up (Mine only): nickname, shape, colour → fleet.set. */
  _renderEdit() {
    const box = this.el("dist-replace");
    const ed = this.edit;
    const row = this.state._row(ed.mac);
    box.innerHTML = `<div class="dist-replace-head"><h3>Edit ${esc(deviceLabel(ed.mac, row?.kind))}</h3></div>`
      + `<div class="dist-edit-row"><b>Name</b><input type="text" class="dist-nick-input" maxlength="8"`
      + ` value="${esc(ed.nk)}" placeholder="${esc(deviceLabel(ed.mac, row?.kind))}" aria-label="Name"></div>`
      + `<div class="dist-edit-row"><b>Shape</b><div class="dist-edit-shapes">`
      + ID_SHAPES.map((sh) => `<button type="button" data-shape="${sh}" class="${ed.sh === sh ? "on" : ""}"`
        + ` title="${sh.toLowerCase().replace(/_/g, " ")}">${gameIconThumb({ shape: `SHAPE_${sh}`, color: ed.co || "WHITE" })}</button>`).join("")
      + `</div></div>`
      + `<div class="dist-edit-row"><b>Color</b><div class="dist-edit-colors">`
      + ID_COLORS.map((co) => `<button type="button" data-color="${co}" class="${ed.co === co ? "on" : ""}"`
        + ` title="${co.toLowerCase()}"><span style="background:${swatch(co)}"></span></button>`).join("")
      + `</div></div>`
      + `<div class="dist-edit-foot"><button type="button" class="btn-secondary btn-compact" data-act="cancel">Cancel</button>`
      + `<button type="button" class="btn-primary btn-compact" data-act="save">Save</button></div>`;
    const input = box.querySelector("input");
    input.addEventListener("input", () => {
      const c = cleanNick(input.value);
      if (c !== input.value) input.value = c;
      ed.nk = c;
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") this._saveEdit();
      else if (e.key === "Escape") { this.edit = null; this.render(); }
    });
  }

  /** "Which game should full devices give up?" One choice for all of them. */
  _renderPicker() {
    const box = this.el("dist-replace");
    box.classList.toggle("hidden", !this.picking && !this.edit && !this.push);
    // Drawing it again (a tick, a device report) keeps the focused control and the typed words.
    const on = document.activeElement;
    const was = [...box.querySelectorAll("button, input")].indexOf(on);
    const typed = was >= 0 && on.matches("input") ? { value: on.value, at: on.selectionStart } : null;
    this._paintPicker(box);
    const now = was < 0 ? null : box.querySelectorAll("button, input")[was];
    if (!now || box.classList.contains("hidden")) return;
    now.focus({ preventScroll: true });
    if (!typed || !now.matches("input")) return;
    now.value = typed.value;
    now.setSelectionRange(typed.at, typed.at);
  }

  _paintPicker(box) {
    if (this.push) {
      this._renderPush();
      const input = box.querySelector(".dist-push-input");
      input.addEventListener("input", () => {
        const c = cleanSlug(input.value, true);
        if (c !== input.value) input.value = c;
      });
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") this._addTyped(); });
      return;
    }
    if (this.edit) return this._renderEdit();
    if (!this.picking) return;
    const rows = this.state.fullRows(this.slug);
    const full = rows.length;
    const noun = deviceNoun(rows);
    const one = noun.replace(/s$/, "");
    const what = this.pretty ? esc(this.pretty) : "the new game";
    const opts = this.state.slotOptions(this.slug);
    const name = displayName;
    const rowsByMac = new Map(rows.map((r) => [r.mac, r]));
    const nice = (g) => esc(String(g).replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()));
    box.innerHTML = `<div class="dist-replace-head">`
      + `<h3>${full === 1 ? `This ${one} is full` : `${full} ${noun} are full`}</h3>`
      + `<p>Each ${one} holds ${SLOT_MAX} games. Pick a slot to clear for ${what}.</p></div>`
      + `<div class="dist-replace-list">`
      + opts.map((o) => `<button type="button" class="dist-replace-opt${o.games.some((g) => g.mode === "x") ? " broken" : ""}" data-slot="${o.index}">`
        + `<span class="dist-replace-slot">Slot ${o.index + 1}${o.index === 0 ? " · oldest" : ""}</span>`
        + `<span class="dist-replace-label">Removes:</span>`
        + o.games.map((g) => `<span class="dist-replace-game"><span class="dist-replace-name">${nice(g.slug)}</span>`
          + `<span class="dist-replace-count">${full > 1 && g.macs.length === full ? `on all ${full}`
            : `on ${esc(g.macs.map((m) => name(rowsByMac.get(m))).join(", "))}`}</span></span>`).join("")
        + (o.games.some((g) => g.mode === "x") ? `<span class="dist-replace-tag">Has a broken game</span>` : "")
        + `</button>`).join("")
      + `</div>`
      + `<div class="dist-replace-foot"><button type="button" class="btn-secondary btn-compact">Cancel</button></div>`;
  }

  render() {
    const s = this.state;
    this._renderCards();
    this._renderPicker();
    this.el("dist-run").classList.toggle("hidden", this.picking || !!this.edit || !!this.push);
    const finished = s.allFinished();
    this.el("dist-pic").classList.toggle("hidden", !s.running && !finished);
    const noun = deviceNoun(s.running || finished ? this._sentRows() : s.rows);
    this.el("dist-title").textContent = this.view ? "Devices" : s.running
      ? `Sending to ${noun}…`
      : `Send ${this.pretty || "the game"} to ${noun}`;
    this.el("btn-dist-rescan").disabled = s.scanning || s.running;
    const selNoun = deviceNoun(s.rows.filter((r) => r.selected));
    const send = this.el("btn-dist-send");
    send.classList.toggle("hidden", this.view || this.picking || !!this.edit || !!this.push
      || (!s.running && !finished && (s.selectedMacs().length === 0 || s.scanning)));
    send.disabled = s.running;
    send.textContent = s.running ? "Sending…" : finished ? "Done" : `Send to ${selNoun}`;
    const starts = s.startMacs(this.slug).length;
    this.startBtn.classList.toggle("hidden", this.view || !starts || s.running || s.scanning || this.picking || !!this.edit || !!this.push);
    this.startBtn.textContent = `Start on ${starts}`;
    const stops = s.stopMacs().length;
    this.stopBtn.classList.toggle("hidden", this.view || !stops || s.running || s.scanning || this.picking || !!this.edit || !!this.push);
    this.stopBtn.textContent = `Stop on ${stops}`;
    if (this._back instanceof Element && !this.picking) this._back.focus({ preventScroll: true });
    if (!this.picking && !this.edit && !this.push && this.el("firmware-overlay").classList.contains("hidden")) this._back = null;
  }
}
