/**
 * advanced_mode_test.mjs: the code drawer, Advanced mode and Developer mode by
 * real clicks and keys, then that every control can be reached at several
 * window sizes with the drawer, the logs and the Advanced controls open.
 *
 * Needs Playwright and Chromium. From ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/advanced_mode_test.mjs [--web] [--only WORDS] [--shots DIR]
 * --web loads the real fonts; without it the page uses the fallback ones.
 * The harness has no real code editor, so typing in it is not tested here.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import { startServer, openApp, pyodideDir, SERVE_ROOT, SAVED_GAMES, NEARBY_WANDS, SPLAT_GAME,
    displayGame, freezeReply } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const at = process.argv.indexOf("--shots");
const shots = at > 0 ? process.argv[at + 1] : null;
if (shots) mkdirSync(shots, { recursive: true });
const server = await startServer(SERVE_ROOT);
const pyodide = pyodideDir();
const browser = await chromium.launch();
const o = process.argv.indexOf("--only");
const only = o > 0 ? process.argv[o + 1] : null;
let failed = 0;

async function t(name, opts, fn) {
    if (only && !name.includes(only)) return;
    let app;
    try {
        app = await openApp(browser, { origin: server.origin, web: process.argv.includes("--web"), pyodide, ...opts });
        app.page.setDefaultTimeout(30000);
        await fn(app, app.page);
        assert.deepEqual(app.errors, [], "page errors");
        console.log(`ok   ${name}`);
    } catch (e) {
        failed++;
        console.log(`FAIL ${name}\n     ${e.message.split("\n").slice(0, 8).join("\n     ")}`);
    } finally {
        await app?.close();
    }
}

const focused = (page, sel) => page.waitForFunction((s) => document.activeElement?.matches(s), sel);
const version = (page, words) => page.waitForFunction((w) => document.getElementById("version-label").textContent === w, words);
const code = (page) => page.evaluate(async () => (await import("./js/editor.js")).getCode());
const width = (page) => page.locator("#code-drawer").evaluate((e) => e.getBoundingClientRect().width);
const height = (page) => page.locator("#serial-log-panel").evaluate((e) => e.getBoundingClientRect().height);
/** The main wand's own controls, not those of the wands in the all-devices view. */
const sim = (page, sel) => page.locator("#wand-sim wand-sim").first().locator(sel);
const ALL_KINDS = { extra: { icon: displayGame(["happy"]), splat: SPLAT_GAME } };

async function drag(page, sel, dx, dy) {
    const b = await page.locator(sel).boundingBox();
    const x = b.x + b.width / 2, y = b.y + b.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + dx, y + dy, { steps: 4 });
    await page.mouse.up();
}

/** More, then Advanced mode, then Developer mode. */
async function developer(app, page) {
    await app.visible("#btn-more").click();
    await page.click("#btn-dev-mode");
    await app.waitFor("serial-log-panel");
}

// -- Practice window's tags ---------------------------------------------------

/** Wait until the tag tray's chips, one list per group, are `want`. */
async function trayIs(page, want, host = "#wand-sim") {
    let got;
    for (let i = 0; i < 100; i++) {
        got = await page.locator(`${host} wand-sim .tag-tray`).first().evaluate((el) => {
            const out = [[]];
            for (const c of el.children) {
                if (c.matches(".tray-sep")) out.push([]);
                else if (c.matches(".tag-tile")) out.at(-1).push(c.textContent);
            }
            return out;
        });
        if (JSON.stringify(got) === JSON.stringify(want)) return;
        await page.waitForTimeout(100);
    }
    assert.deepEqual(got, want);
}

await t("practice tags: the chat's groups, kept with a saved game; none given is one group", {}, async (app, page) => {
    const groups = [["GO", "FREEZE"], ["red"]];
    await app.newGame();
    app.replies.push(freezeReply({ tags: ["GO", "red", "FREEZE", "RESET"] })
        + `\n[GAME_SETTINGS: ${JSON.stringify({ wands: 1, tag_groups: groups })}]`);
    await app.send("Make freeze dance.");
    await app.simRunning();
    await trayIs(page, [...groups, ["RESET"]]);
    assert.ok(!(await page.innerText("#view-workspace")).includes("tag_groups"));
    await page.click("#btn-save-game");
    app.replies.push(freezeReply({ tags: ["GO", "red", "FREEZE"] }));
    await app.send("No reset.");
    await trayIs(page, [["GO", "red", "FREEZE"]]);
    await page.evaluate(() => { window.__app.goHome(); });                 // asks about version 2
    await page.click("#btn-unsaved-discard");
    await app.openSaved(0);
    await trayIs(page, [...groups, ["RESET"]]);
});

