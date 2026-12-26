#!/usr/bin/env node
/**
 * play_test.mjs: the Play page (js/play.js). First its rules without a page,
 * and the built-in game names against the wand's own code. Then real clicks
 * against a pretend teacher hub (app_harness.mjs). No hardware is involved.
 *
 * Run from TeacherApp/:
 *   NODE_PATH=$(npm root -g) node tools/play_test.mjs [--only WORDS] [--shots DIR]
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync, readFileSync, existsSync } from "node:fs";
import { startServer, openApp, fits, SERVE_ROOT, SAVED_GAMES, HOST_ID, NEARBY_WANDS } from "./app_harness.mjs";
import { PlayState, playGames, TOO_OLD_TEXT } from "../js/play.js";
import { BUILTIN_GAMES } from "../js/builtinGames.js";

const { chromium } = createRequire(import.meta.url)("playwright");
const arg = (name) => { const at = process.argv.indexOf(name); return at > 0 ? process.argv[at + 1] : null; };
const shots = arg("--shots"), only = arg("--only");
if (shots) mkdirSync(shots, { recursive: true });
let failed = 0;

async function check(name, fn) {
    if (only && !name.includes(only)) return;
    try {
        await fn();
        console.log(`ok   ${name}`);
    } catch (e) {
        failed++;
        console.log(`FAIL ${name}\n     ${e.message.split("\n").slice(0, 12).join("\n     ")}`);
    }
}

// -- Rules, no page ---------------------------------------------------------

const [A, B, C, D] = ["A", "B", "C", "D"].map((x) => `AA:BB:CC:DD:00:0${x}`);
const HUB = { slug: "tag_game", name: "Tag game", where: "hub" };
const COLOR = { ...BUILTIN_GAMES[0], where: "builtin" };

await check("built-in names: every one is in the wand's GAME_MODULES, with its file", () => {
    const wand = new URL("../../Wand Module/", import.meta.url);
    const src = readFileSync(new URL("main.py", wand), "utf8");
    const table = new Map([...src.match(/^GAME_MODULES = \{([\s\S]*?)^\}/m)[1].matchAll(/^ +"(\w+)": +"(\w+)"/gm)].map((m) => [m[1], m[2]]));
    for (const { slug } of BUILTIN_GAMES) {
        assert.ok(table.has(slug), `${slug} is not in GAME_MODULES`);
        assert.ok(existsSync(new URL(`${table.get(slug)}.py`, wand)), `${slug} has no file`);
        table.delete(slug);
    }
    assert.deepEqual([...table.keys()].sort(), ["finddevice", "goalrace", "splatecho"], "bench-only games left out");
});

await check("ticked by itself: this hub's own known devices only", () => {
    const s = new PlayState(HOST_ID);
    s.upsertReport({ mac: A, kind: "wand", g: [], cls: HOST_ID });
    s.upsertReport({ mac: B, kind: "wand", g: [] });
    s.upsertReport({ mac: C, kind: "wand", g: [], cls: "beef" });
    s.upsertReport({ mac: D, kind: "splat_bar", g: [], cls: HOST_ID });
    s.game = COLOR;
    assert.deepEqual(s.startMacs(), [A]);
    s.toggle(B, true); s.toggle(C, true); s.toggle(D, true);
    assert.deepEqual(s.startMacs(), [A, B], "Not assigned when ticked; never another classroom's or an unknown type");
    assert.deepEqual(s.stopMacs(), [A, B]);
    assert.ok(!s.onlyMine());
    s.toggleMine();
    assert.deepEqual(s.stopMacs(), [A]);
    s.toggleMine();
    assert.deepEqual(s.stopMacs(), []);
});

await check("a tick stays through another scan, and goes when the device changes classroom", () => {
    const s = new PlayState(HOST_ID);
    s.upsertReport({ mac: A, kind: "wand", g: [], cls: HOST_ID });
    s.upsertReport({ mac: B, kind: "wand", g: [] });
    s.toggle(A, false); s.toggle(B, true);
    s.startScan();
    s.upsertReport({ mac: A, kind: "wand", g: [], cls: HOST_ID });
    s.upsertReport({ mac: B, kind: "wand", g: [] });
    assert.deepEqual(s.stopMacs(), [B]);
    s.toggle(A, true);
    s.upsertReport({ mac: A, kind: "wand", g: [] });
    s.upsertReport({ mac: B, kind: "wand", g: [], cls: "beef" });
    assert.deepEqual(s.stopMacs(), [], "now not assigned, and now another hub's");
});

await check("the hub says who it is after the first reports", () => {
    const s = new PlayState();
    s.upsertReport({ mac: A, kind: "wand", g: [], cls: HOST_ID });
    s.upsertReport({ mac: B, kind: "wand", g: [] });
    s.toggle(B, true);
    assert.deepEqual(s.stopMacs(), [B]);
    s.setHost(HOST_ID.toUpperCase());
    assert.deepEqual(s.stopMacs(), [A, B]);
});

await check("Start leaves out devices that cannot play the game, and says why", () => {
    const s = new PlayState(HOST_ID);
    const row = (mac, more) => { s.upsertReport({ mac, cls: HOST_ID, ...more }); return s._row(mac); };
    const has = row(A, { kind: "wand", g: [["tag_game", "o"]] });
    const lacks = row(B, { kind: "wand", g: [] });
    const old = row(C, { kind: "wand" });
    const display = row(D, { kind: "icon_display", g: [] });
    s.game = HUB;
    assert.deepEqual(s.startMacs(), [A]);
    assert.equal(s.cannot(has), "");
    assert.match(s.cannot(lacks), /not have this game/);
    assert.match(s.cannot(old), /firmware update/);
    assert.deepEqual(s.lacking().map((r) => r.mac), [B, D]);
    s.game = COLOR;
    assert.deepEqual(s.startMacs(), [A, B, C]);
    assert.match(s.cannot(display), /for wands/);
    assert.deepEqual(s.lacking(), []);
    for (const mode of ["x", "s", "h", "l"]) assert.match(s.cannot({ kind: "wand", games: [["tag_game", mode]] }, HUB), /does not run/);
    assert.equal(s.cannot({ kind: "splat_companion", games: [["tag_game", "h"]] }, HUB), "");
});

await check("the game list: hub, then others that devices hold, then built in; no name twice", () => {
    const groups = playGames([{ slug: "tag_game", name: "Tag game" }, { slug: "melody", name: "Mine" }], [
        { group: "mine", games: [["tag_game", "o"], ["simon_stomp", "o"]] },
        { group: "other", games: [["secret", "o"]] }, { group: "free", games: null }]);
    assert.deepEqual(groups.map((g) => g.games.map((x) => x.name)),
        [["Tag game"], ["Simon stomp"], BUILTIN_GAMES.map((g) => g.name)]);
    assert.equal(playGames([], []).length, 1);
});

// -- The page ---------------------------------------------------------------

const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
const [PIP, MINE, FREE, OLD, OTHER] = NEARBY_WANDS.map((w) => w.mac);
const card = (mac) => `#play-cards [data-mac="${mac}"]`;
const sent = async (app, cmd) => (await app.hub.sent()).filter((c) => c.cmd === cmd && c.macs?.length !== 0);
const says = (page, words) => page.locator("#play-status").filter({ hasText: words }).waitFor();
const hub = (page, set) => page.evaluate((o) => Object.assign(window.__hub, o), set);
const pick = (page, name) => page.locator("#play-games .tm-game").filter({ hasText: name }).first().click();

const t = (name, opts, fn) => check(name, async () => {
    const app = await openApp(browser, { origin: server.origin, saved: SAVED_GAMES(), serial: "hub", web: !!shots, ...opts });
    try {
        app.page.setDefaultTimeout(20000);
        await app.page.addLocatorHandler(app.page.locator("sim-room").getByRole("button", { name: "Got it" }), (b) => b.dispatchEvent("click"));
        await fn(app, app.page);
        assert.deepEqual(app.errors, [], "page errors");
    } finally {
        await app.close();
    }
});
async function openPlay(app, before = {}) {
    await app.openSaved(0);
    await app.connectHub();
    await hub(app.page, before);
    await app.openHubMenu();
    await app.page.click("#btn-ctl-play");
    await app.waitFor("play-overlay");
}
async function ready(app, n = NEARBY_WANDS.length) {
    await says(app.page, `${n} devices found.`);
}

await t("Start and Stop a built-in game on my devices", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    assert.ok(await page.isDisabled("#btn-play-start"), "no game chosen yet");
    await pick(page, "Color Quest");
    assert.match(await page.innerText("#play-game"), /Color Quest[\s\S]*color tags/);
    assert.equal(await page.innerText("#btn-play-start"), "Start on 2");
    await page.click("#btn-play-start");
    await says(page, "Started Color Quest on 2 of 2.");
    const [start] = await sent(app, "fleet.start");
    assert.deepEqual([start.slug, start.macs], ["colorquest", [PIP, MINE]]);
    await says(page, "Started Color Quest on 2 of 2. 2 say they are playing it.");
    assert.match(await page.innerText(card(PIP)), /Playing Color Quest/);
    await page.click("#btn-play-stop");
    await says(page, /^Stopped on 2 of 2\.$/);
    assert.deepEqual((await sent(app, "fleet.stop"))[0].macs, [PIP, MINE]);
    await page.waitForFunction(() => !document.querySelector(".play-now"));
});

await t("Not assigned: only when ticked. Another classroom's device cannot be ticked", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Melody Builder");
    assert.equal(await page.locator(`${card(OTHER)} input, ${card(OTHER)} button`).count(), 0);
    await page.click(card(OTHER));
    await page.click(`${card(FREE)} input`);
    await page.click(card(OLD));
    await page.click(card(MINE));
    assert.equal(await page.getAttribute("#btn-play-mine", "aria-pressed"), "false");
    await page.click("#btn-play-start");
    await says(page, "3 say they are playing it.");
    assert.deepEqual((await sent(app, "fleet.start"))[0].macs, [PIP, FREE, OLD]);
    await page.click("#btn-play-mine");
    assert.equal(await page.innerText("#btn-play-stop"), "Stop on 2");
});

await t("a game on the hub: only devices that hold it start, and it can be sent to the rest", {}, async (app, page) => {
    const wands = structuredClone(NEARBY_WANDS);
    wands[0].g = [["rainbow_race", "o"], ["old_favorite", "o"]];
    await openPlay(app, { wands });
    await ready(app);
    assert.match(await page.innerText("#play-games"), /On the teacher hub[\s\S]*Rainbow race[\s\S]*Already on devices[\s\S]*Old favorite[\s\S]*Built in/i);
    await pick(page, "Rainbow race");
    assert.equal(await page.innerText("#btn-play-start"), "Start on 1");
    assert.match(await page.innerText(card(MINE)), /Does not have this game yet/);
    await page.click("#btn-play-send");
    await app.waitFor("distribute-overlay");
    assert.match(await page.innerText("#dist-title"), /Send Rainbow race/);
    assert.ok(!await page.isVisible("#play-overlay"));
});

await t("a device that does not answer is counted and named", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Shake Fill");
    await hub(page, { deaf: [MINE] });
    await page.click("#btn-play-start");
    await says(page, "Started Shake Fill on 1 of 2.");
    assert.match(await page.innerText(card(MINE)), /did not answer/);
    await says(page, "1 says it is playing it.");
    assert.match(await page.innerText(card(MINE)), /Not heard/);
    await hub(page, { deaf: [PIP, MINE] });
    await page.click("#btn-play-stop");
    await says(page, "Stopped on 0 of 2.");
});

await t("got the message but not playing: the page says so for Start and for Stop", {}, async (app, page) => {
    await openPlay(app, { builtin: [] });
    await ready(app);
    await pick(page, "Gestures");
    await page.click("#btn-play-start");
    await says(page, "Started Gestures on 2 of 2. 0 say they are playing it.");
    await hub(page, { builtin: ["gestures"], ignoreStop: true });
    await page.click("#btn-play-start");
    await says(page, "2 say they are playing it.");
    await page.click("#btn-play-stop");
    await says(page, "Stopped on 2 of 2. 2 still say they are playing. Press Stop again.");
});

await t("Stop pressed while Start is going out has the last word", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Jump Counter");
    await hub(page, { stall: "fleet.start" });
    await page.click("#btn-play-start");
    await says(page, "Starting Jump Counter…");
    assert.ok(await page.isDisabled("#btn-play-start"));
    await page.click("#btn-play-stop");
    await says(page, "Stopped on 2 of 2.");
    await page.waitForTimeout(8000);   // the Start gives up now
    assert.match(await page.innerText("#play-status"), /^Stopped on 2 of 2\.$/);
});

await t("Last started: kept after a refresh, and Start again starts it", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    assert.ok(!await page.isVisible("#play-last"));
    await pick(page, "Bell Choir");
    await page.click("#btn-play-start");
    await says(page, "Started Bell Choir on 2 of 2.");
    assert.match(await page.innerText("#play-last"), /Last started: Bell Choir, \d+:\d\d/);
    await page.click("#btn-play-close-x");
    await page.reload();
    await page.waitForFunction(() => window.__app?.link?.state === "live");
    await page.evaluate(() => window.__app.openPlay());
    await ready(app);
    await page.click("#btn-play-again");
    await says(page, "Started Bell Choir on 2 of 2.");
    assert.equal((await sent(app, "fleet.start")).at(-1).slug, "sound");
    assert.match(await page.innerText("#play-game"), /Bell Choir/);
});

await t("Find Me from the list; an unknown device type has only that", {}, async (app, page) => {
    await openPlay(app, { wands: [...NEARBY_WANDS, { mac: A, kind: "splat_bar", battery: 9, rssi: -50, g: [], cls: HOST_ID }] });
    await ready(app, 6);
    await pick(page, "Cooking");
    assert.match(await page.innerText(card(A)), /Unknown device/);
    assert.equal(await page.locator(`${card(A)} input`).count(), 0);
    assert.equal(await page.innerText("#btn-play-start"), "Start on 2");
    await page.click(`${card(A)} .dist-find`);
    await page.waitForFunction(() => window.__hub.log.some((c) => c.cmd === "fleet.find"));
    assert.equal((await sent(app, "fleet.find"))[0].mac, A);
});

await t("an older hub: the page says it needs an update and offers nothing else", {}, async (app, page) => {
    await openPlay(app, { old: true });
    await says(page, TOO_OLD_TEXT);
    assert.equal(await page.locator(".overlay-card-play button:visible").count(), 1, "only the X");
    assert.equal((await sent(app, "fleet.scan")).length, 0);
});

await t("a hub on a card screen: it goes back to its home screen and starts the game", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Gestures");
    await hub(page, { cardScreen: true });
    await page.click("#btn-play-start");
    await says(page, "Started Gestures on 2 of 2.");
    assert.equal((await sent(app, "card.exit")).length, 1);
});

await t("unplugged: buttons off and it says so. Plugged in again: it looks again and keeps the ticks", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Shake Rainbow");
    await page.click(card(MINE));
    await page.evaluate(() => window.__hub.unplug());
    await says(page, "Not connected. Plug in the teacher hub.");
    for (const b of ["start", "stop", "rescan"]) assert.ok(await page.isDisabled(`#btn-play-${b}`), b);
    await page.evaluate(() => window.__hub.plug());
    await ready(app);
    assert.equal(await page.innerText("#btn-play-start"), "Start on 1");
    await page.click("#btn-play-start");
    await says(page, "Started Shake Rainbow on 1 of 1. 1 says it is playing it.");
});

await t("unplugged while a Start goes out", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await pick(page, "Rainbow Show");
    await hub(page, { stall: "fleet.start" });
    await page.click("#btn-play-start");
    await says(page, "Starting Rainbow Show…");
    await page.evaluate(() => window.__hub.unplug());
    await says(page, "Not connected.");
    await page.waitForTimeout(300);
    assert.match(await page.innerText("#play-status"), /Not connected/);
});

await t("keyboard: choose, tick and start; Esc closes", {}, async (app, page) => {
    await openPlay(app);
    await ready(app);
    await page.locator("#play-games .tm-game").filter({ hasText: "Cooking" }).focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "play-game");
    await page.focus(`${card(PIP)} input`);
    await page.keyboard.press("Space");
    assert.ok(!await page.isChecked(`${card(PIP)} input`));
    assert.ok(await page.evaluate(() => document.activeElement.matches(".dist-check")), "focus stays on the tick");
    await page.focus("#btn-play-start");
    await page.keyboard.press("Enter");
    await says(page, "Started Cooking on 1 of 1.");
    await page.keyboard.press("Escape");
    await app.waitFor("play-overlay", false);
});

for (const [width, height] of [[1440, 900], [1440, 600], [820, 600], [390, 844], [390, 640]]) {
    await t(`fits ${width}x${height}`, { viewport: { width, height } }, async (app, page) => {
        const shot = async (name) => { if (shots) await page.screenshot({ path: `${shots}/${name}-${width}x${height}.png` }); };
        const look = async (id, name) => { await shot(name); await fits(page, id); };
        const inView = async () => {
            for (const b of ["#btn-play-start", "#btn-play-stop"]) {
                const r = await page.locator(b).boundingBox();
                assert.ok(r && r.y >= 0 && r.y + r.height <= height, `${b} is out of view: ${JSON.stringify(r)}`);
            }
        };
        await app.openSaved(0);
        await app.connectHub();
        await app.openHubMenu();
        await look("controller-menu-overlay", "menu");
        if (height === 600 && width === 820) {   // a phone held sideways: every tile in view
            await page.setViewportSize({ width: 844, height: 390 });
            const cut = await page.$$eval(".hub-tile", (tiles) => {
                const card = document.querySelector(".overlay-card-hub").getBoundingClientRect();
                return tiles.filter((x) => x.getBoundingClientRect().bottom > card.bottom).map((x) => x.id);
            });
            assert.deepEqual(cut, []);
            await page.setViewportSize({ width, height });
        }
        await page.click("#btn-ctl-play");
        await ready(app);
        await look("play-overlay", "play-games");
        await inView();
        await pick(page, "Color Quest");
        await page.click("#btn-play-start");
        await says(page, "2 say they are playing it.");
        await look("play-overlay", "play-started");
        await inView();
        await hub(page, { old: true });
        await page.click("#btn-play-close-x");
        await page.evaluate(() => window.__app.openPlay());
        await says(page, TOO_OLD_TEXT);
        assert.equal(await page.locator(".overlay-card-play button:visible").count(), 1, "only the X");
        await look("play-overlay", "play-old-hub");
    });
}

await browser.close();
server.close();
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
