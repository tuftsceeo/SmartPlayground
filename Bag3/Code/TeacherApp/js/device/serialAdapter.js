/**
 * serialAdapter.js -- thin Web Serial wrapper: port lifecycle, a
 * continuous read loop with pattern-waiters, and paced chunked writes.
 * Modeled on Live_Page/Flasher/js/serial.js's SerialEngine (its shared-
 * buffer-with-waiters design avoids the lock-acquire-per-read churn of
 * WebApp2's mpy/hub_serial.py) -- see the plan §Device layer.
 *
 * This module owns ONLY the browser API surface. It knows nothing about
 * MicroPython's REPL protocol or the icon JSON protocol -- those live in
 * replController.js and ndjsonLink.js, both built on top of this.
 *
 * Everything that crosses the wire is recorded via serialLog.js so a
 * connection failure can be diagnosed from the page's Serial Monitor
 * rather than by guessing.
 */

import { logTx, logRx, logInfo, logWarn, logError } from "./serialLog.js";

const SERIAL_CHUNK = 256; // bytes per paced write -- USB stdin ring buffer is small (~512B), see plan
const SERIAL_CHUNK_DELAY_MS = 10;
const ABORT_WAIT_MS = 500; // longest a close waits for writer.abort() (abortWriter)
const WRITE_LIMIT_MS = 20000; // a Dial that stalled for over 15 s and recovered is in the logs, so not shorter
const LAST_PORT_KEY = "cb.lastSerialPort"; // sessionStorage: {usbVendorId, usbProductId} of the last Box/Dial port

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

/**
 * Abort a writer so queued transmit data is discarded: close() can otherwise
 * wait on data a busy device isn't draining. releaseLock() alone keeps the
 * queue. Bounded, since a spec abort can wait for the write already in flight.
 */
async function abortWriter(writer) {
  if (!writer) return;
  try { await Promise.race([writer.abort(), sleep(ABORT_WAIT_MS)]); } catch { /* already errored */ }
}

/** Release a port's locks and close it, ignoring errors (it may already be gone). */
async function closeQuietly(port, reader, writer) {
  try { await reader?.cancel(); } catch { /* gone */ }
  try { reader?.releaseLock(); } catch { /* released */ }
  await abortWriter(writer);
  try { writer?.releaseLock(); } catch { /* released */ }
  try { await port?.close(); } catch { /* closed */ }
}

/** open(), closing first if this page still holds the port open from an earlier session.
 *  When the port is the adapter's own, its read loop holds the stream lock and
 *  close() would refuse, so the adapter's disconnect() closes it instead. */
async function openPort(port, baudRate, adapter) {
  try {
    await port.open({ baudRate });
  } catch (e) {
    if (e.name !== "InvalidStateError") throw e;
    logWarn("port already open from an earlier session -- closing and reopening");
    if (adapter && port === adapter.port) await adapter.disconnect();
    else await closeQuietly(port, null, null);
    await port.open({ baudRate });
  }
}

export class SerialAdapter {
  static _live = new Set(); // every adapter, for the pagehide release
  constructor() {
    this.port = null;
    this.reader = null;
    this.writer = null;
    this.readBuf = ""; // accumulated decoded text not yet claimed by a waiter
    this.waiters = []; // [{pattern, resolve, settled}] -- readUntil() callers
    this.onData = null; // optional: (chunk:string) => void, called for every decoded chunk
    this.onClose = null; // optional: (reason:string) => void, fired once when the read loop dies
    this.readLoopActive = false;
    this._readLoopPromise = null;
    this._staleClose = null;
    this._rxBytes = 0;
    this._txBytes = 0;
    this._closeFired = false;
    this.writeLimitMs = WRITE_LIMIT_MS;
    this.lastOpenError = null; // {name, message, port} of the last failed open() -- App tells a busy port apart (portBusy.js)
    this._lastPortInfo = null; // {usbVendorId, usbProductId} of the last port opened via connect() -- lets reopenLastPort() find it again in getPorts() without a new requestPort() prompt
    this._openLock = null; // one open at a time: a reload's reopenLastPort() and a Connect click can race on the same SerialPort
    this._wireGlobalDisconnect();
    SerialAdapter._live.add(this);
    SerialAdapter._wirePagehide();
  }

