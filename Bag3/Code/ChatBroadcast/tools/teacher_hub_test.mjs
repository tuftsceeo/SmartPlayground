#!/usr/bin/env node
/**
 * teacher_hub_test.mjs: the pop-ups behind "Teacher hub ready", with real
 * clicks and keys against a pretend teacher hub (app_harness.mjs): the menu,
 * games and usage, the Devices page and Make tags, each also with the cable
 * pulled while it is open. Then every page at several window sizes.
 * No hardware is involved.
 *
 * Run from ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/teacher_hub_test.mjs [--only WORDS] [--shots DIR]
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { startServer, openApp, fits, SERVE_ROOT, SAVED_GAMES, HUB_GAMES, FREEZE_TAGS, HOST_ID, NEARBY_WANDS } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const arg = (name) => { const at = process.argv.indexOf(name); return at > 0 ? process.argv[at + 1] : null; };
const shots = arg("--shots"), only = arg("--only");
if (shots) mkdirSync(shots, { recursive: true });
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

const [PIP, MINE, FREE, OLD, OTHER] = NEARBY_WANDS.map((w) => w.mac);
const row = (mac) => `#dist-cards [data-mac="${mac}"]`;
const game = (page, name) => page.locator("#box-library-list li").filter({ hasText: name });
/** Wait until sel shows words that match. */
const says = (page, sel, words) => page.locator(sel).filter({ hasText: words, visible: true }).first().waitFor();
const sent = async (app, cmd) => (await app.hub.sent()).filter((c) => c.cmd === cmd);
/** Wait for the hub to get its nth command of this kind, and return it. */
async function got(app, cmd, n = 1) {
    await app.page.waitForFunction(([c, k]) => window.__hub.log.filter((x) => x.cmd === c).length >= k, [cmd, n]);
    return (await sent(app, cmd))[n - 1];
}
const focused = (page, sel) => page.waitForFunction((s) => document.activeElement?.matches(s), sel);
const hidden = (page, sel) => page.locator(sel).waitFor({ state: "hidden" });
const foot = (page) => page.locator("#tm-foot button").allInnerTexts();
const unplug = (page) => page.evaluate(() => window.__hub.unplug());
/** Plugged in again: the pop-up covers the header, so the app's own button is called. */
async function plugIn(app) {
    await app.page.evaluate(() => window.__app.onConnect("box"));
    await app.page.waitForFunction(() => window.__app.link.state === "live");
}

async function menu(app) {
    await app.openSaved(0);
    await app.connectHub();
    await app.openHubMenu();
}
async function games(app) {
    await menu(app);
    await app.page.click("#btn-ctl-games");
    await app.waitFor("box-library-overlay");
}
async function devices(app) {
    await menu(app);
    await app.page.click("#btn-ctl-devices");
    await scanned(app);
}
async function scanned(app, n = NEARBY_WANDS.length) {
    await app.page.waitForFunction((k) => document.querySelectorAll("#dist-cards .dcard").length === k
        && !document.getElementById("btn-dist-rescan").disabled, n);
}
async function tags(app) {
    await menu(app);
    await app.page.click("#btn-ctl-tags");
    await app.waitFor("tagmaker-overlay");
}
/** The hub reports on the tag it was last asked for. */
async function tagIs(app, n, state) {
    const { label } = await got(app, "tags.write", n);
    // The pretend hub says "waiting" by itself 30 ms after the command.
    await app.page.evaluate(() => new Promise((r) => { setTimeout(r, 60); }));
    await app.hub.emit({ type: "tag_write", label, state });
    return label;
}

