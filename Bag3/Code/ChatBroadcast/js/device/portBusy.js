/**
 * portBusy.js -- tell a teacher why a serial open() failed when the port is
 * busy. Chrome reports a port held by another tab or program as a
 * NetworkError ("Failed to open serial port"). The app asks its other tabs
 * on a BroadcastChannel whether one of them holds that port; only a tab
 * that answers lets the message name "another tab".
 *
 * No DOM or Web Serial use here, so tools/port_busy_test.mjs runs it in node.
 */

export const PORT_CHANNEL = "playground-coder-port";
export const ASK_TIMEOUT_MS = 300;

/** True when an open() error means the port is held elsewhere. */
export function isPortBusyError(e) {
  return e?.name === "NetworkError" || /failed to open serial port/i.test(e?.message || "");
}

/** Does a held port {usbVendorId, usbProductId} match the one asked about?
 *  An unknown asked port (null) matches any held port. */
export function samePort(held, asked) {
  if (!held) return false;
  if (!asked || asked.usbVendorId == null) return true;
  return held.usbVendorId === asked.usbVendorId && held.usbProductId === asked.usbProductId;
}

/**
 * Answer other tabs' questions. `heldPort()` returns this tab's open port's
 * {usbVendorId, usbProductId}, or null when its link isn't open. Returns the
 * channel (or null where BroadcastChannel is missing).
 */
export function answerPortQuestions(heldPort, Channel = globalThis.BroadcastChannel) {
  if (!Channel) return null;
  const ch = new Channel(PORT_CHANNEL);
  ch.onmessage = (ev) => {
    const m = ev.data;
    if (m?.type !== "who-holds-port") return;
    if (samePort(heldPort(), m.port)) ch.postMessage({ type: "i-hold-port", id: m.id });
  };
  return ch;
}

/** Ask the other tabs; resolves true if one says it holds `port` within timeoutMs. */
export function askOtherTabs(port, { timeoutMs = ASK_TIMEOUT_MS, Channel = globalThis.BroadcastChannel } = {}) {
  if (!Channel) return Promise.resolve(false);
  return new Promise((resolve) => {
    const ch = new Channel(PORT_CHANNEL);
    const id = `${Date.now()}-${Math.random()}`;
    let done = false;
    const finish = (held) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      ch.close();
      resolve(held);
    };
    ch.onmessage = (ev) => {
      if (ev.data?.type === "i-hold-port" && ev.data.id === id) finish(true);
    };
    const timer = setTimeout(() => finish(false), timeoutMs);
    ch.postMessage({ type: "who-holds-port", id, port: port || null });
  });
}

/** Message for a busy port. `noun` is "teacher hub" or "Wand". */
export function portBusyMessage(heldByTab, noun = "teacher hub") {
  return heldByTab
    ? `The ${noun} is being used by another tab.`
    : `The ${noun}'s port is busy — another program may be using it.`;
}
