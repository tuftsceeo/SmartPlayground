#!/usr/bin/env node
/**
 * no_code_entry_test.mjs: "Continue without a code" lets a person use
 * everything but the chat, and the chat asks for the code without losing
 * anything. Real clicks and keys, a pretend teacher hub, a made-up code
 * (app_harness.mjs). Also: the hub is reopened once after a page reload,
 * with or without a code.
 *
 * Run from ChatBroadcast/:  NODE_PATH=$(npm root -g) node tools/no_code_entry_test.mjs
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { startServer, openApp, SERVE_ROOT, SAVED_GAMES, PASS, freezeReply } from "./app_harness.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
let failed = 0;

async function t(name, opts, fn) {
    let app;
    try {
        app = await openApp(browser, { origin: server.origin, unlock: false, saved: SAVED_GAMES(), ...opts });
        await fn(app, app.page);
        assert.deepEqual(app.errors, [], "page errors");
        console.log(`ok   ${name}`);
    } catch (e) {
        failed++;
        console.log(`FAIL ${name}\n     ${e.message.split("\n").slice(0, 6).join("\n     ")}`);
    } finally {
        await app?.close();
    }
}

const skip = async (app) => {
    await app.page.click("#btn-modal-skip");
    await app.waitFor("modal-overlay", false);
};
const text = (page, sel) => page.locator(sel).innerText();
const chat = (page) => page.evaluate(() => ({
    messages: document.querySelectorAll("#chat-box .msg").length,
    busy: window.__app.isGenerating,
    history: window.__app.chatHistory.length,
    interview: window.__app.interview,
}));
const QUIET = { messages: 0, busy: false, history: 0, interview: null };
/** The pop-up is open; close it again and check nothing was left behind. */
const askedThenClosed = async (app, left = QUIET) => {
    await app.waitFor("modal-overlay");
    assert.equal(await app.page.evaluate(() => document.activeElement.id), "modal-passphrase", "focus is in the pop-up");
    assert.equal(await text(app.page, "#modal-error"), "Enter the magic code first.");
    await skip(app);
    assert.deepEqual(await chat(app.page), left);
    assert.equal(app.requests.length, 0, "no request was made");
};

await t("the link closes the pop-up, shows home and stores nothing", {}, async (app, page) => {
    assert.equal(await text(page, "#btn-modal-skip"), "Continue without a code");
    assert.ok(await page.isVisible("#view-splash"), "home is behind the pop-up");
    await page.fill("#modal-passphrase", "wrongcode");
    await page.keyboard.press("Enter");
    assert.equal(await text(page, "#modal-error"), "Wrong code. Try again.");
    await skip(app);
    assert.equal(await page.inputValue("#modal-passphrase"), "");
    assert.equal(await page.evaluate(() => sessionStorage.length), 0);
    assert.ok(!await page.evaluate(() => JSON.stringify(localStorage).includes("wrongcode")));
    await page.click("#btn-scratch");
    await app.waitFor("view-workspace");
    await page.reload();
    await app.waitFor("modal-overlay");
});

await t("an empty code is refused", {}, async (app, page) => {
    await page.click("#btn-modal-unlock");
    assert.equal(await text(page, "#modal-error"), "Please enter the magic code.");
});

await t("the keyboard reaches the link", {}, async (app, page) => {
    await page.focus("#modal-passphrase");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await app.waitFor("modal-overlay", false);
});

await t("chat keeps the typed text, then sends it after the code", {}, async (app, page) => {
    await skip(app);
    await app.newGame();
    for (const how of ["click", "enter"]) {
        await page.fill("#user-input", "a game about frogs");
        if (how === "click") await page.click("#btn-send");
        else { await page.focus("#user-input"); await page.keyboard.press("Enter"); }
        await askedThenClosed(app);
        assert.equal(await page.inputValue("#user-input"), "a game about frogs");
        assert.ok(await page.isVisible('[data-ng="interview"]'), "the New game screen is still there");
    }
    await page.click("#btn-send");
    await app.waitFor("modal-overlay");
    app.replies.push(freezeReply());
    await app.unlock();
    await page.waitForTimeout(300);
    assert.equal(app.requests.length, 0, "unlocking sends nothing by itself");
    assert.equal(await page.evaluate(() => document.activeElement.id), "btn-send", "focus is back");
    await page.click("#btn-send");
    await app.waitRequests(1);
    assert.match(JSON.stringify(app.requests[0].body.messages), /a game about frogs/);
    assert.equal(await page.evaluate(() => document.body.dataset.wsHasCode), "1");
});

await t("Interview me asks for the code and starts nothing", {}, async (app, page) => {
    await skip(app);
    await app.newGame();
    await page.click('[data-ng="interview"]');
    await askedThenClosed(app);
    await page.click('[data-ng="interview"]');
    await app.unlock();
    await page.click('[data-ng="interview"]');
    assert.equal((await chat(page)).interview.asked, 1);
});