for (const [id, want, first, said] of [
    ["cooking", [["tomato", "milk", "cheese", "flour", "egg", "butter", "sugar"], ["reset"]], "Added: tomato", "Recipe reset"],
    ["melody", [["note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high", "rest"],
        ["double_length", "halve_length"], ["backspace", "erase", "reset"]], "Note: note_c", "Melody erased"],
]) {
    await t(`practice tags: ${id} in its groups; reset sends the ${id} tag`, {}, async (app, page) => {
        await page.click("#btn-gallery");
        await page.locator(`[data-id="${id}"] [data-open]`).click();
        await app.simRunning();
        await trayIs(page, want, "#detail-sim");                          // loaded by name
        await page.click("#btn-remix");
        await trayIs(page, want);                                         // loaded as source
        await page.evaluate(() => { window.__simFrame = []; });           // the example's own preview drew these
        await app.simRunning();
        await page.evaluate(() => {
            window.__said = [];
            document.querySelector("#wand-sim").addEventListener("sim-log", (e) => window.__said.push(e.detail.text));
        });
        const hears = (w) => page.waitForFunction((x) => window.__said.some((s) => s.includes(x)), w);
        await sim(page, ".tag-tile").first().click();
        await hears(first);
        await sim(page, ".tag-tile").filter({ hasText: "reset" }).click();
        await hears(said);
    });
}

// -- Code drawer ------------------------------------------------------------

await t("drawer: opened from the chat, focus goes in and comes back", { pyodide: null }, async (app, page) => {
    await app.freezeDanceChat();
    await page.locator(".see-code").focus();
    await page.keyboard.press("Enter");
    await app.waitFor("code-drawer");
    await focused(page, "#drawer-title");
    await version(page, "v1/1");
    assert.ok(await page.isDisabled("#btn-prev") && await page.isDisabled("#btn-next"));
    await page.focus("#btn-close-code");
    await page.keyboard.press("Enter");
    await app.waitFor("code-drawer", false);
    await focused(page, ".see-code");
});

await t("drawer: versions, device tabs, download", { pyodide: null }, async (app, page) => {
    await app.freezeDanceChat(ALL_KINDS);
    await page.click(".see-code");
    await app.waitFor("code-drawer");
    for (const [role, words] of [["icon", "Matrix"], ["splat", "SPLATS_LOCAL"], ["wand", "def play"]]) {
        await page.click(`.device-tab[data-role="${role}"]`);
        await page.waitForSelector(`.device-tab.active[data-role="${role}"]`);
        if (role !== "icon") assert.ok((await code(page)).includes(words), role);
    }
    await page.click("#btn-close-code");
    app.replies.push(freezeReply({ tags: ["GO", "FREEZE"] }));
    await app.send("Only two tags please.");
    await page.click(".see-code >> nth=-1");
    await version(page, "v2/2");
    const second = await code(page);
    await page.click("#btn-prev");
    await version(page, "v1/2");
    assert.notEqual(await code(page), second);
    await page.focus("#btn-next");
    await page.keyboard.press("Enter");
    await version(page, "v2/2");
    assert.equal(await code(page), second);
    const [file] = await Promise.all([page.waitForEvent("download"), page.click("#btn-download")]);
    assert.match(file.suggestedFilename(), /\.py$/);
});

await t("drawer: drag and arrow keys change its width, and it is kept", { pyodide: null }, async (app, page) => {
    await app.freezeDanceChat();
    await page.click(".see-code");
    await app.waitFor("code-drawer");
    const start = await width(page);
    await drag(page, "#code-drawer-resizer", -120, 0);
    const wide = await width(page);
    assert.ok(Math.abs(wide - start - 120) <= 1, `${start} to ${wide}`);
    await page.focus("#code-drawer-resizer");
    await page.keyboard.press("ArrowRight");
    assert.ok(await width(page) < wide);
    assert.ok(Number(await page.evaluate(() => localStorage.getItem("wandcoder.codeDrawerWidth"))) > start);
});

// -- Header menu ------------------------------------------------------------

