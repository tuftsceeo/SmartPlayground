/**
 * play.js: the Play page. Choose a game, choose who plays, Start and Stop.
 *
 * It uses the teacher hub's own commands: fleet.scan finds the devices,
 * fleet.start {slug, macs} and fleet.stop {macs} go to each chosen device.
 * The hub's `acked` list says who got the message, not who is playing, so
 * after each one the page scans again and reads what devices report (`r`).
 *
 * PlayState holds the rows and is DOM-free (tools/play_test.mjs). PlayOverlay
 * paints it into #play-overlay. Nothing else opens or reads that overlay: to
 * move the page, call open() from somewhere else.
 */

import { iconSvg } from "./icons.js";
import { BUILTIN_GAMES } from "./builtinGames.js";
import {
  CARD_SCREEN_TEXT, DistributeState, NEEDS_UPDATE_TEXT, deviceLabel, displayName, isNotServing,
  kindName, knownKind, leavingCardScreen, rowIcon, signalLevel,
} from "./distribute.js";

const LAST_KEY = "teacherapp.lastStarted";
/** Time for a device to load the game before it is asked what it is playing. */
const CHECK_MS = 2500;
export const TOO_OLD_TEXT = "This teacher hub needs a firmware update before it can start games from here.";
const NOT_CONNECTED = "Not connected. Plug in the teacher hub.";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pretty = (slug) => String(slug).replace(/[_-]+/g, " ").replace(/^\w/, (c) => c.toUpperCase());
const BUILTIN = new Map(BUILTIN_GAMES.map((g) => [g.slug, g]));

/** A device that can play games: a known kind, and not a paper remote. */
const plays = (row) => knownKind(row?.kind) && row.kind !== "paper_remote";

/**
 * The games on offer, in groups: on the hub, built in to wands, and any others
 * that devices report. A name is listed once.
 */
export function playGames(hubGames, rows) {
  const hub = (hubGames || []).filter((g) => g.slug && !BUILTIN.has(g.slug))
    .map((g) => ({ slug: g.slug, name: g.name || pretty(g.slug), where: "hub" }));
  const seen = new Set([...BUILTIN.keys(), ...hub.map((g) => g.slug)]);
  const others = [];
  for (const r of rows) {
    if (r.group === "other") continue;
    for (const [slug] of r.games || []) {
      if (seen.has(slug)) continue;
      seen.add(slug);
      others.push({ slug, name: pretty(slug), where: "device" });
    }
  }
  return [
    { title: "On the teacher hub", games: hub },
    { title: "Already on devices", games: others },
    { title: "Built in to wands", games: BUILTIN_GAMES.map((g) => ({ ...g, where: "builtin" })) },
  ].filter((g) => g.games.length);
}

export class PlayState extends DistributeState {
  constructor(hostId = null) {
    super(null, hostId);
    this.game = null;   // {slug, name, where, info}
  }

  /** Ticked by itself: this hub's own devices only. "Not assigned" ones wait for the teacher. */
  _default(row) {
    return plays(row) && this.group(row) === "mine";
  }

  upsertReport(obj) {
    if (!obj?.mac) return;
    const old = this._row(obj.mac);
    const was = old && { group: this.group(old), selected: old.selected };
    super.upsertReport(obj);
    const row = this._row(obj.mac);
    row.at = Date.now();
    row.selected = was && was.group === this.group(row) ? was.selected && plays(row) : this._default(row);
  }

  /** The hub said who it is, perhaps after the first reports. */
  setHost(id) {
    const was = this.rows.map((r) => this.group(r));
    this.hostId = id ? String(id).toLowerCase() : null;
    this.rows.forEach((r, i) => { if (this.group(r) !== was[i]) r.selected = this._default(r); });
  }

  toggle(mac, on) {
    const row = this._row(mac);
    if (row && plays(row) && this.group(row) !== "other") row.selected = on;
  }

  /** "All my devices": ticks exactly those, or nothing when they are the ones ticked. */
  toggleMine() {
    const on = !this.onlyMine();
    for (const r of this.rows) r.selected = on && this._default(r);
  }