  /**
   * A refresh or navigation away (pagehide) releases the port now instead of
   * leaving the browser to close a port with queued data, which can keep it
   * held into the reloaded page. Nothing is awaited: the page is going.
   */
  static _wirePagehide() {
    if (SerialAdapter._pagehideWired || typeof addEventListener !== "function") return;
    SerialAdapter._pagehideWired = true;
    addEventListener("pagehide", () => {
      for (const a of SerialAdapter._live) a._releaseNow();
    });
  }

  _releaseNow() {
    const { port, reader, writer } = this;
    if (!port) return;
    logInfo("pagehide -- releasing the port");
    try { writer?.abort().catch(() => {}); } catch { /* errored */ }
    try { reader?.cancel().catch(() => {}); } catch { /* gone */ }
    try { writer?.releaseLock(); } catch { /* released */ }
    try { reader?.releaseLock(); } catch { /* released */ }
    try { port.close().catch(() => {}); } catch { /* closed */ }
  }

  /**
   * A device yanked (or reset hard enough to re-enumerate) surfaces here.
   * Confirmed on hardware (see chat) that one physical unplug can fire this
   * listener a dozen times in under 5ms, all reporting the identical port
   * (same usbVendorId/usbProductId) -- consistent with the browser dispatching
   * once per stale SerialPort object the page has accumulated across earlier
   * requestPort() calls this session, not per physical event. Logging is
   * de-duplicated by port identity within a short window so the log (and
   * anything reacting to it) isn't misled into thinking the device dropped
   * and came back a dozen times.
   */
  _wireGlobalDisconnect() {
    if (!("serial" in navigator) || SerialAdapter._globalWired) return;
    SerialAdapter._globalWired = true;
    const DEDUPE_MS = 250;
    let lastConnectKey = null, lastConnectAt = 0;
    let lastDisconnectKey = null, lastDisconnectAt = 0;
    navigator.serial.addEventListener("connect", (e) => {
      const info = describePort(e.target);
      const key = `${info.usbVendorId}:${info.usbProductId}`;
      const now = Date.now();
      if (key === lastConnectKey && now - lastConnectAt < DEDUPE_MS) return;
      lastConnectKey = key;
      lastConnectAt = now;
      logInfo("navigator.serial 'connect' event", info);
    });
    navigator.serial.addEventListener("disconnect", (e) => {
      const info = describePort(e.target);
      const key = `${info.usbVendorId}:${info.usbProductId}`;
      const now = Date.now();
      if (key === lastDisconnectKey && now - lastDisconnectAt < DEDUPE_MS) return;
      lastDisconnectKey = key;
      lastDisconnectAt = now;
      logWarn("navigator.serial 'disconnect' event -- device went away", info);
    });
  }

  isConnected() {
    return this.port !== null && this.port.readable !== null;
  }

  /** Run fn() after any open already in flight has finished. */
  async _locked(fn) {
    const prev = this._openLock;
    let release;
    this._openLock = new Promise((r) => { release = r; });
    try {
      await prev;
      return await fn();
    } finally {
      release();
    }
  }

  /**
   * Before opening `port`: true if it is already ours, open, with the read
   * loop running -- keep it (a reopen would toggle DTR/RTS). Any other port
   * this adapter still holds is closed first, so the page never keeps a
   * second port open behind the UI's back.
   */
  async _keepOrRelease(port) {
    if (port === this.port && this.isConnected() && this.readLoopActive) {
      logInfo("port already open in this page -- keeping it", describePort(port));
      return true;
    }
    if (this.port) await this.disconnect();
    return false;
  }

  async connect(opts = {}) {
    this.lastOpenError = null;
    if (!("serial" in navigator)) {
      throw new Error("Web Serial isn't available in this browser (Chrome/Edge only).");
    }

    const granted = await navigator.serial.getPorts();
    logInfo(`requestPort() -- ${granted.length} port(s) already granted to this origin`);

    const port = await navigator.serial.requestPort(); // no filters -- user picks any port
    logInfo("port selected", describePort(port));

    const baudRate = opts.baudRate ?? 115200;
    await this._locked(async () => {
      if (await this._keepOrRelease(port)) return;
      await this._staleClose;
      try {
        await openPort(port, baudRate, this);
      } catch (e) {
        this.lastOpenError = { name: e.name, message: e.message, port: describePort(port) };
        throw e;
      }
      logInfo(`port.open({ baudRate: ${baudRate} }) OK`, {
        readable: !!port.readable,
        writable: !!port.writable,
      });

      this.port = port;
      this.reader = port.readable.getReader();
      this.writer = port.writable.getWriter();
      this.readBuf = "";
      this._rxBytes = 0;
      this._txBytes = 0;
      this._lastPortInfo = describePort(port);

      await this.logSignals("after open");
      this._startReadLoop();
    });
  }

