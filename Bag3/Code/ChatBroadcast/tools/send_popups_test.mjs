#!/usr/bin/env node
/**
 * send_popups_test.mjs: the pop-ups between "Connect" and "Choose devices",
 * with real clicks and keys against a pretend teacher hub (app_harness.mjs):
 * connecting (also canceled, nothing found, wrong device), name and code
 * problems, replacing a game, sending, a cable pulled while sending, sent,
 * and the tag checklist. Then every pop-up at several window sizes: it fits,
 * and no message covers its buttons. No hardware is involved.
 *
 * Run from ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/send_popups_test.mjs [--shots DIR]
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { startServer, openApp, SERVE_ROOT, SAVED_GAMES, SPLAT_GAME, displayGame } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const at = process.argv.indexOf("--shots");
const shots = at > 0 ? process.argv[at + 1] : null;
if (shots) mkdirSync(shots, { recursive: true });
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

async function t(name, opts, fn) {
    let app;
    try {
        app = await openApp(browser, { origin: server.origin, saved: SAVED_GAMES(), serial: "hub", web: !!shots, ...opts });
        app.page.setDefaultTimeout(30000);
        // Without its simulator download, the practice window opens a pop-up of its own over the page.
        await app.page.addLocatorHandler(app.page.locator("sim-room").getByRole("button", { name: "Got it" }), (b) => b.dispatchEvent("click"));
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

const text = async (page, sel) => (await page.locator(sel).innerText()).trim();
const open = (page, id) => page.locator(`#${id}`).isVisible();
/** Wait until sel shows words that match. */
const says = (page, sel, words) => page.locator(sel).filter({ hasText: words, visible: true }).waitFor();
const toastSays = (page, words) => says(page, "#toast", words);
const linkIs = (page, state) => page.waitForFunction((s) => window.__app.link.state === s, state, { timeout: 30000 });
/** Freeze dance, connected to a hub that has no games unless told. */
async function ready(app, games = []) {
    await app.hub.set({ games, active: null });
    await app.openSaved(0);
    await app.connectHub();
}
async function form(app) {
    await app.page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
}
const files = async (app) => (await app.hub.sent()).filter((c) => c.cmd === "file.begin").map((c) => c.path);
/** The pop-up's name for screen readers. */
const sendName = (page) => page.getAttribute("#send-confirm-overlay .overlay-card", "aria-label");
/** Errors are drawn in the same orange as their warning icon. */
const orange = async (page, id) => assert.equal(
    await page.evaluate((x) => getComputedStyle(document.getElementById(x)).color, id), "rgb(180, 81, 15)", `${id} color`);
const focusInside = (page, id) => page.evaluate((x) => document.getElementById(x).contains(document.activeElement), id);

// -- What did you plug in? --------------------------------------------------

await t("connect: Not now and X close it, and focus goes back", {}, async (app, page) => {
    await app.newGame();
    for (const how of ["#btn-connect-cancel", "#btn-connect-close-x"]) {
        await app.openConnect();
        assert.ok(await focusInside(page, "connect-overlay"));
        assert.ok(!await open(page, "btn-connect-wand"), "Wand is for Advanced mode");
        await page.click(how);
        await app.waitFor("connect-overlay", false);
        assert.ok(await page.evaluate(() => document.activeElement.matches("[data-connect-header]")), "focus is back on Connect");
        assert.equal(await page.evaluate(() => window.__hub.opens), 0);
    }
});

await t("connect: by keyboard; the hub answers", {}, async (app, page) => {
    await app.newGame();
    await app.openConnect();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement.id), "btn-connect-box");
    await page.keyboard.press("Enter");
    await app.waitFor("connect-overlay", false);
    await linkIs(page, "live");
});

await t("connect: nothing picked says so in the pop-up; the next try clears it", {}, async (app, page) => {
    await app.newGame();
    await app.openConnect();
    await app.hub.set({ pickFails: true });
    await page.click("#btn-connect-box");
    await says(page, "#connect-error", "Couldn't find a teacher hub — check the cable.");
    await orange(page, "connect-error");
    await linkIs(page, "idle");
    await app.hub.set({ pickFails: false });
    await page.click("#btn-connect-box");
    await linkIs(page, "live");
    assert.equal(await page.locator("#connect-error").textContent(), "");
});

await t("connect: the message while choosing leaves Not now working", { serial: "idle" }, async (app, page) => {
    await app.newGame();
    await app.openConnect();
    await page.click("#btn-connect-box");
    await app.waitFor("connect-toast");
    await page.click("#btn-connect-cancel");
    await app.waitFor("connect-overlay", false);
    await app.waitFor("connect-toast", false);
});

