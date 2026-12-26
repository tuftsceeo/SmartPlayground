#!/usr/bin/env node
/**
 * Issue 1 (link state doesn't match the teacher hub), no browser: the page
 * must never hold the port open while the UI says idle or lost, a Connect
 * into a port the page already holds must work, and a reload restore racing
 * a Connect must end live with no error.
 *
 * Run:  node Bag3/Code/TeacherApp/tools/hub_state_test.mjs
 *
 * The real SerialAdapter, BboxDeviceLink and BboxLink run against a fake
 * navigator.serial whose ports behave as Chrome's do: a second open() throws
 * InvalidStateError, and close() rejects while the readable stream is locked.
 * HubConnection (js/hubConnection.js) is the app's own; only the page around it
 * is missing. Real Web Serial and hardware are not exercised.
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.stack || e.message}`); }
}
const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));

// ---- fake Web Serial ---------------------------------------------------------
function domError(name, message) { const e = new Error(message); e.name = name; return e; }

class FakePort {
  constructor(vid, pid, label) {
    this.info = { usbVendorId: vid, usbProductId: pid };
    this.label = label;
    this.readable = null;
    this.writable = null;
    this.opens = 0;
    this.closes = 0;
    this.written = "";
    this._ctrl = null;
    this._opening = false;
  }
  getInfo() { return this.info; }
  async open() {
    if (this.readable || this._opening) throw domError("InvalidStateError", "The port is already open.");
    this._opening = true;
    await tick(5); // Chrome's open() is async; lets two opens overlap
    this._opening = false;
    this.opens++;
    this.readable = new ReadableStream({ start: (c) => { this._ctrl = c; } });
    this.writable = new WritableStream({ write: (chunk) => { this.written += new TextDecoder().decode(chunk); } });
  }
  async close() {
    if (!this.readable) throw domError("InvalidStateError", "The port is already closed.");
    if (this.readable.locked || this.writable.locked) {
      throw domError("TypeError", "Cannot cancel a locked stream");
    }
    this.closes++;
    try { this._ctrl.close(); } catch { /* already closed */ }
    this.readable = null;
    this.writable = null;
  }
  get isOpen() { return !!this.readable; }
  /** The device sends one line. */
  send(obj) { this._ctrl.enqueue(new TextEncoder().encode(JSON.stringify(obj) + "\n")); }
  /** The device is unplugged: the read loop sees the error. */
  yank() { try { this._ctrl.error(domError("NetworkError", "The device has been lost.")); } catch { /* closed */ } }
}

const serialListeners = { connect: [], disconnect: [] };
const serial = {
  granted: [],
  pick: null, // the port the chooser returns next
  async getPorts() { return [...this.granted]; },
  async requestPort() {
    const p = this.pick;
    if (!p) throw domError("NotFoundError", "No port selected by the user.");
    if (!this.granted.includes(p)) this.granted.push(p);
    return p;
  },
  addEventListener(type, cb) { serialListeners[type]?.push(cb); },
  routes: { connect: [], disconnect: [] },
  fire(type, port) { for (const cb of this.routes[type]) cb({ target: port }); },
};
const storage = new Map();
Object.defineProperty(globalThis, "navigator", { value: { serial }, configurable: true, writable: true });
globalThis.sessionStorage = {
  getItem: (k) => (storage.has(k) ? storage.get(k) : null),
  setItem: (k, v) => storage.set(k, String(v)),
  removeItem: (k) => storage.delete(k),
};

const { SerialAdapter } = await import("../js/device/serialAdapter.js");
const { HubConnection } = await import("../js/hubConnection.js");

// ---- the hub connection, with what app.js adds to it ----------------------------
const logs = [];
const toasts = [];
for (const kind of ["warn", "error"]) console[kind] = (...a) => logs.push([kind, a.join(" ")]);
let errText = () => "";
globalThis.document = { hidden: false, addEventListener() {} };