await t("More: Developer mode only in Advanced; Escape gives focus back", { pyodide: null }, async (app, page) => {
    await app.newGame();
    const more = app.visible("#btn-more");
    await more.click();
    assert.ok(!await page.isVisible("#btn-dev-mode"));
    await page.click("#btn-mode-gear");
    await page.waitForSelector("body.ui-advanced");
    if (!await page.isVisible("#more-panel")) await more.click();
    await page.focus("#btn-dev-mode");
    await page.keyboard.press("Escape");
    await app.waitFor("more-panel", false);
    await focused(page, "#btn-more");
});

// -- Advanced ---------------------------------------------------------------

await t("Advanced: code in the chat hides, shows and opens the drawer", { mode: "advanced", pyodide: null }, async (app, page) => {
    await app.freezeDanceChat();
    const pre = page.locator(".code-block-wrap pre").first();
    await pre.waitFor();
    await page.getByRole("button", { name: "Hide", exact: true }).first().click();
    await pre.waitFor({ state: "hidden" });
    await page.getByRole("button", { name: "Show", exact: true }).first().click();
    await pre.waitFor();
    await page.getByRole("button", { name: "View code" }).first().click();
    await focused(page, "#drawer-title");
    await page.click("#btn-close-code");
    await page.waitForFunction(() => document.activeElement?.textContent.trim() === "View code");
});

await t("Advanced: the wand's own controls", { mode: "advanced" }, async (app, page) => {
    await app.freezeDanceChat({ text: "Shake it.", extra: { wand: `import time
from nfc_reader import NfcReader

def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, set(["banana"]))
    while True:
        accel.read()
        tag, _uid = reader.read_command(timeout=20)
        if tag:
            print("tag", tag)
        msg_type, data, _mac = enow.poll()
        if msg_type:
            print("heard", msg_type, data)
        time.sleep_ms(50)
` } });
    await sim(page, '[data-act="shake"]').waitFor();
    await sim(page, '[data-el="status-text"]').filter({ hasText: "running" }).waitFor({ timeout: 60000 });
    // Keyboard on the shake slider changes its word.
    await sim(page, '[data-act="shake"]').focus();
    await page.keyboard.press("Home");
    assert.equal(await sim(page, '[data-el="shake-val"]').textContent(), "Gentle");
    await page.keyboard.press("End");
    assert.equal(await sim(page, '[data-el="shake-val"]').textContent(), "Intense");
    assert.deepEqual(await sim(page, ".axis-name").allTextContents(), ["X", "Y", "Z"]);
    await sim(page, ".axis-row").evaluate((e) => {
        const was = e.textContent;
        new MutationObserver(() => { window.__axesMoved ||= e.textContent !== was; })
            .observe(e, { subtree: true, childList: true, characterData: true });
    });
    await sim(page, '[data-move="flip"]').click();
    await page.waitForFunction(() => window.__axesMoved);
    for (const which of ["msg", "dials"]) {
        const b = sim(page, `[data-act="drawer-${which}"]`);
        assert.equal(await b.getAttribute("aria-expanded"), "false");
        await b.focus();
        await page.keyboard.press("Enter");
        assert.equal(await b.getAttribute("aria-expanded"), "true");
        await sim(page, `[data-el="drawer-${which}"]`).waitFor();
    }
    await sim(page, '[data-act="free-tag-input2"]').fill("banana");
    await sim(page, '[data-act="free-tag-send2"]').click();
    await sim(page, '[data-act="enow-input"]').fill("hello");
    await sim(page, '[data-act="enow-send"]').click();
    for (const dial of ["battery", "lux"]) {
        const d = sim(page, `[data-act="${dial}"]`), old = await d.inputValue();
        await d.focus();
        await page.keyboard.press("ArrowLeft");
        assert.notEqual(await d.inputValue(), old, dial);
    }
    for (const words of ["tag banana", "hello"]) {
        await page.waitForFunction((w) => document.getElementById("sim-log-text").textContent.includes(w), words);
    }
    await sim(page, '[data-act="restart"]').click();
    await sim(page, '[data-el="status-text"]').filter({ hasText: "running" }).waitFor({ timeout: 60000 });
});