await t("connect: a wrong device is named as such", {}, async (app, page) => {
    await app.newGame();
    await app.hub.set({ stall: "identify" });
    await app.openConnect();
    await page.click("#btn-connect-box");
    await linkIs(page, "waiting");
    await toastSays(page, "Connected — waking up the teacher hub…");
    await page.evaluate(() => window.__hub.emit({ type: "identity", device: "something_else" }));
    await toastSays(page, "That device isn't a teacher hub");
    await linkIs(page, "wrong");
});

await t("connect: Advanced mode shows the Wand tile, and it connects", { mode: "advanced" }, async (app, page) => {
    await app.newGame();
    await app.openConnect();
    await page.click("#btn-connect-wand");
    await app.waitFor("connect-overlay", false);
    assert.equal(await page.evaluate(() => window.__app.device.kind), "wand");
});

// -- Name and check ---------------------------------------------------------

await t("name and check: Not yet and X send nothing; needs are listed", {}, async (app, page) => {
    await ready(app);
    for (const how of ["#btn-send-cancel", "#btn-send-close-x"]) {
        await form(app);
        assert.equal(await page.inputValue("#send-game-name"), "Freeze dance");
        assert.equal(await text(page, "#send-need-label"), "To play you need");
        assert.equal(await text(page, "#send-requirements li >> nth=0"), "Wand");
        await page.click(how);
        await app.waitFor("send-confirm-overlay", false);
    }
    assert.deepEqual(await files(app), []);
});

await t("name problems stop the send, in the pop-up only", {}, async (app, page) => {
    await ready(app);
    await form(app);
    for (const [name, words] of [["???", "no letters or numbers"], ["x_icon", "reserved"]]) {
        await page.fill("#send-game-name", name);
        await page.click("#btn-send-confirm");
        await says(page, "#send-name-error", words);
        assert.equal(await page.getAttribute("#send-game-name", "aria-invalid"), "true");
        assert.ok(!(await page.locator("#toast").isVisible() && /reserved|letters/.test(await text(page, "#toast"))));
        await orange(page, "send-name-error");
        await page.fill("#send-game-name", "Good name");
        assert.equal(await page.getAttribute("#send-game-name", "aria-invalid"), "false", "a new name clears the mark");
        assert.ok(!await open(page, "send-name-error"), "and the words");
    }
    assert.deepEqual(await files(app), []);
});

await t("a name already on the hub asks; a new name takes the question back; Replace sends", {}, async (app, page) => {
    await ready(app, [{ slug: "freeze_dance", name: "Freeze dance", pulls: 0, tags: [] }]);
    await form(app);
    const ask = async () => {
        await page.click("#btn-send-confirm");
        await says(page, "#send-name-error", '"Freeze dance" is already on the teacher hub. Click Replace to overwrite it, or change the name.');
        assert.equal(await text(page, "#btn-send-confirm"), "Replace existing game");
    };
    await ask();
    await page.fill("#send-game-name", "Freeze dance 2");
    assert.equal(await text(page, "#btn-send-confirm"), "Send");
    assert.ok(!await open(page, "send-name-error"));
    await page.fill("#send-game-name", "Freeze dance");
    await ask();
    assert.deepEqual(await files(app), []);
    await page.click("#btn-send-confirm");
    await app.waitFor("send-confirm-success");
    assert.ok((await files(app)).includes("/flash/games/freeze_dance.py"));
});

const broken = { ...SAVED_GAMES()[0], code: "def play(nfc):\n    pass\n" };
await t("a code problem stops the send with its words in the pop-up", { saved: [broken] }, async (app, page) => {
    await ready(app);
    await form(app);
    await page.click("#btn-send-confirm");
    await says(page, "#send-name-error", /play/);
    assert.equal(await page.getAttribute("#send-game-name", "aria-invalid"), "false", "the name is fine");
    assert.ok(await open(page, "btn-send-confirm"), "Send is back");
    assert.equal(await sendName(page), "Send game");
    await page.fill("#send-game-name", "Other name");
    assert.ok(await open(page, "send-name-error"), "a new name does not fix the code");
    assert.deepEqual(await files(app), []);
    await linkIs(page, "live");
});

const noIcon = { ...SAVED_GAMES()[0], roleCode: { icon: displayGame(["no_such_icon"]) } };
await t("a display game with a missing icon is stopped", { saved: [noIcon] }, async (app, page) => {
    await ready(app);
    await form(app);
    await page.click("#btn-send-confirm");
    await says(page, "#send-name-error", "The display game asks for icons that do not exist: no_such_icon.");
    assert.deepEqual(await files(app), []);
});

