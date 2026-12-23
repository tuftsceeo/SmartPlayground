/**
 * icons_tab_test.mjs: the workspace's Icons tab by real clicks and keys: the
 * list, opening, drawing, undo, saving, the More menu, a game with no icons,
 * the "Unsaved changes" pop-up, then the layout at several window sizes.
 *
 * Needs Playwright and Chromium. From ChatBroadcast/:
 *   NODE_PATH=$(npm root -g) node tools/icons_tab_test.mjs [--web] [--shots DIR]
 * --web loads the real fonts; without it the page uses the fallback ones.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import { startServer, openApp, pyodideDir, SERVE_ROOT, SAVED_GAMES, iconsGame, fits } from "./app_harness.mjs";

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
        async draw(tool = "button[aria-label^='Use ']", y = 0.1) {
            await maker.locator(tool).first().click();
            const grid = maker.locator("#gridCanvas");
            const { width } = await grid.boundingBox();
            await grid.click({ position: { x: width * 0.1, y: width * y } });
        },
        /** Draw on the open icon; its pixels before and after. */
        async stroke(y) {
            const before = await this.pixels();
            await this.draw(undefined, y);
            await this.pixelsNot(before);
            return { before, after: await this.pixels() };
        },
        /** Two strokes: undoing the second alone shows, wherever it happens. */
        async strokes() {
            const { before } = await this.stroke();
            return { before, after: (await this.stroke(0.22)).after };
        },
        /** The icon just opened has nothing to undo, and Undo leaves it alone. */
        async nothingToUndo(why) {
            const state = () => page.evaluate(() => {
                const { canUndo, unsaved } = document.getElementById("icon-maker-frame").contentWindow.iconMaker.getState();
                return { canUndo, unsaved };
            });
            const opened = await this.pixels();
            assert.deepEqual(await state(), { canUndo: false, unsaved: false }, why);
            await page.click("#btn-icon-undo");
            assert.equal(await this.pixels(), opened, why);
            assert.equal((await state()).unsaved, false, why);
        },
        unsaved: () => page.evaluate(() => document.getElementById("icon-maker-frame").contentWindow.iconMaker.getState().unsaved),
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
    await page.click("#btn-unsaved-discard");       // the click that closed the More menu drew a cell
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
    assert.equal(await page.isVisible("#unsaved-overlay"), false, "nothing drawn, nothing asked");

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

    // -- Unsaved strokes -------------------------------------------------------
    const PHOTO = (name) => ({ name, mimeType: "image/png", buffer: Buffer.from(photo, "base64") });
    const popup = {
        /** The pop-up is up and says `text`; press `button` in it (null: Escape). */
        async answer(text, button) {
            await app.waitFor("unsaved-overlay");
            assert.equal(await page.innerText("#unsaved-text"), `${text} What would you like to do?`);
            if (button) await page.click(`#btn-unsaved-${button}`);
            else await page.keyboard.press("Escape");
            await app.waitFor("unsaved-overlay", false);
        },
        none: async (why) => assert.equal(await page.isVisible("#unsaved-overlay"), false, why),
    };
    const SUN = "You changed “my_sun” but didn't save it.";
    const savedIcons = () => page.evaluate(() => {
        const g = window.__app;
        return JSON.parse(localStorage.getItem(Object.keys(localStorage).find((k) =>
            localStorage.getItem(k).includes('"roleCode"')))).find((x) => x.id === g.savedId).icons;
    });
    const flat = (pixels) => JSON.parse(pixels).flat();

    ({ app, page, t } = await openIcons(["snowflake", "my_sun", "music", "dance_floor"]));
    await t.item("my_sun").click();
    await t.editing("my_sun");
    await popup.none("opened, not changed");
    let { before: sun, after: sunny } = await t.stroke();
    assert.equal(await t.unsaved(), true);
    await page.click("#btn-icon-undo");
    await t.pixelsAre(sun);
    assert.equal(await t.unsaved(), false, "drawn and undone is not unsaved");
    await t.item("music").click();
    await t.editing("music");
    await popup.none("drawn and undone");

    // Undo stops at the icon it belongs to.
    await t.item("my_sun").click();
    await t.editing("my_sun");
    await t.strokes();
    await t.item("music").click();
    await popup.answer(SUN, "discard");
    await t.editing("music");
    await t.nothingToUndo("a listed icon");
    await t.item("my_sun").click();
    await t.editing("my_sun");
    await t.stroke();

    // The list: Cancel, X and Escape stay, with the strokes and their undo.
    for (const stay of ["cancel", "close-x", null]) {
        await t.item("music").click();
        await popup.answer(SUN, stay);
        await t.editing("my_sun");
        assert.equal(await t.pixels(), sunny);
        assert.equal(await page.evaluate(() => document.activeElement.dataset.name), "music", "the focus goes back");
    }
    await page.click("#btn-icon-undo");
    await t.pixelsAre(sun);
    await t.stroke();
    // A missing icon takes the open picture along, so "my_sun" would lose its change.
    await t.item("dance_floor").click();
    await popup.answer(SUN, "discard");
    await t.editing("dance_floor");
    await t.pixelsAre(sun);
    await t.stroke();
    await t.item("dance_floor").click();
    await popup.none("the same missing icon keeps its drawing");
    await t.pixelsAre(sunny);
    await t.item("my_sun").click();
    await popup.answer("You changed “dance_floor” but didn't save it.", "discard");
    await t.editing("my_sun");
    await t.pixelsAre(sun);
    await page.click("#btn-icon-undo");
    assert.equal(await t.pixels(), sun);
    await t.stroke();
    await t.item("my_sun").click();                 // opening it again would drop them too
    await popup.answer(SUN, "save");
    await t.toast("Saved “my_sun” into this game");
    await t.pixelsAre(sunny);
    assert.equal(await t.unsaved(), false);

    // Open: a sample, then a photo. Looking at the samples loses nothing.
    await t.item("music").click();
    await t.editing("music");
    await t.strokes();
    const MUSIC = "You changed “music” but didn't save it.";
    const pickSample = async () => {
        await page.click("#btn-icon-import");
        await app.waitFor("icon-samples-overlay");
        await popup.none("only looking");
        await page.locator("#icon-samples-grid .samples-item").first().click();
    };
    const drawnMusic = await t.pixels();
    await pickSample();
    await popup.answer(MUSIC, "cancel");
    assert.equal(await page.isVisible("#icon-samples-overlay"), false);
    assert.equal(await t.pixels(), drawnMusic);
    await page.setInputFiles("#icon-file-input", PHOTO("red_block.png"));
    await popup.answer(MUSIC, "cancel");
    assert.equal(await t.pixels(), drawnMusic);
    await pickSample();
    await popup.answer(MUSIC, "save");
    await t.pixelsNot(drawnMusic);
    await t.nothingToUndo("a sample");
    await t.item("music").click();
    await t.editing("music");
    await t.pixelsAre(drawnMusic);
    await page.setInputFiles("#icon-file-input", PHOTO("red_block.png"));
    await t.editing("red_block");
    await popup.none("saved since");
    // Undo inside a photo, and not past it.
    const block = await t.stroke();
    await page.click("#btn-icon-undo");
    await t.pixelsAre(block.before);
    await t.nothingToUndo("a photo with its stroke undone");
    await t.strokes();
    await page.setInputFiles("#icon-file-input", PHOTO("2034.png"));
    await popup.answer("You changed “red_block” but didn't save it.", "discard");
    await t.editing("2034");
    await t.nothingToUndo("a photo");

    // A name the Maker refuses: not kept, so it stays.
    const refused = await t.stroke();
    await t.item("music").click();
    await popup.answer("You changed “2034” but didn't save it.", "save");
    await t.maker.locator(".toast-error").first().waitFor();
    await t.editing("2034");
    assert.equal(await t.pixels(), refused.after);
    await t.item("music").click();
    await popup.answer("You changed “2034” but didn't save it.", "discard");
    await t.editing("music");

    // Cropping is a change like any other, and strokes stay on top of it.
    await page.setInputFiles("#icon-file-input", PHOTO("red_block.png"));
    await t.editing("red_block");
    const uncropped = await t.pixels();
    await t.maker.locator("#cropBtn").click();
    await t.maker.locator(".cropper-view-box").waitFor();
    await t.maker.locator(".crop-foot #cmCancel").click();
    assert.equal(await t.unsaved(), false, "a crop called off changes nothing");
    await t.maker.locator("#cropBtn").click();
    await t.maker.locator(".cropper-view-box").waitFor();
    await t.maker.locator(".cropper-crop-box[role=group]").waitFor();   // set when it takes drags
    const corner = t.maker.locator(".cropper-point.point-se");
    await corner.hover();                           // waits until the dialog stops moving
    const at = await corner.boundingBox();
    await page.mouse.down();
    await page.mouse.move(at.x - 90, at.y - 90, { steps: 4 });
    await page.mouse.up();
    if (shots) await page.screenshot({ path: join(shots, "crop.png") });
    await t.maker.locator("#cmApply").click();
    await t.pixelsNot(uncropped);
    assert.equal(await t.unsaved(), true);
    await t.item("snowflake").click();
    await popup.answer("You changed “red_block” but didn't save it.", "discard");
    await t.editing("snowflake");

    // The Simulation tab: coming back opens the starting icon again.
    const tabs = async (sim) => {
        await page.waitForSelector("#icons-view", { state: sim ? "hidden" : "visible" });
        assert.equal(await page.getAttribute("#btn-sim-view", "aria-selected"), String(sim));
    };
    const FLAKE = "You changed “snowflake” but didn't save it.";
    const flake = await t.stroke();
    await page.click("#btn-sim-view");
    await popup.answer(FLAKE, "cancel");
    await tabs(false);
    assert.equal(await t.pixels(), flake.after);
    // A chat reply can close the tab without a click: the strokes are kept.
    await page.evaluate(() => window.__app.closeIconsView());
    await page.click("#btn-icons-view");
    await tabs(false);
    assert.equal(await t.pixels(), flake.after);
    await page.click("#btn-sim-view");
    await popup.answer(FLAKE, "discard");
    await tabs(true);
    await page.click("#btn-icons-view");
    await t.editing("snowflake");
    await t.pixelsAre(flake.before);
    await t.stroke();
    await page.click("#btn-sim-view");
    await popup.answer(FLAKE, "save");
    await tabs(true);
    await page.click("#btn-icons-view");
    await t.pixelsAre(flake.after);
    await page.click("#btn-sim-view");
    await tabs(true);
    await popup.none("saved");
    await done(app);

    // Leaving a game: one pop-up covers the icon and the game.
    ({ app, page, t } = await openIcons(["my_sun", "music"]));
    ({ before: sun, after: sunny } = await t.stroke());
    await page.click("#btn-new-game");
    await popup.answer(SUN, "cancel");
    assert.equal(await t.pixels(), sunny);
    await t.item("my_sun").focus();
    await page.click("#btn-new-game");
    await popup.answer(SUN, "save");
    await page.waitForSelector('[data-ng="interview"]');
    await popup.none("one pop-up for one click");
    await app.openSaved();
    await page.click("#btn-icons-view");
    await t.editing("my_sun");
    await t.pixelsAre(sunny);
    assert.deepEqual((await savedIcons()).my_sun, flat(sunny), "saved with the game, not only into it");

    await t.item("music").click();
    await t.editing("music");
    const note = await t.stroke();
    await page.click("#btn-icon-save");
    await t.toast("Saved “music” into this game");
    await t.item("my_sun").click();
    await t.editing("my_sun");
    await page.click("#btn-icon-undo");
    assert.equal(await t.pixels(), sunny);
    await t.draw('[data-tool="eraser"]');
    await t.pixelsNot(sunny);
    const name = await page.evaluate(() => window.__app.gameName);
    const both = `“${name}” hasn't been saved yet, and you changed “my_sun” but didn't save it.`;
    await page.locator(".brand-home:visible").click();
    await popup.answer(both, "cancel");
    await page.locator(".brand-home:visible").click();
    await popup.answer(both, "discard");
    await app.waitFor("btn-saved");
    assert.equal(await t.unsaved(), false, "discarded, so not asked about again");
    // The tab was left showing: the next game shows its own icon there.
    await app.openSaved();
    await t.editing("my_sun");
    await t.pixelsAre(sunny);
    assert.notDeepEqual((await savedIcons()).music, flat(note.after), "discarded with the game");
    await done(app);

    // The next game has no icons: an empty grid, with nothing to undo.
    const { id, updatedAt } = SAVED_GAMES()[1];
    ({ app, page, t } = await openIcons(["my_sun"], { saved: [iconsGame(["my_sun"]), { ...iconsGame([]), id, updatedAt }] }));
    await t.strokes();
    await page.locator(".brand-home:visible").click();
    await popup.answer(SUN, "discard");
    await app.openSaved(1);
    await t.editing(null);
    assert.ok(flat(await t.pixels()).every((c) => !c));
    await t.nothingToUndo("an empty grid");
    await done(app);

    // A drawing without a name follows the same rule.
    ({ app, page, t } = await openIcons([]));
    const NEW = "You drew a new icon but didn't save it.";
    const drawing = await t.stroke();
    await page.click("#btn-sim-view");
    await tabs(true);
    await popup.none("this drawing is kept");
    await page.click("#btn-icons-view");
    assert.equal(await t.pixels(), drawing.after);
    await pickSample();
    await popup.answer(NEW, "cancel");
    await t.editing(null);
    await page.click("#btn-new-game");
    await popup.answer(NEW, "save");
    await page.waitForSelector('[data-ng="interview"]');
    await app.openSaved();
    await page.click("#btn-icons-view");
    await t.editing("my_icon");
    await t.pixelsAre(drawing.after);
    await done(app);

    // Named by picking the missing icon: nothing is lost, nothing asked.
    ({ app, page, t } = await openIcons(["dance_floor"], {}, null));
    const dance = await t.stroke();
    await t.item("dance_floor").click();
    await t.editing("dance_floor");
    await popup.none("the drawing got its name");
    assert.equal(await t.pixels(), dance.after);
    await page.click("#btn-icon-undo");             // still its own stroke
    await t.pixelsAre(dance.before);
    await done(app);

    // A missing icon starts from the open picture, saved or dropped or saved
    // earlier; that picture's strokes are not its own to undo.
    for (const how of ["save", "discard", "button"]) {
        ({ app, page, t } = await openIcons(["my_sun", "dance_floor"]));
        const drawn = await t.strokes();
        if (how === "button") {
            await page.click("#btn-icon-save");
            await t.toast("Saved “my_sun” into this game");
        }
        await t.item("dance_floor").click();
        if (how !== "button") await popup.answer(SUN, how);
        await t.editing("dance_floor");
        await t.pixelsAre(how === "discard" ? drawn.before : drawn.after);
        await popup.none("nothing left to lose");
        await t.nothingToUndo(`a missing icon, ${how}`);
        const own = await t.stroke(0.34);
        assert.equal(await t.unsaved(), true);
        await page.click("#btn-icon-undo");
        await t.pixelsAre(own.before);
        await done(app);
    }

    // The pop-up with its longest sentence.
    for (const [width, height] of [[390, 844], [820, 1180], [1440, 900], [1920, 1080]]) {
        ({ app, page, t } = await openIcons(["my_sun"], { viewport: { width, height } }));
        await t.stroke();
        await page.evaluate(() => { window.__app.gameName = "Freeze Dance With Friends"; window.__app.dirty = true; });
        await page.click("#btn-new-game");
        await app.waitFor("unsaved-overlay");
        if (shots) await page.screenshot({ path: join(shots, `unsaved-${width}.png`) });
        await fits(page, "unsaved-overlay");
        await done(app);
    }

    // The Icon Maker's own page forgets the last icon's strokes too.
    {
        const own = await browser.newPage();
        own.on("pageerror", (e) => errors.push(String(e)));
        await own.route((u) => u.origin !== server.origin, (r) => r.fulfill({ status: 204, body: "" }));
        await own.goto(`${server.origin}/IconEditor/webapp/`);
        await own.waitForFunction(() => window.iconMaker?.getState().hasIcon);
        const px = () => own.evaluate(() => JSON.stringify(window.iconMaker.doc.getPixels()));
        await own.locator("#gridCanvas").click({ position: { x: 20, y: 20 } });
        await own.waitForSelector("#btnUndo:enabled");
        await own.selectOption("#fixtureSelect", "lemon");
        await own.waitForFunction(() => window.iconMaker.getState().name === "lemon");
        await own.waitForSelector("#btnUndo:disabled");
        const lemon = await px();
        await own.locator("#gridCanvas").click({ position: { x: 20, y: 20 } });
        assert.notEqual(await px(), lemon);
        await own.click("#btnUndo:enabled");
        assert.equal(await px(), lemon);
        await own.close();
    }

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
