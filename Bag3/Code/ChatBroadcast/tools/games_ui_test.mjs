/**
 * games_ui_test.mjs: My games, Example games and game detail, by real clicks
 * and keys, then the layout at 390, 820, 1440 and 1920 wide.
 *
 * Needs Playwright and Chromium. From ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/games_ui_test.mjs [--shots DIR]
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import { startServer, openApp, pyodideDir, SERVE_ROOT, SAVED_GAMES } from "./app_harness.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const i = process.argv.indexOf("--shots");
const shots = i >= 0 ? process.argv[i + 1] : null;
if (shots) mkdirSync(shots, { recursive: true });

const server = await startServer(SERVE_ROOT);
const { origin } = server;
const pyodide = pyodideDir();
const browser = await chromium.launch();
const open = (o) => openApp(browser, { origin, pyodide, web: true, ...o });
const errors = [];
const done = async (app) => { errors.push(...app.errors); await app.close(); };
const shot = (page, name) => shots && page.screenshot({ path: join(shots, `${name}.png`) });
const names = (page) => page.locator("#gallery-grid h3").allInnerTexts();

try {
    // -- My games ------------------------------------------------------------
    let app = await open({ saved: SAVED_GAMES() });
    let { page } = app;
    await page.click("#btn-saved");
    assert.deepEqual(await names(page), ["Freeze dance", "Rainbow race", "Our melody", "Jump count"]);
    assert.deepEqual(await page.locator(".card-note").allInnerTexts(), ["just now", "2 hours ago", "yesterday", "5 days ago"]);
    assert.equal(await page.isVisible("#btn-station-catalog"), false, "NFC Station is Advanced only");
    assert.equal(await page.isVisible("#gallery-chips"), false);

    const card = (n) => page.locator("#gallery-grid .game-card").nth(n);
    await card(0).locator("[data-more]").click();
    assert.equal(await page.locator(".card-menu:visible").count(), 1);
    await card(1).locator("[data-more]").click();
    assert.equal(await page.locator(".card-menu:visible").count(), 1, "one menu at a time");
    await page.click("#gallery-title");
    assert.equal(await page.locator(".card-menu:visible").count(), 0, "a click elsewhere closes it");

    const rename = async (n) => {
        await card(n).locator("[data-more]").click();
        await card(n).locator("[data-rename]").click();
        assert.equal(await page.locator(".card-menu:visible").count(), 0);
        return card(n).locator("input");
    };
    const before = (await card(0).boundingBox()).height;
    let field = await rename(0);
    assert.equal(await field.evaluate((e) => e === document.activeElement), true);
    assert.equal((await card(0).boundingBox()).height, before, "the card keeps its height");
    await shot(page, "rename");
    await page.keyboard.type("Nope");
    await page.keyboard.press("Escape");
    assert.equal((await names(page))[0], "Freeze dance");
    await rename(0);
    await page.keyboard.type("Statues");
    await page.keyboard.press("Enter");
    assert.equal((await names(page))[0], "Statues");
    field = await rename(1);
    await field.fill("Race");
    await card(1).locator(".card-rename-ok").click();
    assert.equal((await names(page))[1], "Race");
    field = await rename(1);
    await field.fill("Lost");
    await card(1).locator(".card-rename-cancel").click();
    assert.equal((await names(page))[1], "Race");

    await page.click("#gallery-search");
    await page.keyboard.type("melody");
    assert.deepEqual(await names(page), ["Our melody"]);
    await page.fill("#gallery-search", "zzz");
    assert.equal(await page.locator(".game-card").count(), 0);
    assert.equal(await page.innerText(".gallery-empty"), "No games match your search.");
    await shot(page, "no-match");
    await page.fill("#gallery-search", "");

    await card(3).locator("[data-more]").click();
    await card(3).locator("[data-delete]").click();
    await shot(page, "delete");
    await card(3).locator("[data-cancel-del]").click();
    assert.equal((await names(page)).length, 4);
    await card(3).locator("[data-more]").click();
    await card(3).locator("[data-delete]").click();
    await card(3).locator("[data-confirm-del]").click();
    assert.deepEqual(await names(page), ["Statues", "Race", "Our melody"]);
    assert.equal((await page.evaluate(() => JSON.parse(localStorage["wandcoder.savedGames"]))).length, 3);

    await card(0).focus();                                   // the card itself opens too
    await page.keyboard.press("Enter");
    await app.waitFor("view-workspace");
    assert.equal(await page.innerText("#ws-name-label"), "Statues");
    await done(app);

    app = await open({ saved: [] });
    ({ page } = app);
    await page.click("#btn-saved");
    assert.equal(await page.innerText(".gallery-empty"), "No saved games yet — open a workspace and tap Save.");
    await page.fill("#gallery-search", "zzz");
    assert.match(await page.innerText(".gallery-empty"), /No saved games yet/);
    await page.fill("#gallery-search", "");
    await shot(page, "empty");
    await page.click("#btn-gallery-new");
    await app.waitFor("view-workspace");
    await done(app);

    // -- Send games to NFC Station (Advanced) ----------------------------------
    app = await open({ saved: SAVED_GAMES(), mode: "advanced" });
    ({ page } = app);
    await page.click("#btn-saved");
    assert.equal(await page.isVisible("#station-catalog-status"), false);
    await page.click("#btn-station-catalog");                // the pretend port picker never returns
    assert.match(await page.innerText("#station-catalog-status"), /Pick the NFC Station/);
    assert.equal(await page.isDisabled("#btn-station-catalog"), true);
    await shot(page, "advanced-mine");
    await page.locator('#view-gallery [data-nav="examples"]').click();
    assert.equal(await page.isVisible("#btn-station-catalog"), false);
    assert.equal(await page.isVisible("#station-catalog-status"), false);
    await page.locator('[data-id="melody"] [data-open]').click();
    await page.waitForSelector("#detail-sim");
    await app.simRunning();
    await shot(page, "advanced-detail");
    await done(app);

    // -- Example games and detail, no hub --------------------------------------
    app = await open({});
    ({ page } = app);
    await page.click("#btn-gallery");
    const all = (await names(page)).length;
    for (const id of ["sound", "color", "multi"]) {
        await page.click(`.chip[data-id="${id}"]`);
        const n = (await names(page)).length;
        assert.ok(n > 0 && n < all, id);
        assert.deepEqual(await page.locator('.chip[aria-pressed="true"]').evaluateAll((e) => e.map((x) => x.dataset.id)), [id]);
    }
    await page.fill("#gallery-search", "zzz");
    assert.equal(await page.locator(".game-card").count(), 0);
    await page.fill("#gallery-search", "");
    await page.click('.chip[data-id="all"]');
    await page.locator('#view-gallery [data-nav="saved"]').click();
    assert.equal(await page.innerText("#gallery-title"), "My games");
    await page.locator('#view-gallery [data-nav="examples"]').click();
    assert.equal(await page.innerText("#gallery-title"), "Example games");

    await page.locator('[data-id="melody"]').click({ position: { x: 20, y: 20 } });
    await app.waitFor("detail-tag-note");
    assert.equal(await page.textContent("#detail-tag-note"), "needs 8 NFC tags");
    assert.equal(await page.innerText("#detail-devices"), "Wand · 8 NFC tags");
    assert.equal(await page.isDisabled("#btn-use-as-is"), true);
    assert.equal(await page.getAttribute("#btn-use-as-is", "title"), "Connect to the teacher hub first");
    await app.simRunning();
    await shot(page, "detail-melody");
    for (const kind of ["game-over", "cant-simulate", "paused"]) {
        await page.evaluate((k) => document.getElementById("detail-sim").showOverlay(k), kind);
        await page.waitForTimeout(200);
        assert.equal(await page.locator(".detail-preview.has-popup").count(), kind === "paused" ? 0 : 1);
        await shot(page, `detail-${kind}`);
        await page.evaluate(() => document.getElementById("detail-sim").hideOverlay());
    }
    await page.click("#btn-detail-back");
    assert.equal(await page.innerText("#gallery-title"), "Example games");
    assert.equal(await page.locator("#detail-sim").count(), 0, "the practice window stops on the way out");
    await page.locator('[data-id="freezedance"] [data-open]').click();
    assert.equal(await page.isVisible("#detail-tag-note"), false);
    app.replies.push("What shall we change?");
    await page.click("#btn-remix");
    await app.waitFor("view-workspace");
    await app.waitRequests(1);
    await done(app);

    // -- Use as-is, with the pretend hub ---------------------------------------
    app = await open({ serial: "hub" });
    ({ page } = app);
    await app.newGame();
    await app.connectHub();
    await app.goHome();
    await page.click("#btn-gallery");
    await page.locator('[data-id="freezedance"] [data-open]').click();
    await page.click("#btn-use-as-is");
    await app.waitFor("view-workspace");
    await app.waitFor("btn-send-confirm");
    await done(app);

    // -- Widths --------------------------------------------------------------
    for (const width of [390, 820, 1440, 1920]) {
        app = await open({ saved: SAVED_GAMES(), viewport: { width, height: 900 }, mode: width === 820 ? "advanced" : "simple" });
        ({ page } = app);
        const fits = async (what) => {
            const wide = await page.evaluate(() => [...document.querySelectorAll(".view-panel:not(.hidden) *")]
                .filter((e) => { const r = e.getBoundingClientRect(); return r.width && (r.right > innerWidth + 1 || r.left < -1); })
                .map((e) => e.id || e.className));
            assert.deepEqual(wide, [], `${what} at ${width}`);
            const r = await page.locator(".game-card:visible").evaluateAll((c) => c.map((e) => e.getBoundingClientRect().toJSON()));
            r.forEach((a, n) => r.slice(n + 1).forEach((b) => assert.ok(a.right <= b.left || b.right <= a.left
                || a.bottom <= b.top || b.bottom <= a.top, `cards overlap at ${width}`)));
        };
        const headerStays = async (view) => {
            await page.mouse.move(width / 2, 800);
            await page.mouse.wheel(0, 3000);
            await page.waitForTimeout(100);
            assert.equal((await page.locator(`${view} .app-header`).boundingBox()).y, 0, `${view} header at ${width}`);
        };
        await page.click("#btn-saved");
        await fits("My games");
        await shot(page, `mine-${width}`);
        await page.locator('#view-gallery [data-nav="examples"]').click();
        await fits("Example games");
        await shot(page, `examples-${width}`);
        await headerStays("#view-gallery");
        const last = page.locator("#gallery-grid [data-open]").last();
        assert.ok((await last.boundingBox()).y < 900, `the last card scrolls into view at ${width}`);
        await page.locator('[data-id="melody"] [data-open]').click();
        await page.waitForSelector("#detail-sim");
        await app.simRunning();
        await fits("detail");
        const panel = (await page.locator("#detail-preview").boundingBox()).width;
        assert.ok(panel >= Math.min(width - 40, 560), `the preview is ${panel} wide at ${width}`);
        await shot(page, `detail-${width}`);
        // A pop-up stays on the area it dims: the panel, or the window on a phone.
        for (const kind of ["cant-simulate", "game-over"]) {
            const { card, dim } = await page.evaluate((k) => {
                const sim = document.getElementById("detail-sim");
                sim.showOverlay(k);
                const root = sim.wand.shadowRoot || sim.wand._root;
                const box = (e) => e.getBoundingClientRect().toJSON();
                const scrim = root.querySelector(".ov-scrim");
                const own = getComputedStyle(scrim).backgroundColor !== "rgba(0, 0, 0, 0)";
                root.querySelector(".ov-card").style.animation = "none";
                return { card: box(root.querySelector(".ov-card")), dim: box(own ? scrim : document.getElementById("detail-preview")) };
            }, kind);
            assert.ok(card.top >= dim.top && card.bottom <= dim.bottom && card.left >= dim.left && card.right <= dim.right,
                `${kind} at ${width}: ${JSON.stringify({ card, dim })}`);
            if (width === 390) assert.deepEqual([dim.top, dim.bottom, dim.width], [0, 900, 390]);
            await shot(page, `detail-${kind}-${width}`);
            await page.evaluate(() => document.getElementById("detail-sim").hideOverlay());
        }
        await headerStays("#view-detail");
        await page.locator("#btn-use-as-is").scrollIntoViewIfNeeded();
        await shot(page, `detail-end-${width}`);
        await done(app);
    }
    assert.deepEqual(errors, []);
    console.log("games_ui_test: ok");
} finally {
    await browser.close();
    server.close();
}