const splatOnly = { ...SAVED_GAMES()[0], code: "", roleCode: { splat: SPLAT_GAME } };
await t("a game with no wand code points to a teacher hub", { saved: [splatOnly], mode: "advanced" }, async (app, page) => {
    await app.openSaved(0);
    await app.openConnect();
    await page.click("#btn-connect-wand");
    await app.waitFor("connect-overlay", false);
    await page.evaluate(() => window.__app.setLinkState("live"));   // the pretend hub does not talk like a wand
    await form(app);
    await page.click("#btn-send-confirm");
    await says(page, "#send-name-error",
        "This game has no wand code, so it cannot be installed on a wand. Send it to a teacher hub instead.");
});

await t("the hub goes away while naming: Send asks to connect, then comes back to the name", {}, async (app, page) => {
    await ready(app);
    await form(app);
    await page.evaluate(() => window.__hub.unplug());
    await linkIs(page, "lost");
    await page.click("#btn-send-confirm");
    await app.waitFor("connect-overlay");
    assert.ok(!await open(page, "send-confirm-overlay"));
    await page.click("#btn-connect-box");
    await app.waitFor("btn-send-confirm");
    assert.equal(await page.inputValue("#send-game-name"), "Freeze dance");
});

// -- Sending and sent -------------------------------------------------------

await t("sending, sent, then Choose devices", {}, async (app, page) => {
    await ready(app);
    await app.hub.set({ stall: "file.end" });
    await form(app);
    await page.focus("#btn-send-confirm");
    await page.keyboard.press("Enter");
    await app.waitFor("send-sending");
    assert.equal(await text(page, "#sending-title"), "Sending…");
    assert.equal(await sendName(page), "Sending…");
    assert.match(await text(page, "#sending-label"), /^\d+%$/);
    assert.ok(await focusInside(page, "send-confirm-overlay"), "focus stays in the pop-up");
    assert.equal(await page.locator("#send-sending button:enabled").count(), 0);
    await page.evaluate(() => {
        window.__hub.stall = null;
        window.__hub.emit({ type: "ok", id: window.__hub.log.at(-1).id });
    });
    await app.waitFor("send-confirm-success");
    assert.equal(await text(page, "#send-success-title"), "Sent!");
    assert.equal(await sendName(page), "Sent!");
    assert.ok(!await open(page, "send-success-note"));
    assert.ok(await focusInside(page, "send-confirm-overlay"), "focus stays in the pop-up");
    await page.click("#btn-send-distribute");
    await app.waitFor("distribute-overlay");
    await page.waitForSelector("#dist-cards [data-mac]");
    assert.ok(!await open(page, "send-confirm-overlay"));
});

await t("Done for now and X close the Sent screen", {}, async (app, page) => {
    await ready(app);
    for (const [name, how] of [["Freeze one", "#btn-send-done"], ["Freeze two", "#btn-send-close-x"]]) {
        await form(app);
        await page.fill("#send-game-name", name);
        await page.click("#btn-send-confirm");
        await app.waitFor("send-confirm-success");
        await page.click(how);
        await app.waitFor("send-confirm-overlay", false);
        assert.ok(!await open(page, "distribute-overlay"));
        await linkIs(page, "live");
    }
});

await t("the cable pulled while sending: the form is back with the reason", {}, async (app, page) => {
    await ready(app);
    await app.hub.set({ stall: "file.end" });
    await form(app);
    await page.click("#btn-send-confirm");
    await app.waitFor("send-sending");
    await page.evaluate(() => window.__hub.unplug());
    await toastSays(page, "disconnected — check the cable.");
    await app.waitFor("send-name-error");
    assert.ok(await text(page, "#send-name-error"));
    assert.ok(await page.isEnabled("#btn-send-confirm"));
    assert.ok(await focusInside(page, "send-confirm-overlay"));
    await linkIs(page, "lost");
});

await t("X while sending only closes the pop-up; a failure then shows as a message", {}, async (app, page) => {
    await ready(app);
    await app.hub.set({ stall: "file.end" });
    await form(app);
    await page.click("#btn-send-confirm");
    await app.waitFor("send-sending");
    await page.click("#btn-send-close-x");
    await app.waitFor("send-confirm-overlay", false);
    await page.evaluate(() => window.__hub.emit({ type: "error", id: window.__hub.log.at(-1).id, err: "disk_full", msg: "disk full" }));
    await app.page.waitForSelector("#toast.error");
    assert.ok(!await open(page, "send-confirm-overlay"));
});

// -- This game needs tags ---------------------------------------------------