// start() wires the navigator.serial listeners once per connection; each test
// app is a fresh page, so only the listeners the current one added receive
// events.
function freshApp(limits = {}) {
  const app = new HubConnection({ limits: { reboot: 40, reopenRetry: 20, ...limits } });
  const before = { connect: serialListeners.connect.length, disconnect: serialListeners.disconnect.length };
  app.on("notice", (msg, err) => toasts.push([msg, !!err]));
  app.start();
  serial.routes = {
    connect: serialListeners.connect.slice(before.connect),
    disconnect: serialListeners.disconnect.slice(before.disconnect),
  };
  let problem = "";
  app.onConnect = async (kind) => { problem = await app.connect(kind) || ""; };
  errText = () => problem;
  return app;
}
const HUB_IDS = [0x303a, 0x1001];
const WAND_IDS = [0x303a, 0x4001];
function reset() {
  serial.granted = [];
  serial.pick = null;
  storage.clear();
  logs.length = 0;
  toasts.length = 0;
}
/** A Connect click that picks `port`, ending live once the device speaks. */
async function connectLive(app, port) {
  serial.pick = port;
  await app.onConnect("box");
  assert.equal(app.link.state, "waiting");
  port.send({ type: "identity", device: "broadcast_dial" });
  await tick(5);
  assert.equal(app.link.state, "live");
}

// ---- the fake behaves as Chrome does (baseline signature) --------------------
await t("fake port: second open() throws InvalidStateError; close() refuses while locked", async () => {
  const p = new FakePort(...HUB_IDS);
  await p.open();
  await assert.rejects(p.open(), { name: "InvalidStateError" });
  const r = p.readable.getReader();
  await assert.rejects(p.close(), { name: "TypeError" });
  r.releaseLock();
  await p.close();
  assert.equal(p.isOpen, false);
});

/** One function out of a module that does not export it. */
function methodSource(src, header) {
  const start = src.indexOf(header);
  assert.ok(start >= 0, `${header} not found in source`);
  let depth = 0;
  for (let i = src.indexOf("{", start); i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}" && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error(`unbalanced ${header}`);
}

// ---- F3: Connect reuses or truly closes ---------------------------------------
await t("F3 adapter: connect() into the port it already holds keeps it (one open, no error)", async () => {
  reset();
  const a = new SerialAdapter();
  const p = new FakePort(...HUB_IDS);
  serial.pick = p;
  await a.connect();
  await a.connect();
  assert.equal(p.opens, 1);
  assert.equal(a.port, p);
  assert.ok(a.readLoopActive);
  let got = "";
  a.onData = (c) => { got += c; };
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.match(got, /heartbeat/);
  await a.disconnect();
});

await t("F3 adapter: connect() to a different port closes the one it held first", async () => {
  reset();
  const a = new SerialAdapter();
  const p1 = new FakePort(...HUB_IDS);
  const p2 = new FakePort(...WAND_IDS);
  serial.pick = p1;
  await a.connect();
  serial.pick = p2;
  await a.connect();
  assert.equal(p1.isOpen, false);
  assert.equal(p1.closes, 1);
  assert.equal(a.port, p2);
  await a.disconnect();
});

await t("F3 adapter: reopenLastPort() into the port it already holds keeps it", async () => {
  reset();
  const a = new SerialAdapter();
  const p = new FakePort(...HUB_IDS);
  serial.pick = p;
  await a.connect();
  assert.equal(await a.reopenLastPort(), true);
  assert.equal(p.opens, 1);
  assert.ok(a.readLoopActive);
  await a.disconnect();
});

await t("F3 adapter: same port whose read loop died is truly closed and reopened", async () => {
  reset();
  const a = new SerialAdapter();
  const p = new FakePort(...HUB_IDS);
  serial.pick = p;
  await a.connect();
  a.readLoopActive = false; // loop no longer reading, port still held
  await a.connect();
  assert.equal(p.opens, 2);
  assert.equal(p.closes, 1);
  assert.ok(a.readLoopActive);
  await a.disconnect();
});

await t("F3 openPort(): InvalidStateError on the adapter's own locked port closes it through disconnect()", async () => {
  const src = readFileSync(resolve(ROOT, "js/device/serialAdapter.js"), "utf8");
  const quiet = () => {};
  const abortWriter = new Function("sleep", "ABORT_WAIT_MS", "return " + methodSource(src, "async function abortWriter("))(tick, 500);
  const closeQuietly = new Function("abortWriter", "return " + methodSource(src, "async function closeQuietly("))(abortWriter);
  const openPort = new Function("logWarn", "closeQuietly",
    "return " + methodSource(src, "async function openPort("))(quiet, closeQuietly);
  // Ours: the adapter's read loop holds the reader lock.
  const p = new FakePort(...HUB_IDS);
  await p.open();
  const reader = p.readable.getReader();
  const adapter = { port: p, disconnect: async () => { await reader.cancel(); reader.releaseLock(); await p.close(); adapter.port = null; } };
  await openPort(p, 115200, adapter);
  assert.ok(p.isOpen);
  assert.equal(p.opens, 2);
  // Not ours, locked elsewhere: same failure as before the fix (M2's signature).
  const q = new FakePort(...HUB_IDS);
  await q.open();
  q.readable.getReader();
  await assert.rejects(openPort(q, 115200, { port: null }), { name: "InvalidStateError" });
});

