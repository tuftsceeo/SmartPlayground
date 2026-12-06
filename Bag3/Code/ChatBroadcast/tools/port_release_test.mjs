#!/usr/bin/env node
/**
 * F8 (issue 1, used only if reproduction R shows a port held through a
 * refresh), no browser: queued transmit data must never hold a close open,
 * and pagehide releases the port.
 *
 * Run:  node Bag3/Code/ChatBroadcast/tools/port_release_test.mjs
 *
 * The real SerialAdapter runs against a fake port modelled on a busy device
 * that isn't draining: a write never completes, and close() never settles
 * while that write is queued unless writer.abort() discarded it first. As in
 * Chrome, close() also refuses while a stream is locked. Real Web Serial,
 * Chrome's close-on-unload and hardware are not exercised.
 */
import assert from "node:assert/strict";

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.stack || e.message}`); }
}
const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));
const HANG = Symbol("hang");
const within = (p, ms) => Promise.race([p, tick(ms).then(() => HANG)]);
function domError(name, message) { const e = new Error(message); e.name = name; return e; }

class StallPort {
  constructor() {
    this.readable = null;
    this.writable = null;
    this.queued = false; // transmit data the device hasn't taken
    this.calls = [];
  }
  getInfo() { return { usbVendorId: 0x303a, usbProductId: 0x1001 }; }
  async open() {
    if (this.readable) throw domError("InvalidStateError", "The port is already open.");
    const port = this;
    this.readable = new ReadableStream({
      start: (c) => { this._ctrl = c; },
      cancel: () => { port.calls.push("cancel"); },
    });
    this.writable = new WritableStream({
      write(_chunk, controller) {
        port.queued = true;
        return new Promise((_res, rej) => {
          // Chrome discards the transmit buffer on abort.
          controller.signal.addEventListener("abort", () => { port.queued = false; rej(controller.signal.reason); });
        });
      },
      abort() { port.calls.push("abort"); port.queued = false; },
    });
  }
  close() {
    this.calls.push("close");
    if (!this.readable) return Promise.reject(domError("InvalidStateError", "The port is already closed."));
    if (this.readable.locked || this.writable.locked) return Promise.reject(domError("TypeError", "Cannot cancel a locked stream"));
    if (this.queued) return new Promise(() => {}); // held open by data the device isn't draining
    this.readable = null;
    this.writable = null;
    return Promise.resolve();
  }
  get isOpen() { return !!this.readable; }
  yank() { try { this._ctrl.error(domError("NetworkError", "The device has been lost.")); } catch { /* closed */ } }
}

// Fake page: pagehide listeners and navigator.serial, set before the adapter loads.
const pageListeners = { pagehide: [] };
globalThis.addEventListener = (type, cb) => { pageListeners[type]?.push(cb); };
const dispatchPagehide = () => { for (const cb of pageListeners.pagehide) cb({ type: "pagehide", persisted: false }); };
let pick = null;
Object.defineProperty(globalThis, "navigator", {
  value: { serial: { getPorts: async () => [], requestPort: async () => pick, addEventListener() {} } },
  configurable: true, writable: true,
});

const { SerialAdapter } = await import("../js/device/serialAdapter.js");

/** An adapter holding `port` open, with a write the device never drains. */
async function stalledAdapter() {
  const port = new StallPort();
  pick = port;
  const a = new SerialAdapter();
  await a.connect();
  a.write("x".repeat(4096)).catch(() => {}); // the stalled send
  await tick(5);
  assert.ok(port.queued);
  return { a, port };
}

await t("fake port: close() never settles while a write is queued (the stall F8 targets)", async () => {
  const port = new StallPort();
  await port.open();
  const w = port.writable.getWriter();
  w.write(new Uint8Array(8)).catch(() => {});
  await tick(5);
  w.releaseLock();
  assert.equal(await within(port.close(), 200), HANG);
});

await t("F8: disconnect() with a stalled write aborts the writer and settles, port closed", async () => {
  const { a, port } = await stalledAdapter();
  const r = await within(a.disconnect(), 1500);
  assert.notEqual(r, HANG, "disconnect() hung");
  assert.ok(port.calls.includes("abort"));
  assert.equal(port.isOpen, false);
  assert.equal(a.port, null);
});

await t("F8: the close after a drop (closeQuietly) aborts the writer and settles", async () => {
  const { a, port } = await stalledAdapter();
  port.yank(); // read loop error → _fireClose → closeQuietly
  await tick(5);
  assert.notEqual(await within(a._staleClose, 1500), HANG, "closeQuietly hung");
  assert.ok(port.calls.includes("abort"));
  assert.equal(port.isOpen, false);
});

await t("F8: pagehide calls abort, cancel and close without awaiting, and frees the port", async () => {
  const { port } = await stalledAdapter();
  port.calls.length = 0;
  dispatchPagehide();
  await tick(20);
  for (const c of ["abort", "cancel", "close"]) assert.ok(port.calls.includes(c), `${c} not called: ${port.calls}`);
  assert.equal(port.isOpen, false);
});

await t("F8: pagehide leaves adapters without a port alone", async () => {
  const idle = new SerialAdapter();
  dispatchPagehide();
  await tick(5);
  assert.equal(idle.port, null);
  assert.equal(pageListeners.pagehide.length, 1, "pagehide wired more than once");
});

console.log(failed ? `\n${failed} test(s) failed` : "\nall passed");
process.exit(failed ? 1 : 0);
