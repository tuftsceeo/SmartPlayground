/**
 * chat_ui_smoke.mjs — drive the real chat UI in headless Chromium against
 * scripted Claude replies. No API key and no network: the encrypted key,
 * the CodeMirror CDN modules and api.anthropic.com are all served by
 * request routing (app_harness.mjs).
 *
 * Checks: knowledge loads; a complete game streams into the chat, lands in
 * the editor with its markers hidden and its choice chips shown; the next
 * request carries that code in the uncached session block; a snippet reply
 * leaves the editor unchanged; Advanced mode adds the addendum block;
 * the New game screen offers the interview and three ideas; interview mode from
 * title question to brief to game request; an answer still on its way is
 * dropped when the teacher starts from scratch or opens a saved game.
 *
 * Needs Playwright (global install is fine) and Chromium. From
 * ChatBroadcast/:   NODE_PATH=$(npm root -g) node tools/chat_ui_smoke.mjs [--screenshot DIR]
 * Exits non-zero on the first failure.
 */
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import { startServer, openApp, freezeReply, SAVED_GAMES, SERVE_ROOT } from "./app_harness.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const shotArg = process.argv.indexOf("--screenshot");
const SHOT_DIR = shotArg >= 0 ? process.argv[shotArg + 1] : null;

const GAME = `import time
from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import RED

_EXIT_TAGS = exit_tags_excluding("red_flash")
COMMANDS = _EXIT_TAGS

def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    reader = NfcReader(nfc, COMMANDS)
    try:
        while True:
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            leds.fill(RED)
            time.sleep_ms(50)
    finally:
        leds.off()`;

/** Scripted answers, in the order the app asks. */
const REPLIES = [
    `**Every wand glows red.**\n\n### How to play\n1. Tap the game card.\n\n[DEVICE: wand]\n\`\`\`python\n${GAME}\n\`\`\`\n[GAME_NAME: Red Flash]\n[CHOICES: "Make it blink", "Add a sound"]`,
    `Change the color line to \`leds.fill(BLUE)\`:\n\n\`\`\`python\nleds.fill(BLUE)\n\`\`\``,
    `Advanced reply.`,
    // First interview, then the game made from its brief.
    `Frogs — fun! Tell me about your game. What do the children do?\n[CHOICES: "Hop", "Swim"]`,
    `How do the children play together?\n[CHOICES: "Each on their own, like Simon Says", "As a team, like Doña Blanca"]`,
    `I have what I need.\n[GAME_BRIEF]\n- Title: Frog Hop\n- Wands: 1–4\n- How to play: Hop from card to card.\n[/GAME_BRIEF]`,
    `**Frog Hop.**`,
    // A second interview ended with "Make my game now": JSON-format reply.
    `What do the children do?`,
    JSON.stringify({ message: "Here is your game.", title: "Bee Buzz", wands: "2-4", play: "", extras: "",
        how_to_play: "", what_happens: "", start_and_end: "", cards: "", defaults: "Yellow lights" }),
];