await t("Advanced: a device the game has no code for can be picked and sent to", {
    mode: "advanced", serial: "hub", saved: SAVED_GAMES(), pyodide: null }, async (app, page) => {
    const remote = { mac: "A0:B7:65:AA:00:01", kind: "paper_remote", battery: 90, rssi: -50, cls: NEARBY_WANDS[0].cls, v: "0.2.0" };
    await page.addLocatorHandler(page.locator("sim-room").getByRole("button", { name: "Got it" }), (b) => b.dispatchEvent("click"));
    await app.hub.set({ games: [], active: null, wands: [remote] });
    await app.openSaved(0);
    await app.connectHub();
    for (const b of ["btn-send-box", "btn-send-confirm", "btn-send-distribute"]) {
        await app.waitFor(b);
        await page.click(`#${b}`);
    }
    const box = page.locator(`#dist-cards [data-mac="${remote.mac}"] .dist-check`);
    await box.click();
    await page.waitForSelector(`[data-mac="${remote.mac}"].sel`);
    await page.click("#btn-dist-send");
    await page.waitForFunction((m) => window.__hub.log.some((c) => c.cmd === "fleet.distribute" && c.macs.includes(m)), remote.mac);
});

// -- Developer --------------------------------------------------------------

await t("Developer: three logs, Copy, resize", { mode: "advanced", serial: "hub", pyodide: null }, async (app, page) => {
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: server.origin });
    await app.newGame();
    assert.ok(!await page.isVisible("#serial-log-panel"));
    await developer(app, page);
    await app.connectHub();
    for (const log of ["sim", "radio", "serial"]) {
        await page.click(`.log-tab[data-log="${log}"]`);
        await page.waitForSelector(`#serial-log-panel.open .log-pane.active[data-log="${log}"]`);
        assert.equal(await page.isVisible("#btn-copy-log"), log === "serial");
    }
    await page.waitForFunction(() => /identity|identify/.test(document.getElementById("serial-log-text").textContent));
    await page.click("#btn-copy-log");
    await page.waitForFunction(() => document.getElementById("toast").textContent === "Serial log copied");
    assert.match(await page.evaluate(() => navigator.clipboard.readText()), /identi/);
    const was = await height(page);
    await drag(page, "#serial-log-resizer", 0, -80);
    const tall = await height(page);
    assert.ok(Math.abs(tall - was - 80) <= 2, `${was} to ${tall}`);
    await page.focus("#serial-log-resizer");
    await page.keyboard.press("ArrowDown");
    assert.ok(await height(page) < tall);
    // The page ends where the logs start.
    await page.waitForFunction(() => {
        const view = document.getElementById("view-workspace").getBoundingClientRect();
        return Math.abs(view.bottom - document.getElementById("serial-log-panel").getBoundingClientRect().top) <= 1;
    });
    await page.click('.log-tab[data-log="serial"]');
    await page.waitForSelector("#serial-log-panel:not(.open)");
    // Text on the logs and on the code: at least 4.5:1.
    const low = await page.evaluate(() => {
        const lum = (c) => c.map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
            .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
        const probe = document.body.appendChild(document.createElement("i"));
        const rgb = (v) => { probe.style.color = v; return getComputedStyle(probe).color.match(/[\d.]+/g).slice(0, 3).map(Number); };
        const pairs = ["text", "keyword", "string", "comment", "number", "function", "literal"].map((n) => [`var(--code-${n})`, "var(--code-bg)"]);
        const panel = getComputedStyle(document.getElementById("serial-log-panel"));
        pairs.push([panel.color, panel.backgroundColor], [getComputedStyle(document.getElementById("serial-log-preview")).color, "#fff"]);
        return pairs.map(([a, b]) => {
            const [x, y] = [lum(rgb(a)), lum(rgb(b))].sort((p, q) => q - p);
            return [a, (x + 0.05) / (y + 0.05)];
        }).filter(([, r]) => r < 4.5);
    });
    assert.deepEqual(low, []);
});

// -- Pop-ups ----------------------------------------------------------------

await t("a simulator pop-up over the tabs: one click still opens Icons", { pyodide: null }, async (app, page) => {
    await app.freezeDanceChat();
    await page.waitForSelector("#wand-sim wand-sim[overlay]");
    const b = await page.locator("#btn-icons-view").boundingBox();
    await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
    await page.waitForSelector('#btn-icons-view[aria-selected="true"]');
    await page.waitForSelector("#wand-sim wand-sim[overlay]", { state: "detached" });
});