  /**
   * Keep the last port's USB ids in sessionStorage (tab-scoped) so a page
   * reload can find it again with reopenLastPort(). Never throws.
   */
  saveLastPortInfo() {
    try { sessionStorage.setItem(LAST_PORT_KEY, JSON.stringify(this._lastPortInfo)); } catch { /* storage blocked */ }
  }

  /** Load what saveLastPortInfo() kept. Returns true if there was one. */
  loadSavedPortInfo() {
    try {
      const info = JSON.parse(sessionStorage.getItem(LAST_PORT_KEY) || "null");
      if (info && info.usbVendorId != null && info.usbProductId != null) {
        this._lastPortInfo = { usbVendorId: info.usbVendorId, usbProductId: info.usbProductId };
        return true;
      }
    } catch { /* storage blocked or bad JSON */ }
    return false;
  }

  /**
   * Reopen the same physical port after an unplanned drop (e.g. the
   * device's own soft-reset re-enumerating its native USB), without
   * prompting the user again. requestPort() always shows a picker and
   * needs a user gesture; getPorts() returns ports this origin was
   * already granted, and opening one of those needs neither. Works
   * identically for the Box and the Dial -- this only cares about the
   * previously-seen USB vendor/product id, not what device it is.
   * Resolves false (never throws) on anything short of success: no
   * matching granted port, or that port refusing to open (already open
   * elsewhere, or genuinely gone) -- the caller's timeout/retry logic is
   * what decides how long to keep hoping.
   */
  async reopenLastPort(opts = {}) {
    this.lastOpenError = null;
    if (!("serial" in navigator) || !this._lastPortInfo) return false;
    let granted;
    try {
      granted = await navigator.serial.getPorts();
    } catch (e) {
      logWarn(`reopenLastPort: getPorts() failed: ${e.message}`);
      return false;
    }
    const match = granted.find((p) => {
      const info = describePort(p);
      return info.usbVendorId === this._lastPortInfo.usbVendorId
        && info.usbProductId === this._lastPortInfo.usbProductId;
    });
    if (!match) {
      logInfo("reopenLastPort: no previously granted port matches", this._lastPortInfo);
      return false;
    }
    return this._locked(async () => {
      try {
        if (await this._keepOrRelease(match)) return true;
        const baudRate = opts.baudRate ?? 115200;
        await this._staleClose;
        await openPort(match, baudRate, this);
      } catch (e) {
        logWarn(`reopenLastPort: open() failed: ${e.message}`);
        this.lastOpenError = { name: e.name, message: e.message, port: describePort(match) };
        return false;
      }
      logInfo("reopenLastPort: reopened without prompting", describePort(match));
      this.port = match;
      this.reader = match.readable.getReader();
      this.writer = match.writable.getWriter();
      this.readBuf = "";
      this._rxBytes = 0;
      this._txBytes = 0;
      await this.logSignals("after reopen");
      this._startReadLoop();
      return true;
    });
  }

  /**
   * Control-signal state. Worth logging explicitly: this board is a native
   * "USB JTAG_serial debug unit", where DTR/RTS are wired to reset/boot
   * strapping, so a signal transition can reboot the chip mid-session.
   */
  async logSignals(when) {
    if (!this.port?.getSignals) {
      logInfo(`signals (${when}): getSignals() unsupported`);
      return null;
    }
    try {
      const s = await this.port.getSignals();
      logInfo(`signals (${when})`, s);
      return s;
    } catch (e) {
      logWarn(`signals (${when}) read failed: ${e.message}`);
      return null;
    }
  }

  /** Explicit DTR/RTS control, so the effect on this board is observable. */
  async setSignals(signals) {
    if (!this.port?.setSignals) {
      logWarn("setSignals() unsupported on this port");
      return;
    }
    try {
      await this.port.setSignals(signals);
      logInfo("setSignals()", signals);
      await this.logSignals("after setSignals");
    } catch (e) {
      logError(`setSignals() failed: ${e.message}`, signals);
    }
  }

