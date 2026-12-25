#!/usr/bin/env node
/**
 * keep_work_test.mjs: moving between games loses nothing the teacher made and
 * carries nothing over: hand edits in the code drawer, Save & Continue and
 * Discard, "Use as-is", a saved game opened during an interview, the search box.
 *
 * Run from TeacherApp/:
 *   NODE_PATH=$(npm root -g) node tools/keep_work_test.mjs
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { startServer, openApp, SERVE_ROOT, SAVED_GAMES, FREEZE_ASK, freezeReply, displayGame } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

async function t(name, opts, fn) {
    let app;
    try {
        app = await openApp(browser, { origin: server.origin, saved: SAVED_GAMES(), ...opts });
        app.page.setDefaultTimeout(15000);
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

const code = (page, role) => page.evaluate(async (r) => (await import("./js/editor.js")).getCode(r), role);
const edit = (page) => page.evaluate(async () => {
    const m = await import("./js/editor.js");
    m.setCode("# my edit\n" + m.getCode());
});
const hidden = (page, id) => page.locator(id).waitFor({ state: "hidden" });
const home = (page) => page.locator("#view-workspace .brand-home").click();
/** Open the first example's page and use it as it is. */
async function asIs(app) {
    await app.connectHub();
    await app.goHome();
    await app.page.click("#btn-gallery");
    await app.page.locator("#gallery-grid [data-open]").first().click();
    await app.page.click("#btn-use-as-is");
    await app.page.locator("#view-workspace").waitFor();
}

await t("Use as-is leaves nothing of the last game, and shows its code", { serial: "hub" }, async (app, page) => {
    await app.openSaved(1);
    assert.match(await code(page, "icon"), /\S/, "this saved game has a display file");
    await asIs(app);
    await page.waitForFunction(() => document.querySelector("#chat-box .see-code"));
    assert.equal((await code(page, "icon")).includes("def "), false);
    assert.doesNotMatch(await page.innerText("#chat-box"), /Rainbow race/);
    await app.waitFor("btn-send-confirm");
    await page.click("#btn-send-close-x");
    await page.locator("#chat-box .see-code").click();
    await page.locator("#code-drawer").waitFor();
});

await t("a saved game with no code in its chat still opens its code", {}, async (app, page) => {
    await app.openSaved(0);
    await page.locator("#chat-box .see-code").last().click();
    await page.locator("#code-drawer").waitFor();
});

await t("a saved game opened during an interview ends the interview", {}, async (app, page) => {
    await app.newGame();
    await page.evaluate(() => { window.__app.interview = { asked: 1 }; });
    await app.goHome();
    await app.openSaved(0);
    assert.equal(await page.evaluate(() => !!window.__app.interview), false);
});

await t("a hand edit survives See the code, and is asked about", {}, async (app, page) => {
    await app.freezeDanceChat();
    await page.click("#btn-save-game");
    await page.locator(".see-code").last().click();
    const before = await code(page);
    await edit(page);
    await page.click("#btn-close-code");
    await page.locator(".see-code").last().click();
    assert.match(await code(page), /^# my edit/);
    await page.click("#btn-prev");
    assert.equal(await code(page), before);
    await page.click("#btn-next");
    assert.match(await code(page), /^# my edit/);
    await edit(page);
    await page.click("#btn-close-code");
    await home(page);
    await page.locator("#unsaved-overlay").waitFor();
});

await t("Save & Continue with nothing to save stays; Discard asks once", { saved: [] }, async (app, page) => {
    await app.freezeDanceChat();
    await page.evaluate(async () => (await import("./js/editor.js")).setCode(""));
    await home(page);
    await page.click("#btn-unsaved-save");
    await hidden(page, "#unsaved-overlay");
    assert.equal(await page.isVisible("#view-workspace"), true);
    await home(page);
    await page.click("#btn-unsaved-discard");
    await hidden(page, "#view-workspace");
    assert.equal(await page.evaluate(() => window.__app.dirty), false);
});

await t("the search box is empty on the other list", {}, async (app, page) => {
    await page.click("#btn-gallery");
    await page.fill("#gallery-search", "zzz");
    await app.goHome();
    await page.click("#btn-saved");
    assert.equal(await page.inputValue("#gallery-search"), "");
    assert.equal(await page.locator("#gallery-grid h3").count(), 4);
});

await t("leaving the page asks first while a game is not saved or a reply is coming, not otherwise", {}, async (app, page) => {
    const asked = [];
    page.on("dialog", async (d) => { asked.push(d.type()); await d.dismiss(); });
    const refresh = () => page.evaluate(() => { location.reload(); }).then(() => page.waitForTimeout(500));
    await app.freezeDanceChat();
    await refresh();
    assert.deepEqual(asked, ["beforeunload"], "not saved");
    await page.click("#btn-save-game");
    await page.waitForFunction(() => !window.__app.dirty);
    app.replies.push(null);
    await app.send("Make it faster");
    await refresh();
    assert.equal(asked.length, 2, "a reply is on its way");
    await page.evaluate(() => { window.__app.cancelReply(); window.__app.dirty = false; window.__stay = true; });
    await refresh();
    await page.waitForFunction(() => window.__app && !window.__stay);
    assert.equal(asked.length, 2, "nothing to lose");
});

await t("the second device's file is missing: Send waits, says which part, and Write it now gets it", { serial: "hub" }, async (app, page) => {
    const toast = (words) => page.locator("#toast").filter({ hasText: words }).waitFor();
    const confirm = () => page.isVisible("#btn-send-confirm");
    await app.newGame();
    await app.connectHub();
    app.replies.push(`${freezeReply()}\n[NEXT_DEVICE: icon]`, false);
    await app.send(FREEZE_ASK);
    await app.waitRequests(2);
    const chip = page.locator("[data-missing-part]");
    await chip.waitFor();
    assert.match(await page.innerText("#chat-box"), /display part of this game is not written yet/);
    await page.click("#btn-send-box");
    await toast(/display part is not written yet/);
    assert.ok(!await confirm());
    assert.equal(await chip.count(), 1, "one line, not two");
    app.replies.push(null);
    await chip.click();
    await app.waitRequests(3);
    await page.click("#btn-send-box");
    await toast(/still being written/);
    assert.ok(!await confirm());
    await page.evaluate(() => window.__app.cancelReply());
    app.replies.push(`Here it is.\n[DEVICE: icon]\n\`\`\`python\n${displayGame([])}\n\`\`\``);
    await page.evaluate(() => window.__app.writePart("icon", 1));
    assert.match(await code(page, "icon"), /def play/);
    await page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
});

await t("a new request that drops the second device lets the game be sent", { serial: "hub" }, async (app, page) => {
    await app.newGame();
    await app.connectHub();
    app.replies.push(`${freezeReply()}\n[NEXT_DEVICE: icon]`, false);
    await app.send(FREEZE_ASK);
    await app.waitRequests(2);
    app.replies.push(freezeReply());
    await app.send("No display, only wands");
    await page.click("#btn-send-box");
    await app.waitFor("btn-send-confirm");
});

await t("the menu shows the app version", {}, async (app, page) => {
    await app.newGame();
    await page.click("#btn-more");
    assert.match(await page.locator("#app-version").innerText(), /^App version \d{4}-\d\d-\d\d$/);
});

await browser.close();
server.close();
console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