// ---- O2: reload restore racing a Connect --------------------------------------
await t("O2: restoreLinkAfterReload() racing a Connect click ends live with no error", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  serial.granted = [p];
  serial.pick = p;
  sessionStorage.setItem("cb.lastSerialPort", JSON.stringify(p.info));
  const app = freshApp();
  const restore = app.restoreLinkAfterReload();
  const click = app.onConnect("box");
  await Promise.all([restore, click]);
  assert.equal(errText(), "");
  assert.equal(p.opens, 1);
  assert.equal(app.link.state, "waiting");
  p.send({ type: "identity", device: "broadcast_dial" });
  await tick(5);
  assert.equal(app.link.state, "live");
  assert.equal(logs.filter(([k]) => k === "error").length, 0, JSON.stringify(logs.filter(([k]) => k === "error")));
  await app.device.disconnect();
});

await t("O2 reversed: Connect first, then the restore reopen, ends live with no error", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  serial.granted = [p];
  serial.pick = p;
  sessionStorage.setItem("cb.lastSerialPort", JSON.stringify(p.info));
  const app = freshApp();
  const click = app.onConnect("box");
  app.link.state = "idle"; // restore ran its idle check before the click registered
  const restore = app.restoreLinkAfterReload();
  await Promise.all([restore, click]);
  assert.equal(errText(), "");
  assert.equal(p.opens, 1);
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  await app.device.disconnect();
});

await t("O2: reload restore's open() succeeds, then a second Connect picks the same port: live, no error", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  serial.granted = [p];
  sessionStorage.setItem("cb.lastSerialPort", JSON.stringify(p.info));
  const app = freshApp();
  await app.restoreLinkAfterReload();
  assert.ok(p.isOpen);
  assert.equal(app.link.state, "waiting");
  serial.pick = p;
  await app.onConnect("box");
  assert.equal(errText(), "");
  assert.equal(p.opens, 1);
  assert.equal(app.link.state, "waiting");
  p.send({ type: "identity", device: "broadcast_dial" });
  await tick(5);
  assert.equal(app.link.state, "live");
  assert.equal(logs.filter(([k]) => k === "error").length, 0, JSON.stringify(logs.filter(([k]) => k === "error")));
  await app.device.disconnect();
});

// ---- M2 + F3 at app level ----------------------------------------------------
await t("F3 app: Connect into the port the page still holds (UI idle) works, no error", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  app.link.state = "idle"; // an unknown orphan path: idle without closing
  await app.onConnect("box");
  assert.equal(errText(), "");
  assert.equal(app.link.state, "waiting");
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  await app.device.disconnect();
});

// ---- F1: no hidden open port --------------------------------------------------
await t("F1: entering lost or idle with the port open closes it", async () => {
  for (const state of ["lost", "idle"]) {
    reset();
    const p = new FakePort(...HUB_IDS);
    const app = freshApp();
    await connectLive(app, p);
    app.setLinkState(state);
    await app._closingPort;
    assert.equal(p.isOpen, false, state);
    assert.equal(app.device.isConnected(), false, state);
    serial.pick = p;
    await app.onConnect("box"); // and a later Connect just works
    assert.equal(errText(), "");
    assert.equal(app.link.state, "waiting");
    await app.device.disconnect();
  }
});

await t("F1: entering idle with no open port does not call disconnect()", async () => {
  reset();
  const app = freshApp();
  let calls = 0;
  app.device.disconnect = async () => { calls++; };
  app.setLinkState("idle");
  assert.equal(calls, 0);
  assert.equal(app._closingPort, null);
});

// ---- F2: reboot timer ----------------------------------------------------------
await t("F2: reboot timer with the port still open → no-answer, then a heartbeat → live", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  app._rebooting();
  await tick(70);
  assert.equal(app.link.state, "no-answer");
  assert.ok(p.isOpen);
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  await app.device.disconnect();
});