async function t(name, opts, fn) {
    if (only && !name.includes(only)) return;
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

// -- Menu -------------------------------------------------------------------

await t("menu: three tiles by keyboard, close X, and each opens its page", {}, async (app, page) => {
    await menu(app);
    assert.deepEqual(await page.locator(".hub-tile").allInnerTexts(), ["Games", "Devices", "Make tags"]);
    await page.click("#btn-ctl-menu-close-x");
    await hidden(page, "#controller-menu-overlay");
    await app.openHubMenu();
    const off = await page.evaluate(() => {
        const mid = (el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; };
        const x = document.getElementById("btn-ctl-menu-close-x");
        return Math.abs(mid(x) - mid(x.querySelector("svg")));
    });
    assert.ok(off < 0.1, `the X is ${off}px off the middle of its button`);
    await page.click("#btn-ctl-menu-close-x");
    for (const [n, id, x] of [[2, "box-library-overlay", "btn-box-lib-close"], [3, "distribute-overlay", "btn-dist-close-x"],
        [4, "tagmaker-overlay", "btn-tm-close-x"]]) {
        await app.openHubMenu();
        for (let i = 0; i < n; i++) await page.keyboard.press("Tab");
        await page.keyboard.press("Enter");
        await app.waitFor(id);
        assert.ok(!await page.isVisible("#controller-menu-overlay"));
        await page.click(`#${x}`);
        await hidden(page, `#${id}`);
    }
});

await t("another USB device unplugged: the hub stays connected; the hub's own cable disconnects it", {}, async (app, page) => {
    await menu(app);
    const state = () => page.evaluate(() => window.__app.link.state);
    const hellos = (await sent(app, "identify")).length;
    await page.evaluate(() => window.__hub.unplugOther());
    await page.waitForTimeout(300);
    assert.equal(await state(), "live");
    await page.click("#btn-ctl-games");                                    // it still answers
    await page.waitForSelector("#box-library-list li");
    assert.equal((await sent(app, "identify")).length, hellos, "no new connection");
    await unplug(page);
    await page.waitForFunction(() => window.__app.link.state === "lost");
});

await t("the hub's own unplug event is enough to disconnect it", {}, async (app, page) => {
    await menu(app);
    await page.evaluate(() => window.__hub.usbGone(window.__app.device.adapter.port));
    await page.waitForFunction(() => window.__app.link.state !== "live");
});

await t("menu: an old hub that cannot look for devices has no Devices tile or Distribute", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    await page.waitForFunction(() => window.__app.link.deviceInfo?.version);
    await app.hub.emit({ type: "identity", device: "broadcast_box", version: "0.9.0", nfc: false });
    await page.waitForFunction(() => window.__app.link.deviceInfo.version === "0.9.0");
    await app.openHubMenu();
    assert.ok(!await page.isVisible("#btn-ctl-devices"));
    assert.equal(await page.innerText("#ctl-menu-title"), "Teacher hub");
    await page.click("#btn-ctl-games");
    await page.waitForSelector("#box-library-list li");
    assert.equal(await page.locator(".box-lib-dist:visible").count(), 0);
    assert.equal(await page.getAttribute("#mybox-nfc", "title"), "NFC reader not responding");
    assert.equal(await page.innerText("#mybox-fw-version"), "v0.9.0");
});

await t("What did you plug in? still connects", {}, async (app, page) => {
    await app.openSaved(0);
    await app.openConnect();
    const pic = await page.locator("#btn-connect-box img").boundingBox();
    assert.ok(pic.width > 100 && pic.height > 100);
    await page.click("#btn-connect-box");
    await page.waitForFunction(() => window.__app.link.state === "live");
});

// -- Games and usage --------------------------------------------------------

