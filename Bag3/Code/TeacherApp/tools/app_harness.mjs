/**
 * app_harness.mjs: open the real ChatBroadcast page in headless Chromium with
 * no API key, no hardware and no CodeMirror CDN, and put it into a chosen
 * state. Imported by board_pairs.mjs and chat_ui_smoke.mjs; not a test itself.
 *
 *   startServer(root)       static server for Bag3/Code (or a boards folder)
 *   openApp(browser, o)     page + unlock + fakes; returns the App below
 *   App.replies.push(...)   what the pretend Claude answers next, in order
 *   App.requests            every request the app made to the model
 *   App.errors              page errors so far
 *   App.connectHub() ...    states, reached by clicking as a person would
 *   freezeDance(tags)       the boards' example game
 *   SAVED_GAMES()           the four games on the My games board
 *
 * The pretend teacher hub sits behind navigator.serial, so the app's own
 * serial adapter, JSON link and heartbeat run unchanged. App.hub.emit(obj)
 * sends an event line from it.
 *
 * App selectors use element ids and data attributes only.
 */
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { existsSync, mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { deepEqual } from "node:assert/strict";
import { dirname, resolve, extname, join, sep } from "node:path";
import { tmpdir } from "node:os";
import { BUILTIN_GAMES } from "../js/builtinGames.js";

const HERE = dirname(fileURLToPath(import.meta.url));
export const SERVE_ROOT = resolve(HERE, "../..");          // Bag3/Code
const FLASHER_LISTS = resolve(SERVE_ROOT, "../../Live_Page/Flasher/js/devices.js");
const PAGE = "/TeacherApp/index.html";
export const PASS = "testpass";
const FAKE_KEY = "sk-ant-fake-key";
const PYODIDE_VERSION = "0.27.0";

const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
    ".css": "text/css", ".md": "text/markdown", ".json": "application/json", ".wasm": "application/wasm",
    ".zip": "application/zip", ".svg": "image/svg+xml", ".png": "image/png", ".py": "text/plain" };

/** Outside hosts that decide how the page looks. */
const REAL_WEB = /^https:\/\/(fonts\.googleapis\.com|fonts\.gstatic\.com|cdn\.tailwindcss\.com|unpkg\.com\/lucide@)/;

/** Static file server. `fallback` is the type of a file with no known extension. */
export async function startServer(root, fallback = "application/octet-stream") {
    const server = createServer(async (req, res) => {
        const name = decodeURIComponent(req.url.split("?")[0]);
        const path = resolve(root, "." + (name.endsWith("/") ? name + "index.html" : name));
        if (!path.startsWith(root + sep)) { res.writeHead(403); res.end(); return; }
        try {
            const body = await readFile(path);
            res.writeHead(200, { "Content-Type": MIME[extname(path)] || fallback });
            res.end(body);
        } catch {
            res.writeHead(404); res.end();
        }
    });
    await new Promise((r) => server.listen(0, r));
    return { origin: `http://localhost:${server.address().port}`, close: () => server.close() };
}

/** Local copy of the simulator's Python runtime (as preview_no_wand.mjs). */
export function pyodideDir() {
    if (process.env.PYODIDE_DIR) return process.env.PYODIDE_DIR;
    const dir = join(tmpdir(), `pyodide-npm-${PYODIDE_VERSION}`);
    const pkg = join(dir, "package");
    if (!existsSync(join(pkg, "pyodide.asm.wasm"))) {
        mkdirSync(dir, { recursive: true });
        execFileSync("npm", ["pack", `pyodide@${PYODIDE_VERSION}`, "--silent"], { cwd: dir, stdio: "inherit" });
        execFileSync("tar", ["xzf", `pyodide-${PYODIDE_VERSION}.tgz`], { cwd: dir, stdio: "inherit" });
    }
    return pkg;
}

// Minimal CodeMirror stand-ins: enough of the API editor.js uses.
const CM_STUB = `
class Doc { constructor(t){ this.t = t; this.length = t.length; } toString(){ return this.t; } }
export class EditorView {
  constructor(o){ this.state = { doc: new Doc(o.doc || '') }; }
  dispatch(tr){ const c = tr.changes; const t = this.state.doc.toString();
    this.state = { doc: new Doc(t.slice(0, c.from) + c.insert + t.slice(c.to)) }; }
  static theme(){ return {}; }
}
export const basicSetup = {};
export const python = () => ({});
export const HighlightStyle = { define: () => ({}) };
export const syntaxHighlighting = () => ({});
const fn = () => tags;
export const tags = new Proxy(fn, { get: () => tags, apply: () => tags });
`;

