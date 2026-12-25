#!/usr/bin/env node
/**
 * Requirement check, no browser: a hidden tab never reopens the port
 * (tryAutoReconnect() returns before counting an attempt), and a busy-port
 * open() failure gets the right message depending on whether another tab
 * answers on the BroadcastChannel. Real Web Serial and real tabs are not
 * exercised.
 *
 * Run:  node Bag3/Code/TeacherApp/tools/port_busy_test.mjs
 */
import assert from "node:assert/strict";
import {
  isPortBusyError, samePort, askOtherTabs, answerPortQuestions, portBusyMessage, PORT_CHANNEL,
} from "../js/device/portBusy.js";
import { HubConnection } from "../js/hubConnection.js";
import { deviceProductName } from "../js/device/bboxDeviceLink.js";

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message}`); }
}

// ---- tryAutoReconnect(), on the real HubConnection ---------------------------------
const doc = { hidden: false, listeners: [], addEventListener(type, cb) { if (type === "visibilitychange") this.listeners.push(cb); } };
globalThis.document = doc;
Object.defineProperty(globalThis, "navigator", { value: { serial: { addEventListener() {} } }, configurable: true });

function stubApp(state) {
  const app = new HubConnection();
  Object.assign(app, { reopenCalls: 0, states: [] });
  app.link.state = state;
  app.device.reconnect = async () => { app.reopenCalls++; return true; };
  app.on("state", (s) => app.states.push(s));
  return app;
}

await t("hidden tab: tryAutoReconnect() does not reopen or count an attempt", async () => {
  doc.hidden = true;
  const app = stubApp("lost");
  await app.tryAutoReconnect();
  assert.equal(app.reopenCalls, 0);
  assert.equal(app._reconnectAttempts, 0);
  assert.deepEqual(app.states, []);
});

await t("visible tab: tryAutoReconnect() reopens as before", async () => {
  doc.hidden = false;
  const app = stubApp("lost");
  await app.tryAutoReconnect();
  assert.equal(app.reopenCalls, 1);
  assert.deepEqual(app.states, ["waiting"]);
});

await t("a tab that is shown again reconnects, once", async () => {
  const app = stubApp("lost");
  app.start();
  app.start();
  assert.equal(doc.listeners.length, 1);
  doc.listeners[0]();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(app.reopenCalls, 1);
});

// ---- busy-port message ------------------------------------------------------
/** In-process BroadcastChannel: delivers to every other open channel of the same name. */
class FakeChannel {
  static open = new Set();
  constructor(name) { this.name = name; this.onmessage = null; FakeChannel.open.add(this); }
  postMessage(data) {
    for (const c of FakeChannel.open) {
      if (c !== this && c.name === this.name) setTimeout(() => c.onmessage?.({ data }), 5);
    }
  }
  close() { FakeChannel.open.delete(this); }
}
const HUB = { usbVendorId: 0x303a, usbProductId: 0x1001 };
const OTHER = { usbVendorId: 0x2e8a, usbProductId: 0x0005 };

await t("busy error is recognised; other open failures are not", () => {
  assert.ok(isPortBusyError({ name: "NetworkError", message: "Failed to open serial port." }));
  assert.ok(isPortBusyError({ name: "Error", message: "Failed to open serial port." }));
  assert.ok(!isPortBusyError({ name: "NotFoundError", message: "No port selected by the user." }));
  assert.ok(!isPortBusyError(null));
});

await t("no other tab answers -> 'another program' message", async () => {
  const held = await askOtherTabs(HUB, { Channel: FakeChannel, timeoutMs: 50 });
  assert.equal(held, false);
  assert.equal(portBusyMessage(held), "The teacher hub's port is busy — another program may be using it.");
});

await t("a tab holding the same port answers -> 'another tab' message", async () => {
  const responder = answerPortQuestions(() => HUB, FakeChannel);
  try {
    const held = await askOtherTabs(HUB, { Channel: FakeChannel, timeoutMs: 300 });
    assert.equal(held, true);
    assert.equal(portBusyMessage(held), "The teacher hub is being used by another tab.");
  } finally { responder.close(); }
});

await t("a tab with its link closed, or holding a different port, does not answer", async () => {
  const closed = answerPortQuestions(() => null, FakeChannel);
  const other = answerPortQuestions(() => OTHER, FakeChannel);
  try {
    assert.equal(await askOtherTabs(HUB, { Channel: FakeChannel, timeoutMs: 50 }), false);
  } finally { closed.close(); other.close(); }
});

await t("channel name, missing BroadcastChannel, Wand wording", async () => {
  assert.equal(PORT_CHANNEL, "playground-coder-port");
  assert.equal(await askOtherTabs(HUB, { Channel: undefined }), false);
  assert.ok(samePort(HUB, null));
  assert.equal(portBusyMessage(true, "Wand"), "The Wand is being used by another tab.");
});

await t("deviceProductName(): Wand, else Teacher hub", () => {
  assert.equal(deviceProductName("wand"), "Wand");
  for (const d of ["broadcast_box", "broadcast_dial", "emulated_tag_dial", "crowpanel", undefined]) {
    assert.equal(deviceProductName(d), "Teacher hub");
  }
});

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