await t("games: status, rows, choose one, tags, note, usage", { mode: "advanced" }, async (app, page) => {
    const TWO = [...HUB_GAMES, { slug: "from_away", name: "From away", pulls: 1, tags: ["HOP"] }];
    await app.hub.set({ games: TWO, writes: { GO: 2 } });
    await games(app);
    const dialog = (name) => page.getByRole("dialog", { name, exact: true }).waitFor();
    await dialog("Teacher hub games");
    await page.waitForFunction(() => document.querySelectorAll("#box-library-list li").length === 4);
    assert.equal((await page.innerText("#mybox-mode-chip")).trim(), "Teacher hub ready");
    assert.equal(await page.innerText("#mybox-fw-version"), "v1.4.2");
    assert.ok(!await page.isVisible("#box-library-status"));
    assert.equal(await page.locator(".box-lib-pulls").first().innerText(), "12×");
    assert.match(await page.innerText("#box-stats-text"), /pulls: .*freeze_dance.*writes: .*GO.*since: 0/s);

    await page.focus("#box-library-list li:first-child .box-lib-expand");
    await page.keyboard.press("Enter");
    const tagRows = game(page, "Freeze dance").locator(".box-tag-row");
    await tagRows.first().waitFor();
    const text = (await tagRows.allInnerTexts()).map((s) => s.replace(/\s+/g, " ").trim());
    assert.ok(text.includes("GO") && text.includes("FREEZE not written"), text.join("|"));
    assert.equal(await tagRows.filter({ hasText: /^GO$/ }).locator("[role=img]").getAttribute("aria-label"), "written 2×");
    assert.equal(await game(page, "Freeze dance").locator(".box-tag-note").count(), 0);   // saved on this computer
    await page.keyboard.press("Enter");
    await tagRows.first().waitFor({ state: "hidden" });
    await game(page, "From away").locator(".box-lib-expand").click();
    await says(page, ".box-tag-note", "Sent from another computer");

    await app.hub.set({ active: "rainbow_race" });
    await game(page, "Rainbow race").locator(".box-lib-radio").click();
    assert.equal((await got(app, "games.select")).slug, "rainbow_race");
    await page.locator("#box-library-list li.active").filter({ hasText: "Rainbow race" }).waitFor();
    await page.click("#btn-box-lib-refresh");
    await got(app, "games.list", 3);
});

await t("games: a wand on the cable has its own name on this page", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    await page.evaluate(() => { window.__app.device.kind = "wand"; window.__app.openControllerMenu(); });
    await page.getByRole("dialog", { name: "Wand games", exact: true }).waitFor();
});

await t("games: Usage and Reset stats only in Advanced; Refresh always", {}, async (app, page) => {
    await games(app);
    await page.waitForSelector("#box-library-list li");
    assert.equal(await page.isVisible(".mybox-stats"), false);
    assert.equal(await page.isVisible("#btn-box-stats-reset"), false);
    assert.equal(await page.isVisible("#btn-box-lib-refresh"), true);
    await page.evaluate(() => document.body.classList.add("ui-advanced"));
    assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".mybox-stats")).display), "flex");
    assert.equal(await page.isVisible("#btn-box-stats-reset"), true);
    assert.equal(await page.isVisible("#btn-box-lib-refresh"), true);
});

await t("games: Delete? asks first, then Clear all and Reset stats ask too", { mode: "advanced" }, async (app, page) => {
    await games(app);
    await game(page, "Our melody").locator(".box-lib-del").focus();
    await page.keyboard.press("Enter");
    await focused(page, ".box-lib-del-confirm");
    assert.equal((await sent(app, "games.delete")).length, 0);
    await app.hub.set({ games: HUB_GAMES.slice(0, 2) });
    await page.keyboard.press("Enter");
    assert.equal((await got(app, "games.delete")).slug, "our_melody");
    await page.waitForFunction(() => document.querySelectorAll("#box-library-list li").length === 2);
    await focused(page, "#box-library-overlay .overlay-card");

    await page.click("#btn-box-stats-reset");
    await says(page, "#confirm-message", "on the teacher hub");
    await page.click("#btn-confirm-cancel");
    assert.equal((await sent(app, "stats.reset")).length, 0);
    await page.click("#btn-box-stats-reset");
    await page.click("#btn-confirm-ok");
    await got(app, "stats.reset");

    assert.equal(await page.getAttribute("#btn-box-lib-clear", "title"), "Remove every game from the teacher hub");
    await page.click("#btn-box-lib-clear");
    await app.hub.set({ games: [] });
    await page.click("#btn-confirm-ok");
    await got(app, "games.clear");
    await says(page, "#box-library-status", "No games on the teacher hub yet — send one from chat.");
});