function xorB64(text, pass) {
    let out = "";
    for (let i = 0; i < text.length; i++) out += String.fromCharCode(text.charCodeAt(i) ^ pass.charCodeAt(i % pass.length));
    return Buffer.from(out, "binary").toString("base64");
}

function sse(text, stop = "end_turn") {
    const ev = [
        { type: "message_start", message: { usage: { input_tokens: 12, cache_read_input_tokens: 0 } } },
        { type: "content_block_start", index: 0, content_block: { type: "text", text: "" } },
        ...text.match(/[\s\S]{1,40}/g).map((t) => ({ type: "content_block_delta", index: 0, delta: { type: "text_delta", text: t } })),
        { type: "content_block_stop", index: 0 },
        ...(stop ? [{ type: "message_delta", delta: { stop_reason: stop }, usage: { output_tokens: 50 } },
            { type: "message_stop" }] : []),
    ];
    return ev.map((e) => `event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`).join("");
}

// -- Content from the boards ------------------------------------------------

export const FREEZE_TAGS = ["GO", "FREEZE", "DANCE", "RESET"];
export const FREEZE_ASK = "Make freeze dance: wands glow orange while music plays and turn white when it stops.";
export const FREEZE_ANSWER = "Done. Wands glow orange during the song and turn white when you press pause. Hold still to stay in!";

/** Wand file for Freeze dance: lit orange, white while the button is down. */
export function freezeDance(tags = FREEZE_TAGS) {
    return `import time
from machine import Pin
from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import ORANGE, WHITE

_EXIT_TAGS = exit_tags_excluding("freeze_dance")
COMMANDS = set([${tags.map((t) => `"${t}"`).join(", ")}]) | _EXIT_TAGS

def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    button = Pin(0, Pin.IN, Pin.PULL_UP)
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            tag, _uid = reader.read_command(timeout=20)
            if tag in _EXIT_TAGS:
                return
            leds.fill(ORANGE if button.value() else WHITE)
            time.sleep_ms(50)
    finally:
        leds.off()`;
}

/** Icon display file that shows the first icon, and the others when asked by number. */
export function displayGame(icons) {
    const show = (name, pad) => `${pad}icon_store.read_icon("${name}", into=panel.src)
${pad}panel.draw_bytes(panel.src)
`;
    return `import time
import icon_store

def play(nfc, panel, enow):
    try:
${icons.length ? show(icons[0], " ".repeat(8)) : ""}        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
${icons.slice(1).map((n, i) => `            if data == "${i + 2}":\n${show(n, " ".repeat(16))}`).join("")}            time.sleep_ms(50)
    finally:
        panel.clear()`;
}

/** Splat file: the pad stays pink. */
export const SPLAT_GAME = `import time

SPLATS_LOCAL = 1

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    pad.color("turnpink")
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        time.sleep_ms(50)`;

/**
 * The model's reply that makes the game above.
 * extra: other devices' files by marker name, e.g. { icon: displayGame([...]) }.
 */
export function freezeReply({ tags = FREEZE_TAGS, text = FREEZE_ANSWER, choices = [], extra = {} } = {}) {
    const files = { wand: freezeDance(tags), ...extra };
    return `${text}\n\n`
        + Object.entries(files).map(([role, code]) => `[DEVICE: ${role}]\n\`\`\`python\n${code}\n\`\`\`\n`).join("\n")
        + "[GAME_NAME: Freeze dance]\n"
        + `[NFC_CARDS: ${tags.join(", ")}]\n[GAME_ICON: SNOWFLAKE, ORANGE]`
        + (choices.length ? `\n[CHOICES: ${choices.map((c) => `"${c}"`).join(", ")}]` : "");
}

/** A 16x16 sun, as the icon library stores a game's own icon (linear duty). */
export function sunIcon() {
    const duty = [];
    for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) {
        const r = Math.hypot(x - 7.5, y - 7.5);
        const ray = r > 5.4 && r < 7.6 && (Math.abs(x - 7.5) < 1 || Math.abs(y - 7.5) < 1 || Math.abs(Math.abs(x - 7.5) - Math.abs(y - 7.5)) < 1);
        duty.push(...(r < 4.6 ? [200, 110, 0] : ray ? [200, 60, 0] : [0, 0, 0]));
    }
    return duty;
}

