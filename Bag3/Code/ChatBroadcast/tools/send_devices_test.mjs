#!/usr/bin/env node
/**
 * send_devices_test.mjs: "Send to wands" and "Needs a firmware update", with
 * real clicks and keys against a pretend teacher hub (app_harness.mjs):
 * choosing, sending with mixed results, full wands, Start and Stop, Find Me,
 * the paper remote, the update pop-up and back. Then both pop-ups at several
 * window sizes. No hardware is involved.
 *
 * Run from ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/send_devices_test.mjs [--shots DIR]
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { startServer, openApp, fits, SERVE_ROOT, SAVED_GAMES, NEARBY_WANDS } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const at = process.argv.indexOf("--shots");
const shots = at > 0 ? process.argv[at + 1] : null;
if (shots) mkdirSync(shots, { recursive: true });
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

const [PIP, MINE, FREE, OLD, OTHER] = NEARBY_WANDS.map((w) => w.mac);
const HOST = NEARBY_WANDS[0].cls;
const REMOTE = { mac: "A0:B7:65:AA:00:01", kind: "paper_remote", battery: 90, rssi: -50, cls: HOST, v: "0.2.0", gm: ["freeze_dance"] };
const SPLAT = { mac: "A0:B7:65:AA:00:02", kind: "splat_companion", battery: 77, rssi: -50, cls: HOST, v: "0.2.0", role: "splat_host" };
const row = (mac) => `#dist-cards [data-mac="${mac}"]`;
const box = (mac) => `${row(mac)} .dist-check`;
/** Wait until sel shows words that match. */
const says = (page, sel, words) => page.locator(sel).filter({ hasText: words, visible: true }).first().waitFor();
const sent = async (app, cmd) => (await app.hub.sent()).filter((c) => c.cmd === cmd);
/** Wait for the hub to get its nth command of this kind, and return it. */
async function got(app, cmd, n = 1) {
    await app.page.waitForFunction(([c, k]) => window.__hub.log.filter((x) => x.cmd === c).length >= k, [cmd, n]);
    return (await sent(app, cmd))[n - 1];
}
const focused = (page, sel) => page.waitForFunction((s) => document.activeElement?.matches(s), sel);

/** Freeze dance is sent to the hub and "Send to wands" has its list. */
async function devices(app, wands = NEARBY_WANDS, games = []) {
    await app.hub.set({ games, active: null, wands });
    await app.openSaved(0);
    await app.connectHub();
    await app.page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
    await app.page.click("#btn-send-confirm");
    await app.waitFor("btn-send-distribute");
    await app.page.click("#btn-send-distribute");
    await scanned(app, wands);
}
async function scanned(app, wands = NEARBY_WANDS) {
    await app.page.waitForFunction((n) => document.querySelectorAll("#dist-cards .dcard").length === n
        && !document.getElementById("btn-dist-rescan").disabled, wands.length);
}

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

// -- Choosing ---------------------------------------------------------------

await t("choose: groups, who can be picked, and the keyboard keeps its place", {}, async (app, page) => {
    await devices(app);
    assert.deepEqual(await page.locator(".dist-group").evaluateAll((g) => g.map((x) => x.firstChild.textContent)),
        ["Mine (2)", "Not assigned (2)", "Other controller (1)"]);
    assert.ok(await page.isChecked(box(PIP)) && await page.isChecked(box(MINE)) && !await page.isChecked(box(FREE)));
    assert.ok(await page.isDisabled(box(OLD)) && await page.isDisabled(box(OTHER)));
    assert.equal(await page.locator(`${row(OTHER)} .dist-find`).count(), 0);
    await page.focus(box(FREE));
    await page.keyboard.press("Space");
    await page.waitForSelector(`${row(FREE)}.sel`);
    await focused(page, box(FREE));
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await page.waitForSelector(`${row(FREE)} .dist-details`);
    await focused(page, `${row(FREE)} .dist-more`);
    await page.click(`${row(PIP)} .dname-row b`);           // the whole card is a target
    await page.waitForSelector(`${row(PIP)}:not(.sel)`);
    await page.click("#btn-dist-send");
    assert.deepEqual((await got(app, "fleet.distribute")).macs, [MINE, FREE]);
});

