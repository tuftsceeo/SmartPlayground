/**
 * bboxDeviceLink.js — Broadcast Box serial lifecycle (adapted from deviceLink.js).
 * Connect resolves on port open. Liveness comes from any typed message --
 * in practice `heartbeat`, which the Box sends unconditionally every 5s.
 * `identity` is a question about what the device is, never the gate for
 * considering the link up: it is volunteered only once per boot, so a host
 * that attaches later never sees it.
 */

import { SerialAdapter } from "./serialAdapter.js";
import { ReplController } from "./replController.js";
import { BboxLink } from "./bboxLink.js";
import { installBoxFirmware, pushPayload } from "./boxFirmwareInstaller.js";
import { supportsJsonUpload, uploadGameOverJson } from "./jsonGameUpload.js";
import { logInfo, logWarn, toText } from "./serialLog.js";

const FORWARDED_EVENTS = [
  "identity", "heartbeat", "fatal", "bye", "error", "repl",
  "card_present", "card_written", "info", "mode",
  "games", "stats", "ok", "booting",
  "pull", "status_report", "status_done", "dist_progress", "dist_done", "dist_restart",
  "write_failed", "released", "tag_write",
];

/** Must exceed GRACE_S (~1s) + NFC init; plan §3.1. Kept for callers that
 *  want a single long-deadline probe (restartFirmware's waitForRunning). */
export const VALIDATE_LIMIT_MS = 8000;

/** Per-nudge deadline. Short on purpose: the retry loop re-asks every
 *  IDENTIFY_NUDGE_MS, so a single unanswered probe should give up quickly
 *  rather than overlapping the next one. */
const NUDGE_TIMEOUT_MS = 2000;

/** Box, Dial, Emulated Tag Dial and CrowPanel share ChatBroadcast; anything else is wrong_device. */
const EXPECTED_DEVICES = new Set(["broadcast_box", "broadcast_dial", "crowpanel", "emulated_tag_dial"]);

/**
 * Short label for UI copy: "Box", "Dial" or "Wand". Generic "Device" before
 * identity arrives or for any future product this app doesn't know about
 * yet -- this used to default to "Box" whenever the device type was
 * unknown, which wrongly named a specific product on every pre-connection
 * label (the connect button, mode pill, restart button, etc.). Only a
 * confirmed identity earns its real name.
 *
 * "wand" is here, not just Box/Dial, because a wand's own `identity` payload
 * really does say `"device":"wand"` (MockWand/main.py's `_emit()`) -- these
 * two functions are shared UI copy, not exclusive to BboxDeviceLink, and
 * app.js/router.js call them on whatever `deviceInfo` the currently-linked
 * device reported.
 */
export function deviceShortName(infoOrDevice) {
  const d = typeof infoOrDevice === "string"
    ? infoOrDevice
    : infoOrDevice?.device;
  if (d === "wand") return "Wand";
  // The UI calls a Box or a Dial the "teacher hub"; the debug log keeps
  // the device field.
  if (d === "broadcast_dial" || d === "broadcast_box") return "teacher hub";
  if (d === "emulated_tag_dial") return "ET Dial";
  if (d === "crowpanel") return "Panel";
  return "Device";
}

/** Product name for UI copy: "Wand", else "Teacher hub" (every other
 *  device, and before the identity arrives). */