await t("games: Distribute opens Send to devices as before", {}, async (app, page) => {
    await games(app);
    await game(page, "Rainbow race").locator(".box-lib-dist").click();
    await scanned(app);
    assert.ok(!await page.isVisible("#box-library-overlay"));
    await says(page, "#dist-title", "Send Rainbow race to wands");
    assert.ok(await page.isVisible(`${row(PIP)} .dist-check`) && await page.isVisible("#btn-dist-send"));
    assert.ok(!await page.isVisible("#dist-health") && !await page.isVisible("#dist-foot"));
    assert.ok(!await page.isVisible(".dist-rescan-text"));
});

await t("games: loading, no answer, then the cable out and in again", { mode: "advanced" }, async (app, page) => {
    await app.hub.set({ stall: "games.list" });
    await games(app);
    await says(page, "#box-library-status", "Loading…");
    await says(page, "#box-library-status", "Could not load library");      // after the app's own 5 s limit
    await app.hub.set({ stall: null });
    await page.click("#btn-box-lib-refresh");
    await page.waitForSelector("#box-library-list li");
    await unplug(page);
    await says(page, "#box-library-status", "Connect to the teacher hub first.");
    assert.equal(await page.locator("#box-library-list li").count(), 0);
    assert.equal((await page.innerText("#mybox-mode-chip")).trim(), "Teacher hub");
    assert.equal(await page.innerText("#mybox-fw-version"), "v—");
    assert.equal(await page.innerText("#box-stats-text"), "—");
    await plugIn(app);
    await page.waitForSelector("#box-library-list li");
    assert.ok(!await page.isVisible("#box-library-status"));
    await app.hub.set({ stall: "games.list" });
    await page.click("#btn-box-lib-refresh");
    await unplug(page);                                                    // in the middle of an answer
    await says(page, "#box-library-status", "Connect to the teacher hub first.");
});

// -- Devices page -----------------------------------------------------------

await t("devices: the list, Find Me and details; nothing to choose or send", {}, async (app, page) => {
    await devices(app);
    assert.equal(await page.innerText("#dist-title"), "Devices");
    assert.equal((await page.innerText("#dist-health .mybox-mode-chip")).trim(), "Teacher hub ready");
    assert.deepEqual(await page.locator(".dist-group").evaluateAll((g) => g.map((x) => x.firstChild.textContent)),
        ["Mine (2)", "Not assigned (2)", "Other controller (1)"]);
    await says(page, "#dist-status", "5 found.");
    for (const sel of [".dist-check", "#btn-dist-send", "#dist-run button", "#dist-note"]) {
        assert.equal(await page.locator(sel).locator("visible=true").count(), 0, sel);
    }
    await page.click(`${row(PIP)} .dname-row b`);
    assert.equal(await page.locator(".dcard.sel").count(), 0);
    await page.click(`${row(FREE)} .dist-find`);
    assert.equal((await got(app, "fleet.find")).mac, FREE);
    assert.equal(await page.locator(`${row(OTHER)} .dist-find`).count(), 0);
    await page.focus(`${row(PIP)} .dist-more`);
    await page.keyboard.press("Enter");
    await says(page, `${row(PIP)} .dist-details`, /Games.*Version.*0\.2\.0.*Controller.*This one/s);
    await focused(page, `${row(PIP)} .dist-more`);
    await page.click("#btn-dist-rescan");
    await got(app, "fleet.scan", 2);
    await scanned(app);
    assert.equal((await sent(app, "fleet.distribute")).length, 0);
    await page.click(`${row(OLD)} button.dist-badge`);
    await app.waitFor("firmware-overlay");
    await page.click("#btn-fw-back");
    await hidden(page, "#firmware-overlay");
});