await t("refresh keeps the choice; Find Me and edit reach the wand", {}, async (app, page) => {
    await devices(app);
    await page.click(box(FREE));
    await page.click("#btn-dist-rescan");
    await got(app, "fleet.scan", 2);
    await scanned(app);
    assert.ok(await page.isChecked(box(FREE)));
    await page.click(`${row(FREE)} .dist-find`);
    assert.equal((await got(app, "fleet.find")).mac, FREE);
    await page.click(`${row(MINE)} .dist-edit`);
    await page.fill(".dist-nick-input", "zed");
    await page.click('[data-shape="HEART"]');
    await page.click('[data-act="save"]');
    const set = await got(app, "fleet.set");
    assert.deepEqual([set.mac, set.nk, set.sh], [MINE, "ZED", "HEART"]);
    await says(page, `${row(MINE)} .dname-row b`, "ZED");
    await focused(page, `${row(MINE)} .dist-edit`);
});

await t("paper remote: Push games sends the chosen list", {}, async (app, page) => {
    await devices(app, [...NEARBY_WANDS, REMOTE, SPLAT]);
    assert.equal(await page.locator(`${row(SPLAT.mac)} .dist-code i`).count(), 3);
    await says(page, `${row(SPLAT.mac)} .dsub`, "Splat host");
    await page.click(`${row(REMOTE.mac)} .dist-push`);
    for (const name of ["freeze_dance", "tag"]) {          // one on the list already, then a new one
        await page.focus(".dist-push-input");
        await page.keyboard.type(name);
        await page.keyboard.press("Enter");
        assert.equal(await page.inputValue(".dist-push-input"), "");
        await focused(page, ".dist-push-input");
    }
    await page.click('[data-act="push"]');
    assert.deepEqual((await got(app, "fleet.set")).gm.sort(), ["freeze_dance", "tag"]);
});

// -- Sending ----------------------------------------------------------------

await t("send: each wand shows its own state, a failure says why, then Done", {}, async (app, page) => {
    await devices(app);
    await page.click(box(FREE));
    await page.click("#btn-dist-send");
    await got(app, "fleet.distribute");
    await says(page, "#dist-title", "Sending to devices…");
    assert.ok(await page.isDisabled("#btn-dist-send") && await page.isDisabled("#btn-dist-rescan"));
    await app.hub.emit({ type: "dist_progress", mac: PIP, ok: true });
    await app.hub.emit({ type: "dist_progress", mac: MINE, ok: null });
    await says(page, `${row(PIP)} .dstatus`, "Ready");
    await says(page, `${row(MINE)} .dstatus`, "Getting it");
    await says(page, `${row(FREE)} .dstatus`, "Waiting");
    await app.hub.emit({ type: "dist_progress", mac: MINE, ok: false, why: "no_ack" });
    await says(page, `${row(MINE)} .dstatus`, "Failed");
    await says(page, `${row(MINE)} .dist-unfit-note`, "It did not answer.");
    await app.hub.emit({ type: "dist_progress", mac: FREE, ok: true });
    await app.hub.emit({ type: "dist_done", ok: 2, total: 3 });
    await says(page, "#btn-dist-send", /^Done$/);
    // Refresh goes back to choosing, to try again.
    await page.click("#btn-dist-rescan");
    await got(app, "fleet.scan", 2);
    await scanned(app);
    await page.click("#btn-dist-send");
    await got(app, "fleet.distribute", 2);
});

await t("send: X while sending cancels it; Done closes", {}, async (app, page) => {
    await devices(app);
    await page.click("#btn-dist-send");
    await got(app, "fleet.distribute");
    await page.click("#btn-dist-close-x");
    await app.waitFor("distribute-overlay", false);
    await got(app, "fleet.cancel");
});

await t("full wand: the question asks which slot; Cancel, then a slot", {}, async (app, page) => {
    const full = NEARBY_WANDS.map((w) => w.mac === PIP ? { ...w, g: ["a_one", "b_two", "c_three"].map((s) => [s, 1, "p"]) } : w);
    await devices(app, full);
    await page.click("#btn-dist-send");
    await page.waitForSelector(".dist-replace-opt");
    assert.equal((await sent(app, "fleet.distribute")).length, 0);
    await page.click("#dist-replace .btn-secondary");
    await page.waitForSelector(row(PIP));
    await focused(page, "#btn-dist-send");
    await page.keyboard.press("Enter");
    await page.click('.dist-replace-opt[data-slot="1"]');
    const c = await got(app, "fleet.distribute");
    assert.equal(Object.values(c.replace)[0], "b_two");
});