export const ICONS_ASK = "Show a sun on the icon display when the music stops.";
export const ICONS_ANSWER = "Done. When the music stops the display shows my_sun. You can draw it in the Icons tab.";

/** A saved Freeze dance whose display file names `icons`; my_sun is its own drawing. */
export function iconsGame(icons) {
    const game = { ...SAVED_GAMES()[0], roleCode: { icon: displayGame(icons) } };
    if (icons.includes("my_sun")) game.icons = { my_sun: sunIcon() };
    const [ask, answer] = icons.length ? [ICONS_ASK, ICONS_ANSWER] : [FREEZE_ASK, FREEZE_ANSWER];
    game.chatHistory = [{ role: "user", content: ask },
        { role: "assistant", content: `${answer}\n[code: 20 lines, sent to editor]\n` }];
    return game;
}

const HOUR = 3600e3;

/** Saved games as library.js stores them: the My games board's four cards. */
export function SAVED_GAMES(now = Date.now()) {
    const g = (id, name, ago, shape, color, extra = {}) => ({ id, name, desc: "", code: freezeDance([]),
        iconCode: null, roleCode: {}, requiredTags: [], hardware: null, chatHistory: [], icons: {},
        simSettings: {}, gameIcon: { shape, color }, updatedAt: now - ago, ...extra });
    return [
        g("g1", "Freeze dance", 0, "SHAPE_INNER_3x3", "ORANGE", { chatHistory: [
            { role: "user", content: FREEZE_ASK }, { role: "assistant", content: FREEZE_ANSWER }] }),
        g("g2", "Rainbow race", 2 * HOUR, "SHAPE_ARROW_UP", "PURPLE",
            { simSettings: { wands: 3 }, roleCode: { icon: "def play(display, enow):\n    pass\n" } }),
        g("g3", "Our melody", 26 * HOUR, "SHAPE_PLAY", "TEAL",
            { requiredTags: ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"] }),
        g("g4", "Jump count", 5 * 24 * HOUR, "SHAPE_ARROW_UP", "GREEN"),
    ];
}

/** Games on the pretend hub, and the wands near it (Send to devices board). */
export const HUB_GAMES = [
    { slug: "freeze_dance", name: "Freeze dance", pulls: 12, tags: ["GO", "FREEZE"] },
    { slug: "rainbow_race", name: "Rainbow race", pulls: 7, tags: [] },
    { slug: "our_melody", name: "Our melody", pulls: 3, tags: [] },
];
export const HOST_ID = "7a3f";
export const NEARBY_WANDS = [
    { mac: "A0:B7:65:3F:A2:1C", kind: "wand", battery: 88, rssi: -50, g: [], cls: HOST_ID, nk: "PIP", v: "0.2.0" },
    { mac: "A0:B7:65:91:C0:D4", kind: "wand", battery: 64, rssi: -60, g: [], cls: HOST_ID, v: "0.2.0" },
    { mac: "A0:B7:65:55:AB:10", kind: "wand", battery: 41, rssi: -80, g: [], v: "0.2.0" },
    { mac: "A0:B7:65:07:E2:F9", kind: "wand", battery: 72, rssi: -50 },
    { mac: "A0:B7:65:C4:D8:8E", kind: "wand", battery: 50, rssi: -60, g: [], cls: "beef", v: "0.2.0" },
];

// -- Runs in the page before the app ----------------------------------------

/**
 * Replaces navigator.serial. serial: "none" (browser without USB), "idle"
 * (the port picker never returns) or "hub" (a teacher hub answers).
 * __hub.stall names a command that gets no answer; __hub.log has every one.
 * __hub.pickFails makes the port picker
 * return nothing, __hub.unplug() pulls the cable, __hub.plug() puts it back.
 * As in Chrome: opening an open port fails, and so does opening one that
 * another tab holds.
 * __hub.opens counts port openings since the page loaded. A picked hub stays
 * granted after a reload, as in Chrome.
 */
function installFakes({ serial, games, wands, builtin, hostId, storage }) {
    for (const [k, v] of Object.entries(storage)) if (localStorage.getItem(k) === null) localStorage.setItem(k, v);
    window.addEventListener("sim-frame", (e) => { window.__simFrame = e.detail.pixels; }, true);
    window.addEventListener("sim-error", (e) => { window.__simError = e.detail.message; }, true);
    // __seed(n) makes Math.random repeatable from that moment.
    window.__seed = (n) => {
        let a = n >>> 0;
        Math.random = () => {
            a = (a + 0x6D2B79F5) >>> 0;
            let t = Math.imul(a ^ (a >>> 15), 1 | a);
            t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
            return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
        };
    };
    if (serial === "none") {
        delete Navigator.prototype.serial;
        return;
    }
    let out = null, buf = "", timer = null;
    const hub = { stall: null, log: [], opens: 0, games: structuredClone(games), wands, active: games[0]?.slug,
        pickFails: false, plugged: true, deaf: [], builtin, old: false, cardScreen: false, ignoreStop: false,
        writes: { GO: 1, FREEZE: 1 } };
    window.__hub = hub;
    hub.emit = (o) => out?.enqueue(new TextEncoder().encode(JSON.stringify(o) + "\n"));
    hub.unplug = () => {
        clearInterval(timer);
        const pulled = out;
        out = null;
        hub.plugged = false;
        letGo();
        fire("disconnect");
        pulled?.error(new DOMException("The device has been lost.", "NetworkError"));
    };
    hub.plug = () => { hub.plugged = true; fire("connect"); };
    const HELD = "test.portHeldBy", tab = String(Math.random());
    const letGo = () => { if (localStorage.getItem(HELD) === tab) localStorage.removeItem(HELD); };
    window.addEventListener("pagehide", letGo);   // Chrome closes a page's ports with it
    const on = { connect: [], disconnect: [] };
    const fire = (type) => { for (const cb of on[type]) cb({ target: port }); };
    const answers = {
        identify: () => ({ type: "identity", device: "broadcast_dial", version: "1.4.2", fleet: 1, upload: 1,
            nfc: true, host_id: hostId }),
        "games.list": () => ({ type: "games", list: hub.games, active: hub.active }),
        "stats.get": () => ({ type: "stats", writes: hub.writes, since: 0,
            pulls: Object.fromEntries(hub.games.map((g) => [g.slug, g.pulls])) }),
        "games.rescan": (c) => ({ type: "ok", active: c.active }),
        "tags.games": () => ({ type: "ok", mode: "write", games: hub.games.map((g) => ({ ...g,
            tags: (g.tagList || g.tags).map((t) => ({ label: t, text: t })) })) }),
    };
    // A device that gets Start plays the game if it holds it, and says so (r) in its next report.
    // __hub.deaf lists devices that do not answer; __hub.old makes a hub from before these commands.
    const device = (mac) => hub.wands.find((w) => w.mac === mac);
    const reach = (macs) => macs.filter((m) => !hub.deaf.includes(m));
    const fleet = (c, act) => {
        if (hub.old) return { type: "error", code: "unknown_cmd" };
        if (!c.macs?.length) return { type: "error", code: "no_macs" };
        if (hub.cardScreen) return { type: "error", code: "not_serving" };
        const acked = reach(c.macs);
        acked.map(device).forEach(act);
        return { type: "ok", cmd: c.cmd, total: c.macs.length, acked };
    };
    answers["fleet.start"] = (c) => fleet(c, (w) => {
        if (hub.builtin.includes(c.slug) || (w.g || []).some((g) => g[0] === c.slug)) w.r = c.slug;
    });
    answers["fleet.stop"] = (c) => fleet(c, (w) => { if (!hub.ignoreStop) delete w.r; });
    answers["card.exit"] = () => { hub.cardScreen = false; return { type: "ok" }; };
    const after = {
        "fleet.scan": () => {
            for (const w of hub.wands) if (!hub.deaf.includes(w.mac)) hub.emit({ type: "status_report", ...w });
            hub.emit({ type: "status_done", n: hub.wands.length });
        },
        "tags.write": (c) => hub.emit({ type: "tag_write", label: c.label, state: "waiting" }),
    };
    function onLine(line) {
        let c;
        try { c = JSON.parse(line); } catch { return; }
        hub.log.push(c);
        if (c.cmd === hub.stall) return;
        hub.emit({ ...(answers[c.cmd]?.(c) || { type: "ok" }), id: c.id });
        if (after[c.cmd]) setTimeout(() => after[c.cmd](c), 30);
    }
    const port = {
        readable: null, writable: null,
        getInfo: () => ({ usbVendorId: 0x303a, usbProductId: 0x1001 }),
        getSignals: async () => ({ clearToSend: true, dataSetReady: true }),
        setSignals: async () => {},
        addEventListener() {}, removeEventListener() {},
        async open() {
            if (this.readable) throw new DOMException("The port is already open.", "InvalidStateError");
            if ((localStorage.getItem(HELD) || tab) !== tab) throw new DOMException("Failed to open serial port.", "NetworkError");
            localStorage.setItem(HELD, tab);
            hub.opens++;
            this.readable = new ReadableStream({ start(c) { out = c; } });
            this.writable = new WritableStream({ write(chunk) {
                buf += new TextDecoder().decode(chunk);
                let i;
                while ((i = buf.search(/[\r\n]/)) >= 0) {
                    const line = buf.slice(0, i).trim();
                    buf = buf.slice(i + 1);
                    if (line) onLine(line);
                }
            } });
            timer = setInterval(() => hub.emit({ type: "heartbeat" }), 1000);
        },
        async close() { clearInterval(timer); out = null; this.readable = this.writable = null; letGo(); },
    };
    Object.defineProperty(navigator, "serial", { configurable: true, value: {
        getPorts: async () => hub.plugged && sessionStorage.getItem("test.portGranted") ? [port] : [],
        requestPort: () => {
            if (serial !== "hub") return new Promise(() => {});
            const none = () => new DOMException("No port selected by the user.", "NotFoundError");
            if (hub.pickBlocked) return Promise.reject(none());          // the list never opens
            if (hub.pickFails) return new Promise((_, no) => setTimeout(() => no(none()), 300));
            sessionStorage.setItem("test.portGranted", "1");
            hub.plugged = true;
            return Promise.resolve(port);
        },
        addEventListener(type, cb) { on[type]?.push(cb); }, removeEventListener() {},
    } });
}

// -- The page ---------------------------------------------------------------

/**
 * @param {object} o
 *   origin    from startServer(SERVE_ROOT)
 *   serial    "idle" (default), "hub" or "none"
 *   saved     saved games already in this browser
 *   mode      "simple" (default) or "advanced"
 *   unlock    false leaves the magic code pop-up open
 *   web       true loads the real Google Fonts and the Icon Maker's two scripts
 *   viewport  default 1440x900
 *   esm       "blocked" or "hangs": the code editor's site refuses, or never answers
 *   ctx       a context to open another tab in
 *   pyodide   folder from pyodideDir(); without it the simulator cannot start
 */
export async function openApp(browser, o) {
    const ctx = o.ctx || await browser.newContext({ viewport: o.viewport || { width: 1440, height: 900 },
        deviceScaleFactor: 1, reducedMotion: "reduce" });
    const page = await ctx.newPage();
    const app = new App(page, o);
    page.on("pageerror", (e) => app.errors.push(e.message));

    const storage = { "wandcoder.uiMode": o.mode || "simple" };
    if (o.saved) storage["wandcoder.savedGames"] = JSON.stringify(o.saved);
    await page.addInitScript(installFakes, { serial: o.serial || "idle", games: HUB_GAMES,
        wands: NEARBY_WANDS, builtin: BUILTIN_GAMES.map((g) => g.slug), hostId: HOST_ID, storage });

    await page.route("**/*", async (route) => {
        const url = route.request().url();
        if (url.startsWith(o.origin)) {
            if (!url.split("?")[0].endsWith("/TeacherApp/js/app.js")) return route.continue();
            // The app object, for the few states no click reaches.
            const body = await readFile(join(SERVE_ROOT, "TeacherApp/js/app.js"), "utf8");
            return route.fulfill({ contentType: "text/javascript", body: `${body}\nwindow.__app = app;\n` });
        }
        if (url.includes("esm.sh/") && o.esm === "blocked") return route.abort();
        if (url.includes("esm.sh/") && o.esm === "hangs") return;
        if (url.includes("esm.sh/")) return route.fulfill({ contentType: "text/javascript", body: CM_STUB });
        if (url.includes("encrypted_key.txt")) return route.fulfill({ contentType: "text/plain", body: xorB64(FAKE_KEY, PASS) });
        if (url.startsWith("https://api.anthropic.com/v1/messages")) return app._answer(route);
        // Flasher's lists, from this repo. flasher: false is a site that does not answer.
        if (url.endsWith("/Flasher/js/devices.js") && o.flasher !== false) {
            return route.fulfill({ contentType: "text/javascript", headers: { "Access-Control-Allow-Origin": "*" },
                body: await readFile(FLASHER_LISTS, "utf8") });
        }
        if (o.web && REAL_WEB.test(url)) return route.continue();
        const py = url.match(/\/pyodide\/v[\d.]+\/full\/([^?]+)/);
        if (py && o.pyodide) {
            const file = join(o.pyodide, py[1]);
            if (existsSync(file)) {
                return route.fulfill({ contentType: MIME[extname(file)], body: await readFile(file),
                    headers: { "Access-Control-Allow-Origin": "*" } });
            }
        }
        return route.fulfill({ status: 204, body: "" });
    });
    await page.goto(o.origin + PAGE, { waitUntil: "load" });
    await page.waitForFunction(() => window.__app);
    if (o.unlock !== false) await app.unlock();
    return app;
}

export class App {
    constructor(page, opts) {
        this.page = page;
        this.opts = opts;
        this.errors = [];
        this.requests = [];
        /** Next answers: strings; null leaves the request waiting ("Thinking…"), false fails it;
         *  { text, stop } ends with that stop_reason, stop null with none. */
        this.replies = [];
        this.hub = {
            emit: (o) => page.evaluate((x) => window.__hub.emit(x), o),
            set: (o) => page.evaluate((x) => { Object.assign(window.__hub, x); }, o),
            sent: () => page.evaluate(() => window.__hub.log),
        };
    }

    async _answer(route) {
        const body = JSON.parse(route.request().postData());
        this.requests.push({ body, headers: route.request().headers() });
        const next = this.replies.length ? this.replies.shift() : "(no scripted reply)";
        const { text, stop } = next && typeof next === "object" ? next : { text: next };
        if (text === null) return;                       // left open on purpose
        if (text === false) return route.abort();        // the network failed
        if (body.stream === false) {
            return route.fulfill({ status: 200, contentType: "application/json",
                body: JSON.stringify({ content: [{ type: "text", text }], stop_reason: "end_turn" }) });
        }
        return route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(text, stop) });
    }

    /** Wait until #id is on screen (or, with shown=false, is not). */
    waitFor(id, shown = true) {
        return this.page.waitForSelector(`#${id}`, { state: shown ? "visible" : "hidden", timeout: 15000 });
    }

    async unlock(pass = PASS) {
        await this.page.fill("#modal-passphrase", pass);
        await this.page.click("#btn-modal-unlock");
        if (pass === PASS) await this.waitFor("modal-overlay", false);
        else await this.page.waitForFunction(() => document.getElementById("modal-error").textContent.trim());
    }

    /** From home (or wherever the app opened) to the New game screen. */
    async newGame() {
        if (await this.page.isVisible("#btn-scratch")) await this.page.click("#btn-scratch");
        await this.waitFor("view-workspace");
        await this.page.waitForSelector('[data-ng="interview"]');
    }

    /** Send a chat message and wait until its reply is in. */
    async send(text) {
        const n = this.requests.length;
        await this.page.fill("#user-input", text);
        await this.page.click("#btn-send");
        await this.waitRequests(n + 1);
    }

    /** Wait for request n, and for its answer unless it is held open. */
    async waitRequests(n) {
        const end = Date.now() + 10000;
        while (this.requests.length < n) {
            if (Date.now() > end) throw new Error(`the app made ${this.requests.length} requests, not ${n}`);
            await this.page.waitForTimeout(25);
        }
        await this.page.waitForTimeout(600);
    }

    /** New game, one message, and a finished Freeze dance in the workspace. */
    async freezeDanceChat(reply = {}) {
        await this.newGame();
        this.replies.push(freezeReply(reply));
        await this.send(FREEZE_ASK);
    }

    /** Open a saved game from My games by its place in the list. */
    async openSaved(i = 0) {
        await this.goHome();
        await this.page.click("#btn-saved");
        await this.waitFor("gallery-grid");
        await this.page.locator("#gallery-grid [data-open]").nth(i).click();
        await this.waitFor("view-workspace");
    }

    async goHome() {
        if (!await this.page.isVisible("#btn-saved")) await this.page.evaluate(() => window.__app.goHome());
        await this.waitFor("btn-saved");
    }

    /** Until the practice window has drawn a lit wand. */
    async simRunning() {
        const h = await this.page.waitForFunction(() => window.__simError
            || (window.__simFrame || []).some((p) => p[0] + p[1] + p[2] > 0), null, { timeout: 60000 });
        const got = await h.jsonValue();
        if (got !== true) throw new Error(`the simulator stopped: ${got}`);
    }

    async connectHub() {
        await this.openConnect();
        await this.page.click("#btn-connect-box");
        await this.waitFor("connect-overlay", false);
        await this.page.waitForFunction(() => window.__app.link?.state === "live", null, { timeout: 30000 });
    }

    async openConnect() {
        await this.visible("[data-connect-header]").click();
        await this.waitFor("connect-overlay");
    }

    /** "This game needs tags", GO written, on a hub that writes a tag when asked. */
    async openTagChecklist(tags = FREEZE_TAGS, written = { GO: 1 }) {
        await this.page.evaluate(async ([tags, written]) => {
            const nfc = await import("./js/nfc.js");
            window.__cards = [];
            nfc.setCardWriter({ write: async (tag) => { window.__cards.push(tag); }, cancel: () => window.__cards.push("cancel") });
            nfc.showTagChecklist({ title: "This game needs tags", tags, written })
                .then((r) => { window.__checklist = r.action; });
        }, [tags, written]);
        await this.waitFor("tag-checklist-overlay");
    }

    async openHubMenu() {
        await this.visible("[data-mode-pill]").click();
        await this.waitFor("controller-menu-overlay");
    }

    /** Each view has its own header; this is the one showing. */
    visible(selector) {
        return this.page.locator(selector).locator("visible=true").first();
    }

    async close() { await this.page.context().close(); }
}