await t("devices: rename, shape and color; cancel changes nothing", {}, async (app, page) => {
    await devices(app);
    await page.click(`${row(MINE)} .dist-edit`);
    await page.fill(".dist-nick-input", "nope");
    await page.keyboard.press("Escape");
    await page.waitForSelector(row(MINE));
    await page.click(`${row(MINE)} .dist-edit`);
    await page.click('[data-act="cancel"]');
    assert.equal((await sent(app, "fleet.set")).length, 0);
    await page.click(`${row(MINE)} .dist-edit`);
    await page.fill(".dist-nick-input", "zed");
    await page.click('[data-shape="HEART"]');
    await page.locator("[data-color]").nth(2).click();
    const color = await page.locator("[data-color].on").getAttribute("data-color");
    await page.click('[data-act="save"]');
    const set = await got(app, "fleet.set");
    assert.deepEqual([set.mac, set.nk, set.sh, set.co], [MINE, "ZED", "HEART", color]);
    await says(page, `${row(MINE)} .dname-row b`, "ZED");
});

await t("devices: none found, then the cable out and in again", {}, async (app, page) => {
    await app.hub.set({ wands: [] });
    await menu(app);
    await page.click("#btn-ctl-devices");
    await says(page, "#dist-status", "No devices found.");
    await app.hub.set({ wands: NEARBY_WANDS });
    await page.click("#btn-dist-rescan");
    await scanned(app);
    await app.hub.set({ stall: "fleet.scan" });
    await page.click("#btn-dist-rescan");
    await says(page, "#dist-status", "Looking…");
    await unplug(page);
    await says(page, "#dist-status", "Not connected.");
    assert.ok(await page.isEnabled("#btn-dist-rescan"));
    assert.equal((await page.innerText("#dist-health .mybox-mode-chip")).trim(), "Teacher hub");
    await app.hub.set({ stall: null });
    await plugIn(app);
    await says(page, "#dist-status", "5 found.");
});

await t("devices: opened with the cable out, it loads when the hub is back", {}, async (app, page) => {
    await menu(app);
    await unplug(page);
    await page.waitForFunction(() => window.__app.link.state !== "live");
    await page.click("#btn-ctl-devices");
    await says(page, "#dist-status", "Reconnecting…");
    await page.evaluate(() => { const now = Date.now; Date.now = () => now() + 31000; });   // its 30 s wait is over
    await says(page, "#dist-status", "Not connected.");
    assert.equal((await sent(app, "fleet.scan")).length, 0);
    await plugIn(app);
    await says(page, "#dist-status", "5 found.");
    assert.equal((await sent(app, "fleet.scan")).length, 1);
});

// -- Make tags --------------------------------------------------------------