await t("Start and Stop reach the wands that hold the game", {}, async (app, page) => {
    await devices(app, NEARBY_WANDS.map((w) => w.mac === PIP ? { ...w, g: [["freeze_dance", 1, "p"]] } : w));
    await says(page, "#btn-dist-start", "Start on 1");
    await page.click("#btn-dist-start");
    assert.deepEqual((await got(app, "fleet.start")).macs, [PIP]);
    await says(page, "#dist-status", "Started on 1 of 1.");
    await page.click("#btn-dist-stop");
    assert.deepEqual((await got(app, "fleet.stop")).macs, [PIP, MINE]);
    await says(page, "#dist-status", "Stopped on 2 of 2.");
});

// -- Needs update -----------------------------------------------------------

await t("needs update: what Flasher will open with, and back to the same list", {}, async (app, page) => {
    await devices(app);
    await page.click(box(FREE));
    const scans = (await sent(app, "fleet.scan")).length;
    for (const back of ["#btn-fw-back", "#btn-fw-close-x"]) {
        await page.focus(`${row(OLD)} button.dist-badge`);
        await page.keyboard.press("Enter");
        await app.waitFor("firmware-overlay");
        await says(page, "#fw-title", "W-07E2F9 needs a firmware update");
        await says(page, "#fw-text", "We've already picked the right settings for you.");
        await says(page, "#fw-picks", "Flasher will open with");
        await says(page, "#fw-version", "Bag3 — September 2026");
        await says(page, "#fw-device", "Bag3 Wand · XIAO ESP32-C6");
        const link = page.locator("#btn-fw-open");
        const url = new URL(await link.getAttribute("href"));
        assert.equal(url.origin + url.pathname, "https://tuftsceeo.github.io/SmartPlayground/Flasher/");
        assert.deepEqual(Object.fromEntries(url.searchParams), { version: "September_2026", device: "wand3" });
        assert.equal(await link.getAttribute("target"), "_blank");
        assert.match(await link.getAttribute("rel"), /noopener/);
        await page.click(back);
        await app.waitFor("firmware-overlay", false);
        assert.ok(await page.isVisible("#distribute-overlay"));
        assert.ok(await page.isChecked(box(FREE)));
        await focused(page, `${row(OLD)} button.dist-badge`);
    }
    assert.equal((await sent(app, "fleet.scan")).length, scans, "no new scan");
});

await t("needs update: the device has its own picture", {}, async (app, page) => {
    const old = { ...SPLAT, mac: "A0:B7:65:AA:00:03", v: "0.1.0" };
    await devices(app, [...NEARBY_WANDS, old]);
    for (const mac of [OLD, old.mac]) {
        const drawn = await page.locator(`${row(mac)} .dicon svg`).innerHTML();
        await page.click(`${row(mac)} button.dist-badge`);
        await app.waitFor("firmware-overlay");
        assert.equal(await page.locator("#fw-device-icon svg").innerHTML(), drawn);
        await page.click("#btn-fw-back");
        await app.waitFor("firmware-overlay", false);
    }
});

