/**
 * board_pairs.mjs: compare today's app with the ChatBroadcast 2.0 boards.
 *
 * For each board it puts the real app into the same state (app_harness.mjs),
 * takes both pictures at 1440x900 and measures every text and box on both
 * sides. Written to OUT/BOARD/:
 *   app.png  board.png
 *   pair.png     both, labelled, side by side
 *   diff.png     red: pixels that differ. Numbered frames: the worst
 *                mismatches in numbers.txt (magenta on both sides, blue only
 *                on the board, orange only in the app)
 *   numbers.txt  mismatches worst first, then texts and boxes on one side
 *   numbers.json the same, for scripts
 * and OUT/summary.txt with one line per board.
 *
 * Text is matched by its words, boxes by the words inside them (then by
 * place). SAME_TEXT lists wording that differs from the board by decision;
 * those still match and are measured.
 *
 * To add a screen: write a driver and name it in DRIVERS. A driver opens the
 * app, reaches the state by element ids, and returns it. A board whose driver
 * is null prints "no driver".
 *
 * The boards folder is not in this repo. It holds *.dc.html, support.js and _blob/.
 *
 * Needs Playwright (global install is fine), Chromium, internet access for
 * Google Fonts and the Icon Maker's scripts and, the first time, npm for the
 * simulator's Python runtime. From ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/board_pairs.mjs --boards DIR --out DIR [--only NAME,NAME]
 * All boards take about 5 minutes. Exits 1 on a page error, a simulator
 * error, a driver that fails or fonts that did not load.
 * Mismatches alone exit 0.
 */
