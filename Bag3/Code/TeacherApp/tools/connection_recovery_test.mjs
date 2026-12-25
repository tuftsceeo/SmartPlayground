#!/usr/bin/env node
/**
 * connection_recovery_test.mjs: the one hub connection in a real page, against
 * a pretend teacher hub (app_harness.mjs): refresh, unplug, replug, a second
 * tab, the connect pop-up, leaving in the middle of a send, and opening the app
 * when the code editor's site (esm.sh) is blocked or silent.
 * No hardware and no real Web Serial is involved.
 *
 * Run from TeacherApp/:
 *   NODE_PATH=$(npm root -g) node tools/connection_recovery_test.mjs [--only WORDS] [--shots DIR]
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { startServer, openApp, SERVE_ROOT, SAVED_GAMES, NEARBY_WANDS } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const arg = (name) => { const at = process.argv.indexOf(name); return at > 0 ? process.argv[at + 1] : null; };
const shots = arg("--shots"), only = arg("--only");
if (shots) mkdirSync(shots, { recursive: true });
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

const state = (page, want) => page.waitForFunction((s) => window.__app.link.state === s, want);
const unplug = (page) => page.evaluate(() => window.__hub.unplug());
const plug = (page) => page.evaluate(() => window.__hub.plug());
const opens = (page) => page.evaluate(() => window.__hub.opens);
const toast = (page, words) => page.locator("#toast").filter({ hasText: words }).waitFor();
const open = (o) => openApp(browser, { origin: server.origin, saved: SAVED_GAMES(), serial: "hub", web: !!shots, ...o });
const shot = async (page, name) => {
    if (shots) await page.screenshot({ path: `${shots}/${name}-${page.viewportSize().width}.png` });
};

async function t(name, opts, fn) {
    if (only && !name.includes(only)) return;
    let app;
    try {
        app = await open(opts);
        app.page.setDefaultTimeout(20000);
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

await t("refresh: the page reconnects by itself, with no click on Connect", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    await page.reload({ waitUntil: "load" });
    await page.waitForFunction(() => window.__app);
    if (await page.isVisible("#modal-passphrase")) await app.unlock();
    await state(page, "live");
    assert.equal(await opens(page), 1);
});

for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    await t(`unplug and replug at ${viewport.width} wide: said once, then back by itself, three times`, { viewport }, async (app, page) => {
        await app.openSaved(0);
        await app.connectHub();
        await shot(page, "connected");
        for (let i = 0; i < 3; i++) {
            await unplug(page);
            await state(page, "lost");
            await toast(page, "Teacher hub disconnected — check the cable.");
            if (i === 0) await shot(page, "unplugged");
            await plug(page);
            await state(page, "live");
        }
        assert.equal(await opens(page), 4);
    });
}

await t("replug while the connect pop-up is open: it closes, and says nothing went wrong", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    await unplug(page);
    await state(page, "lost");
    await app.openConnect();
    await shot(page, "connect-popup");
    await plug(page);
    await state(page, "live");
    await app.waitFor("connect-overlay", false);
});

await t("replug with the Devices page open: the search ends, then runs again", {}, async (app, page) => {
    const scans = (n) => page.waitForFunction((k) => window.__hub.log.filter((c) => c.cmd === "fleet.scan").length >= k, n);
    const found = () => page.waitForFunction((n) => document.querySelectorAll("#dist-cards .dcard").length === n
        && !document.getElementById("btn-dist-rescan").disabled, NEARBY_WANDS.length);
    await app.openSaved(0);
    await app.connectHub();
    await app.openHubMenu();
    await page.click("#btn-ctl-devices");
    await found();
    const before = await page.evaluate(() => window.__hub.log.filter((c) => c.cmd === "fleet.scan").length);
    await unplug(page);
    await state(page, "lost");
    await shot(page, "devices-unplugged");
    await plug(page);
    await state(page, "live");
    await scans(before + 1);
    await found();
});

await t("second tab: told the hub is open in another tab, and connects once that tab lets go", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    const second = await open({ ctx: page.context() });
    await second.openSaved(0);
    await second.openConnect();
    await second.page.click("#btn-connect-box");
    await second.page.locator("#connect-error").filter({ hasText: /another tab/i }).waitFor();
    await shot(second.page, "second-tab");
    await state(page, "live");                       // the first tab is not disturbed
    await page.evaluate(() => window.__app.hub.leave());
    await second.page.click("#btn-connect-box");
    await state(second.page, "live");
    await second.waitFor("connect-overlay", false);
    assert.deepEqual(second.errors, []);
});

await t("leaving the page: asked first in the middle of a send, not otherwise", {}, async (app, page) => {
    await app.openSaved(0);
    await app.connectHub();
    const asked = [];
    page.on("dialog", async (d) => { asked.push(d.type()); await d.accept(); });
    await page.evaluate(() => window.__app.hub.beginSend());
    await page.reload({ waitUntil: "load" });
    assert.deepEqual(asked, ["beforeunload"]);
    await page.waitForFunction(() => window.__app);
    await page.mouse.click(5, 5);
    await page.reload({ waitUntil: "load" });
    assert.deepEqual(asked, ["beforeunload"]);
});

for (const esm of ["blocked", "hangs"]) {
    await t(`esm.sh ${esm}: the app opens, a game's code shows, and the hub connects`, { esm, mode: "advanced" }, async (app, page) => {
        await app.openSaved(0);
        const code = await page.evaluate(() => window.__app.editor?.getValue?.() ?? document.querySelector("textarea.code-plain")?.value);
        assert.match(code || "", /\w/);
        assert.equal(await page.locator("textarea.code-plain").count(), 1);
        await app.connectHub();
        await shot(page, `no-esm-${esm}`);
    });
}

await browser.close();
server.close();
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