for (const mode of ["simple", "advanced"]) {
    await t(`${mode}: the practice window's pop-up is full size on a phone, and centered`, {
        mode, viewport: { width: 390, height: 844 } }, async (app, page) => {
        await app.freezeDanceChat(ALL_KINDS);
        await app.simRunning();
        await page.evaluate(() => window.__app._sim.showOverlay("game-over"));
        const again = page.locator("#wand-sim").getByRole("button", { name: /Play again/ });
        const b = await again.boundingBox();
        assert.ok(b.height >= 44, `button ${b.height}`);
        const card = await page.locator("#wand-sim .ov-card").first().boundingBox();
        assert.ok(Math.abs(card.x + card.width / 2 - 195) <= 1, `card at ${card.x}`);
        await page.locator("#wand-sim").getByRole("button", { name: "Close", exact: true }).click();
        await page.locator("#wand-sim [data-el=open]").click();
        const x = await page.locator("#wand-sim [data-el=close]").boundingBox();
        assert.ok(x.width >= 44 && x.height >= 44 && x.x + x.width <= 390, JSON.stringify(x));
        await page.locator("#wand-sim [data-el=close]").click();
    });
}

await t("Advanced: the detail preview and its pop-up are centered", { mode: "advanced", saved: SAVED_GAMES() }, async (app, page) => {
    await page.click("#btn-gallery");
    await page.locator("#gallery-grid [data-open]").first().click();
    await page.waitForFunction(() => window.__app._detailSim);
    await page.evaluate(() => window.__app._detailSim.showOverlay("game-over"));
    const off = await page.waitForFunction(() => {
        const box = document.getElementById("detail-preview").getBoundingClientRect();
        const wand = window.__app._detailSim.shadowRoot.querySelector("wand-sim");
        const card = wand.shadowRoot.querySelector(".ov-card");
        if (!card) return null;
        const mid = (r) => r.left + r.width / 2;
        return [wand, card].map((e) => Math.abs(mid(e.getBoundingClientRect()) - mid(box)));
    });
    for (const d of await off.jsonValue()) assert.ok(d <= 1, `off by ${d}`);
});

for (const [w, h] of [[390, 844], [768, 1024]]) {
    await t(`${w}x${h}: a long chat scrolls in its own box, the message box stays in the window`, {
        mode: "advanced", viewport: { width: w, height: h } }, async (app, page) => {
        // No scrollIntoView here: this is what the window shows by itself.
        const shown = (sel) => page.waitForFunction((sel) => {
            const r = document.querySelector(sel).getBoundingClientRect();
            return r.top >= 0 && r.bottom <= innerHeight && document.querySelector(".ws-body").scrollTop === 0;
        }, sel);
        await app.newGame();
        await shown("#user-input");
        await app.freezeDanceChat();
        await app.simRunning();
        await shown("#user-input");
        app.replies.push(Array(40).fill("A paragraph of a long answer.").join("\n\n"));
        await app.send("Tell me more.");
        await page.waitForFunction(() => {
            const c = document.getElementById("chat-box");
            return c.scrollHeight > 2 * c.clientHeight && c.scrollTop + c.clientHeight >= c.scrollHeight - 2;
        });
        await shown("#user-input");
        await shown("#btn-send");
    });
}

for (const [w, h] of [[390, 844], [820, 600], [1440, 900]]) {
    await t(`${w}x${h}: the tallest logs leave the drawer room for the code, also in a shorter window`, {
        mode: "advanced", viewport: { width: w, height: h } }, async (app, page) => {
        await app.freezeDanceChat();
        await app.simRunning();
        await developer(app, page);
        await page.click('.log-tab[data-log="serial"]');
        await page.focus("#serial-log-resizer");
        for (let i = 0; i < 20; i++) await page.keyboard.press("ArrowUp");
        const alone = await height(page);
        assert.ok(alone > h * 0.6, `logs ${alone}`);
        await page.getByRole("button", { name: "View code" }).last().dispatchEvent("click");
        await app.waitFor("code-drawer");
        const room = () => page.waitForFunction(() => {
            const code = document.getElementById("code-editor-container").getBoundingClientRect();
            const logs = document.getElementById("serial-log-panel").getBoundingClientRect();
            return code.height >= 200 && code.bottom <= logs.top;
        });
        await room();
        await page.setViewportSize({ width: w, height: 600 });
        await room();
        // The first arrow press already makes the logs shorter.
        const was = await height(page);
        await page.focus("#serial-log-resizer");
        await page.keyboard.press("ArrowDown");
        assert.ok(await height(page) < was);
    });
}

// -- Everything open, at several sizes --------------------------------------