export function deviceProductName(infoOrDevice) {
  const d = typeof infoOrDevice === "string"
    ? infoOrDevice
    : infoOrDevice?.device;
  if (d === "wand") return "Wand";
  return "Teacher hub";
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

export class BboxDeviceLink {
  kind = "box"; // covers both Box and Dial -- see deviceShortName()/deviceProductName() above

  /** @param {{adapter?: object}} [o]  the transport; USB unless given (hubConnection.js says what one must offer) */
  constructor({ adapter } = {}) {
    this.adapter = adapter || new SerialAdapter();
    this.repl = new ReplController(this.adapter);
    this.json = null;
    this.running = false;
    this.atRepl = false;
    this.wrongDevice = false;
    this.deviceInfo = null;
    this._autoRecoverArmed = false;
    this._listeners = new Map();
    this.adapter.onClose = (reason) => {
      logWarn(`adapter onClose: ${reason}`);
      this.running = false;
      this._emit("close", { reason });
    };
  }

  isConnected() {
    return this.adapter.isConnected();
  }

  isRunning() {
    return this.running;
  }

  on(type, cb) {
    if (!this._listeners.has(type)) this._listeners.set(type, new Set());
    this._listeners.get(type).add(cb);
    return () => this._listeners.get(type)?.delete(cb);
  }

  _emit(type, payload) {
    this._listeners.get(type)?.forEach((cb) => cb(payload));
  }

  _markRunning(obj) {
    if (obj?.type === "identity") {
      if (obj.device && !EXPECTED_DEVICES.has(obj.device)) {
        this.wrongDevice = true;
        this.running = false;
        logWarn(`wrong device on identity: ${obj.device} (expected broadcast_box|broadcast_dial|crowpanel|emulated_tag_dial)`);
        this._emit("wrong_device", obj);
        return;
      }
      // Store reported device so the app/installer can name Box vs Dial.
      this.deviceInfo = obj;
      this.wrongDevice = false;
    }
    if (obj?.type) {
      this.running = true;
      this.atRepl = false;
    }
  }

  _attachJson() {
    this.json?.stop(); // a Connect that kept the already-open port re-attaches; drop the old link first
    const json = new BboxLink(this.adapter);
    json.start();
    this.json = json;
    for (const type of FORWARDED_EVENTS) {
      json.on(type, (obj) => {
        if (type !== "booting") this._markRunning(obj);
        this._emit(type, obj);
      });
    }
    // waitForRunning() listens for this on `this`, not on `json` -- without
    // forwarding it here, restartFirmware() always times out to "unknown"
    // even when identity/heartbeat arrive fine right after, because nothing
    // ever emits "*" on the BboxDeviceLink instance itself.
    json.on("*", (obj) => {
      this._markRunning(obj);
      this._emit("*", obj);
    });
    json.on("bye", () => {
      this.running = false;
    });
    json.on("repl", (info) => {
      this.running = false;
      this.atRepl = true;
      this._emit("repl", info);
      if (this._autoRecoverArmed) {
        this._autoRecoverArmed = false;
        logWarn(`REPL detected (${info?.reason}) — attempting one automatic firmware restart`);
        this.restartFirmware().catch((e) => logWarn(`auto-restart failed: ${e.message}`));
      } else {
        logWarn(`REPL detected (${info?.reason}) — not auto-restarting again`);
      }
    });
    return json;
  }

  _detachJson() {
    this.json?.stop();
    this.json = null;
    this.running = false;
    this.atRepl = false;
    this.wrongDevice = false;
    this.deviceInfo = null;
  }

  async connect() {
    logInfo("=== connect() begin ===");
    this._autoRecoverArmed = true;
    this.atRepl = false;
    this.wrongDevice = false;
    await this.adapter.connect();
    this.adapter.saveLastPortInfo(); // lets a page reload reopen it (HubConnection.restoreLinkAfterReload)
    this._attachJson();
    // Fire the first identify without awaiting it. The reply arrives as an
    // ordinary `identity` event either way, so awaiting bought nothing and cost
    // the caller the full timeout sitting in "connecting…" before the UI
    // could even show "waking up the device". Retries are the host's job now
    // (HubConnection._armIdentifyNudge), because one probe can cross a busy moment on
    // the device and nothing would ever ask again.
    this.nudgeIdentify().catch(() => {});
    logInfo("=== connect() returned (port open; awaiting device messages) ===");
  }

  /**
   * Reopen the same physical port after an unplanned drop (typically the
   * device's own reboot re-enumerating its native USB) without prompting
   * for a new port pick. Device-agnostic -- Box and Dial both go through
   * this the same way, since it only cares about the USB port, not what
   * firmware answers on it. Resolves false (never throws) if there is
   * nothing to reopen yet; the caller decides how long to keep trying.
   */
  async reconnect() {
    logInfo("=== reconnect() begin (reopening previously granted port) ===");
    this._autoRecoverArmed = true;
    this.atRepl = false;
    this.wrongDevice = false;
    const reopened = await this.adapter.reopenLastPort();
    if (!reopened) {
      logInfo("=== reconnect(): nothing to reopen ===");
      return false;
    }
    this._attachJson();
    this.nudgeIdentify().catch(() => {});
    logInfo("=== reconnect() returned (port open; awaiting device messages) ===");
    return true;
  }

  /**
   * Ask the device to identify itself. Never throws — a timeout here is
   * normal (the device may still be booting, or mid-serve with its main
   * loop blocked), and the caller decides when silence has gone on too
   * long.
   * @returns {Promise<boolean>} true if the device replied
   */
  async nudgeIdentify({ timeoutMs = NUDGE_TIMEOUT_MS } = {}) {
    if (!this.json) return false;
    try {
      await this.json.identify({ timeoutMs });
      return true;
    } catch (e) {
      logWarn(`identify nudge: ${e.message}`);
      return false;
    }
  }

  async probe() {
    logInfo("=== probe: begin (read-only) ===");
    await this.adapter.logSignals("probe start");
    await this.adapter.write("\r\n");
    await sleep(500);
    // '\r\n', not bare '\n' -- see bboxLink.js send() for why a lone '\n'
    // never submits at the raw REPL and used to hang this probe forever.
    await this.adapter.write('{"cmd":"identify","id":9001}\r\n');
    await sleep(1200);
    logInfo("=== probe: end ===");
  }

  async restartFirmware({ timeoutMs = 12000 } = {}) {
    this._autoRecoverArmed = false;
    if (!this.json) this._attachJson();
    this._emit("restarting");
    if (this.deviceInfo?.device === "crowpanel") {
      // A soft reset panics the CrowPanel and leaves touch dead; pulse EN through RTS instead.
      logInfo("=== restartFirmware: EN pulse (RTS) ===");
      await this.adapter.setSignals({ dataTerminalReady: false, requestToSend: true });
      await sleep(150);
      await this.adapter.setSignals({ dataTerminalReady: false, requestToSend: false });
    } else {
      logInfo("=== restartFirmware: Ctrl-C then Ctrl-D ===");
      await this.adapter.write("\x03");
      await sleep(200);
      await this.adapter.write("\x04");
    }
    const state = await this.waitForRunning(timeoutMs);
    logInfo(state === "running" ? "restartFirmware: firmware is up" : `restartFirmware: ${state}`);
    return state;
  }

  /** Resolve 'running' on any typed message, 'unknown' on timeout, never 'absent'. */
  waitForRunning(timeoutMs = 10000) {
    return new Promise((resolve) => {
      let done = false;
      const off = this.on("*", (obj) => {
        if (done || !obj?.type) return;
        done = true;
        off();
        resolve("running");
      });
      setTimeout(() => {
        if (done) return;
        done = true;
        off();
        resolve("unknown");
      }, timeoutMs);
    });
  }

  async sendRaw(text) {
    const s = text.endsWith("\n") ? text : text + "\r\n";
    await this.adapter.write(s);
  }

  async installFirmware(onProgress) {
    const device = this.deviceInfo?.device;
    this._detachJson();
    try {
      // Uses the identity already seen; with none, the installer refuses
      // rather than guessing Box (Box firmware once landed on a Dial).
      await installBoxFirmware(
        this.repl, this.adapter, onProgress, device);
      return true;
    } finally {
      this._attachJson();
    }
  }

  /**
   * @param {string} code
   * @param {{ destPath?: string, destLabel?: string }} [meta]
   */
  async sendGame(code, meta = {}, onProgress) {
    // The CrowPanel keeps running after an install: no reset (it would kill its touch bus).
    // Read before _detachJson(), which clears deviceInfo.
    const info = this.deviceInfo;
    // A Dial with `upload` in its identity takes the game over the JSON link
    // and keeps running (no reset, USB stays up). On any failure, fall back
    // to the raw-REPL path below, which works on every firmware.
    if (this.json && supportsJsonUpload(info)) {
      try {
        return await uploadGameOverJson((c, o) => this.json.send(c, o), code, meta, onProgress);
      } catch (e) {
        logWarn(`JSON upload failed (${e.message}); falling back to the raw REPL`);
      }
    }
    const resume = info?.device === "crowpanel";
    this._detachJson();
    let pushResult;
    try {
      pushResult = await pushPayload(this.repl, this.adapter, code, onProgress,
        { ...meta, resume, onRestart: () => this._emit("restarting") });
    } finally {
      this._attachJson();
      this.deviceInfo = info;
    }
    return pushResult;
  }

  async disconnect() {
    if (this.json && this.deviceInfo?.device === "crowpanel") {
      try { await this.json.send({ cmd: "unlink" }, { timeoutMs: 500 }); } catch (e) { /* best effort */ }
    }
    this._detachJson();
    await this.adapter.disconnect();
  }

  _requireJson() {
    if (!this.json) throw new Error("Not connected. Check the cable.");
    return this.json;
  }

  /** Rejects, never throws, when the hub is unplugged. */
  async sendCmd(cmd, opts) {
    return this._requireJson().send(cmd, opts);
  }

  copySerialLog() {
    return toText();
  }
}

export function createDeviceLink(opts) {
  return new BboxDeviceLink(opts);
}
