#!/usr/bin/env node
/**
 * Requirement check, no browser: a hidden tab never reopens the port
 * (tryAutoReconnect() returns before counting an attempt), and a busy-port
 * open() failure gets the right message depending on whether another tab
 * answers on the BroadcastChannel. Real Web Serial and real tabs are not
 * exercised.
 *
 * Run:  node Bag3/Code/ChatBroadcast/tools/port_busy_test.mjs
 *
 * app.js builds the whole app on import, so tryAutoReconnect() is lifted out
 * of its source text and run against a stub `this`.
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import {
  isPortBusyError, samePort, askOtherTabs, answerPortQuestions, portBusyMessage, PORT_CHANNEL,
} from "../js/device/portBusy.js";
import { deviceProductName } from "../js/device/bboxDeviceLink.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message}`); }
}

// ---- tryAutoReconnect(), lifted from app.js ---------------------------------
function methodSource(src, header) {
  const start = src.indexOf(header);
  assert.ok(start >= 0, `${header} not found in app.js`);
  let depth = 0;
  for (let i = src.indexOf("{", start); i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}" && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error(`unbalanced ${header}`);
}
const appSrc = readFileSync(resolve(ROOT, "js/app.js"), "utf8");
const doc = { hidden: false };
const makeTry = new Function("document", "dbg", "dbgWarn", "toast", "MAX_AUTO_RECONNECT_ATTEMPTS",
  `return ({ ${methodSource(appSrc, "async tryAutoReconnect() {")} }).tryAutoReconnect;`);
const tryAutoReconnect = makeTry(doc, () => {}, () => {}, () => {}, 2);

function stubApp(state) {
  const app = {
    link: { state }, _reconnecting: false, _reconnectAttempts: 0, reopenCalls: 0, states: [],
    device: { reconnect: async () => { app.reopenCalls++; return true; } },
    _clearRebootTimer() {}, setLinkState(s) { app.states.push(s); app.link.state = s; }, deviceShort: () => "teacher hub",
  };
  return app;
}

await t("hidden tab: tryAutoReconnect() does not reopen or count an attempt", async () => {
  doc.hidden = true;
  const app = stubApp("lost");
  await tryAutoReconnect.call(app);
  assert.equal(app.reopenCalls, 0);
  assert.equal(app._reconnectAttempts, 0);
  assert.deepEqual(app.states, []);
});

await t("visible tab: tryAutoReconnect() reopens as before", async () => {
  doc.hidden = false;
  const app = stubApp("lost");
  await tryAutoReconnect.call(app);
  assert.equal(app.reopenCalls, 1);
  assert.deepEqual(app.states, ["waiting"]);
});

await t("app.js wires one reconnecting visibilitychange listener, inside the _globalSerialWired guard", () => {
  const guard = methodSource(appSrc, "if (navigator.serial && !this._globalSerialWired) {");
  assert.match(guard, /addEventListener\('visibilitychange'/);
  const reconnecting = appSrc.match(/addEventListener\('visibilitychange'[^}]*tryAutoReconnect/g) || [];
  assert.equal(reconnecting.length, 1);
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
