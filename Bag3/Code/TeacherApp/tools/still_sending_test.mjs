#!/usr/bin/env node
/**
 * still_sending_test.mjs: the Dial restarts in the middle of a send (dist_restart, bye, USB away, back) and
 * finishes it. The app's own HubConnection, device link and DistributeOverlay, against a pretend Dial behind
 * navigator.serial. No browser and no hardware; what the page looks like is not tested.
 *
 * Run from TeacherApp/: node tools/still_sending_test.mjs
 */
import assert from "node:assert/strict";

const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.stack || e.message}`); }
}

// ---- a page: any element, with its text ------------------------------------------
function element() {
  const own = { textContent: "", innerHTML: "", value: "", className: "", disabled: false, dataset: {}, style: {}, children: [] };
  return new Proxy(own, {
    get(o, k) {
      if (k in o) return o[k];
      if (k === "classList") return { add() {}, remove() {}, toggle() {}, contains: () => false };
      if (k === "querySelector" || k === "closest") return () => element();
      if (k === "querySelectorAll") return () => [];
      if (k === Symbol.toPrimitive) return () => "";
      return () => undefined;
    },
    set(o, k, v) { o[k] = v; return true; },
  });
}
const els = new Map();
const onVisible = [];
globalThis.document = {
  hidden: false, body: element(), activeElement: null,
  getElementById: (id) => { if (!els.has(id)) els.set(id, element()); return els.get(id); },
  createElement: element, querySelector: () => null, querySelectorAll: () => [],
  addEventListener: (type, cb) => { if (type === "visibilitychange") onVisible.push(cb); },
};
globalThis.Element = class {};
globalThis.localStorage = globalThis.sessionStorage = { getItem: () => null, setItem() {}, removeItem() {} };
for (const kind of ["warn", "error", "info", "debug", "groupCollapsed"]) console[kind] = () => {};

// ---- the pretend Dial ------------------------------------------------------------
const WANDS = ["AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02"];
class Dial {
  constructor() { this.mode = "normal"; this.results = []; this.asked = []; this.readable = null; this.buf = ""; }
  getInfo() { return { usbVendorId: 0x303a, usbProductId: 0x1001 }; }
  async open() {
    if (!this.plugged) throw new Error("gone");
    this.isOpen = true;
    this.readable = new ReadableStream({ start: (c) => { this.ctrl = c; } });
    this.writable = new WritableStream({ write: (b) => {
      this.buf += new TextDecoder().decode(b);
      const lines = this.buf.split("\n");
      this.buf = lines.pop();
      for (const l of lines) { try { this.command(JSON.parse(l)); } catch { /* not a command */ } }
    } });
  }
  async close() { this.isOpen = false; try { this.ctrl.close(); } catch { /* closed */ } this.readable = this.writable = null; }
  say(obj) { if (this.isOpen) this.ctrl.enqueue(new TextEncoder().encode(JSON.stringify(obj) + "\n")); }
  command(c) {
    this.asked.push(c.cmd);
    if (c.cmd === "identify") {
      this.say({ type: "identity", id: c.id, device: "broadcast_dial", host_id: "004c", ...(this.mode === "send" ? { send_mode: 1 } : {}) });
      if (this.mode === "send") for (const r of this.results) this.say(r);
      return;
    }
    this.say({ type: "ok", id: c.id, cmd: c.cmd });
    if (c.cmd === "fleet.scan") {
      for (const mac of WANDS) this.say({ type: "status_report", mac, kind: "wand", cls: "004c", g: [], rssi: -50, battery: 80 });
      this.say({ type: "status_done", n: 2 });
    }
  }
  result(r) { this.results.push(r); this.say(r); }
  plug() { this.plugged = true; fire("connect", this); }
  unplug() {
    this.plugged = this.isOpen = false;
    try { this.ctrl.error(new Error("The device has been lost.")); } catch { /* closed */ }
    fire("disconnect", this);
  }
}
const listeners = { connect: [], disconnect: [] };
const fire = (type, port) => { for (const cb of listeners[type]) cb({ target: port }); };
let dial;
Object.defineProperty(globalThis, "navigator", { configurable: true, writable: true, value: { serial: {
  getPorts: async () => [dial], requestPort: async () => dial,
  addEventListener: (type, cb) => listeners[type]?.push(cb),
} } });

const { HubConnection } = await import("../js/hubConnection.js");
const { DistributeOverlay } = await import("../js/distribute.js");

/** A send to two wands, the first of them done, with the overlay open. */
async function sending(limits = {}) {
  listeners.connect.length = listeners.disconnect.length = onVisible.length = 0;
  document.hidden = false;
  els.clear();
  dial = new Dial();
  dial.plugged = true;
  const hub = new HubConnection({ limits: { reboot: 400, reopenRetry: 20, ...limits } });
  hub.start();
  const o = new DistributeOverlay({ app: hub, showOverlay() {}, hideOverlay() {}, toast() {} });
  // as app.js onLinkState() does
  hub.on("state", (s, prev) => {
    const down = s === "idle" || s === "lost";
    if (s !== prev && (down || s === "live")) o.linkChanged(!down);
  });
  await hub.connect("box");
  await tick(30);
  assert.equal(hub.link.state, "live");
  await o.open("game", "Game");
  await tick(20);
  for (const r of o.state.rows) r.selected = true;
  await o.distribute();
  dial.result({ type: "dist_progress", mac: WANDS[0], ok: true, done: 1, total: 2 });
  dial.result({ type: "dist_progress", mac: WANDS[1], ok: null, why: "pushed", done: 1, total: 2 });
  await tick(20);
  assert.deepEqual(rows(o), ["done", "pulling"]);
  return { hub, o };
}
const rows = (o) => o.state.rows.map((r) => r.status);
const status = () => document.getElementById("dist-status").textContent;
async function restart() {
  dial.say({ type: "dist_restart", done: 1, total: 2, why: "memory" });
  dial.say({ type: "bye", id: null, reboot: "hard" });
  await tick(20);
  dial.unplug();
  dial.mode = "send";
}
function finish() {
  dial.result({ type: "dist_progress", mac: WANDS[1], ok: true, done: 2, total: 2 });
  dial.result({ type: "dist_done", done: 2, total: 2, ok: 2 });
}

await t("the restart says Still sending, never an error, and the result comes in", async () => {
  const { hub, o } = await sending();
  await restart();
  await tick(20);
  assert.equal(status(), "Still sending…");
  assert.equal(hub.link.state, "rebooting");
  assert.deepEqual(rows(o), ["done", "pulling"]);
  dial.plug();
  await tick(40);
  assert.equal(hub.link.state, "live");
  assert.equal(status(), "Still sending…");
  finish();
  await tick(20);
  assert.deepEqual(rows(o), ["done", "done"]);
  assert.equal(o.state.running, false);
  assert.equal(status(), "");
});

await t("a send that ended while USB was away: the repeated results finish it", async () => {
  const { o } = await sending();
  await restart();
  finish();
  await tick(20);
  dial.plug();
  await tick(40);
  assert.deepEqual(rows(o), ["done", "done"]);
  assert.equal(o.state.running, false);
});

await t("an old Dial sends no dist_restart: a send is as before", async () => {
  const { o } = await sending();
  finish();
  await tick(20);
  assert.deepEqual(rows(o), ["done", "done"]);
  assert.equal(status(), "");
});

await t("a Dial that never comes back still ends in an error", async () => {
  const { o } = await sending({ reboot: 60 });
  await restart();
  await tick(120);
  assert.deepEqual(rows(o), ["done", "failed"]);
  assert.equal(o.state.rows[1].why, "Not connected. Check the cable.");
  assert.equal(status(), "Not connected.");
});

const show = () => { document.hidden = false; for (const cb of onVisible) cb(); };

await t("hidden tab, shown again within 20 s: it reconnects then, and the results come in", async () => {
  const { hub, o } = await sending();
  document.hidden = true;
  await restart();
  dial.plug();
  finish();
  await tick(60);
  assert.equal(hub.link.state, "rebooting");          // a hidden tab does not reopen the port
  assert.equal(status(), "Still sending…");
  show();
  await tick(60);
  assert.equal(hub.link.state, "live");
  assert.deepEqual(rows(o), ["done", "done"]);
});

/** Hidden past the app's 20 s limit for a restart; the game arrived meanwhile. */
async function hiddenTooLong() {
  const { hub, o } = await sending({ reboot: 60 });
  document.hidden = true;
  await restart();
  dial.plug();
  finish();
  await tick(120);
  assert.equal(hub.link.state, "lost");
  assert.deepEqual(rows(o), ["done", "failed"]);
  assert.equal(o.state.rows[1].why, "Not connected. Check the cable.");
  return { hub, o };
}

await t("hidden tab, over 20 s, the Dial still in send mode: an error first, then the real results", async () => {
  const { hub, o } = await hiddenTooLong();
  show();
  await tick(80);
  assert.equal(hub.link.state, "live");
  assert.deepEqual(rows(o), ["done", "done"]);
});

await t("hidden tab, the Dial already back to normal: the error stays until Refresh (known gap)", async () => {
  const { hub, o } = await hiddenTooLong();
  dial.mode = "normal";
  show();
  await tick(80);
  assert.equal(hub.link.state, "live");
  assert.deepEqual(rows(o), ["done", "failed"]);
  assert.equal(status(), "Not connected.");
  await o.scan();                                      // the Refresh button
  await tick(20);
  assert.deepEqual(rows(o), ["", ""]);
});

console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