await t("make tags: list, pick, every step, then the closing page and Write more", {}, async (app, page) => {
    await tags(app);
    await page.waitForSelector(".tm-game");
    assert.equal(await page.innerText("#tm-title"), "Pick a game");
    assert.deepEqual(await page.locator(".tm-game b").allInnerTexts(), ["Freeze dance", "Rainbow race", "Our melody"]);
    await page.click('[data-game="rainbow_race"]');
    assert.ok(await page.isDisabled('[data-act="start"]'));                // no tags in this game
    await page.click('[data-act="back"]');
    await page.focus('[data-game="freeze_dance"]');
    await page.keyboard.press("Enter");
    await says(page, "#tm-body", "Which tags?");
    await page.focus('[data-label="FREEZE"]');
    await page.keyboard.press("Space");
    assert.ok(!await page.isChecked('[data-label="FREEZE"]'));
    await focused(page, '[data-label="FREEZE"]');
    await page.click('.tm-tag:has([data-label="GO"])');                    // the whole box is a target
    assert.ok(await page.isDisabled('[data-act="start"]'));
    await page.click('.tm-tag:has([data-label="GO"])');
    await page.click('.tm-tag:has([data-label="FREEZE"])');
    await page.click('[data-act="start"]');
    assert.equal(await page.innerText("#tm-title"), "Tag 1 of 2");
    await says(page, ".tm-line", "Tap a tag: GO");
    assert.deepEqual(await foot(page), ["Done"]);
    assert.equal(await tagIs(app, 1, "failed"), "GO");
    await says(page, ".tm-line", "Didn't work.");
    assert.deepEqual(await foot(page), ["Try again", "Next", "Done"]);
    await page.click('[data-act="again"]');
    await tagIs(app, 2, "written");
    await says(page, ".tm-line", "Written ✓");
    assert.deepEqual(await foot(page), ["Next", "Again", "Done"]);
    await page.click('[data-act="again"]');
    await tagIs(app, 3, "written");
    await page.click('[data-act="next"]');
    assert.equal(await page.innerText("#tm-title"), "Tag 2 of 2");
    assert.equal(await tagIs(app, 4, "written"), "FREEZE");
    await says(page, ".tm-line", "Written ✓");
    assert.deepEqual(await foot(page), ["Next", "Again", "Done"]);
    assert.deepEqual((await sent(app, "tags.write")).map((c) => [c.label, c.text]),
        [["GO", "GO"], ["GO", "GO"], ["GO", "GO"], ["FREEZE", "FREEZE"]]);
    await page.click('[data-act="next"]');
    await says(page, "#tm-title", "All tags done");
    assert.deepEqual(await foot(page), ["Write more", "Done"]);
    assert.equal(await page.locator("#tm-body button, #tm-body input").count(), 0);   // nothing to tap but the two
    assert.equal((await sent(app, "tags.cancel")).length, 1);              // the hub waits for nothing here
    // Write more: a page of its own, nothing ticked. The next try fails.
    await page.focus('[data-act="more"]');
    await page.keyboard.press("Enter");
    await says(page, "#tm-title", "Write more");
    assert.equal(await page.locator(".tm-check:checked").count(), 0);
    assert.ok(await page.isDisabled('[data-act="start"]'));
    await page.click('[data-act="back"]');
    await says(page, "#tm-title", "All tags done");
    await page.click('[data-act="more"]');
    await page.click('.tm-tag:has([data-label="GO"])');
    await page.click('[data-act="start"]');
    assert.equal(await page.innerText("#tm-title"), "Tag 1 of 1");
    await tagIs(app, 5, "failed");
    await page.click('[data-act="next"]');
    await says(page, "#tm-title", "1 of 2 tags written");
    await says(page, "#tm-body", "Not written: GO");
    await page.click('[data-act="more"]');
    assert.ok(await page.isChecked('[data-label="GO"]') && !await page.isChecked('[data-label="FREEZE"]'));
    await page.click('[data-act="start"]');
    await tagIs(app, 6, "written");
    await page.click('[data-act="next"]');
    await says(page, "#tm-title", "All tags done");
    await page.click('[data-act="done"]');
    await hidden(page, "#tagmaker-overlay");
    assert.equal((await sent(app, "tags.cancel")).length, 3);              // one per closing page, none more for Done
    // Closed while a tag is waiting: the hub is told.
    await app.openHubMenu();
    await page.click("#btn-ctl-tags");
    await page.click(".tm-game >> nth=0");
    await page.click('[data-act="start"]');
    await got(app, "tags.write", 7);
    await page.click('[data-act="done"]');
    await got(app, "tags.cancel", 4);
});

await t("make tags: opens on the game just sent, and Back has the others", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    await page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
    await page.click("#btn-send-confirm");
    if (await page.locator("#btn-send-confirm").filter({ hasText: "Replace" }).isVisible()) await page.click("#btn-send-confirm");
    await app.waitFor("send-confirm-success");
    await page.click("#btn-send-done");
    await page.waitForFunction(() => window.__app.link.state === "live");
    await app.openHubMenu();
    await page.click("#btn-ctl-tags");
    await says(page, "#tm-title", "Freeze dance");
    assert.match(await page.getAttribute("#tm-pic", "src"), /freeze-dance-tags/);
    await page.click('[data-act="back"]');
    await page.click('[data-game="our_melody"]');
    await says(page, "#tm-title", "Our melody");
    assert.match(await page.getAttribute("#tm-pic", "src"), /wand-with-two-tags/);
});