import { readdirSync, mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { createRequire } from "node:module";
import { STARTER_IDEAS, drawStarterIdeas } from "../js/starterIdeas.js";
import { startServer, openApp, pyodideDir, SERVE_ROOT, SAVED_GAMES, SPLAT_GAME,
    FREEZE_TAGS, FREEZE_ANSWER, freezeDance, displayGame, iconsGame, freezeReply } from "./app_harness.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const SIZE = { width: 1440, height: 900 };
const arg = (name) => {
    const i = process.argv.indexOf(name);
    return i >= 0 ? process.argv[i + 1] : null;
};

/** Decided wording: board text -> what the app may say instead. */
const SAME_TEXT = {
    "Send to Box →": ["Send to teacher hub →"],
    "Restart the Box": ["Restart the teacher hub"],
    "Choose your Box or Dial…": ["Choose your teacher hub…"],
    "Flasher will open with": ["In Flasher, pick"],
    "Matches your Box": ["Matches your teacher hub"],
};

// -- Drivers ----------------------------------------------------------------

/** Replaced in main(): opens a fresh app with these options. */
let open;

const NEW_GAME_IDEAS = ["What can the wand show on its lights?",
    "Every wand glows a different color when the button is pressed",
    "Show a whale on the big display when someone shakes a wand"];

/** A seed that makes the app draw the board's three starter ideas, or 0. */
function ideaSeed() {
    const texts = (x) => [x.label, x.text, x.prompt].filter(Boolean);
    for (let seed = 1; seed < 200000; seed++) {
        const drawn = drawStarterIdeas(mulberry(seed));
        if (drawn.every((x, i) => texts(x).includes(NEW_GAME_IDEAS[i]))) return seed;
    }
    return 0;
}

/** The generator __seed() installs in the page. */
function mulberry(a) {
    return () => {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

async function home(o) {
    const app = await open(o);
    await app.goHome();
    return app;
}

async function newGame() {
    const app = await home();
    const seed = ideaSeed();
    if (seed) await app.page.evaluate((n) => window.__seed(n), seed);
    await app.newGame();
    return app;
}

/** Freeze dance after one chat, with the wand lit in the practice window. */
async function workspace({ reply, ...o } = {}) {
    const app = await home(o);
    await app.freezeDanceChat(reply);
    await app.simRunning();
    return app;
}

/** The workspace with a teacher hub plugged in. */
async function connected(o) {
    const app = await workspace({ serial: "hub", ...o });
    await app.connectHub();
    await app.waitFor("toast", false);
    return app;
}

async function hubLibrary(o) {
    const app = await connected(o);
    await app.openHubMenu();
    await app.page.click("#btn-ctl-games");
    await app.page.waitForSelector("#box-library-list li");
    return app;
}

/** The send button is off until a hub is connected, so it is here (the board's header shows no hub). */
async function sendConfirm() {
    const app = await connected({ reply: { tags: ["GO", "FREEZE"] } });
    await app.page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
    return app;
}

/** Connected, with nothing of the same name on the hub, and Send pressed. */
async function sendGame(hub = {}) {
    const app = await connected({ reply: { tags: ["GO", "FREEZE"] } });
    await app.hub.set({ games: [], active: null, ...hub });
    await app.page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
    await app.page.click("#btn-send-confirm");
    return app;
}

async function sendDevices() {
    const app = await sendGame();
    await app.waitFor("btn-send-distribute");
    await app.page.click("#btn-send-distribute");
    await app.waitFor("distribute-overlay");
    await app.page.waitForSelector("#dist-cards [data-mac]");
    await app.page.waitForTimeout(300);
    return app;
}

async function makeTags() {
    const app = await connected();
    await app.hub.set({ games: [{ slug: "freeze_dance", name: "Freeze dance", pulls: 12, tags: FREEZE_TAGS }] });
    await app.openHubMenu();
    await app.page.click("#btn-ctl-tags");
    await app.page.locator('#tm-body [data-game="freeze_dance"]').click();
    for (const t of ["DANCE", "RESET"]) await app.page.locator(`#tm-body [data-label="${t}"]`).uncheck();
    return app;
}

/** The Icons tab of a game whose display file names `icons`, my_sun open. */
async function iconsTab(icons, openName = "my_sun") {
    const app = await open({ saved: [iconsGame(icons)] });
    await app.openSaved();
    await app.waitFor("btn-icons-view");
    await app.page.click("#btn-icons-view");
    await app.page.waitForFunction(() => document.getElementById("icon-maker-frame").contentWindow?.iconMaker?.getState().hasIcon,
        null, { timeout: 30000 });
    if (openName) await app.page.click(`#icons-list [data-name="${openName}"]`);
    await app.page.waitForTimeout(500);
    return app;
}
const BOARD_ICONS = ["music", "snowflake", "my_sun", "dance_floor"];

/** The Editor board's sun, uploaded as a photo through the host's file input. */
const BOARD_SUN = ".......oo.........ooo..oo..ooo....ooo......ooo....ooo......ooo.......yyyyyy.........yyyyyyyy........yyyyyyyy....oo..yyyyyyyy..oooo..yyyyyyyy..oo....yyyyyyyy........yyyyyyyy.........yyyyyy.......ooo......ooo....ooo......ooo....ooo..oo..ooo.........oo.......";
async function withPhoto(icons = BOARD_ICONS) {
    const app = await iconsTab(icons);
    const url = await app.page.evaluate((sun) => {
        const c = Object.assign(document.createElement("canvas"), { width: 512, height: 512 });
        const g = c.getContext("2d");
        [...sun].forEach((k, i) => {
            if (k === ".") return;
            g.fillStyle = k === "o" ? "#ff8400" : "#ffc800";
            g.fillRect((i % 16) * 32, Math.floor(i / 16) * 32, 32, 32);
        });
        return c.toDataURL("image/png");
    }, BOARD_SUN);
    await app.page.setInputFiles("#icon-file-input",
        { name: "my_sun.png", mimeType: "image/png", buffer: Buffer.from(url.split(",")[1], "base64") });
    app.maker = app.page.frames().find((f) => f.url().includes("embed=1"));
    await app.maker.waitForSelector("#cropBtn");
    await app.page.waitForTimeout(500);
    await app.maker.click('[data-tool="pencil"]');
    await app.maker.locator("[data-swatch]").nth(0).click();
    return app;
}

/** The tags the practice window boards draw. */
const SIM_TAGS = ["GO", "FREEZE", "DANCE", "RESET", "orange", "pink"];
/** Freeze dance as those boards draw it: the wand reads its accelerometer too. */
const simWand = () => freezeDance(SIM_TAGS).replace("button =", "accel.read()\n    button =");
/** The settings line that asks for more Splats or wands. */
const simText = (settings) => `${FREEZE_ANSWER}\n[GAME_SETTINGS: ${JSON.stringify(settings)}]`;

/** Every board except HomeAppText, in the plan's groups. null: no driver yet. */
const DRIVERS = {
    // Home and galleries
    Main: () => home(),
    NewGame: newGame,
    GalleryMine: async () => {
        const app = await home({ saved: SAVED_GAMES() });
        await app.page.click("#btn-saved");
        await app.page.locator("#gallery-grid [data-more]").first().click();
        return app;
    },
    GalleryExamples: async () => {
        const app = await home();
        await app.page.click("#btn-gallery");
        await app.page.waitForSelector("#gallery-grid [data-open]");
        return app;
    },
    GameDetail: async () => {
        // With a teacher hub, as drawn: without one "Use as-is" is off.
        const app = await open({ serial: "hub" });
        await app.newGame();
        await app.connectHub();
        await app.goHome();
        await app.page.click("#btn-gallery");
        await app.page.locator('#gallery-grid [data-id="freezedance"] [data-open]').click();
        await app.waitFor("btn-remix");
        await app.simRunning().catch(() => {});       // the preview may stay unlit
        return app;
    },

    // Workspace
    Workspace: () => workspace(),
    WorkspaceMenu: async () => {
        const app = await workspace();
        app.replies.push(freezeReply({ text: "Changed it. Wands now turn pink when the music stops.",
            choices: ["Make the freeze longer", "Add a sound"] }));
        await app.send("Can the wands turn pink instead of white?");
        await app.page.click("#btn-more");
        await app.waitFor("more-panel");
        return app;
    },
    WorkspaceInterview: async () => {
        const app = await newGame();
        await app.page.click('[data-ng="interview"]');
        app.replies.push(null);
        await app.send("Freeze dance");
        return app;
    },
    WorkspaceGuided: async () => {
        // Nothing in the app opens this yet.
        const app = await newGame();
        await app.page.evaluate(() => window.__app.startGuidedMode());
        await app.page.locator("#chat-box button", { hasText: "Just wands" }).click();
        return app;
    },
    NoSerialBanner: () => workspace({ serial: "none" }),

    // Practice window
    SimPanel: () => workspace({ reply: { tags: SIM_TAGS, text: simText({ wands: 2 }), extra: { wand: simWand() } } }),
    SimWandDisplay: async () => {
        const app = await workspace({ reply: { tags: SIM_TAGS, extra: { wand: simWand(), icon: displayGame(["happy"]) } } });
        await app.waitFor("btn-icons-view");
        await app.page.waitForTimeout(3000);          // the display starts after the wand
        return app;
    },
    SimSplats: async () => {
        const app = await workspace({ reply: { tags: SIM_TAGS, text: simText({ splats: 2 }),
            extra: { wand: simWand(), splat: SPLAT_GAME } } });
        await app.page.waitForTimeout(3000);
        return app;
    },
    SimAllWands: async () => {
        const app = await workspace({ reply: { text: simText({ wands: 3 }),
            extra: { icon: displayGame(["happy"]) } } });
        await app.page.waitForTimeout(2000);
        await app.page.locator('#preview-panel [data-el="open"]').click();
        await app.page.locator('dialog.all-wands [data-el="add"]').click();
        await app.page.locator(".wand-card .min-btn").nth(3).click();
        await app.page.waitForTimeout(12000);         // every wand starts its own Pyodide
        return app;
    },
    SimWelcome: async () => {
        const app = await workspace();
        await app.page.evaluate(() => document.getElementById("wand-sim").showOverlay("welcome"));
        return app;
    },
    SimGameOver: async () => {
        const app = await workspace();
        await app.page.evaluate(() => document.getElementById("wand-sim").showOverlay("game-over"));
        return app;
    },
    SimPaused: async () => {
        const app = await workspace();
        await app.page.evaluate(() => {               // as when the tab is hidden
            Object.defineProperty(document, "hidden", { configurable: true, value: true });
            document.dispatchEvent(new Event("visibilitychange"));
        });
        return app;
    },
    SimCantSimulate: async () => {
        const app = await workspace();
        await app.page.evaluate(() => document.getElementById("wand-sim").showOverlay("cant-simulate"));
        return app;
    },

    // Icons tab
    IconsEmpty: async () => {
        const app = await iconsTab([], null);
        const maker = app.page.frames().find((f) => f.url().includes("embed=1"));
        await maker.click('[data-tool="pencil"]');
        await maker.click('[data-swatch][title="Use black"]');
        return app;
    },
    IconsEditor: () => withPhoto(),
    IconsMenu: async () => {
        const app = await withPhoto();
        await app.page.click("#btn-icon-more");
        await app.waitFor("icon-more-panel");
        return app;
    },
    IconsSaved: async () => {
        const app = await withPhoto(BOARD_ICONS.slice(0, 3));
        await app.page.click("#btn-icon-save");
        await app.waitFor("toast");
        return app;
    },
    IconsAdjust: async () => {
        const app = await DRIVERS.IconsMenu();
        await app.page.click("#btn-icon-adjust");
        await app.page.mouse.click(5, 5);             // closes the menu
        return app;
    },
    IconsBrushColour: async () => {
        const app = await withPhoto();
        await app.maker.click("#brushColor");
        await app.page.waitForTimeout(600);
        return app;
    },
    IconsCrop: async () => {
        const app = await withPhoto();
        await app.maker.click("#cropBtn");
        await app.maker.waitForSelector(".cropper-view-box");
        await app.page.waitForTimeout(600);
        return app;
    },
    PopOpenIcon: async () => {
        const app = await iconsTab(BOARD_ICONS);
        await app.page.click("#btn-icon-import");
        await app.waitFor("icon-samples-overlay");
        return app;
    },

    // Pop-ups
    PopWelcome: () => open({ unlock: false }),
    PopWelcomeError: async () => {
        const app = await open({ unlock: false, serial: "none" });
        await app.unlock("wrongcode");
        return app;
    },
    PopConnect: async () => {
        const app = await workspace();
        await app.openConnect();
        return app;
    },
    PopUnsaved: async () => {
        const app = await workspace();
        await app.page.click("#btn-new-game");
        await app.waitFor("unsaved-overlay");
        return app;
    },
    PopToasts: async () => {
        // The board stacks three messages. No click shows the "Sent!" one, so it
        // is unhidden here to measure how it is drawn.
        const app = await workspace();
        await app.openConnect();
        await app.page.click("#btn-connect-box");
        await app.waitFor("connect-toast");
        await app.page.evaluate(() => document.getElementById("btn-save-game").click());
        await app.page.evaluate(() => document.getElementById("sent-banner").classList.remove("hidden"));
        await app.waitFor("toast");
        return app;
    },
    PopConfirm: async () => {
        const app = await hubLibrary();
        await app.page.click("#btn-box-lib-clear");
        await app.waitFor("confirm-overlay");
        return app;
    },
    PopTeacherHub: async () => {
        const app = await connected();
        await app.openHubMenu();
        return app;
    },
    PopBoxLibrary: async () => {
        const app = await hubLibrary();
        await app.page.locator('#box-library-list [title="Which tags are written?"]').first().click();
        await app.page.locator('#box-library-list [title^="Delete"]').nth(2).click();
        return app;
    },
    PopSendConfirm: () => sendConfirm(),
    PopSending: async () => {
        const app = await sendGame({ stall: "file.end" });
        await app.waitFor("send-sending");
        await app.page.waitForTimeout(300);
        return app;
    },
    PopSent: async () => {
        const app = await sendGame();
        await app.waitFor("send-confirm-success");
        return app;
    },
    PopSendDevices: sendDevices,
    PopSendDevicesRunning: async () => {
        const app = await sendDevices();
        await app.page.locator('#dist-cards [data-mac="A0:B7:65:55:AB:10"] input').check();
        await app.page.click("#btn-dist-send");
        await app.hub.emit({ type: "dist_progress", mac: "A0:B7:65:3F:A2:1C", ok: true });
        await app.hub.emit({ type: "dist_progress", mac: "A0:B7:65:91:C0:D4", ok: null });
        return app;
    },
    PopMakeTagsPick: makeTags,
    PopMakeTagsStep: async () => {
        const app = await makeTags();
        await app.page.click('#tm-foot [data-act="start"]');
        await app.page.waitForTimeout(200);           // the hub's own "waiting" comes first
        await app.hub.emit({ type: "tag_write", label: "GO", state: "written" });
        await app.page.click('#tm-foot [data-act="next"]');
        await app.page.waitForTimeout(200);
        return app;
    },
    PopTagChecklist: async () => {
        // No click opens this one, so the app's own function is called.
        const app = await workspace();
        await app.openTagChecklist();
        return app;
    },
    PopFirmwareUpdate: async () => {
        const app = await sendDevices();
        await app.page.click('[data-mac="A0:B7:65:07:E2:F9"] button.dist-badge');
        await app.page.waitForSelector("#fw-picks:not(.hidden)");
        return app;
    },
};

// -- Measuring --------------------------------------------------------------

/**
 * Runs in the page: every visible text run and every box, with its styles.
 * Walks open shadow roots and same-origin frames. A text run is the text
 * inside one non-inline element. `behind`: something else is drawn over it.
 */
function measure() {
    const texts = [], boxes = [];
    const round = (n) => Math.round(n * 10) / 10;
    const clean = (s) => s.replace(/\s+/g, " ").trim();
    const parent = (e) => e.parentElement || e.getRootNode().host || null;
    const inside = (a, b) => { for (let e = a; e; e = parent(e)) if (e === b) return true; return false; };
    const vw = innerWidth, vh = innerHeight;

    function topAt(doc, x, y) {
        let e = doc.elementFromPoint(x, y);
        while (e?.shadowRoot) {
            const deeper = e.shadowRoot.elementFromPoint(x, y);
            if (!deeper || deeper === e) break;
            e = deeper;
        }
        return e;
    }
    function alpha(el) {
        let a = 1;
        for (let e = el; e; e = parent(e)) a *= Number(getComputedStyle(e).opacity);
        return a;
    }
    function shown(el, r, dx, dy) {
        if (r.width < 1 || r.height < 1) return false;
        if (r.right + dx <= 0 || r.bottom + dy <= 0 || r.left + dx >= vw || r.top + dy >= vh) return false;
        if (getComputedStyle(el).visibility !== "visible" || alpha(el) < 0.05) return false;
        for (let e = el; e; e = parent(e)) {               // scrolled or clipped away, or for screen readers
            if (getComputedStyle(e).overflow === "visible" || getComputedStyle(e).display === "inline") continue;
            const c = e.getBoundingClientRect();
            if (c.width < 2 || c.height < 2) return false;
            if (r.right <= c.left || r.left >= c.right || r.bottom <= c.top || r.top >= c.bottom) return false;
        }
        return true;
    }
    function behind(doc, el, r) {
        if (el.closest("[inert]")) return true;
        const top = topAt(doc, Math.min(Math.max(r.left + r.width / 2, 0), doc.defaultView.innerWidth - 1),
            Math.min(Math.max(r.top + r.height / 2, 0), doc.defaultView.innerHeight - 1));
        return !!top && !inside(top, el) && !inside(el, top);
    }
    const place = (r, dx, dy) => ({ x: round(r.left + dx), y: round(r.top + dy), w: round(r.width), h: round(r.height) });

    function addText(doc, el, text, r, dx, dy, pseudo) {
        const s = getComputedStyle(el);
        const p = pseudo ? getComputedStyle(el, pseudo) : s;
        texts.push({ text, ...place(r, dx, dy), family: s.fontFamily.split(",")[0].replace(/["']/g, "").trim(),
            size: parseFloat(s.fontSize), weight: s.fontWeight, line: s.lineHeight === "normal" ? "normal" : parseFloat(s.lineHeight),
            color: p.color, behind: behind(doc, el, r) });
    }

    function visit(root, doc, dx, dy) {
        const groups = new Map();
        for (const el of root.querySelectorAll("*")) {
            if (/^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT|HEAD|TITLE|LINK|META)$/.test(el.tagName)) continue;
            const s = getComputedStyle(el);
            if (s.display === "none") continue;
            const r = el.getBoundingClientRect();
            if (!(el instanceof doc.defaultView.SVGElement)) box(el, s, r, doc, dx, dy);
            if (el.shadowRoot) visit(el.shadowRoot, doc, dx, dy);
            if (el.tagName === "IFRAME" && shown(el, r, dx, dy)) {
                try { if (el.contentDocument?.body) visit(el.contentDocument, el.contentDocument, dx + r.left, dy + r.top); } catch { /* another origin */ }
                continue;
            }
            if (/^(INPUT|TEXTAREA)$/.test(el.tagName)) {
                if (/^(checkbox|radio|file|hidden|range|color)$/.test(el.type) || !shown(el, r, dx, dy)) continue;
                const t = clean(el.value ? (el.type === "password" ? "•".repeat(el.value.length) : el.value) : el.placeholder || "");
                if (t) addText(doc, el, t, r, dx, dy, el.value ? null : "::placeholder");
                continue;
            }
            for (const n of el.childNodes) {
                if (n.nodeType !== 3 || !clean(n.data)) continue;
                let host = el;
                while (parent(host) && getComputedStyle(host).display.startsWith("inline")
                    && getComputedStyle(host).display === "inline") host = parent(host);
                if (!groups.has(host)) groups.set(host, []);
                groups.get(host).push(n);
            }
        }
        for (const [host, nodes] of groups) {
            const range = doc.createRange();
            range.setStart(nodes[0], 0);
            range.setEnd(nodes.at(-1), nodes.at(-1).data.length);
            const r = range.getBoundingClientRect();
            const el = nodes[0].parentElement;
            if (!shown(el, r, dx, dy)) continue;
            let text = nodes.map((n) => n.data).join(" ");
            if (getComputedStyle(el).textTransform === "uppercase") text = text.toUpperCase();
            addText(doc, el, clean(text), r, dx, dy);
        }
    }

    function box(el, s, r, doc, dx, dy) {
        const clear = (c) => /^(transparent|rgba\(.*, 0\))$/.test(c);
        const side = (k) => (s[`border${k}Style`] === "none" ? 0 : parseFloat(s[`border${k}Width`]));
        const border = ["Top", "Right", "Bottom", "Left"].map(side);
        const control = /^(BUTTON|INPUT|TEXTAREA)$/.test(el.tagName);
        const painted = !clear(s.backgroundColor) || s.backgroundImage !== "none" || s.boxShadow !== "none" || border.some(Boolean);
        if (!control && !painted) return;
        if (r.width < 12 || r.height < 12 || !shown(el, r, dx, dy)) return;
        if (!control && !el.childNodes.length && el.parentElement?.childElementCount >= 20) return;   // one LED of a grid
        const line = border.findIndex(Boolean);
        const name = ["Top", "Right", "Bottom", "Left"][line];
        // A button with a picture only goes by its spoken name.
        const words = clean(el.innerText || el.placeholder || "");
        const spoken = control ? el.getAttribute("aria-label") || el.title || "" : "";
        boxes.push({ text: /[a-z0-9]/i.test(words) ? words.slice(0, 200) : spoken, words: /[a-z0-9]/i.test(words), control, id: el.id || "", ...place(r, dx, dy),
            background: s.backgroundImage !== "none" ? s.backgroundImage.slice(0, 160) : clear(s.backgroundColor) ? "none" : s.backgroundColor,
            border: line < 0 ? "none" : `${border.join(" ")} ${s[`border${name}Style`]} ${s[`border${name}Color`]}`,
            radius: Math.min(parseFloat(s.borderTopLeftRadius) || 0, 999), shadow: s.boxShadow,
            padding: [s.paddingTop, s.paddingRight, s.paddingBottom, s.paddingLeft].map(parseFloat).join(" "),
            behind: behind(doc, el, r) });
    }

    // Clicks pass through some layers; the eye does not.
    const roots = [document];
    for (const e of document.querySelectorAll("*")) if (e.shadowRoot) roots.push(e.shadowRoot);
    const sheets = roots.map((x) => {
        const st = document.createElement("style");
        st.textContent = "*{pointer-events:auto!important}";
        (x.head || x).appendChild(st);
        return st;
    });
    visit(document, document, 0, 0);
    sheets.forEach((s) => s.remove());
    // A wrapper that repaints its parent's color in the same place shows nothing.
    const plain = (b) => !b.control && b.border === "none" && b.shadow === "none";
    const seen = boxes.filter((b, i) => !(plain(b) && boxes.slice(0, i).some((a) => plain(a) && a.background === b.background
        && a.radius === b.radius && a.behind === b.behind && a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h)));
    return { texts, boxes: seen, fonts: [...new Set([...document.fonts].filter((f) => f.status === "loaded")
        .map((f) => f.family.replace(/["']/g, "")))] };
}

// -- Comparing --------------------------------------------------------------

const key = (s) => s.toLowerCase().replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/\s+/g, " ").trim();
const SAME = new Map(Object.entries(SAME_TEXT).flatMap(([b, apps]) => apps.map((a) => [key(a), key(b)])));
/** The app's words, put the board's way where the difference is decided. */
const boardKey = (s) => {
    let k = key(s);
    for (const [a, b] of SAME) k = k.replaceAll(a, b);
    return k;
};
const far = (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y) + (a.behind === b.behind ? 0 : 5000);

/** Pair items with equal keys, nearest first. */
function pairUp(apps, boards, keyA, keyB) {
    const all = [];
    apps.forEach((a, i) => boards.forEach((b, j) => {
        if (keyA(a) && keyA(a) === keyB(b)) all.push([far(a, b), i, j]);
    }));
    all.sort((p, q) => p[0] - q[0]);
    const usedA = new Set(), usedB = new Set(), pairs = [];
    for (const [, i, j] of all) {
        if (usedA.has(i) || usedB.has(j)) continue;
        usedA.add(i); usedB.add(j);
        pairs.push([apps[i], boards[j]]);
    }
    return { pairs, appOnly: apps.filter((_, i) => !usedA.has(i)), boardOnly: boards.filter((_, j) => !usedB.has(j)) };
}

function overlap(a, b) {
    const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    if (w <= 0 || h <= 0) return 0;
    return (w * h) / (a.w * a.h + b.w * b.h - w * h);
}

function colorGap(a, b) {
    const p = (c) => (c.match(/[\d.]+/g) || []).slice(0, 4).map(Number);
    const [x, y] = [p(a), p(b)];
    if (x.length < 3 || y.length < 3) return a === b ? 0 : 100;
    const [xa, ya] = [x[3] ?? 1, y[3] ?? 1];
    return Math.abs(x[0] - y[0]) + Math.abs(x[1] - y[1]) + Math.abs(x[2] - y[2]) + Math.abs(xa - ya) * 255;
}

/** Differences of one pair as [property, app, board, weight]. Positions within 1px pass. */
function differences(a, b, isText) {
    const out = [];
    const add = (prop, weight) => { if (weight > 0) out.push([prop, a[prop], b[prop], weight]); };
    if (isText) {
        add("family", a.family.toLowerCase() === b.family.toLowerCase() ? 0 : 40);
        add("size", Math.abs(a.size - b.size) >= 0.25 ? 5 + 5 * Math.abs(a.size - b.size) : 0);
        add("weight", Math.abs(a.weight - b.weight) / 10);
        add("line", a.line === b.line ? 0 : a.line === "normal" || b.line === "normal" ? 3
            : Math.abs(a.line - b.line) > 0.5 ? 2 + Math.abs(a.line - b.line) : 0);
        add("color", Math.min(colorGap(a.color, b.color) / 4, 40));
        if (a.text !== b.text && !SAME.has(key(a.text))) add("text", 3);
    } else {
        const plain = (v) => v === "none" || /^rgba?\(/.test(v);
        add("background", a.background === b.background ? 0
            : plain(a.background) && plain(b.background) && a.background !== "none" && b.background !== "none"
                ? Math.min(colorGap(a.background, b.background) / 4, 40) : 40);
        add("border", a.border === b.border ? 0 : a.border === "none" || b.border === "none" ? 20 : 10);
        add("radius", Math.min(Math.abs(Math.min(a.radius, a.h / 2) - Math.min(b.radius, b.h / 2)), 20));
        add("shadow", a.shadow === b.shadow ? 0 : 15);
        // An icon is centered in its box, so padding that leaves the size alone does not show.
        const iconOnly = !a.words && !b.words && Math.abs(a.w - b.w) <= 1 && Math.abs(a.h - b.h) <= 1;
        add("padding", a.padding === b.padding || iconOnly ? 0
            : Math.min(a.padding.split(" ").reduce((n, v, i) => n + Math.abs(v - b.padding.split(" ")[i]), 0) / 4, 15));
    }
    for (const k of ["x", "y", "w", "h"]) add(k, Math.abs(a[k] - b[k]) > 1 ? Math.min(Math.abs(a[k] - b[k]) / 4, 25) : 0);
    return out;
}

function compare(app, board) {
    const t = pairUp(app.texts, board.texts, (a) => boardKey(a.text), (b) => key(b.text));
    // Boxes: the same words inside, then whatever covers the same place.
    const b = pairUp(app.boxes, board.boxes, (a) => a.text && `${boardKey(a.text)}|${a.control}`, (x) => x.text && `${key(x.text)}|${x.control}`);
    const near = [];
    b.appOnly.forEach((a, i) => b.boardOnly.forEach((x, j) => {
        const o = Math.round(overlap(a, x) * 100);
        const gap = differences(a, x, false).reduce((n, d) => n + d[3], 0);
        if (o > 40 && a.behind === x.behind) near.push([o, i, j, gap]);
    }));
    near.sort((p, q) => q[0] - p[0] || p[3] - q[3]);       // same place: the one that looks closest
    const ua = new Set(), ub = new Set();
    for (const [, i, j] of near) {
        if (ua.has(i) || ub.has(j)) continue;
        ua.add(i); ub.add(j);
        b.pairs.push([b.appOnly[i], b.boardOnly[j]]);
    }
    b.appOnly = b.appOnly.filter((_, i) => !ua.has(i));
    b.boardOnly = b.boardOnly.filter((_, j) => !ub.has(j));

    const rows = [];
    for (const [kind, { pairs }] of [["text", t], ["box", b]]) {
        for (const [a, x] of pairs) {
            const diffs = differences(a, x, kind === "text");
            if (!diffs.length) continue;
            const back = a.behind && x.behind;
            // What sits behind a pop-up counts for less than the pop-up.
            const score = diffs.reduce((n, d) => n + d[3], 0) * (back ? 0.2 : 1);
            rows.push({ kind, name: x.text || a.id || "(no words)", behind: back, score: Math.round(score),
                diffs: diffs.map(([prop, av, bv]) => ({ prop, app: av, board: bv })),
                app: { x: a.x, y: a.y, w: a.w, h: a.h }, board: { x: x.x, y: x.y, w: x.w, h: x.h } });
        }
    }
    rows.sort((p, q) => q.score - p.score);
    const front = (l) => l.slice().sort((p, q) => p.behind - q.behind || p.y - q.y || p.x - q.x);
    const count = { texts: t.pairs.length, textMismatches: rows.filter((r) => r.kind === "text").length,
        boxes: b.pairs.length, boxMismatches: rows.filter((r) => r.kind === "box").length,
        textOnlyApp: t.appOnly.length, textOnlyBoard: t.boardOnly.length,
        boxOnlyApp: b.appOnly.length, boxOnlyBoard: b.boardOnly.length };
    return { count, mismatches: rows, textOnlyBoard: front(t.boardOnly), textOnlyApp: front(t.appOnly),
        boxOnlyBoard: front(b.boardOnly), boxOnlyApp: front(b.appOnly) };
}

const short = (s, n = 60) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

function countLine(c) {
    return `texts ${c.texts} matched, ${c.textMismatches} differ, only on board ${c.textOnlyBoard}, only in app ${c.textOnlyApp}; `
        + `boxes ${c.boxes} matched, ${c.boxMismatches} differ, only on board ${c.boxOnlyBoard}, only in app ${c.boxOnlyApp}`;
}

function report(name, r) {
    const at = (o) => `(${o.x}, ${o.y}, ${o.w} x ${o.h})`;
    const back = (o) => (o.behind ? "  [behind]" : "");
    const out = [`${name}: ${countLine(r.count)}`, "", "Mismatches, worst first (score, then app -> board):"];
    r.mismatches.forEach((m, i) => {
        out.push(`${String(i + 1).padStart(3)}. ${String(m.score).padStart(3)}  ${m.kind}  "${short(m.name)}"${back(m)}`);
        for (const d of m.diffs) out.push(`             ${d.prop.padEnd(10)} ${d.app} -> ${d.board}`);
    });
    for (const [title, list, box] of [["Text only on the board", r.textOnlyBoard], ["Text only in the app", r.textOnlyApp],
        ["Boxes only on the board", r.boxOnlyBoard, true], ["Boxes only in the app", r.boxOnlyApp, true]]) {
        out.push("", `${title}: ${list.length}`);
        for (const o of list) {
            out.push(`     "${short(o.text)}" ${at(o)}${back(o)}`
                + (box ? `  bg ${short(o.background, 40)}; border ${o.border}; radius ${o.radius}${o.id ? `; #${o.id}` : ""}`
                    : `  ${o.family} ${o.size}px ${o.weight} ${o.color}`));
        }
    }
    return `${out.join("\n")}\n`;
}

// -- Pictures ---------------------------------------------------------------

/** Runs in a blank page: draws pair.png and diff.png on canvases. */
async function draw({ appPng, boardPng, name, marks, W, H }) {
    const load = async (b64) => {
        const i = new Image();
        i.src = `data:image/png;base64,${b64}`;
        await i.decode();
        return i;
    };
    const [a, b] = [await load(appPng), await load(boardPng)];
    const canvas = (w, h) => Object.assign(document.createElement("canvas"), { width: w, height: h });
    const png = (c) => c.toDataURL("image/png").split(",")[1];

    const pair = canvas(W * 2 + 16, H + 40);
    let g = pair.getContext("2d");
    g.fillStyle = "#222"; g.fillRect(0, 0, pair.width, pair.height);
    g.drawImage(a, 0, 40); g.drawImage(b, W + 16, 40);
    g.font = "bold 22px sans-serif"; g.fillStyle = "#fff";
    g.fillText(`APP today: ${name}`, 12, 28); g.fillText(`BOARD: ${name}`, W + 28, 28);

    const pixels = (img) => {
        const c = canvas(W, H).getContext("2d", { willReadFrequently: true });
        c.drawImage(img, 0, 0);
        return c.getImageData(0, 0, W, H);
    };
    const pa = pixels(a), pb = pixels(b);
    let differ = 0;
    for (let i = 0; i < pa.data.length; i += 4) {
        const d = Math.max(Math.abs(pa.data[i] - pb.data[i]), Math.abs(pa.data[i + 1] - pb.data[i + 1]), Math.abs(pa.data[i + 2] - pb.data[i + 2]));
        const grey = 200 + ((pb.data[i] + pb.data[i + 1] + pb.data[i + 2]) / 3) * 0.2;
        if (d > 16) differ++;
        const red = d > 16 ? 0.35 + Math.min(d / 255, 1) * 0.65 : 0;
        pb.data[i] = grey * (1 - red) + 225 * red;
        pb.data[i + 1] = grey * (1 - red) + 40 * red;
        pb.data[i + 2] = grey * (1 - red) + 40 * red;
    }
    const diff = canvas(W, H);
    g = diff.getContext("2d");
    g.putImageData(pb, 0, 0);
    g.font = "bold 12px sans-serif";
    for (const m of marks) {
        g.strokeStyle = m.color; g.lineWidth = 2;
        g.strokeRect(m.x, m.y, m.w, m.h);
        if (!m.label) continue;
        g.fillStyle = m.color; g.fillRect(m.x, m.y - 14, 8 + 8 * m.label.length, 15);
        g.fillStyle = "#fff"; g.fillText(m.label, m.x + 4, m.y - 2);
    }
    return { pair: png(pair), diff: png(diff), percent: Math.round((differ / (W * H)) * 1000) / 10 };
}

function marksFor(r) {
    return [
        ...r.textOnlyBoard.filter((o) => !o.behind).map((o) => ({ ...o, color: "#1463d8" })),
        ...r.textOnlyApp.filter((o) => !o.behind).map((o) => ({ ...o, color: "#e07b00" })),
        ...r.mismatches.slice(0, 12).map((m, i) => ({ ...m.board, color: "#c2189b", label: String(i + 1) })),
    ].map(({ x, y, w, h, color, label }) => ({ x, y, w, h, color, label }));
}

// -- Run --------------------------------------------------------------------

async function settle(page) {
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(400);
}

async function main() {
    const boards = arg("--boards") && resolve(arg("--boards"));
    const outDir = arg("--out") && resolve(arg("--out"));
    if (!boards || !outDir) {
        console.error("usage: node tools/board_pairs.mjs --boards DIR --out DIR [--only NAME,NAME]");
        return 2;
    }
    const found = readdirSync(boards).filter((f) => f.endsWith(".dc.html")).map((f) => f.replace(".dc.html", ""))
        .filter((n) => n !== "HomeAppText");
    const only = arg("--only")?.split(",").map((s) => s.trim()).filter(Boolean);
    const unknown = (only || []).filter((n) => !(n in DRIVERS));
    if (unknown.length) {
        console.error(`not in the board table: ${unknown.join(", ")}`);
        return 2;
    }
    const names = only || [...new Set([...Object.keys(DRIVERS), ...found])];

    mkdirSync(outDir, { recursive: true });
    const appServer = await startServer(SERVE_ROOT);
    const boardServer = await startServer(boards, "image/png");       // _blob files have no extension
    const pyodide = pyodideDir();
    const browser = await chromium.launch();
    const summary = [];
    const failed = [];
    const say = (line) => { summary.push(line); console.log(line); };

    for (const name of names) {
        const bad = [];
        if (!found.includes(name)) { failed.push(name); say(`${name}: board file missing`); continue; }
        if (!DRIVERS[name]) { say(`${name}: no driver`); continue; }
        const dir = join(outDir, name);
        mkdirSync(dir, { recursive: true });
        const opened = [];
        open = async (o = {}) => {
            const app = await openApp(browser, { origin: appServer.origin, web: true, pyodide, ...o });
            opened.push(app);
            return app;
        };
        let board;
        try {
            let app;
            try {
                app = await DRIVERS[name]();
            } catch (e) {
                bad.push(`driver failed: ${e.message.split("\n")[0]}`);
                app = opened.at(-1);                       // show how far it got
            }
            if (!app) throw new Error(bad.join("; ") || "the app did not open");
            await app.page.mouse.move(0, 0);
            await settle(app.page);
            const appPng = await app.page.screenshot({ path: join(dir, "app.png") });
            const a = await app.page.evaluate(measure);
            for (const o of opened) bad.push(...o.errors.map((e) => `page error (app): ${e}`));
            const simError = await app.page.evaluate(() => window.__simError);
            if (simError) bad.push(`simulator error: ${simError}`);

            board = await browser.newContext({ viewport: SIZE, deviceScaleFactor: 1, reducedMotion: "reduce" });
            const bp = await board.newPage();
            bp.on("pageerror", (e) => bad.push(`page error (board): ${e.message}`));
            await bp.goto(`${boardServer.origin}/${name}.dc.html`, { waitUntil: "networkidle" });
            await settle(bp);
            const boardPng = await bp.screenshot({ path: join(dir, "board.png") });
            const b = await bp.evaluate(measure);
            for (const [side, m] of [["app", a], ["board", b]]) {
                if (!m.fonts.includes("Nunito")) bad.push(`Google Fonts did not load (${side})`);
            }

            const r = compare(a, b);
            const blank = await board.newPage();
            const pics = await blank.evaluate(draw, { appPng: appPng.toString("base64"), boardPng: boardPng.toString("base64"),
                name, marks: marksFor(r), W: SIZE.width, H: SIZE.height });
            writeFileSync(join(dir, "pair.png"), Buffer.from(pics.pair, "base64"));
            writeFileSync(join(dir, "diff.png"), Buffer.from(pics.diff, "base64"));
            r.count.pixels = pics.percent;
            writeFileSync(join(dir, "numbers.txt"), report(name, r));
            writeFileSync(join(dir, "numbers.json"), `${JSON.stringify({ board: name, errors: bad, ...r }, null, 1)}\n`);
            say(`${name}: ${countLine(r.count)}; ${pics.percent}% of pixels differ`);
            for (const m of r.mismatches.slice(0, only ? 15 : 3)) {
                console.log(`   ${String(m.score).padStart(3)} ${m.kind} "${short(m.name, 40)}"${m.behind ? " [behind]" : ""}: `
                    + m.diffs.map((d) => `${d.prop} ${short(String(d.app), 50)} -> ${short(String(d.board), 50)}`).join("; "));
            }
        } catch (e) {
            bad.push(e.message.split("\n")[0]);
        }
        for (const line of bad) say(`${name}: ERROR ${line}`);
        if (bad.length) failed.push(name);
        for (const a of opened) await a.close();
        await board?.close();
    }

    const without = names.filter((n) => found.includes(n) && !DRIVERS[n]);
    say(`\n${names.length} boards: ${names.length - without.length - failed.length} compared, ${failed.length} with errors`
        + `${failed.length ? ` (${failed.join(", ")})` : ""}, ${without.length} with no driver${without.length ? ` (${without.join(", ")})` : ""}`);
    writeFileSync(join(outDir, "summary.txt"), `${summary.join("\n")}\n`);
    await browser.close();
    appServer.close();
    boardServer.close();
    return failed.length ? 1 : 0;
}

process.exit(await main());
