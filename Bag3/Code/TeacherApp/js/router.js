import { dbg, dbgWarn } from "./debug.js";
import { iconSvg } from "./icons.js";
import { deviceShortName } from "./device/bboxDeviceLink.js";

const VIEWS = ["splash", "gallery", "detail", "workspace"];

export function showView(name) {
    dbg("router", `showView("${name}")`);
    if (!VIEWS.includes(name)) {
        dbgWarn("router", `showView called with unknown view "${name}" — no-op on the view panels`);
    }
    VIEWS.forEach((v) => {
        const el = document.getElementById(`view-${v}`);
        if (el) el.classList.toggle("hidden", v !== name);
    });
    document.querySelectorAll(".overlay-view").forEach((el) => {
        if (el.dataset.persistent) {
            dbg("router", `showView("${name}") skipping persistent overlay #${el.id}`);
            return;
        }
        el.classList.add("hidden");
    });
    syncNavTabs(name);
}

/** Highlight Saved / Examples from the visible view. Home is no longer a tab —
 *  the brand carries it — so the views that are not a tab highlight nothing. */
export function syncNavTabs(viewName) {
    let tab = null;
    if (viewName === "gallery") {
        tab = document.body.dataset.galleryMode === "saved" ? "saved" : "examples";
    } else if (viewName === "detail") {
        tab = "examples";
    }
    document.querySelectorAll(".app-tab").forEach((btn) => {
        const nav = btn.dataset.nav;
        btn.classList.toggle("active", tab != null && nav === tab);
    });
}

/** What had the keyboard focus when each pop-up opened, by its id. */
const openers = new Map();

export function showOverlay(id) {
    const el = document.getElementById(id);
    if (!el) {
        dbgWarn("router", `showOverlay("${id}") — element not found`);
        return;
    }
    dbg("router", `showOverlay("${id}")`);
    el.classList.remove("hidden");
    // Keyboard focus moves into the pop-up, and hideOverlay() puts it back.
    if (el.contains(document.activeElement)) return;
    openers.set(id, document.activeElement);
    const target = el.querySelector("[data-focus]") || el.querySelector(".overlay-card");
    if (target?.matches(".overlay-card")) target.tabIndex = -1;
    target?.focus({ preventScroll: true });
}

export function hideOverlay(id) {
    const el = document.getElementById(id);
    if (!el) {
        dbgWarn("router", `hideOverlay("${id}") — element not found`);
        return;
    }
    dbg("router", `hideOverlay("${id}")`);
    const hadFocus = el.contains(document.activeElement);
    el.classList.add("hidden");
    if (hadFocus) openers.get(id)?.focus({ preventScroll: true });
    openers.delete(id);
}

function all(sel) {
    return Array.from(document.querySelectorAll(sel));
}