await t("F2: reboot timer with the port gone → lost", async () => {
  reset();
  const app = freshApp();
  app._rebooting();
  await tick(70);
  assert.equal(app.link.state, "lost");
});

// ---- F4: adopt -----------------------------------------------------------------
await t("F4: a heartbeat in idle with the port open and read → live, with an 'adopted' warning", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  app.link.state = "idle"; // held open behind the UI's back
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  assert.ok(logs.some(([k, m]) => k === "warn" && /adopted an open port/.test(m)));
  await app.device.disconnect();
});

await t("F4: identity in lost with the port open → live", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  app.link.state = "lost";
  p.send({ type: "identity", device: "broadcast_dial" });
  await tick(5);
  assert.equal(app.link.state, "live");
  await app.device.disconnect();
});

await t("F4 guard: no adoption while the port is being closed, or after the teacher chose idle", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  app.setLinkState("lost"); // starts closing the port
  app.device._emit("heartbeat", { type: "heartbeat" }); // the last chunk, mid-close
  assert.equal(app.link.state, "lost");
  await app._closingPort;

  reset();
  const app2 = freshApp();
  await connectLive(app2, p);
  app2.link.state = "idle";
  app2._chosenIdle = true;
  app2.device._emit("heartbeat", { type: "heartbeat" });
  assert.equal(app2.link.state, "idle");
  await app2.device.disconnect();
});

await t("F4 guard: a user Disconnect ends idle even if a heartbeat follows", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  await app.leave();
  assert.equal(app.link.state, "idle");
  assert.equal(p.isOpen, false);
  app.device._emit("heartbeat", { type: "heartbeat" });
  assert.equal(app.link.state, "idle");
});

// ---- F5: our port only -----------------------------------------------------------
await t("F5: another device's unplug leaves the hub live; our port's unplug drops it", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const wand = new FakePort(...WAND_IDS);
  const app = freshApp();
  await connectLive(app, p);
  serial.fire("disconnect", wand);
  assert.equal(app.link.state, "live");
  assert.ok(p.isOpen);
  serial.fire("disconnect", p);
  assert.equal(app.link.state, "lost");
  await app._closingPort;
  assert.equal(p.isOpen, false);
});

// ---- F6: plugging in -------------------------------------------------------------
await t("F6: replugging our port after the cap was used up reconnects", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const wand = new FakePort(...WAND_IDS);
  const app = freshApp();
  await connectLive(app, p);
  serial.granted = [wand]; // the hub is unplugged: not in getPorts()
  p.yank();
  await tick(10);
  assert.equal(app.link.state, "lost");
  serial.fire("disconnect", p);
  // A wand plugged in and out twice uses up the attempt cap.
  serial.fire("connect", wand); await tick(10);
  serial.fire("connect", wand); await tick(10);
  assert.equal(app._reconnectAttempts, 2);
  serial.granted = [wand, p]; // the hub comes back on the same port
  serial.fire("connect", p);
  await tick(20);
  assert.equal(app.link.state, "waiting");
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  await app.device.disconnect();
});

await t("F6: another device's 'connect' does not reset the cap", async () => {
  reset();
  const app = freshApp();
  app.device.adapter._lastPortInfo = { usbVendorId: HUB_IDS[0], usbProductId: HUB_IDS[1] };
  app.link.state = "lost";
  app._lastPortGone = true;
  app._reconnectAttempts = 2;
  serial.fire("connect", new FakePort(...WAND_IDS));
  await tick(5);
  assert.equal(app._reconnectAttempts, 2);
  assert.equal(app._lastPortGone, true);
});

await t("F6: idle after an error reconnects when the hub is plugged in", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  serial.granted = [];
  p.yank();
  await tick(10);
  serial.fire("disconnect", p);
  serial.pick = null; // the Connect click finds nothing
  await app.onConnect("box");
  assert.equal(app.link.state, "idle");
  assert.equal(app._chosenIdle, false);
  serial.granted = [p];
  serial.fire("connect", p);
  await tick(20);
  assert.equal(app.link.state, "waiting");
  await app.device.disconnect();
});