await t("make tags: a tag shown on the hub itself says teacher hub, then the closing page", {}, async (app, page) => {
    await tags(app);
    await page.waitForSelector(".tm-game");
    await page.evaluate(() => { window.__app._tagMaker.tm.mode = "emulate"; });
    await page.click('[data-game="freeze_dance"]');
    await page.click('[data-act="start"]');
    await tagIs(app, 1, "showing");
    await says(page, ".tm-line", "Tap wand on teacher hub");
    assert.deepEqual(await foot(page), ["Next", "Done"]);
    await page.click('[data-act="next"]');
    await tagIs(app, 2, "waiting");
    assert.deepEqual(await foot(page), ["Next", "Done"]);
    await page.click('[data-act="next"]');                                 // before the hub showed it
    await says(page, "#tm-title", "1 of 2 tags shown");
    await says(page, "#tm-body", "Not shown: FREEZE");
    await got(app, "tags.cancel");
    assert.deepEqual(await foot(page), ["Show more", "Done"]);
    await page.click('[data-act="more"]');
    await says(page, "#tm-title", "Show more");
    await page.click('[data-act="start"]');
    await tagIs(app, 3, "showing");
    await page.click('[data-act="next"]');
    await says(page, "#tm-title", "All tags done");
    await page.click('[data-act="done"]');
    await hidden(page, "#tagmaker-overlay");
});

for (const width of [360, 390, 560, 820]) {
    await t(`make tags: tag names stay on one line at ${width} wide`, { viewport: { width, height: 844 } }, async (app, page) => {
        await app.hub.set({ games: [{ ...HUB_GAMES[0], tags: FREEZE_TAGS }] });
        await tags(app);
        await page.click('[data-game="freeze_dance"]');
        await page.waitForSelector(".tm-tag");
        const lines = await page.locator(".tm-tag span").evaluateAll((s) => s.filter((x) => x.textContent.trim())
            .map((x) => [x.textContent.trim(), Math.round(x.getBoundingClientRect().height / parseFloat(getComputedStyle(x).lineHeight))]));
        assert.deepEqual(lines, FREEZE_TAGS.map((n) => [n, 1]));
    });
}

await t("make tags: loading, no games, cannot load, and the cable out", {}, async (app, page) => {
    await app.hub.set({ stall: "tags.games" });
    await tags(app);
    await says(page, "#tm-body", "Loading…");
    await unplug(page);
    await says(page, "#tm-body", "Can't load games.");
    await page.click('[data-act="done"]');
    await hidden(page, "#tagmaker-overlay");
    await app.hub.set({ stall: null, games: [] });
    await plugIn(app);
    await app.openHubMenu();
    await page.click("#btn-ctl-tags");
    await says(page, "#tm-body", "No games yet.");
    await page.click("#btn-tm-close-x");
    await app.hub.set({ games: HUB_GAMES });
    await app.openHubMenu();
    await page.click("#btn-ctl-tags");
    await page.click('[data-game="freeze_dance"]');
    await page.click('[data-act="start"]');
    await got(app, "tags.write");
    await unplug(page);
    await says(page, ".tm-line", "Didn't work.");
    await page.click('[data-act="again"]');                                // still out
    await says(page, ".tm-line", "Didn't work.");
    await plugIn(app);
    await page.click('[data-act="again"]');
    await tagIs(app, 2, "written");
    await says(page, ".tm-line", "Written ✓");
});

// -- Sizes ------------------------------------------------------------------