  async disconnect() {
    logInfo("disconnect() requested");
    // Mark intentional so the read-loop exit does not fire onClose.
    this._closeFired = true;
    this.readLoopActive = false;
    try {
      await this.reader?.cancel();
    } catch {
      /* already gone */
    }
    try {
      this.reader?.releaseLock();
    } catch {
      /* already released */
    }
    await abortWriter(this.writer);
    try {
      this.writer?.releaseLock();
    } catch {
      /* already released */
    }
    try {
      await this.port?.close();
    } catch (e) {
      logWarn(`port.close() threw: ${e.message}`);
    }
    this.port = null;
    this.reader = null;
    this.writer = null;
    this.readBuf = "";
    this._releaseWaiters("port disconnected");
    logInfo(`disconnected (session totals: tx ${this._txBytes}B, rx ${this._rxBytes}B)`);
  }

  /**
   * Resolve every still-pending readUntil() immediately with found:false,
   * rather than leaving them for their own setTimeout.
   *
   * Confirmed on hardware (see chat: send-overlay hang investigation) that
   * simply reassigning `this.waiters = []` here orphaned any waiter already
   * in flight: its setTimeout closure captured the OLD array, so its later
   * `indexOf` lookup against the NEW array always returned -1 and the
   * `if (idx >= 0)` guard silently skipped calling resolve() -- the promise
   * never settled, which is what kept confirmSend()'s send-confirm-overlay
   * stuck on "Sending..." forever. Each waiter now carries its own
   * `settled` flag instead of relying on array identity, so it resolves
   * exactly once regardless of which array object holds it.
   */
  _releaseWaiters(reason) {
    const pending = this.waiters;
    this.waiters = [];
    for (const w of pending) {
      if (w.settled) continue;
      w.settled = true;
      logWarn(`readUntil for ${JSON.stringify(w.pattern)} released early: ${reason}`);
      w.resolve({ found: false, text: "", closed: true });
    }
  }

  /** One write, with a limit: a device that stops reading its USB would hold it for ever. */
  async _put(bytes) {
    let timer, stalled = false;
    const limit = new Promise((_, reject) => {
      timer = setTimeout(() => { stalled = true; reject(new Error("The device stopped answering. Unplug it, plug it in again, then try again.")); }, this.writeLimitMs);
    });
    try {
      if (!this.writer) throw new Error("Not connected. Check the cable.");
      const write = this.writer.write(bytes);
      write.catch(() => {}); // rejected later, when the port is closed
      await Promise.race([write, limit]);
    } catch (e) {
      if (stalled) this._fireClose(`a write took over ${this.writeLimitMs} ms`);
      throw e;
    } finally {
      clearTimeout(timer);
    }
  }

  /** Raw write -- string or Uint8Array, no framing. */
  async write(data) {
    const bytes = typeof data === "string" ? new TextEncoder().encode(data) : data;
    if (!this.writer) {
      logError(`write(${bytes.length}B) failed -- no writer (not connected)`);
      throw new Error("Not connected. Check the cable.");
    }
    logTx(typeof data === "string" ? data : `<${bytes.length} binary bytes>`, { bytes: bytes.length });
    await this._put(bytes);
    this._txBytes += bytes.length;
  }

  /** Paced write in SERIAL_CHUNK-byte pieces -- see module docstring. */
  async writeChunked(data, chunkSize = SERIAL_CHUNK, delayMs = SERIAL_CHUNK_DELAY_MS) {
    const bytes = typeof data === "string" ? new TextEncoder().encode(data) : data;
    if (!this.writer) {
      logError(`writeChunked(${bytes.length}B) failed -- no writer (not connected)`);
      throw new Error("Not connected. Check the cable.");
    }
    const nChunks = Math.ceil(bytes.length / chunkSize);
    logTx(typeof data === "string" ? data : `<${bytes.length} binary bytes>`, {
      bytes: bytes.length,
      chunks: nChunks,
      chunkSize,
    });
    for (let i = 0; i < bytes.length; i += chunkSize) {
      await this._put(bytes.subarray(i, i + chunkSize));
      if (i + chunkSize < bytes.length) await sleep(delayMs);
    }
    this._txBytes += bytes.length;
  }

  /** Write one JSON command as a line (used by ndjsonLink). */
  async writeLine(text) {
    await this.write(text.endsWith("\n") ? text : text + "\n");
  }