await t("F6: after the teacher's Disconnect, plugging in does nothing; the first Connect works", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  await app.leave();
  assert.equal(app.link.state, "idle");
  serial.fire("disconnect", p);
  serial.fire("connect", p);
  await tick(20);
  assert.equal(app.link.state, "idle");
  assert.equal(p.isOpen, false);
  serial.pick = p;
  await app.onConnect("box");
  assert.equal(errText(), "");
  assert.equal(app.link.state, "waiting");
  await app.device.disconnect();
});

await t("F6: Cancel during rebooting is a chosen idle too", async () => {
  reset();
  const app = freshApp();
  app.device.adapter._lastPortInfo = { usbVendorId: HUB_IDS[0], usbProductId: HUB_IDS[1] };
  app.setLinkState("rebooting");
  await app.leave();
  assert.equal(app.link.state, "idle");
  assert.equal(app._chosenIdle, true);
  let reopens = 0;
  app.device.reconnect = async () => { reopens++; return true; };
  await app.tryAutoReconnect();
  assert.equal(reopens, 0);
});

// ---- F7: kind swap ----------------------------------------------------------------
await t("F7: switching device kind closes the old link's port before opening the new one", async () => {
  reset();
  const wandPort = new FakePort(...WAND_IDS);
  const hubPort = new FakePort(...HUB_IDS);
  const app = freshApp();
  serial.pick = wandPort;
  await app.onConnect("wand");
  assert.equal(app.device.kind, "wand");
  assert.ok(wandPort.isOpen);
  serial.pick = hubPort;
  await app.onConnect("box");
  assert.equal(app.device.kind, "box");
  assert.equal(wandPort.isOpen, false);
  assert.ok(hubPort.isOpen);
  assert.equal(errText(), "");
  await app.device.disconnect();
});

