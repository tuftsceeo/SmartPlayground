/**
 * icons_tab_test.mjs: the workspace's Icons tab by real clicks and keys: the
 * list, opening, drawing, undo, saving, the More menu, a game with no icons,
 * then the layout at several window sizes.
 *
 * Needs Playwright and Chromium. From ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/icons_tab_test.mjs [--web] [--shots DIR]
 * --web loads the real fonts; without it the page uses the fallback ones.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import { startServer, openApp, pyodideDir, SERVE_ROOT, iconsGame } from "./app_harness.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const i = process.argv.indexOf("--shots");
const shots = i >= 0 ? process.argv[i + 1] : null;
if (shots) mkdirSync(shots, { recursive: true });

const server = await startServer(SERVE_ROOT);
const pyodide = pyodideDir();
const browser = await chromium.launch();
const errors = [];
const done = async (app) => { errors.push(...app.errors); await app.close(); };

/** The Icons tab of a saved game that uses `icons`. */
async function openIcons(icons, o = {}, first = icons[0] || null) {
    const app = await openApp(browser, { origin: server.origin, pyodide, web: process.argv.includes("--web"),
        saved: [iconsGame(icons)], ...o });
    await app.openSaved();
    await app.page.click("#btn-icons-view");
    const t = tab(app.page);
    await t.editing(first);
    return { app, page: app.page, t };
}

function tab(page) {
    const maker = page.frameLocator("#icon-maker-frame");
    const until = (fn, arg) => page.waitForFunction(fn, arg, { timeout: 15000 });
    return {
        maker,
        until,
        item: (name) => page.locator(`#icons-list [data-name="${name}"]`),
        /** The Maker holds `name` (null: an unnamed, empty grid) and the page says so. */
        editing: (name) => until((n) => {
            const s = document.getElementById("icon-maker-frame").contentWindow?.iconMaker?.getState();
            const text = document.getElementById("icons-editing").textContent;
            return s && (s.name || null) === n && text === (n ? `Editing “${n}”` : "No icon open");
        }, name),
        pixels: () => page.evaluate(() => JSON.stringify(
            document.getElementById("icon-maker-frame").contentWindow.iconMaker.doc.getPixels())),
        pixelsNot: (old) => until((o) => JSON.stringify(
            document.getElementById("icon-maker-frame").contentWindow.iconMaker.doc.getPixels()) !== o, old),
        pixelsAre: (now) => until((o) => JSON.stringify(
            document.getElementById("icon-maker-frame").contentWindow.iconMaker.doc.getPixels()) === o, now),
        /** Paint near the top left corner, dark in every icon used here. */
        async draw() {
            const crayon = maker.locator("button[aria-label^='Use ']").first();
            await crayon.click();
            const grid = maker.locator("#gridCanvas");
            const { width } = await grid.boundingBox();
            await grid.click({ position: { x: width * 0.1, y: width * 0.1 } });
        },
        toast: (text) => until((s) => document.getElementById("toast").textContent.trim() === s, text),
        list: () => page.locator("#icons-list button").evaluateAll((all) => all.map((b) =>
            `${b.querySelector(".icons-name").textContent} ${b.querySelector(".icons-badge").textContent}`)),
        focused: () => page.evaluate(() => document.activeElement.id),
    };
}