await t("tag checklist: states, Write, Cancel, a written tag, Done and X", {}, async (app, page) => {
    await app.newGame();
    await app.openTagChecklist();
    const rows = () => page.evaluate(() => [...document.querySelectorAll("#tag-checklist-list .tag-row")]
        .map((r) => [...r.children].map((c) => c.innerText || c.getAttribute("aria-label") || "").filter(Boolean).join(" ")));
    assert.deepEqual(await rows(), ["GO done Write", "FREEZE next Write", "DANCE not yet Write", "RESET not yet Write"]);
    const write = page.locator('[data-tag="FREEZE"]');
    await write.focus();
    await page.keyboard.press("Enter");
    assert.deepEqual(await page.evaluate(() => window.__cards), ["FREEZE"]);
    assert.deepEqual(await rows(), ["GO done Write", "FREEZE next Cancel", "DANCE not yet Write", "RESET not yet Write"]);
    assert.ok(await write.evaluate((b) => b === document.activeElement), "focus stays on the button");
    assert.ok(await page.locator('[data-tag="GO"]').isDisabled());
    await write.click();
    assert.deepEqual(await page.evaluate(() => window.__cards), ["FREEZE", "cancel"]);
    assert.equal(await text(page, '[data-tag="FREEZE"]'), "Write");
    await page.evaluate(async () => (await import("./js/nfc.js")).updateTagChecklist({ GO: 1, FREEZE: 1 }));
    assert.deepEqual((await rows()).slice(1, 3), ["FREEZE done Write", "DANCE next Write"]);
    await page.click("#tag-checklist-continue");
    await app.waitFor("tag-checklist-overlay", false);
    assert.equal(await page.evaluate(() => window.__checklist), "continue");
    await app.openTagChecklist();
    await page.click("#tag-checklist-close-x");
    await app.waitFor("tag-checklist-overlay", false);
    assert.equal(await page.evaluate(() => window.__checklist), "dismiss");
});

// -- Window sizes -----------------------------------------------------------

/**
 * The pop-up is inside the window, nothing in it is cut off sideways, and
 * every button is on screen and gets its own click, with a long error message
 * at the bottom of the page.
 */
async function fits(page, id, { scrolls = false } = {}) {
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
        for (const b of card.querySelectorAll("button, input")) {
            const o = b.getBoundingClientRect();
            if (b !== x && o.width && o.left < xr.right && o.right > xr.left && o.top < xr.bottom - 0.5 && o.bottom > xr.top) bad.push(`the close button overlaps ${b.id || b.className}`);
            if (!b.getClientRects().length || b.disabled || b.closest("#tag-checklist-list")) continue;
            if (scrolls) b.scrollIntoView({ block: "nearest" });
            const q = b.getBoundingClientRect();
            for (const y of [q.top + 3, q.top + q.height / 2, q.bottom - 3]) {
                const hit = document.elementFromPoint(q.left + q.width / 2, y);
                if (!b.contains(hit)) bad.push(`${b.id || b.className} is covered by ${hit?.id || hit?.className}`);
            }
        }
        t.className = "toast hidden";
        return bad;
    }, { id, scrolls });
    assert.deepEqual(why, [], `${id} at ${page.viewportSize().width}x${page.viewportSize().height}`);
}

const SIZES = [[390, 844], [820, 1180], [1440, 600], [1440, 900], [1920, 1080], [820, 600], [390, 664]];
for (const [width, height] of SIZES) {
    const small = width < 1200 && height < 700;
    await t(`every pop-up fits at ${width}x${height}`, { viewport: { width, height } }, async (app, page) => {
        const look = async (id, name) => {
            if (shots) await page.screenshot({ path: `${shots}/${width}x${height}_${name}.png` });
            await fits(page, id, { scrolls: small });
        };
        await app.hub.set({ games: [{ slug: "freeze_dance", name: "Freeze dance", pulls: 0, tags: [] }], active: null });
        await app.openSaved(0);
        await app.openConnect();
        await look("connect-overlay", "connect");
        await app.hub.set({ pickFails: true });
        await page.click("#btn-connect-box");
        await app.waitFor("connect-error");
        await look("connect-overlay", "connect_error");
        await app.hub.set({ pickFails: false });
        await page.click("#btn-connect-box");
        await linkIs(page, "live");
        await form(app);
        await look("send-confirm-overlay", "form");
        await page.click("#btn-send-confirm");
        await app.waitFor("send-name-error");
        await look("send-confirm-overlay", "replace");
        await app.hub.set({ stall: "file.end" });
        await page.click("#btn-send-confirm");
        await app.waitFor("send-sending");
        await look("send-confirm-overlay", "sending");
        await page.evaluate(() => {
            window.__hub.stall = null;
            window.__hub.emit({ type: "ok", id: window.__hub.log.at(-1).id });
        });
        await app.waitFor("send-confirm-success");
        await look("send-confirm-overlay", "sent");
        await page.click("#btn-send-done");
        await app.openTagChecklist();
        await look("tag-checklist-overlay", "tags");
        await page.click("#tag-checklist-continue");
        await page.evaluate(() => document.body.classList.add("ui-advanced"));
        await page.evaluate(() => document.getElementById("connect-overlay").classList.remove("hidden"));
        await look("connect-overlay", "connect_advanced");
    });
}

await browser.close();
server.close();
console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