// ---- Sends and restarts (Bug Review H2 to H6) -------------------------------------
/** A Box: takes a game over the raw REPL and drops its USB when it restarts. */
class BoxPort extends FakePort {
  constructor() { super(...HUB_IDS); this.raw = false; this.script = ""; this.failWrites = false; this.restarts = 0; this.deaf = false; }
  async open() {
    await super.open();
    this.raw = false;
    this.writable = new WritableStream({ write: (chunk) => this.deaf ? new Promise(() => {}) : this.take(new TextDecoder().decode(chunk)) });
  }
  say(text) { this._ctrl.enqueue(new TextEncoder().encode(text)); }
  take(text) {
    for (const c of text) {
      if (c === "\x01") { this.raw = true; this.script = ""; this.say("raw REPL; CTRL-B to exit\r\n>"); }
      else if (c === "\x02") { this.raw = false; this.say("\r\n>>> "); }
      else if (c === "\x04" && this.raw) {
        const bad = this.failWrites && /open\(/.test(this.script);
        this.script = "";
        this.say(bad ? "OK\x04Traceback\r\nOSError: 28\r\n\x04>" : "OKOK\r\n\x04\x04>");
      } else if (c === "\x04") { this.restarts++; serial.granted = []; serial.fire("disconnect", this); this.yank(); }
      else this.script += c;
    }
  }
  back() { serial.granted = [this]; serial.fire("connect", this); }
}
const wentWrong = () => toasts.filter(([, err]) => err).map(([m]) => m);
const BOX = { type: "identity", device: "broadcast_box" };
async function connectBox(app, p) {
  serial.pick = p;
  await app.onConnect("box");
  p.send(BOX);
  await tick(5);
  assert.equal(app.link.state, "live", errText());
}
async function sendGame(app) {
  app.beginSend();
  let result;
  try { result = await app.device.sendGame("x = 1", { destPath: "/flash/games/x.py" }); } catch (e) { result = { ok: false, error: e.message }; }
  app.endSend(result);
  return result;
}

await t("H5: a Box send that worked restarts the hub with no 'disconnected' warning, and comes back", async () => {
  reset();
  const p = new BoxPort();
  const app = freshApp({ reboot: 5000 });
  await connectBox(app, p);
  const result = await sendGame(app);
  assert.equal(result.ok, true, result.error);
  assert.equal(p.restarts, 1);
  assert.equal(app.link.state, "rebooting");
  p.back();
  await tick(20);
  assert.equal(app.link.state, "waiting");
  p.send(BOX);
  await tick(5);
  assert.equal(app.link.state, "live");
  assert.deepEqual(wentWrong(), []);
  // The next drop is a real one.
  serial.granted = []; serial.fire("disconnect", p); p.yank();
  await tick(10);
  assert.equal(app.link.state, "lost");
  assert.deepEqual(wentWrong(), ["Teacher hub disconnected — check the cable."]);
});

await t("H5: a hub that never comes back from its restart is reported once", async () => {
  reset();
  const p = new BoxPort();
  const app = freshApp();
  await connectBox(app, p);
  await sendGame(app);
  await tick(70);
  assert.equal(app.link.state, "lost");
  assert.deepEqual(wentWrong(), ["The teacher hub did not come back — check the cable."]);
});

await t("H2: a Box send that failed restarts the hub and says so in plain words", async () => {
  reset();
  const p = new BoxPort();
  p.failWrites = true;
  const app = freshApp({ reboot: 5000 });
  await connectBox(app, p);
  const result = await sendGame(app);
  assert.equal(result.ok, false);
  assert.match(result.error, /could not save the game, so it is restarting/);
  assert.doesNotMatch(result.error, /OSError/);
  assert.equal(p.restarts, 1);
  assert.equal(app.link.state, "rebooting");
  assert.deepEqual(wentWrong(), []);
  p.back();
  await tick(20);
  p.send(BOX);
  await tick(5);
  assert.equal(app.link.state, "live");
});

await t("a cable pulled during a send is reported, not taken for a restart", async () => {
  reset();
  const p = new BoxPort();
  const app = freshApp();
  await connectBox(app, p);
  const sending = sendGame(app);
  await tick(50);
  serial.granted = []; serial.fire("disconnect", p); p.yank();
  const result = await sending;
  assert.equal(result.ok, false);
  assert.match(result.error, /lost during the send/);
  assert.equal(app.link.state, "lost");
  assert.deepEqual(wentWrong(), ["Teacher hub disconnected — check the cable."]);
});

await t("H6: a hub that stops reading its USB ends the send after the limit", async () => {
  reset();
  const p = new BoxPort();
  const app = freshApp();
  await connectBox(app, p);
  app.device.adapter.writeLimitMs = 60;
  p.deaf = true;
  const result = await sendGame(app);
  assert.equal(result.ok, false);
  assert.equal(app.uploading, false);
  await tick(600); // closing gives up on the stuck write after 500 ms
  assert.equal(app.link.state, "lost");
});

await t("H3: a device that has not said what it is, is asked; silent means no send", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  serial.pick = p;
  await app.onConnect("box");
  p.send({ type: "heartbeat" });
  await tick(5);
  assert.equal(app.link.state, "live");
  assert.ok(app._identifyNudgeTimer, "still asking what it is");
  assert.equal(await app.knowsDevice(), false);
  p.send(BOX);
  await tick(5);
  assert.equal(await app.knowsDevice(), true);
  assert.equal(app._identifyNudgeTimer, null);
  await app.device.disconnect();
});

await t("H4: a port that refuses its first open after a replug is tried once more", async () => {
  reset();
  const p = new FakePort(...HUB_IDS);
  const app = freshApp();
  await connectLive(app, p);
  serial.granted = []; p.yank(); serial.fire("disconnect", p);
  await tick(10);
  const open = p.open.bind(p);
  let tries = 0;
  p.open = async () => { if (++tries === 1) throw domError("NetworkError", "Failed to open serial port."); return open(); };
  serial.granted = [p]; serial.fire("connect", p);
  await tick(60);
  assert.equal(tries, 2);
  assert.equal(app.link.state, "waiting");
  await app.device.disconnect();
});

await t("a screen's subscription moves to the new link when the device kind changes", async () => {
  reset();
  const app = freshApp();
  const got = [];
  const off = app.on("status_report", (o) => got.push(o.mac));
  app.device._emit("status_report", { mac: "a" });
  serial.pick = new FakePort(...WAND_IDS);
  await app.onConnect("wand");
  serial.pick = new FakePort(...HUB_IDS);
  await app.onConnect("box");
  app.device._emit("status_report", { mac: "b" });
  assert.deepEqual(got, ["a", "b"]);
  off();
  app.device._emit("status_report", { mac: "c" });
  assert.deepEqual(got, ["a", "b"]);
  await app.device.disconnect();
});

console.log(failed ? `\n${failed} test(s) failed` : "\nall passed");
process.exit(failed ? 1 : 0);