try {
    // -- The list -------------------------------------------------------------
    let { app, page, t } = await openIcons(["snowflake", "dance_floor", "my_sun", "music"]);
    assert.deepEqual(await t.list(), ["snowflake built-in", "my_sun custom", "music built-in", "dance_floor missing"],
        "the game's order, missing ones last");
    assert.equal(await t.item("dance_floor").locator(".icons-thumb").innerText(), "?");
    assert.equal(await page.locator("#icons-list canvas").count(), 3);
    assert.match(await page.innerText("#icons-list-note"), /^Missing icons stop the game being sent: dance_floor\./);
    assert.equal(await page.locator("#icons-list-note.missing").count(), 1);

    // Selecting, by click and by key; the keyboard keeps its place.
    await t.item("my_sun").click();
    await t.editing("my_sun");
    assert.deepEqual(await page.locator("#icons-list [aria-current=true]").evaluateAll((a) => a.map((b) => b.dataset.name)), ["my_sun"]);
    await t.item("music").focus();
    await page.keyboard.press("Enter");
    await t.editing("music");
    assert.equal(await page.evaluate(() => document.activeElement.dataset.name), "music");

    // -- Draw, undo, save ----------------------------------------------------
    await t.item("my_sun").click();
    await t.editing("my_sun");
    const before = await t.pixels();
    await t.draw();
    await t.pixelsNot(before);
    await page.click("#btn-icon-undo");
    await t.pixelsAre(before);
    await t.draw();
    await t.pixelsNot(before);
    const drawn = await t.pixels();
    await page.click("#btn-icon-save");
    await t.toast("Saved “my_sun” into this game");
    await t.item("music").click();
    await t.editing("music");
    await t.item("my_sun").click();
    await t.editing("my_sun");
    await t.pixelsAre(drawn);

    // A missing icon is drawn under its own name, and is then not missing.
    await t.item("dance_floor").click();
    await t.editing("dance_floor");
    await t.draw();
    await page.click("#btn-icon-save");
    await t.toast("Saved “dance_floor” into this game");
    assert.deepEqual(await t.list(), ["snowflake built-in", "dance_floor custom", "my_sun custom", "music built-in"]);
    assert.equal(await page.isVisible("#icons-list-note"), false);

    // -- More menu -----------------------------------------------------------
    const more = page.locator("#btn-icon-more");
    const open = () => page.isVisible("#icon-more-panel");
    await more.focus();
    await page.keyboard.press("Enter");
    assert.equal(await open(), true);
    assert.equal(await more.getAttribute("aria-expanded"), "true");
    await page.keyboard.press("Tab");
    assert.equal(await t.focused(), "btn-icon-adjust");
    await page.keyboard.press("Escape");
    assert.equal(await open(), false);
    assert.equal(await more.getAttribute("aria-expanded"), "false");
    assert.equal(await t.focused(), "btn-icon-more", "Escape gives the focus back");

    const adjust = page.locator("#btn-icon-adjust");
    for (const on of [true, false]) {
        if (!await open()) await page.keyboard.press("Enter");
        await adjust.focus();
        await page.keyboard.press("Space");
        assert.equal(await adjust.getAttribute("aria-checked"), String(on));
        assert.equal(await adjust.evaluate((e) => e.classList.contains("active")), on, "the tick agrees");
    }
    await page.click("#icons-editing");
    assert.equal(await open(), false, "a click elsewhere closes it");
    await more.click();
    await t.maker.locator("#gridCanvas").click({ position: { x: 20, y: 300 } });
    await t.until(() => document.getElementById("icon-more-panel").classList.contains("hidden"));

    await more.click();
    const [file] = await Promise.all([page.waitForEvent("download"), page.click("#btn-icon-export")]);
    assert.match(file.suggestedFilename(), /^dance_floor\./);
    assert.equal(await open(), false);

    // -- Open an icon ---------------------------------------------------------
    await page.click("#btn-icon-import");
    await app.waitFor("icon-samples-overlay");
    await page.click("#icon-samples-close-x");
    await app.waitFor("icon-samples-overlay", false);
    await page.click("#btn-icon-import");
    const sample = page.locator("#icon-samples-grid .samples-item").first();
    const was = await t.pixels();
    await sample.click();
    await app.waitFor("icon-samples-overlay", false);
    await t.pixelsNot(was);
    const sampled = await t.pixels();
    const photo = await page.evaluate(() => {
        const c = document.createElement("canvas");
        c.width = c.height = 64;
        const g = c.getContext("2d");
        g.fillStyle = "#ff2020";
        g.fillRect(8, 8, 30, 48);
        return c.toDataURL().split(",")[1];
    });
    await page.click("#btn-icon-import");
    const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.click("#btn-icon-upload-photo")]);
    await chooser.setFiles({ name: "red_block.png", mimeType: "image/png", buffer: Buffer.from(photo, "base64") });
    await t.pixelsNot(sampled);

    // A saved icon is unsaved work in the game: leaving asks first.
    await page.click("#btn-new-game");
    await app.waitFor("unsaved-overlay");
    await page.click("#btn-unsaved-cancel");
    await app.waitFor("unsaved-overlay", false);
    await done(app);

    // -- No icons in the game ------------------------------------------------
    ({ app, page, t } = await openIcons([]));
    assert.equal(await page.innerText("#icons-list-note"), "This game uses no icons yet.");
    assert.doesNotMatch(await t.pixels(), /[1-9]/, "an empty grid, not the Maker's sample");
    await page.click("#btn-icon-save");
    await t.toast("Nothing to save yet. Draw or open an icon first.");
    await t.draw();
    const empty = await t.pixels();
    assert.match(empty, /[1-9]/);
    await page.click("#btn-sim-view");
    await page.click("#btn-icons-view");
    assert.equal(await t.pixels(), empty, "changing tabs keeps the new drawing");
    await page.click("#btn-icon-save");
    await t.toast("Saved “my_icon” into this game");
    await t.editing("my_icon");
    assert.deepEqual(await t.list(), ["my_icon custom"]);
    await done(app);

    // Saving a missing icon before anything is drawn keeps it missing.
    ({ app, page, t } = await openIcons(["dance_floor"], {}, null));
    await t.item("dance_floor").click();
    await t.editing("dance_floor");
    await page.click("#btn-icon-save");
    await t.toast("Nothing to save yet. Draw or open an icon first.");
    assert.deepEqual(await t.list(), ["dance_floor missing"]);
    await t.draw();
    await page.click("#btn-icon-save");
    await t.toast("Saved “dance_floor” into this game");
    assert.deepEqual(await t.list(), ["dance_floor custom"]);
    await done(app);

    // -- Window sizes ---------------------------------------------------------
    for (const [width, height] of [[390, 667], [390, 844], [768, 600], [820, 600], [820, 1180], [1024, 768], [1200, 800], [1440, 600], [1920, 1080]]) {
        ({ app, page, t } = await openIcons(["music", "snowflake", "my_sun", "dance_floor"], { viewport: { width, height } }));
        const at = `${width}x${height}`;
        const inside = async (loc, what) => {
            await loc.click({ trial: true, timeout: 10000 }).catch((e) => assert.fail(`${what} at ${at}: ${e.message}`));
            const [b, col] = [await loc.boundingBox(), await page.locator(".preview-col").boundingBox()];
            assert.ok(b.x >= col.x && b.x + b.width <= col.x + col.width + 0.5, `${what} runs out of its column at ${at}`);
        };
        for (const name of ["music", "snowflake", "my_sun", "dance_floor"]) await inside(t.item(name), name);
        for (const id of ["btn-icon-import", "btn-icon-undo", "btn-icon-save", "btn-icon-more"]) await inside(page.locator(`#${id}`), id);
        // The menu shows whole wherever its button is; trial clicks would scroll to it.
        await page.evaluate(() => {
            const view = document.getElementById("icons-view");
            const button = document.getElementById("btn-icon-more").getBoundingClientRect();
            view.scrollTop += Math.max(0, button.bottom + 10 - view.getBoundingClientRect().bottom);
        });
        await page.locator("#btn-icon-more").focus();
        await page.keyboard.press("Enter");
        await t.until(() => {
            const el = document.getElementById("icon-more-panel");
            if (el.getAnimations().length) return false;
            const [m, v, body] = [el, document.getElementById("icons-view"), document.querySelector(".ws-body")]
                .map((e) => e.getBoundingClientRect());
            return m.top >= Math.max(v.top, body.top) && m.bottom <= Math.min(v.bottom, body.bottom, innerHeight);
        }).catch(() => assert.fail(`the More menu is cut off at ${at}`));
        for (const id of ["btn-icon-adjust", "btn-icon-export"]) await inside(page.locator(`#${id}`), id);
        await page.keyboard.press("Escape");
        await inside(t.maker.locator("button[aria-label^='Use ']").last(), "the last crayon");
        for (const id of ["btn-send", "user-input"]) await page.locator(`#${id}`).click({ trial: true });
        const over = await page.evaluate(() => {
            const r = (s) => document.querySelector(s).getBoundingClientRect();
            const [v, chat] = [r("#icons-view"), r(".chat-col")];
            const apart = v.right <= chat.left + 0.5 || v.bottom <= chat.top + 0.5;
            const wide = document.documentElement.scrollWidth - innerWidth;
            return { apart, wide, tall: Math.round(v.height), maker: r("#icon-maker-frame").height };
        });
        assert.ok(over.apart, `the editor lies over the chat at ${at}`);
        assert.ok(over.wide <= 0, `the page scrolls sideways at ${at}`);
        assert.ok(over.tall >= 240, `only ${over.tall}px high at ${at}`);
        assert.ok(over.maker >= 240, `the Maker is only ${over.maker}px high at ${at}`);
        if (shots) await page.screenshot({ path: join(shots, `icons-${at}.png`) });
        await done(app);
    }

    assert.deepEqual(errors, []);
    console.log("ok: Icons tab");
} finally {
    await browser.close();
    server.close();
}