export function setConnectionBadge(link) {
    const state = typeof link === "object" && link !== null ? link.state : null;
    if (state == null && arguments.length >= 1 && typeof link !== "object") {
        const connected = !!arguments[0];
        const running = !!arguments[1];
        const atRepl = !!arguments[2];
        const wrongDevice = !!arguments[3];
        return setConnectionBadge({
            state: wrongDevice ? "wrong" : atRepl ? "stuck" : connected && running ? "live" : connected ? "waiting" : "idle",
            boxMode: null,
            detail: null,
        });
    }

    const mode = link?.boxMode;
    const name = link?.detail?.activeName || link?.detail?.active || null;
    const isLive = state === "live";
    // `link.kind` (set by app.js's paintLink() from the active device link)
    // is known the instant "Wand" is picked on the connect overlay, before
    // its own `identity` has arrived -- deviceShortName() alone would still
    // say the generic "Device" at that point. Box vs. Dial share one link
    // class and are told apart only by deviceInfo, once it arrives.
    const short = link?.kind === "wand" ? "Wand" : deviceShortName(link?.deviceInfo);
    // Sentences and the send button name the teacher hub unless something
    // else is connected.
    const target = short === "Device" || state === "idle" ? "teacher hub" : short;

    // Mode pill -- opens the library overlay (games/health/tag status), it
    // does NOT change the device's mode (that's the device's own controls
    // to switch), so its label never names a mode ("Code Server"/"Tag
    // Writing") -- that read as if clicking it would start/stop something.
    // Just "connected or not", always the same regardless of SERVE/WRITE.
    //
    // That overlay is Box/Dial-only: games.list/stats.get have no wand
    // equivalent, because a wand has no command channel at all (see
    // wandDeviceLink.js). So the pill stays muted and disabled for a wand
    // even while live -- the same shape as "not live yet" for the Box -- and
    // app.js's .mode-pill listener never fires for one.
    const isWandLink = link?.kind === "wand";
    all(".mode-pill").forEach((pill) => {
        const label = pill.querySelector(".mode-pill-label");
        pill.classList.remove("write", "muted");
        if (!isLive || isWandLink) {
            pill.classList.add("muted");
            pill.disabled = true;
            if (label) label.textContent = short;
            pill.title = isWandLink ? "No game library on a wand" : `Connect to the ${target} first`;
        } else {
            pill.disabled = false;
            if (label) label.textContent = `${short[0].toUpperCase()}${short.slice(1)} ready`;
            pill.title = `Games, health & battery on the ${target}`;
        }
    });

    // Connect button
    let btnLabel = "Connect";
    let btnTitle = `Connect to the ${target}`;
    let btnDisabled = false;
    let connectedClass = false;
    let connectIcon = "cable";

    switch (state) {
        case "opening":
            btnLabel = "Connect";
            btnDisabled = true;
            break;
        case "waiting":
            btnLabel = "Cancel";
            btnTitle = "Cancel connecting";
            break;
        case "live":
            // The design's green "Connected" pill: a dot in place of the
            // icon. It still disconnects on click, which the title says.
            btnLabel = "Connected";
            btnTitle = "Connected — click to disconnect";
            connectedClass = true;
            connectIcon = null;
            break;
        case "sending":
            btnLabel = "Disconnect";
            connectedClass = true;
            btnDisabled = true;
            connectIcon = "unplug";
            break;
        case "rebooting":
            // Not disabled, unlike "sending": there is nothing unsafe about
            // walking away from a reboot/auto-reconnect wait, so the
            // teacher always has a way to cancel it rather than watch a
            // timer or a capped retry count run out.
            btnLabel = "Cancel";
            btnTitle = "Waiting for the device to restart — click to stop waiting";
            connectedClass = true;
            connectIcon = "unplug";
            break;
        case "lost":
            btnLabel = "Connect";
            break;
        case "wrong":
            btnLabel = "Disconnect";
            connectedClass = true;
            connectIcon = "unplug";
            break;
        case "stuck":
        case "no-answer":
            btnLabel = "Disconnect";
            connectedClass = true;
            connectIcon = "unplug";
            break;
        default:
            btnLabel = "Connect";
            break;
    }

    all(".btn-connect-header").forEach((btn) => {
        const labelEl = btn.querySelector(".connect-label");
        const iconHost = btn.querySelector(".connect-icon");
        if (labelEl) labelEl.textContent = btnLabel;
        else btn.textContent = btnLabel;
        if (iconHost) iconHost.innerHTML = connectIcon ? iconSvg(connectIcon, { size: 15 }) : '<span class="conn-dot"></span>';
        btn.disabled = btnDisabled;
        btn.title = btnTitle;
        btn.setAttribute("aria-label", isLive ? btnTitle : btnLabel);
        btn.classList.toggle("is-connected", connectedClass);
    });

    // Compact error / recovery chip (not for idle/live happy path)
    let chipText = "";
    let chipClass = "";
    switch (state) {
        case "opening":
            chipText = "connecting…";
            chipClass = "sending";
            break;
        case "waiting":
            chipText = "waking up…";
            chipClass = "sending";
            break;
        case "sending":
            chipText = "sending…";
            chipClass = "sending";
            break;
        case "rebooting":
            chipText = "Reconnecting…";
            chipClass = "sending";
            break;
        case "lost":
            chipText = `lost the ${target}`;
            break;
        case "wrong":
            chipText = "not a Broadcast device";
            break;
        case "stuck":
            chipText = "needs a nudge";
            chipClass = "repl";
            break;
        case "no-answer":
            chipText = "isn't answering";
            chipClass = "repl";
            break;
        default:
            chipText = "";
            break;
    }
    all(".conn-chip").forEach((el) => {
        el.classList.remove("sending", "repl");
        if (chipText) {
            el.classList.remove("hidden");
            if (chipClass) el.classList.add(chipClass);
            el.textContent = chipText;
        } else {
            el.classList.add("hidden");
            el.textContent = "";
        }
    });

    const showRestart = state === "stuck" || state === "no-answer";
    all(".btn-restart-box").forEach((btn) => {
        btn.classList.toggle("hidden", !showRestart);
        btn.disabled = !showRestart;
        btn.querySelector(".restart-label").textContent = `Restart the ${target}`;
    });

    // Send CTA needs BOTH halves: a device to send to, and something to send.
    // The code half is written to body.dataset by app.js's updatePreview(),
    // because this function runs on link changes and knows nothing about the
    // editor. The title says which half is missing.
    const sendBtn = document.getElementById("btn-send-box");
    if (sendBtn) {
        const isLinkReady = state === "live";
        const hasCode = document.body.dataset.wsHasCode === "1";
        sendBtn.disabled = !(isLinkReady && hasCode);
        sendBtn.textContent = `Send to ${target} →`;
        if (!hasCode) {
            sendBtn.title = "Describe your game in chat first — there is no code to send yet";
        } else if (!isLinkReady) {
            sendBtn.title = `Connect to the ${target} first`;
        } else {
            sendBtn.title = `Send to the ${target}`;
        }
    }

    // The connect overlay's h2 stays static ("Connect over USB") -- it now
    // offers a device-kind choice (Broadcast Box/Dial vs. Wand) rather than
    // naming one device, so there is no single `product` to render into it.
}

/** A toast's color (css .toast) and icon, from what it says. */
function toastLook(msg, isError) {
    if (isError) return ["error", "warning"];
    if (msg.endsWith("…")) return ["busy", "refresh"];
    if (/^(Saved|Updated) “[^”]*”$/.test(msg)) return ["saved", "save"];
    return ["", "circle-check"];
}

export function toast(msg, isError = false) {
    const el = document.getElementById("toast");
    if (!el) return;
    (isError ? dbgWarn : dbg)("router", `toast: ${msg}`);
    const [look, icon] = toastLook(String(msg), isError);
    const text = document.createElement("span");
    text.textContent = msg;
    el.innerHTML = iconSvg(icon, { size: 18 });
    el.append(text);
    el.className = `toast ${look}`;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 5000);
}

export function showConnectToast(show) {
    const el = document.getElementById("connect-toast");
    if (!el) return;
    el.classList.toggle("hidden", !show);
}

/** The "Sending…" screen's bar, and the file being written under it. */
export function setSendProgress(pct, label) {
    const bar = document.getElementById("sending-bar");
    const txt = document.getElementById("sending-label");
    if (bar) bar.style.width = `${pct}%`;
    if (txt) txt.textContent = label || "";
}

function escapeHtml(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