  onlyMine() {
    return this.rows.some((r) => this._default(r)) && this.rows.every((r) => r.selected === this._default(r));
  }

  /** Why this device can't play the chosen game, or "". */
  cannot(row, game = this.game) {
    if (!game || !plays(row)) return "";
    if (game.where === "builtin") return row.kind === "wand" ? "" : "This game is for wands.";
    if (this.needsUpdate(row)) return NEEDS_UPDATE_TEXT;
    const held = (row.games || []).find((g) => g[0] === game.slug);
    if (!held) return "Does not have this game yet.";
    // The wand refuses lobby and Splat games (main.py _LOBBY_KEYS).
    if (held[1] === "x" || (row.kind === "wand" && "shl".includes(held[1] || "-"))) return "This game does not run on it.";
    return "";
  }

  _chosen() {
    return this.rows.filter((r) => r.selected && plays(r) && this.group(r) !== "other");
  }

  startMacs() {
    return this.game ? this._chosen().filter((r) => !this.cannot(r)).map((r) => r.mac) : [];
  }

  stopMacs() {
    return this._chosen().map((r) => r.mac);
  }

  /** Chosen devices that only need the game sent to them. */
  lacking() {
    return this.game?.where === "hub"
      ? this._chosen().filter((r) => !this.needsUpdate(r) && !(r.games || []).some((g) => g[0] === this.game.slug)) : [];
  }
}