await t("a starter idea fills the input and asks for the code", {}, async (app, page) => {
    await skip(app);
    await app.newGame();
    const idea = page.locator(".ng-idea").first();
    const words = (await idea.innerText()).trim();
    await idea.click();
    await askedThenClosed(app);
    assert.equal(await page.inputValue("#user-input"), words);
});

await t("Fix it and the simulator's Send problem to chat ask for the code", { mode: "advanced" }, async (app, page) => {
    await skip(app);
    await app.openSaved(3);
    const before = await chat(page);
    await page.evaluate(() => {
        window.__app.gameCheckProblems = () => ["a made-up problem"];
        window.__app.checkNewGame();
    });
    const shown = { ...before, messages: before.messages + 1 };
    await page.click("[data-game-check-fix]");
    await askedThenClosed(app, shown);
    assert.ok(await page.isVisible("[data-game-check-fix]"), "the chip is still there");
    await page.evaluate(() => {
        window.__app._simLastError = { phase: "load", message: "a made-up error" };
        window.__app.onSimOverlayAction({ kind: "cant-simulate", action: "debug-in-chat" });
    });
    await askedThenClosed(app, shown);
});

await t("Simple mode: a failed game check shows the problem, and Fix it asks for the code", {}, async (app, page) => {
    await skip(app);
    await app.openSaved(3);
    const before = await chat(page);
    const check = () => page.evaluate(() => {
        window.__app.gameCheckProblems = () => ["a made-up problem"];
        return window.__app.checkNewGame();
    });
    for (const n of [1, 2]) {
        await check();
        assert.ok(!await page.isVisible("#modal-overlay"), "the check itself asks for nothing");
        assert.equal((await chat(page)).messages, before.messages + n);
        assert.match(await page.locator("#chat-box .msg").last().innerText(), /This game has a problem to fix before it can be sent\./);
        assert.equal(await page.locator("[data-game-check-fix]").count(), 1);
    }
    await page.click("[data-game-check-fix]");
    await askedThenClosed(app, { ...before, messages: before.messages + 2 });
    await page.click("[data-game-check-fix]");
    await app.unlock();
    app.replies.push("All fixed.");
    await page.click("[data-game-check-fix]");
    await app.waitRequests(1);
    assert.match(JSON.stringify(app.requests[0].body.messages), /a made-up problem/);
});

for (const [width, height] of [[1440, 600], [390, 667]]) {
    for (const serial of ["hub", "none"]) {
        await t(`nothing covers the pop-up's buttons at ${width}x${height}, ${serial === "none" ? "no USB" : "USB"}`,
            { viewport: { width, height }, serial }, async (app, page) => {
                await skip(app);
                await app.newGame();
                await page.fill("#user-input", "frogs");
                await page.click("#btn-send");
                await app.waitFor("modal-overlay");
                await page.waitForTimeout(100);
                assert.deepEqual(await page.evaluate(() => ["modal-passphrase", "btn-modal-unlock", "btn-modal-skip"].filter((id) => {
                    const el = document.getElementById(id);
                    el.scrollIntoView({ block: "nearest" });
                    const b = el.getBoundingClientRect();
                    return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) !== el;
                })), [], "covered");
                await askedThenClosed(app);
            });
    }
}

await t("Remix loads the example and only its chat part asks", {}, async (app, page) => {
    await skip(app);
    await page.click("#btn-gallery");
    await page.locator("#gallery-grid [data-open]").first().click();
    await app.waitFor("view-detail");
    await page.click("#btn-remix");
    await app.waitFor("modal-overlay");
    await askedThenClosed(app, await chat(page));
    assert.deepEqual(await chat(page), QUIET);
    assert.equal(await page.evaluate(() => document.body.dataset.wsHasCode), "1", "the game is loaded");
    assert.ok(await page.isVisible("#preview-panel"), "the simulator is there");
});

await t("My games, code, Icons tab, hub, devices, tags and sending need no code", { serial: "hub", mode: "advanced" },
    async (app, page) => {
        await skip(app);
        await page.click("#btn-gallery");
        await app.waitFor("gallery-grid");
        await app.openSaved();
        assert.ok(await page.isVisible("#preview-panel"));
        await page.click("#btn-icons-view", { force: true });   // through the simulator's pop-up
        await app.waitFor("icons-view");
        await app.connectHub();
        await app.openHubMenu();
        await page.click("#btn-ctl-games");
        await app.waitFor("box-library-overlay");
        await page.click("#btn-box-lib-close");
        await app.openHubMenu();
        await page.click("#btn-ctl-devices");
        await app.waitFor("distribute-overlay");
        await page.click("#btn-dist-close-x");
        await app.openHubMenu();
        await page.click("#btn-ctl-tags");
        await app.waitFor("tagmaker-overlay");
        await page.click("#btn-tm-close-x");
        await page.click("#btn-send-box");
        await app.waitFor("send-confirm-overlay");
        assert.ok(!await page.isVisible("#modal-overlay"));
        assert.equal(app.requests.length, 0);
    });