  /** Null the port and fire onClose once. Called from both read-loop exits. */
  _fireClose(reason) {
    if (this._closeFired) return;
    this._closeFired = true;
    this.readLoopActive = false;
    // Release and close the dead port too: a port left open with its locks held
    // makes every later open() of it fail, so the device could never re-pair.
    this._staleClose = closeQuietly(this.port, this.reader, this.writer);
    this.port = null;
    this.reader = null;
    this.writer = null;
    logWarn(`serial close: ${reason}`);
    // Release BEFORE onClose: app.js's close handler calls disconnect() as
    // part of handling this event, and by then any in-flight readUntil()
    // (e.g. the one confirmSend() is awaiting deep inside pushPayload())
    // should already be unblocked -- not still waiting on disconnect() to
    // get around to it, and not left for its own now-irrelevant timeout.
    this._releaseWaiters(`adapter closed: ${reason}`);
    try {
      this.onClose?.(reason);
    } catch (e) {
      logError(`onClose callback threw: ${e.message}`);
    }
  }

  _startReadLoop() {
    this.readLoopActive = true;
    this._closeFired = false;
    const decoder = new TextDecoder();
    logInfo("read loop starting");
    this._readLoopPromise = (async () => {
      let closeReason = null;
      try {
        while (this.readLoopActive) {
          const { value, done } = await this.reader.read();
          if (done) {
            logWarn("read loop: stream reported done (port closed by the other side)");
            closeReason = "stream done";
            break;
          }
          if (!value) continue;
          this._rxBytes += value.length;
          const chunk = decoder.decode(value, { stream: true });
          logRx(chunk, { bytes: value.length });
          this.readBuf += chunk;
          this._resolveWaiters();
          this.onData?.(chunk);
        }
        if (!closeReason && this.readLoopActive) {
          closeReason = "read loop exited";
        }
        logInfo("read loop exited cleanly");
      } catch (e) {
        // The single most diagnostic line in the whole app: a device that
        // resets or is unplugged lands here as "The device has been lost".
        if (this.readLoopActive) {
          logError(`read loop error: ${e.name}: ${e.message}`);
          console.error("serialAdapter: read loop error", e);
          closeReason = `${e.name}: ${e.message}`;
        } else {
          logInfo(`read loop canceled: ${e.name}`);
        }
      }
      // Intentional disconnect() sets readLoopActive=false before cancel —
      // do not fire onClose for that path (caller already knows).
      if (closeReason) this._fireClose(closeReason);
    })();
  }

  _resolveWaiters() {
    if (!this.waiters.length) return;
    this.waiters = this.waiters.filter((w) => {
      const i = this.readBuf.indexOf(w.pattern);
      if (i < 0) return true;
      const consumed = this.readBuf.slice(0, i + w.pattern.length);
      this.readBuf = this.readBuf.slice(i + w.pattern.length);
      logInfo(`readUntil matched ${JSON.stringify(w.pattern)}`);
      w.settled = true;
      w.resolve({ found: true, text: consumed });
      return false;
    });
  }

  /** Wait until `pattern` appears in the incoming stream, or timeoutMs elapses. */
  readUntil(pattern, timeoutMs = 5000) {
    return new Promise((resolve) => {
      // check backlog first
      const i = this.readBuf.indexOf(pattern);
      if (i >= 0) {
        const consumed = this.readBuf.slice(0, i + pattern.length);
        this.readBuf = this.readBuf.slice(i + pattern.length);
        logInfo(`readUntil ${JSON.stringify(pattern)} satisfied from backlog`);
        resolve({ found: true, text: consumed });
        return;
      }
      // `settled` (not array membership) is the single source of truth for
      // whether this waiter still needs resolving -- a match, a disconnect,
      // and this timeout can all race to be the one that settles it, and
      // exactly one must win regardless of which `this.waiters` array
      // object is live at that moment (see _releaseWaiters()).
      const waiter = { pattern, resolve, settled: false };
      this.waiters.push(waiter);
      logInfo(`readUntil waiting for ${JSON.stringify(pattern)} (${timeoutMs}ms)`);
      setTimeout(() => {
        if (waiter.settled) return;
        waiter.settled = true;
        const idx = this.waiters.indexOf(waiter);
        if (idx >= 0) this.waiters.splice(idx, 1);
        logWarn(`readUntil TIMEOUT after ${timeoutMs}ms waiting for ${JSON.stringify(pattern)}`);
        resolve({ found: false, text: "" });
      }, timeoutMs);
    });
  }

  /** Drop any buffered/backlog text (used when switching protocol modes). */
  clearBacklog() {
    this.readBuf = "";
  }
}

function describePort(port) {
  try {
    const info = port?.getInfo?.() ?? {};
    return {
      usbVendorId: info.usbVendorId ?? null,
      usbProductId: info.usbProductId ?? null,
    };
  } catch {
    return {};
  }
}