await t("needs update: Open Flasher opens a new tab", {}, async (app, page) => {
    await devices(app);
    await page.click(`${row(OLD)} button.dist-badge`);
    await says(page, "#fw-version", "Bag3");
    await page.context().route("**/Flasher/**", (r) => r.fulfill({ contentType: "text/html", body: "Flasher" }));
    const [tab] = await Promise.all([page.waitForEvent("popup"), page.click("#btn-fw-open")]);
    await tab.waitForURL(/\/SmartPlayground\/Flasher\//);
    assert.equal(await tab.evaluate(() => window.opener), null);
    assert.ok(await page.isVisible("#firmware-overlay"));
});

await t("needs update: without Flasher's lists, no version or device is named", { flasher: false }, async (app, page) => {
    await devices(app);
    await page.click(`${row(OLD)} button.dist-badge`);
    await says(page, "#fw-text", "Flasher updates it over USB.");
    assert.ok(!await page.isVisible("#fw-picks"));
    assert.ok(!(await page.innerText("#firmware-overlay")).includes("already picked"));
    assert.equal(await page.getAttribute("#btn-fw-open", "href"), "https://tuftsceeo.github.io/SmartPlayground/Flasher/");
});

// -- Window sizes -----------------------------------------------------------

/** Nothing on a card runs into anything else on it. */
const overlaps = (page) => page.evaluate(() => [...document.querySelectorAll("#dist-cards .dcard")].flatMap((c) => {
    const parts = [...c.querySelectorAll(".dist-check, .dicon, .thumb5, .dname-row > *, .dsub, .dist-unfit-note, .dbatt, .dist-find, .dstatus")]
        .filter((e) => e.getClientRects().length);
    return parts.flatMap((a, i) => parts.slice(i + 1).filter((b) => {
        const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
        return p.left < q.right - 0.5 && q.left < p.right - 0.5 && p.top < q.bottom - 0.5 && q.top < p.bottom - 0.5;
    }).map((b) => `${c.dataset.mac}: ${a.className || a.tagName} on ${b.className || b.tagName}`));
}));

const MANY = [...NEARBY_WANDS, REMOTE, SPLAT, { ...SPLAT, mac: "A0:B7:65:AA:00:03", v: "0.1.0" },
    { mac: "A0:B7:65:AA:00:04", kind: "icon_display", battery: 100, rssi: -90, cls: HOST, nk: "WWWWWWWW", g: [], v: "0.1.0", sh: "HEART", co: "RED" },
    { ...NEARBY_WANDS[0], g: [["a_one", 1, "p"], ["b_two", 1, "p"], ["c_three", 1, "p"]] }]
    .filter((w, i, all) => all.findLastIndex((x) => x.mac === w.mac) === i);
// Names as long as they can be, and enough games for the "holds N games" note.
await t("cable pulled while sending: the rows fail and the pop-up closes", {}, async (app, page) => {
    await devices(app);
    await page.click("#btn-dist-send");
    await got(app, "fleet.distribute");
    await page.evaluate(() => window.__hub.unplug());
    await says(page, `${row(MINE)}`, "Not connected. Check the cable.");
    await says(page, "#btn-dist-send", "Done");
    await page.click("#btn-dist-close-x");
    await page.locator("#distribute-overlay").waitFor({ state: "hidden" });
});

await t("cable out: Find Me and Send say so", {}, async (app, page) => {
    await devices(app);
    await page.evaluate(() => window.__hub.unplug());
    await says(page, "#toast", "Teacher hub disconnected");
    await page.click(`${row(PIP)} .dist-find`);
    await says(page, "#toast", "Not connected. Check the cable.");
    await page.click("#btn-dist-send");
    await says(page, `${row(MINE)}`, "Not connected. Check the cable.");
});

const LONG = ["rainbow_marathon", "wwwwwwwwwwwwwwww"];
const GAMES = Array.from({ length: 14 }, (_, i) => ({ slug: LONG[i] || `game_${i}`, name: LONG[i] || `game_${i}` }));
const SIZES = [[390, 844], [820, 1180], [1024, 768], [1440, 600], [1440, 900], [1920, 1080], [820, 600], [390, 664]];
for (const [width, height] of SIZES) {
    const small = width < 1200 && height < 700;
    await t(`fits at ${width}x${height}`, { viewport: { width, height } }, async (app, page) => {
        const look = async (id, name) => {
            // The pop-up moves in when it opens; measure it at rest.
            await page.evaluate(() => Promise.all(document.getAnimations()
                .filter((a) => a.effect.getComputedTiming().iterations === 1).map((a) => a.finished)));
            if (shots) await page.screenshot({ path: `${shots}/${width}x${height}_${name}.png` });
            await fits(page, id, { scrolls: small });
            assert.deepEqual(await overlaps(page), [], name);
            assert.deepEqual(await page.locator("#dist-replace button").evaluateAll((all) => all
                .filter((b) => b.scrollWidth > b.clientWidth).map((b) => b.textContent)), [], `${name}: words outside a button`);
        };
        await devices(app, MANY, GAMES);
        await says(page, "#dist-note", "holds 15 games");
        await look("distribute-overlay", "pick");
        await page.click(`${row(PIP)} .dist-edit`);
        await look("distribute-overlay", "edit");
        await page.click('[data-act="cancel"]');
        await page.click(`${row(REMOTE.mac)} .dist-push`);
        await look("distribute-overlay", "push");
        await page.click('#dist-replace [data-act="cancel"]');
        await page.click(`${row(OLD)} button.dist-badge`);
        await says(page, "#fw-version", "Bag3");
        await look("firmware-overlay", "firmware");
        await page.click("#btn-fw-back");
        await page.click("#btn-dist-send");
        await page.waitForSelector(".dist-replace-opt");
        await look("distribute-overlay", "full");
        await page.click('.dist-replace-opt[data-slot="0"]');
        await got(app, "fleet.distribute");
        await app.hub.emit({ type: "dist_progress", mac: PIP, ok: true });
        await app.hub.emit({ type: "dist_progress", mac: MINE, ok: false, why: "timeout" });
        await says(page, `${row(MINE)} .dstatus`, "Failed");
        await look("distribute-overlay", "sending");
    });
}

await browser.close();
server.close();
console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