/** Hold every request for `glob` until the returned function is called. */
const hold = async (page, glob) => {
    let release;
    const released = new Promise((r) => { release = r; });
    await page.route(glob, async (route) => { await released; await route.fallback(); });
    return release;
};

await t("a simulator that loads late leaves the Icons tab open", { mode: "advanced" }, async (app, page) => {
    const release = await hold(page, "**/Simulator/sim-room.js");
    await skip(app);
    await app.openSaved();
    await page.click("#btn-icons-view");
    await app.waitFor("icons-view");
    await app.openSaved(3);
    assert.ok(!await page.isVisible("#icons-view"), "another game opens on the simulator");
    await page.click("#btn-icons-view");
    await app.waitFor("icons-view");
    assert.equal(await page.evaluate(() => window.__app._sim), null, "the simulator is still held");
    release();
    await page.waitForFunction(() => window.__app._simLastSource);
    assert.ok(await page.isVisible("#icons-view"), "the Icons tab is still open");
    assert.ok(await page.evaluate(() => window.__app._sim.source.includes("def play(")), "the game reached the simulator");
});

await t("the simulator's pop-up takes the keyboard only when nothing else has it", {}, async (app, page) => {
    // Held, then answered empty by the harness: the simulator fails to start.
    const release = await hold(page, "**/pyodide.js");
    /** Id of what has the focus; the button's action inside the simulator. */
    const focused = () => page.evaluate(() => {
        let el = document.activeElement;
        while (el?.shadowRoot?.activeElement) el = el.shadowRoot.activeElement;
        return el.dataset.action || el.id || el.tagName;
    });
    const popUp = () => page.evaluate(() => window.__app._sim.showOverlay("cant-simulate"));
    await skip(app);
    await app.openSaved(3);
    await page.waitForFunction(() => window.__app._sim);
    await page.fill("#user-input", "frogs");
    await page.click("#btn-send");
    await app.waitFor("modal-overlay");
    await page.keyboard.type("test");
    release();
    await page.waitForFunction(() => window.__app._sim.wand.overlay === "cant-simulate");
    assert.equal(await focused(), "modal-passphrase", "the magic code pop-up keeps it");
    await page.keyboard.type("pass");
    assert.equal(await page.inputValue("#modal-passphrase"), PASS);
    await skip(app);

    await page.focus("#user-input");
    await popUp();
    assert.equal(await focused(), "user-input", "the chat box keeps it");
    for (let i = 0; i < 60 && await focused() !== "debug-in-chat"; i++) await page.keyboard.press("Tab");
    assert.equal(await focused(), "debug-in-chat", "Tab reaches the simulator's pop-up");
    await popUp();
    assert.equal(await focused(), "debug-in-chat", "taken from inside the simulator");

    await app.openConnect();
    await page.evaluate(() => document.activeElement.blur());
    await popUp();
    assert.equal(await focused(), "BODY", "not taken under a pop-up of the app");
    await page.click("#btn-connect-cancel");
    await app.waitFor("connect-overlay", false);
    await page.evaluate(() => document.activeElement.blur());
    await popUp();
    assert.equal(await focused(), "debug-in-chat", "taken when nothing has it");
});

for (const withCode of [false, true]) {
    await t(`a reload reopens the hub once, ${withCode ? "with the saved" : "without a"} code`, { serial: "hub" }, async (app, page) => {
        if (withCode) await app.unlock(); else await skip(app);
        await app.openSaved();
        await app.connectHub();
        assert.equal(await page.evaluate(() => window.__hub.opens), 1);
        await page.reload();
        await page.waitForFunction(() => window.__app?.link?.state === "live", null, { timeout: 20000 });
        assert.equal(await page.isVisible("#modal-overlay"), !withCode);
        if (!withCode) {
            await skip(app);
            await app.newGame();
            await page.fill("#user-input", "hello");
            await page.click("#btn-send");
            await app.unlock();
        }
        await page.waitForTimeout(1500);
        assert.equal(await page.evaluate(() => window.__hub.opens), 1, "opened once since the reload");
        assert.equal(await page.evaluate(() => window.__app.link.state), "live");
    });
}

await t("a reload that never had a hub opens nothing", { serial: "hub" }, async (app, page) => {
    await skip(app);
    await page.reload();
    await app.waitFor("modal-overlay");
    await page.waitForTimeout(800);
    assert.equal(await page.evaluate(() => window.__hub.opens), 0);
});

await t("without USB the pop-up warns, and the link still works", { serial: "none" }, async (app, page) => {
    assert.ok(await page.isVisible("#no-serial-note"));
    await skip(app);
    assert.ok(await page.isVisible(".no-serial-banner"));
});

await browser.close();
server.close();
console.log(failed ? `${failed} failed` : `all passed (made-up code "${PASS}")`);
process.exit(failed ? 1 : 0);