/**
 * The pop-up is inside the window, nothing in it is cut off sideways, and
 * every button is on screen and gets its own click, with a long error message
 * at the bottom of the page. Lists that scroll by themselves are scrolled to it.
 */
export async function fits(page, id, { scrolls = false } = {}) {
    const why = await page.evaluate(({ id, scrolls }) => {
        const t = document.getElementById("toast");
        t.className = "toast error";
        t.textContent = "The teacher hub isn't answering. If it stays quiet, try Restart the teacher hub.";
        const card = document.querySelector(`#${id} .overlay-card`), r = card.getBoundingClientRect();
        const bad = [];
        if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) bad.push(`outside: ${r.left} ${r.top} ${r.right} ${r.bottom}`);
        if (card.scrollWidth > card.clientWidth) bad.push(`cut off sideways by ${card.scrollWidth - card.clientWidth}`);
        if (!scrolls && card.scrollHeight > card.clientHeight) bad.push(`scrolls by ${card.scrollHeight - card.clientHeight}`);
        const x = card.querySelector(".overlay-close-x"), xr = x.getBoundingClientRect();
        for (const b of card.querySelectorAll("button, input, a")) {
            const o = b.getBoundingClientRect();
            if (b !== x && o.width && o.left < xr.right && o.right > xr.left && o.top < xr.bottom - 0.5 && o.bottom > xr.top) bad.push(`the close button overlaps ${b.id || b.className}`);
            if (!b.getClientRects().length || b.disabled || b.closest("#tag-checklist-list")) continue;
            if (scrolls || b.closest(".dist-cards, .dist-replace, .box-library-list, .tm-games, .tm-tags, .play-games")) b.scrollIntoView({ block: "nearest" });
            const q = b.getBoundingClientRect();
            for (const y of [q.top + 3, q.top + q.height / 2, q.bottom - 3]) {
                const hit = document.elementFromPoint(q.left + q.width / 2, y);
                if (!b.contains(hit)) bad.push(`${b.id || b.className} is covered by ${hit?.id || hit?.className}`);
            }
        }
        t.className = "toast hidden";
        return bad;
    }, { id, scrolls });
    deepEqual(why, [], `${id} at ${page.viewportSize().width}x${page.viewportSize().height}`);
}