/** Each control, scrolled to, is inside the window and gets a click at its middle. */
const unreachable = (page, selectors) => page.evaluate((selectors) => {
    const all = [];
    (function walk(root) {
        for (const e of root.querySelectorAll("*")) { all.push(e); if (e.shadowRoot) walk(e.shadowRoot); }
    })(document);
    const inside = (e, box) => { for (let n = e; n; n = n.parentNode || n.host) if (n === box) return true; return false; };
    const bad = [];
    for (const s of selectors) {
        const e = all.find((x) => x.matches(s) && x.checkVisibility() && x.getClientRects().length);
        if (!e) { bad.push(`${s}: not shown`); continue; }
        e.scrollIntoView({ block: "center", inline: "nearest" });
        const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
        let hit = document.elementFromPoint(x, y);
        while (hit?.shadowRoot?.elementFromPoint(x, y) && hit.shadowRoot.elementFromPoint(x, y) !== hit) hit = hit.shadowRoot.elementFromPoint(x, y);
        if (r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1) bad.push(`${s}: outside ${[r.left, r.top, r.right, r.bottom].map(Math.round)}`);
        else if (!hit || !inside(hit, e)) bad.push(`${s}: covered by ${hit?.id || hit?.className || hit?.tagName}`);
    }
    return bad;
}, selectors);

const LOGS = ['.log-tab[data-log="serial"]', '.log-tab[data-log="sim"]', '.log-tab[data-log="radio"]', "#btn-copy-log", "#serial-log-resizer"];
const DRAWER = ["#btn-prev", "#btn-next", "#btn-download", "#btn-close-code", "#code-drawer-resizer", "#code-editor-container",
    '.device-tab[data-role="wand"]', '.device-tab[data-role="icon"]', '.device-tab[data-role="splat"]'];
const PAGE = ["#btn-more", "#btn-send-box", ".code-action-btn", "#user-input", "#btn-send", "#btn-sim-view", "#btn-icons-view",
    '[data-act="mute"]', '[data-act="restart"]', '[data-act="free-tag-input2"]', '[data-act="free-tag-send2"]',
    '[data-act="enow-input"]', '[data-act="enow-send"]', '[data-act="battery"]', '[data-act="lux"]',
    '[data-act="drawer-msg"]', '[data-act="drawer-dials"]', '[data-el="open"]'];

for (const [w, h] of [[390, 844], [820, 600], [820, 1180], [1440, 600], [1440, 900], [1920, 1080]]) {
    await t(`${w}x${h}: all reachable with the drawer, logs and Advanced controls open`, {
        mode: "advanced", viewport: { width: w, height: h } }, async (app, page) => {
        await app.freezeDanceChat(ALL_KINDS);
        await app.simRunning();
        await developer(app, page);
        await page.click('.log-tab[data-log="serial"]');
        for (const d of ["msg", "dials"]) await sim(page, `[data-act="drawer-${d}"]`).click();
        await page.getByRole("button", { name: "View code" }).last().click();
        await app.waitFor("code-drawer");
        if (shots) await page.screenshot({ path: join(shots, `all-open-${w}x${h}.png`) });
        assert.deepEqual(await unreachable(page, [...LOGS, ...DRAWER]), []);
        await page.click("#btn-close-code");
        assert.deepEqual(await unreachable(page, [...LOGS, ...PAGE]), []);
        if (shots) await page.screenshot({ path: join(shots, `logs-${w}x${h}.png`) });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no sideways scroll");
    });
}

// -- The standalone Simulator page ------------------------------------------

await t("standalone Simulator: Advanced controls and the display fit from 320 to 900", {}, async (app, page) => {
    await page.goto(`${server.origin}/Simulator/index.html?game=goalrace`);
    await page.locator(".display-dev .rm").waitFor();
    for (const width of [320, 390, 480, 520, 560, 900]) {
        await page.setViewportSize({ width, height: 900 });
        assert.deepEqual(await unreachable(page, [".display-dev .rm", ".display-dev .min-btn", '[data-act="restart"]',
            '[data-act="drawer-msg"]', '[data-act="drawer-dials"]']), [], `${width}`);
        const body = await page.locator(".display-body").evaluate((e) => e.getBoundingClientRect().width);
        assert.ok(body >= 177.5, `${width}: the display is ${body} wide, so its picture is cut off`);
    }
});

await browser.close();
server.close();
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
