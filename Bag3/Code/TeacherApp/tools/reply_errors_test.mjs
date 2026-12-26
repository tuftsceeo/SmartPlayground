#!/usr/bin/env node
/**
 * reply_errors_test.mjs: chat replies that end badly (too long, cut short, the
 * network lost half way) and saves that cannot be kept. The teacher is told,
 * and the game they had stays as it was.
 *
 * Run from TeacherApp/:
 *   NODE_PATH=$(npm root -g) node tools/reply_errors_test.mjs
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { startServer, openApp, SERVE_ROOT, SAVED_GAMES, freezeReply, freezeDance, displayGame } from "./app_harness.mjs";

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
const code = (page, role = "wand") => page.evaluate(async (r) => (await import("./js/editor.js")).getCode(r), role);
const chat = (page) => page.innerText("#chat-box");
const HALF = "Here is the change.\n```python\nimport time\n\ndef play(nfc, leds, buz, accel, i2c, enow, batt=None):\n    while Tr";

for (const [what, stop] of [["too long", "max_tokens"], ["cut short with no reason", null]]) {
    await t(`a reply ${what} is asked for again once, and the shorter one is used`, {}, async (app, page) => {
        await app.newGame();
        app.replies.push({ text: HALF, stop }, freezeReply());
        await app.send("Make freeze dance");
        await app.waitRequests(2);
        assert.match(app.requests[1].body.messages.at(-1).content, /cut off/);
        assert.match(await code(page), /def play/);
        assert.doesNotMatch(await chat(page), /while Tr/);
    });
}

await t("a reply that is too long twice says so and leaves the game as it was", {}, async (app, page) => {
    await app.freezeDanceChat();
    const before = await code(page);
    app.replies.push({ text: HALF, stop: "max_tokens" }, { text: HALF, stop: "max_tokens" });
    await app.send("Make it much longer");
    await app.waitRequests(3);
    assert.match(await chat(page), /too long and got cut off, so your game was not changed/);
    assert.equal(await code(page), before);
    await page.waitForTimeout(500);
    assert.equal(app.requests.length, 3, "not asked a third time");
});

await t("the network lost half way: no half-written code stays, the game does", {}, async (app, page) => {
    await app.freezeDanceChat();
    const before = await code(page);
    await page.evaluate((half) => {
        const real = window.fetch;
        window.fetch = (url, o) => {
            if (!String(url).includes("anthropic")) return real(url, o);
            window.fetch = real;
            const ev = { type: "content_block_delta", delta: { type: "text_delta", text: half } };
            return Promise.resolve(new Response(new ReadableStream({
                start(c) {
                    c.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(ev)}\n\n`));
                    setTimeout(() => c.error(new TypeError("network error")), 400);
                },
            }), { status: 200 }));
        };
    }, HALF);
    await page.fill("#user-input", "Make it blue");
    await page.click("#btn-send");
    await page.waitForFunction(() => /Here is the change/.test(document.getElementById("chat-box").innerText));
    await page.waitForFunction(() => /Network error/.test(document.getElementById("chat-box").innerText));
    await page.waitForTimeout(300);
    assert.doesNotMatch(await chat(page), /Here is the change|while Tr/);
    assert.equal(await code(page), before);
    app.replies.push("Yes.");
    await app.send("Hello?");
    const roles = app.requests.at(-1).body.messages.map((m) => m.role);
    assert.ok(roles.every((r, i) => !i || r !== roles[i - 1]), `turns alternate: ${roles}`);
});

await t("no room to save: the teacher is told and the game still counts as not saved", {}, async (app, page) => {
    await app.freezeDanceChat();
    await page.evaluate(() => {
        Storage.prototype.setItem = () => { throw new DOMException("full", "QuotaExceededError"); };
    });
    await page.click("#btn-save-game");
    await page.waitForFunction(() => /not saved/i.test(document.getElementById("toast").innerText));
    assert.equal(await page.evaluate(() => window.__app.dirty), true);
});

await t("Save & Continue during a reply says the change was not made", {}, async (app, page) => {
    await app.freezeDanceChat();
    app.replies.push(null);
    await page.fill("#user-input", "Make it blue");
    await page.click("#btn-send");
    await app.waitRequests(2);
    await page.locator("#view-workspace .brand-home").click();
    await page.click("#btn-unsaved-save");
    await page.locator("#view-workspace").waitFor({ state: "hidden" });
    assert.match(await page.innerText("#toast"), /last change was not made/);
    assert.equal(await page.evaluate(() => window.__app.isGenerating), false);
});

await t("See the code on an old wand answer leaves the display's file alone", {}, async (app, page) => {
    await app.freezeDanceChat();
    app.replies.push(freezeReply({ extra: { wand: freezeDance().replace("import time", "import time\nSECOND = 1") } }),
        `Now a display.\n[DEVICE: icon]\n\`\`\`python\n${displayGame(["star"])}\n\`\`\``);
    await app.send("Slower");
    await app.send("Add a display");
    const icon = await code(page, "icon");
    assert.match(icon, /def play/);
    await page.evaluate(() => window.__app.selectRole("icon"));
    await page.locator("#chat-box .see-code").first().evaluate((el) => el.click()); // under "earlier versions"
    assert.equal(await code(page, "icon"), icon);
    assert.doesNotMatch(await code(page), /SECOND/, "the wand has the old answer");
});

await t("a display icon that does not exist is found before Send", {}, async (app, page) => {
    await app.freezeDanceChat();
    app.replies.push(null);
    await page.evaluate(async (c) => {
        (await import("./js/editor.js")).setCode(c, "icon");
    }, `${displayGame(["star"])}\nX = read_icon("nosuchicon")\n`);
    const p = await page.evaluate(() => window.__app.gameCheckProblems());
    assert.deepEqual(p.length, 1);
    assert.match(p[0], /nosuchicon/);
});

await t("a game name the wand cannot open is refused", {}, async (app, page) => {
    const r = await page.evaluate(async () => {
        const { validateGameName } = await import("./js/gameName.js");
        return ["Actions", "Freeze Dance", "EchoBeat", "Freeze party"].map((n) => validateGameName(n).ok);
    });
    assert.deepEqual(r, [false, false, false, true]);
});

await t("a game with only a display file asks for no wand, even with a placeholder wand file", {}, async (app, page) => {
    await app.newGame();
    app.replies.push(`A sun.\n[DEVICE: icon]\n\`\`\`python\n${displayGame(["star"])}\n\`\`\`\n[GAME_NAME: Sun]`);
    await app.send("Show a star on the display");
    const hw = await page.evaluate(async () => {
        (await import("./js/editor.js")).setCode("# AI-generated code will appear here", "wand");
        return window.__app.refreshHardware();
    });
    assert.deepEqual([hw.minWands, hw.displays], [0, 1]);
});

await t("Simple mode's summary lists the Splats and displays of a brief", {}, async (app, page) => {
    await app.newGame();
    await page.click('[data-ng="interview"]');
    app.replies.push("[GAME_BRIEF]\n- Title: Pond\n- How to play: Stomp a pad.\n- Wands: none\n- Splats: 2 Splats\n- Displays: 1 icon display\n[/GAME_BRIEF]");
    await app.send("A pond game");
    assert.match(await chat(page), /Devices: 2 Splats; 1 icon display/);
});

await browser.close();
server.close?.();
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