export class PlayOverlay {
  constructor({ app, showOverlay, hideOverlay }) {
    this.app = app;
    this.showOverlay = showOverlay;
    this.hideOverlay = hideOverlay;
    this.state = new PlayState();
    this.picking = true;
    this.busy = "";      // "start" or "stop" while the hub sends it
    this.check = null;   // the last action, until a scan has checked it: {kind, macs, n, game}
    this._turn = 0;
    this._unsub = [];
    this.el = (id) => document.getElementById(id);
    const on = (id, fn) => this.el(id).addEventListener("click", fn);
    on("btn-play-close-x", () => this.close());
    on("btn-play-start", () => this.start());
    on("btn-play-stop", () => this.stop());
    on("btn-play-again", () => this.startAgain());
    on("btn-play-rescan", () => this.scan());
    on("btn-play-mine", () => { this.state.toggleMine(); this.render(); });
    on("btn-play-send", () => {
      const { slug, name } = this.state.game;
      this.close();
      this.app.openDistribute(slug, name);
    });
    on("play-game", () => { this.picking = !this.picking; this.render(); });
    const ov = this.el("play-overlay");
    ov.addEventListener("click", (e) => { if (e.target === ov) this.close(); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.isOpen()) this.close();
    });
    this.el("play-games").addEventListener("click", (e) => {
      const b = e.target.closest("[data-slug]");
      if (b) this.choose(b.dataset.slug);
    });
    this.el("play-cards").addEventListener("click", (e) => this._onCard(e));
  }

  isOpen() {
    return !this.el("play-overlay").classList.contains("hidden");
  }

  _live() {
    return this.app.link?.state === "live";
  }

  _games() {
    return playGames(this.app._boxGames, this.state.rows.map((r) => ({ ...r, group: this.state.group(r) })));
  }

  _find(slug) {
    return this._games().flatMap((g) => g.games).find((g) => g.slug === slug);
  }

  /** Open the page, on `slug` when given. Devices seen before stay listed while it looks again. */
  async open(slug = null) {
    this.showOverlay("play-overlay");
    if (slug) this.choose(slug);
    this.render();
    await this._begin();
  }

  close() {
    this._stopListening();
    this.hideOverlay("play-overlay");
  }

  _stopListening() {
    clearTimeout(this._timer);
    for (const off of this._unsub) off();
    this._unsub = [];
    this.state.endScan();
    this.check = null;
  }

  /** The hub is there: its games, what it can do, then its devices. */
  async _begin() {
    if (!this._live()) return this.linkChanged(false);
    this.tooOld = this.app.boxWithoutFleet();
    if (!this.tooOld) {
      this._listen();
      this._say("Looking for devices…");
      try {
        // No devices named, so nothing stops: only an old hub answers unknown_cmd.
        await this.app.device.sendCmd({ cmd: "fleet.stop", macs: [] });
      } catch (e) {
        this.tooOld = /^unknown_cmd\b/.test(e.message);
      }
    }
    if (this.tooOld) {
      this._say(TOO_OLD_TEXT, true);
      return this.render();
    }
    try { await this.app.fetchBoxGames(); } catch { /* the built-in games are still there */ }
    if (this.state.game) this.state.game = this._find(this.state.game.slug) || this.state.game;
    if (this.isOpen() && this._live()) await this.scan();
  }

  _listen() {
    for (const off of this._unsub) off();
    const d = this.app.device;
    this.state.setHost(d.deviceInfo?.host_id ?? this.app.link?.deviceInfo?.host_id);
    this._unsub = [
      d.on("identity", (o) => { this.state.setHost(o.host_id); this.render(); }),
      d.on("status_report", (o) => { this.state.upsertReport(o); this.render(); }),
      d.on("status_done", () => {
        this.state.endScan();
        if (this.check) this._checked();
        else if (!this.busy) this._found();
        this.render();
      }),
    ];
  }

  linkChanged(up) {
    if (!this.isOpen()) return;
    if (up) return void this._begin();
    this._stopListening();
    this.busy = "";
    this._turn++;
    this._say(NOT_CONNECTED, true);
    this.render();
  }

  async scan() {
    if (this.state.scanning) return;
    const quiet = !!this.check;
    this.state.startScan();
    if (!quiet) this._say("Looking for devices…");
    this.render();
    try {
      await this._send({ cmd: "fleet.scan" });
    } catch (e) {
      if (!this._live()) return;   // linkChanged() has said so
      this.state.endScan();
      this.check = null;
      if (!quiet) this._fail("Could not look for devices.", e);
      this.render();
    }
  }

  _send(cmd, opts) {
    return leavingCardScreen((c, o) => this.app.device.sendCmd(c, o), cmd, opts);
  }

  _found() {
    const n = this.state.rows.filter((r) => r.heard).length;
    this._say(n ? `${n} ${n === 1 ? "device" : "devices"} found.` : "No devices found. Check that they are on.");
  }

  choose(slug) {
    const last = this._last();
    this.state.game = this._find(slug) || (last?.slug === slug ? last : { slug, name: pretty(slug), where: "hub" });
    this.picking = false;
    this.render();
    this.el("play-game").focus({ preventScroll: true });
  }

  start() {
    const game = this.state.game;
    const macs = this.state.startMacs();
    if (!macs.length) return;
    return this._act("start", { cmd: "fleet.start", slug: game.slug, macs }, game);
  }

  startAgain() {
    const last = this._last();
    if (!last) return;
    this.state.game = this._find(last.slug) || last;
    this.picking = false;
    this.render();
    if (this.state.startMacs().length) return this.start();
    this._say(`No chosen device can play ${last.name}.`, true);
  }

  stop() {
    const macs = this.state.stopMacs();
    if (!macs.length) return;
    return this._act("stop", { cmd: "fleet.stop", macs }, null);
  }

  /** Send Start or Stop, say who got it, then ask the devices what they are playing. */
  async _act(kind, cmd, game) {
    const turn = ++this._turn;   // a later Start or Stop has the last word
    const total = cmd.macs.length;
    clearTimeout(this._timer);
    this.check = null;
    this.busy = kind;
    for (const r of this.state.rows) r.missed = false;
    this._say(kind === "start" ? `Starting ${game.name}…` : "Stopping…");
    this.render();
    try {
      // Twice the time per device: a Start may still be going out before a Stop.
      const res = await this._send(cmd, { timeoutMs: 5000 + 1000 * total });
      if (turn !== this._turn) return;
      const acked = Array.isArray(res?.acked) ? res.acked : cmd.macs;
      for (const mac of cmd.macs) {
        const row = this.state._row(mac);
        if (row) row.missed = !acked.includes(mac);
      }
      this.busy = "";
      this.check = { kind, macs: acked, total, game };
      this._say(this._result(), acked.length < total);
      if (kind === "start" && acked.length) this._remember(game);
      if (acked.length && this.isOpen()) this._timer = setTimeout(() => this.scan(), CHECK_MS);
      else this.check = null;
    } catch (e) {
      if (turn !== this._turn) return;
      this.busy = "";
      if (this._live()) this._fail(kind === "start" ? "Could not start the game." : "Could not stop the game.", e);
    }
    this.render();
  }

  _result() {
    const { kind, macs, total, game } = this.check;
    return kind === "start" ? `Started ${game.name} on ${macs.length} of ${total}.` : `Stopped on ${macs.length} of ${total}.`;
  }

  /** The scan after a Start or Stop is in: say what the devices report. */
  _checked() {
    const { kind, macs, total, game } = this.check;
    const heard = macs.map((m) => this.state._row(m)).filter((r) => r?.heard);
    const line = this._result();
    let more = "", bad = macs.length < total;
    if (kind === "start") {
      const n = heard.filter((r) => r.r === game.slug).length;
      more = ` ${n} ${n === 1 ? "says it is" : "say they are"} playing it.`;
      bad ||= n < macs.length;
    } else {
      const n = heard.filter((r) => r.r).length;
      if (n) more = ` ${n} still ${n === 1 ? "says it is" : "say they are"} playing. Press Stop again.`;
      bad ||= n > 0;
    }
    this.check = null;
    this._say(line + more, bad);
  }

  _fail(text, e) {
    this._say(isNotServing(e) ? CARD_SCREEN_TEXT : `${text} Try again.`, true);
    console.warn(`play: ${text} ${e.message}`);
  }

  _say(text, bad = false) {
    const p = this.el("play-status");
    p.textContent = text;
    p.classList.toggle("bad", bad);
  }

  _last() {
    try {
      const g = JSON.parse(localStorage.getItem(LAST_KEY));
      return g?.slug && g.name ? g : null;
    } catch { return null; }
  }

  _remember(game) {
    try { localStorage.setItem(LAST_KEY, JSON.stringify({ ...game, at: Date.now() })); } catch { /* storage off */ }
  }

  _onCard(e) {
    const mac = e.target.closest(".dcard")?.dataset.mac;
    if (!mac) return;
    if (e.target.closest(".dist-find")) {
      this._send({ cmd: "fleet.find", mac }).catch((err) => { this._fail("Find Me did not work.", err); });
      return;
    }
    this.state.toggle(mac, !this.state._row(mac).selected);
    this.render();
  }

  render() {
    const s = this.state;
    const live = this._live() && !this.tooOld;
    this.el("play-overlay").querySelector(".overlay-card").classList.toggle("play-off", !!this.tooOld);
    const game = s.game;
    const pick = this.picking || !game;
    const button = this.el("play-game");
    button.classList.toggle("hidden", !game);
    button.setAttribute("aria-expanded", String(pick));
    if (game) {
      const info = game.info || (game.where === "device" ? "Already on some devices." : "On the teacher hub.");
      button.innerHTML = `<div><b>${esc(game.name)}</b><span>${esc(info)}</span></div><em>${pick ? "Keep" : "Change"}</em>`;
    }
    this.el("play-games").classList.toggle("hidden", !pick);
    this.el("play-who").classList.toggle("hidden", pick);
    if (pick) this._renderGames();
    this._renderCards();
    const mine = this.el("btn-play-mine");
    mine.setAttribute("aria-pressed", String(s.onlyMine()));
    mine.disabled = !s.rows.some((r) => s._default(r));
    this.el("btn-play-rescan").disabled = !live || s.scanning;
    this.el("btn-play-send").classList.toggle("hidden", !live || !s.lacking().length);
    const starts = s.startMacs().length, stops = s.stopMacs().length;
    const start = this.el("btn-play-start"), stop = this.el("btn-play-stop");
    start.textContent = starts ? `Start on ${starts}` : "Start";
    stop.textContent = stops ? `Stop on ${stops}` : "Stop";
    start.disabled = !live || pick || !starts || !!this.busy;
    stop.disabled = !live || !stops || this.busy === "stop";
    const last = this._last();
    this.el("play-last").classList.toggle("hidden", !last);
    if (last) {
      const at = new Date(last.at);
      const when = at.toDateString() === new Date().toDateString()
        ? at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
        : at.toLocaleDateString([], { month: "short", day: "numeric" });
      this.el("play-last-text").textContent = `Last started: ${last.name}, ${when}`;
      this.el("btn-play-again").disabled = !live || !!this.busy || !stops;
    }
  }

  _renderGames() {
    const box = this.el("play-games");
    const html = this._games().map((g) => `<div class="dist-group">${esc(g.title)}</div>`
      + g.games.map((x) => `<button type="button" class="tm-game${x.slug === this.state.game?.slug ? " on" : ""}" data-slug="${esc(x.slug)}">`
        + `<b>${esc(x.name)}</b>${iconSvg("chevronRight", { size: 18 })}</button>`).join("")).join("");
    if (html === this._gamesHtml) return;   // a device report leaves the list, its scroll and focus alone
    this._gamesHtml = html;
    const slug = box.contains(document.activeElement) ? document.activeElement.dataset.slug : null;
    box.innerHTML = html;
    if (slug) box.querySelector(`[data-slug="${CSS.escape(slug)}"]`)?.focus({ preventScroll: true });
  }

  _renderCards() {
    const wrap = this.el("play-cards");
    const on = document.activeElement;
    const focus = wrap.contains(on) ? [on.closest(".dcard")?.dataset.mac, on.matches(".dist-find") ? ".dist-find" : "input"] : null;
    const top = wrap.scrollTop;
    wrap.innerHTML = this.state.grouped().map((g) => `<div class="dist-group">${esc(g.title)} (${g.rows.length})`
      + `${g.note ? `<small>${esc(g.note)}</small>` : ""}</div>${g.rows.map((r) => this._card(r, g.key)).join("")}`).join("");
    wrap.scrollTop = top;
    if (focus?.[0]) wrap.querySelector(`[data-mac="${CSS.escape(focus[0])}"] ${focus[1]}`)?.focus({ preventScroll: true });
  }

  _card(r, group) {
    const s = this.state;
    const name = displayName(r), other = group === "other", can = plays(r) && !other;
    const note = can && r.missed ? "It did not answer." : can ? s.cannot(r) : "";
    const level = signalLevel(r.rssi);
    const playing = r.r ? this._find(r.r)?.name || pretty(r.r) : "";
    return `<div class="dcard${r.selected ? " sel" : ""}${other ? " dist-other" : ""}${can ? "" : " play-fixed"}" data-mac="${esc(r.mac)}">`
      + (can ? `<input type="checkbox" class="dist-check"${r.selected ? " checked" : ""} aria-label="${esc(name)} plays">` : "")
      + rowIcon(r)
      + `<div class="dname"><div class="dname-row"><b>${esc(name)}</b>`
      + (r.heard ? "" : `<span class="dist-badge quiet">${this.state.scanning ? "Looking" : "Not heard"}</span>`)
      + `</div><span class="dsub">${esc(r.nk ? `${deviceLabel(r.mac, r.kind)} · ${kindName(r.kind)}` : kindName(r.kind))}`
      + ` <span class="dist-sig dist-sig-${level}" role="img" aria-label="Signal ${Math.max(level, 0)} of 3"><i></i><i></i><i></i></span></span>`
      + (playing ? `<span class="play-now">Playing ${esc(playing)}</span>` : "")
      + (note ? `<span class="dist-unfit-note">${esc(note)}</span>` : "")
      + `</div>`
      + (r.battery == null ? "" : `<span class="dbatt" title="Battery">${esc(r.battery)}%</span>`)
      + (other ? "" : `<button type="button" class="dist-find" aria-label="Find Me ${esc(name)}">${iconSvg("search", { size: 16 })}Find Me</button>`)
      + `</div>`;
  }
}