await t("devices: the hub says who it is after the wands did", {}, async (app, page) => {
    await devices(app);
    // The listing goes by the id the hub gave last.
    await app.hub.emit({ type: "identity", host_id: "00:00:00:00:00:01" });
    const noMine = (page, none) => page.waitForFunction((n) =>
        ![...document.querySelectorAll("#dist-cards .dist-group")].some((g) => g.textContent.startsWith("Mine")) === n, none);
    await noMine(page, true);
    await app.hub.emit({ type: "identity", host_id: HOST_ID });
    await noMine(page, false);
});

await t("tags: opened with the cable out, the list loads when the hub is back", {}, async (app, page) => {
    await menu(app);
    await unplug(page);
    await says(page, "#toast", "Teacher hub disconnected");
    await page.evaluate(() => window.__app.openTagMaker());
    await says(page, "#tagmaker-overlay", "Can't load games.");
    await plugIn(app);
    await page.waitForSelector(".tm-game");
});

const MANY = [...HUB_GAMES, ...Array.from({ length: 9 }, (_, i) => ({ slug: `game_${i}`, pulls: i, tags: [],
    name: i ? `Game number ${i}` : "Supercalifragilistic_expialidocious" }))]
    .map((g) => ({ ...g, tagList: g.slug === "game_0" ? Array.from({ length: 18 }, (_, i) => i ? `TAG${i}` : "getcode:supercalifragilistic") : undefined }));
for (const [width, height] of [[390, 844], [820, 600], [820, 1180], [1440, 600], [1440, 900], [1920, 1080]]) {
    await t(`every page fits ${width}x${height}`, { viewport: { width, height } }, async (app, page) => {
        const shot = async (name) => { if (shots) await page.screenshot({ path: `${shots}/${name}-${width}x${height}.png` }); };
        const check = async (id, name) => { await shot(name); await fits(page, id); };
        await games(app);
        await page.waitForSelector("#box-library-list li");
        await page.locator(".box-lib-expand").first().click();
        await page.locator(".box-lib-del").nth(2).click();
        await check("box-library-overlay", "games");
        await app.hub.set({ games: MANY });
        await page.click("#btn-box-lib-refresh");
        await page.waitForFunction(() => document.querySelectorAll("#box-library-list li").length === 12);
        await check("box-library-overlay", "games-many");
        await page.click("#btn-box-lib-close");
        await app.openHubMenu();
        await check("controller-menu-overlay", "menu");
        await page.click("#btn-ctl-devices");
        await scanned(app);
        await page.click(`${row(PIP)} .dist-more`);
        await check("distribute-overlay", "devices");
        await page.click(`${row(MINE)} .dist-edit`);
        await check("distribute-overlay", "devices-edit");
        await page.click("#btn-dist-close-x");
        await app.openHubMenu();
        await page.click("#btn-ctl-tags");
        await page.waitForSelector(".tm-game");
        await check("tagmaker-overlay", "tags-list");
        await page.click('[data-game="game_0"]');
        await check("tagmaker-overlay", "tags-pick");
        await page.click('[data-act="start"]');
        await tagIs(app, 1, "failed");
        await says(page, ".tm-line", "Didn't work.");
        const tops = await page.locator("#tm-foot button").evaluateAll((b) => b.map((x) => Math.round(x.getBoundingClientRect().top)));
        assert.equal(tops.length, 3);
        assert.equal(new Set(tops).size, 1, "Try again, Next and Done on one line");
        await tagIs(app, 1, "written");
        await says(page, ".tm-line", "Written ✓");
        await check("tagmaker-overlay", "tags-step");
        await page.evaluate(() => { const { tm } = window.__app._tagMaker; tm.i = tm.steps.length - 1; });   // 18 tags: straight to the last
        await page.click('[data-act="next"]');
        await says(page, "#tm-title", "1 of 18 tags written");
        await check("tagmaker-overlay", "tags-closing");
        await page.click('[data-act="more"]');
        await check("tagmaker-overlay", "tags-more");
        await unplug(page);
        await page.click("#btn-tm-close-x");
    });
}

await browser.close();
server.close();
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