const server = await startServer(SERVE_ROOT);
const browser = await chromium.launch();
const app = await openApp(browser, { origin: server.origin, viewport: { width: 1280, height: 860 } });
app.replies.push(...REPLIES);
const { page, requests, errors: pageErrors } = app;
async function shot(name) { if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/${name}.png` }); }

let passed = 0;
async function test(name, fn) { await fn(); passed++; console.log(`ok   ${name}`); }

await app.newGame();

/** Reload in simple mode with a new game; the code stays unlocked. */
async function freshWorkspace() {
    await page.evaluate(async () => (await import("./js/uiMode.js")).setUiMode("simple"));
    await page.reload({ waitUntil: "load" });
    await page.waitForFunction(() => window.__app);
    await app.goHome();
    await app.newGame();
}

async function send(text) {
    const before = requests.length;
    await app.send(text);
    assert.equal(requests.length, before + 1, "one API request per send");
}

/** The choices under the last message. */
const choices = () => page.$$eval("#chat-box .choice-chips .starter-chip", els => els.map(e => e.textContent.trim()));

await test("page has no errors after load", () => {
    assert.deepEqual(pageErrors, []);
});

await test("header has no SoftAP network chip", async () => {
    assert.equal(await page.$$eval("[data-ssid-chip], .ssid-chip", els => els.length), 0);
});

await shot("1-starter-chips");
await test("New game screen: the interview, three ideas led by a question, chat alone", async () => {
    assert.ok((await page.textContent('#chat-box [data-ng="interview"]')).includes("Interview me"));
    const ideas = await page.$$eval("#chat-box .ng-idea", els => els.map(e => e.textContent.trim()));
    assert.equal(ideas.length, 3);
    assert.ok(ideas.every(t => t.length > 0), `labels: ${ideas}`);
    assert.ok(ideas[0].endsWith("?"), `the first idea is a question: ${ideas[0]}`);
    assert.equal(await page.$("#chat-box .msg"), null, "no intro text");
    const st = await page.evaluate(() => ({
        fresh: document.body.classList.contains("chat-fresh"),
        ph: document.getElementById("user-input").placeholder,
    }));
    assert.equal(st.fresh, true);
    assert.equal(st.ph, "Or say your own idea…");
    assert.equal(await page.isVisible("#wand-sim"), false, "no simulator yet");
    assert.equal(requests.length, 0);
});

await test("first reply: complete game lands in the editor, markers hidden, chips shown", async () => {
    await send("Make every wand glow red");
    const r = requests[0];
    assert.equal(r.body.model, "claude-sonnet-5-5");
    assert.equal(r.body.stream, true);
    assert.equal(r.headers["anthropic-beta"], "server-side-fallback-2026-07-01");
    assert.equal(r.body.system.length, 2);
    assert.ok(r.body.system[0].text.includes("# SmartPlayground Game Helper"));
    assert.ok(r.body.system[1].text.includes("The editor is empty"));
    const chat = await page.textContent("#chat-box");
    assert.ok(chat.includes("Every wand glows red"));
    assert.ok(!/\[(DEVICE|GAME_NAME|CHOICES):/.test(chat), "markers must be hidden");
    assert.ok(!chat.includes("Code updated"), "process messages are hidden in simple mode");
    assert.equal(await page.$$eval(".see-code", e => e.length), 1, "code sits behind a See the code link");
    assert.equal(await page.$$eval(".code-block-wrap", e => e.length), 0);
    const chips = await choices();
    assert.deepEqual(chips, ["Make it blink", "Add a sound"]);
});

await shot("2-game-reply");
await test("second request carries the editor code; snippet leaves the editor unchanged", async () => {
    await send("How do I make it blue?");
    const r = requests[1];
    assert.ok(r.body.system[1].text.includes('exit_tags_excluding("red_flash")'), "editor code sent");
    assert.ok(!r.body.system[1].cache_control, "session block is not cached");
    assert.equal(r.body.messages[0].role, "user");
    const chat = await page.textContent("#chat-box");
    assert.ok(!chat.includes("This is a code snippet"), "snippet notice is hidden in simple mode");
    assert.equal(await page.$$eval(".earlier-toggle", e => e.map(x => x.textContent.trim())).then(a => a[0]), "Earlier: Red Flash made");
    const editorCode = await page.evaluate(async () => (await import("./js/editor.js")).getCode("wand"));
    assert.ok(editorCode.includes("leds.fill(RED)"), "editor still holds the full game");
});

await test("Advanced mode adds the addendum block", async () => {
    await page.evaluate(async () => (await import("./js/uiMode.js")).setUiMode("advanced"));
    await send("Explain the loop");
    const r = requests[2];
    assert.equal(r.body.system.length, 3);
    assert.ok(r.body.system[1].text.includes("# Advanced mode"));
});

await test("interview: title asked locally, no choices before question 3, brief becomes a game request", async () => {
    const before = requests.length;
    await freshWorkspace();
    await page.click('[data-ng="interview"]');
    assert.equal(requests.length, before, "title question needs no model call");
    assert.ok((await page.textContent("#chat-box")).includes("What is the title of your game?"));

    await send("Frog Hop");
    const r = requests.at(-1).body;
    assert.equal(r.stream, false);
    assert.equal(r.system.length, 3);
    assert.ok(r.system[1].text.startsWith("# Interview mode"));
    assert.ok(r.system[2].text.includes("1 of 6"));
    assert.equal(r.output_config.format, undefined, "only the last turn is constrained");
    assert.equal(r.messages[1].content, "What is the title of your game?");
    let chips = await choices();
    assert.deepEqual(chips, ["Make my game now"], "question 2 shows no answer choices");
    await shot("4-interview-q2");

    await send("They hop between lily pad cards");
    chips = await choices();
    assert.deepEqual(chips, ["Each on their own, like Simon Says", "As a team, like Doña Blanca", "Make my game now"]);

    await page.click('#chat-box .choice-chips .starter-chip:has-text("Each on their own, like Simon Says")');
    await page.waitForTimeout(600);
    const chat = await page.textContent("#chat-box");
    assert.ok(chat.includes("Name: Frog Hop") && chat.includes("What players do: Hop from card to card.") && !chat.includes("GAME_BRIEF"));
    await shot("5-interview-brief");

    const n = requests.length;
    await page.click('#chat-box .choice-chips .starter-chip:has-text("Make this game")');
    await page.waitForTimeout(600);
    assert.equal(requests.length, n + 1);
    const game = requests.at(-1).body;
    assert.equal(game.stream, true, "the brief goes to the normal game chat");
    assert.ok(game.messages.at(-1).content.includes("- Title: Frog Hop"));
});

await test("interview: Make my game now gets a JSON brief on the first try", async () => {
    await freshWorkspace();
    await page.click('[data-ng="interview"]');
    await send("Bee Buzz");
    const n = requests.length;
    await page.click('#chat-box .choice-chips .starter-chip:has-text("Make my game now")');
    await page.waitForTimeout(600);
    assert.equal(requests.length, n + 1);
    const r = requests.at(-1).body;
    assert.equal(r.output_config.format.type, "json_schema");
    assert.ok(r.system[2].text.includes("asked to stop"));
    const roles = r.messages.map(m => m.role).join(",");
    assert.ok(!roles.includes("user,user"), `no back-to-back user turns: ${roles}`);
    const chat = await page.textContent("#chat-box");
    assert.ok(chat.includes("Title: Bee Buzz") && chat.includes("Defaults I chose: Yellow lights"));
    assert.ok(!chat.includes("did not write"));
    const chips = await choices();
    assert.deepEqual(chips, ["Make this game", "Start the interview over"]);
});

/** Hold the next model answer; the returned function sends it. */
async function holdAnswer(ask) {
    let release;
    const held = new Promise((r) => { release = r; });
    const answer = app._answer;
    app._answer = async (route) => {
        app._answer = answer;
        await held;
        await app._answer(route).catch(() => {});        // the page may have dropped the request
    };
    await page.fill("#user-input", ask);
    await page.click("#btn-send");
    await page.waitForFunction(() => window.__app.isGenerating);
    return async () => { release(); await page.waitForTimeout(600); };
}
const discard = async () => {
    await page.click("#btn-unsaved-discard");
    await app.waitFor("unsaved-overlay", false);
};
/** Home from a game with unsaved work, throwing the work away. */
async function leaveGame() {
    await page.evaluate(() => { window.__app.goHome(); });
    await discard();
    await app.waitFor("btn-scratch");
}
const gameState = () => page.evaluate(() => {
    const a = window.__app;
    return { name: a.gameName, dirty: a.dirty, busy: a.isGenerating, history: a.chatHistory.length };
});

await test("Start from scratch drops an answer still on its way, and the next one arrives", async () => {
    await freshWorkspace();
    app.replies.push(freezeReply());
    const release = await holdAnswer("Make freeze dance");
    await leaveGame();
    await page.click("#btn-scratch");
    await discard();
    await page.waitForSelector('[data-ng="interview"]');
    await release();
    assert.deepEqual(await gameState(), { name: "Your game", dirty: false, busy: false, history: 0 });
    assert.equal(await page.$("#chat-box .msg"), null, "no message from the old game");

    app.replies.push("Hello again.");
    await send("Hi");
    assert.ok((await page.textContent("#chat-box")).includes("Hello again."));
    assert.equal((await gameState()).busy, false);
});

await test("a dropped answer does not end the wait for the new game's answer", async () => {
    await freshWorkspace();
    const releaseOld = await holdAnswer("Old game");
    await leaveGame();
    await page.click("#btn-scratch");
    await discard();
    const releaseNew = await holdAnswer("New game");
    app.replies.push("Old answer.", "New answer.");
    await releaseOld();
    assert.equal((await gameState()).busy, true);
    await releaseNew();
    const chat = await page.textContent("#chat-box");
    assert.ok(chat.includes("New answer.") && !chat.includes("Old answer."), chat);
});

await test("Start from scratch drops an interview question still on its way", async () => {
    await freshWorkspace();
    await page.click('[data-ng="interview"]');
    app.replies.push("What do the children do?");
    const release = await holdAnswer("Frog Hop");
    await app.goHome();
    await page.click("#btn-scratch");
    await page.waitForSelector('[data-ng="interview"]');
    await release();
    assert.equal((await gameState()).busy, false);
    assert.equal(await page.$("#chat-box .msg"), null);
});

await test("a saved game keeps its own name and chat when an old answer comes in", async () => {
    await page.evaluate((g) => localStorage.setItem("wandcoder.savedGames", JSON.stringify(g)), SAVED_GAMES());
    await freshWorkspace();
    app.replies.push(freezeReply());
    const release = await holdAnswer("Make freeze dance");
    await leaveGame();
    await page.click("#btn-saved");
    await page.locator("#gallery-grid [data-open]").nth(1).click();
    await release();
    assert.deepEqual(await gameState(), { name: "Rainbow race", dirty: false, busy: false, history: 0 });
});

/** Is the last chip fully inside the chat, and does a stacked preview end above the chat? */
const chatFit = () => page.evaluate(() => {
    const box = (s) => document.querySelector(s).getBoundingClientRect();
    const chat = box("#chat-box");
    const chip = [...document.querySelectorAll("#chat-box .choice-chips .starter-chip")].pop().getBoundingClientRect();
    const drawn = [...document.querySelectorAll(".preview-segment, .preview-empty *")].map((e) => e.getBoundingClientRect().bottom);
    return { chipInView: chip.top >= chat.top && chip.bottom <= chat.bottom, previewClear: innerWidth > 768 || Math.max(...drawn) <= chat.top };
});
const FITS = { chipInView: true, previewClear: true };

await test("the last chip stays in view: interview, a new game, a growing message; wide and narrow", async () => {
    for (const [width, height] of [[1440, 700], [390, 844], [768, 700]]) {
        const at = `${width}x${height}`;
        await page.setViewportSize({ width, height });
        await freshWorkspace();
        await page.click('[data-ng="interview"]');
        for (let i = 0; i < 2; i++) {
            app.replies.push("Nice idea, tell me a little more about it. What should the wands do when the children stop moving?");
            await send("They run around and tap cards with their friends");
            assert.deepEqual(await chatFit(), FITS, `${at}, interview answer ${i + 1}`);
        }
        await freshWorkspace();
        app.replies.push(freezeReply({ choices: ["One more idea", "Add a sound"] }));
        await send("Make freeze dance: wands glow orange while music plays and turn white when it stops.");
        await page.waitForTimeout(500);
        assert.deepEqual(await chatFit(), FITS, `${at}, new game`);
        await page.focus("#user-input");
        for (let i = 0; i < 4; i++) await page.keyboard.press("Shift+Enter");
        await page.waitForTimeout(100);
        assert.deepEqual(await chatFit(), FITS, `${at}, growing message`);
        await page.fill("#user-input", "");
    }
});

await test("no page errors during the run", () => {
    assert.deepEqual(pageErrors, []);
});

await browser.close();
server.close();
console.log(`\n${passed} checks passed`);
