/**
 * chat_request_test.mjs — offline checks for the chat request pipeline.
 *
 * No network and no API key. Covers: every knowledge file exists and loads
 * into the system blocks in order; block layout and cache markers; the
 * history window; the SSE reader against a synthetic stream; marker
 * parsing; and the complete-file check that decides whether a code block
 * may replace the editor. Run from ChatBroadcast/:
 *   node tools/chat_request_test.mjs
 * Exits non-zero on the first failure.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import assert from "node:assert/strict";

import {
    knowledgePaths, knowledgeText, buildSystemBlocks, buildRequestBody,
    historyWindow, ADVANCED_KNOWLEDGE, CLAUDE_MODEL,
    buildInterviewSystemBlocks, interviewMessages, interviewStatusText,
    INTERVIEW_KNOWLEDGE, INTERVIEW_MAX_QUESTIONS, INTERVIEW_FIRST_QUESTION,
    briefFormat, briefFromJson,
} from "../js/prompt/buildRequest.js";
import { readMessageStream } from "../js/prompt/stream.js";
import { extractCodeBlocks, parseChoices, parseGameBrief, stripGameBrief, stripAllMarkers, parseNfcCards, parseGameName, parseGameSettings } from "../js/chat.js";
import { validateGameSignature, validateGameCode, MAX_WAND_GAME_BYTES } from "../js/upload.js";
import { listSplatActions } from "../js/splat/splatActionCheck.js";
import { drawStarterIdeas, STARTER_IDEAS, GUIDED_STEPS, guidedPrompt } from "../js/starterIdeas.js";
import { ROLES } from "../js/roles.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
let passed = 0;
function test(name, fn) {
    return Promise.resolve().then(fn).then(() => { passed++; console.log(`ok   ${name}`); });
}

export function loadFilesFromDisk() {
    return Object.fromEntries(knowledgePaths().map(p => [p, readFileSync(resolve(ROOT, p), "utf8")]));
}

const files = loadFilesFromDisk();
const knowledge = knowledgeText(files, listSplatActions());

await test("every knowledge file is non-empty", () => {
    for (const p of knowledgePaths()) assert.ok(files[p].length > 200, `${p} looks empty`);
});

await test("knowledge text contains every file, policy first", () => {
    assert.ok(knowledge.indexOf("# SmartPlayground Game Helper") < knowledge.indexOf("# Device: Wand"));
    for (const h of ["# Platform rules", "# Game patterns", "# Troubleshooting",
                     "# Device: Wand", "# Device: Icon display", "# Device: Splat Companion",
                     "SPLAT ACTION NAMES", "Reserved key `cls`", "CLASS_ONLY", "Pattern E — waiting screen"]) {
        assert.ok(knowledge.includes(h), `missing ${h}`);
    }
    // Joint plan §8: the companion is back as the `splat` role (devices/splat.md); the old
    // October splat_companion.md, with its different play() contract, must not return.
    assert.ok(knowledgePaths().includes("knowledge/devices/splat.md"), "devices/splat.md not listed");
    assert.ok(!knowledgePaths().some(p => p.includes("splat_companion")), "splat_companion.md still listed");
    assert.ok(!knowledge.includes("# Advanced mode"), "advanced.md must not be in the cached base");
});

await test("splat role: wand contract with the Splat 8th; names checked; file is <slug>_splat.py", async () => {
    const { validateGameCode } = await import("../js/upload.js");
    const { signatureFor } = await import("../js/roles.js");
    const role = ROLES.find(r => r.key === "splat");
    assert.equal(role.designator, "_splat");
    assert.equal(role.hubtype, "splat_companion");
    assert.equal(signatureFor("splat"),
        "def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None)");
    const md = readFileSync(resolve(ROOT, "knowledge/devices/splat.md"), "utf8");
    const template = md.split("```python")[2].split("```")[0];       // the canonical template
    assert.deepEqual(validateGameCode(template, "splat"), [true, null]);
    const [ok1, e1] = validateGameCode(template.replace(", splats=None", ""), "splat");
    assert.equal(ok1, false);
    assert.match(e1, /missing parameters: splats/);
    // app.js runs role.unknownNamesIn at send time and refuses on any name.
    assert.deepEqual(role.unknownNamesIn(template), []);
    assert.deepEqual(role.unknownNamesIn(template.replace('"dog"', '"dinosaur"')), ["dinosaur"]);
});

await test("missing knowledge file throws", () => {
    const partial = { ...files };
    delete partial["knowledge/policy.md"];
    assert.throws(() => knowledgeText(partial, listSplatActions()), /policy\.md/);
});

await test("system blocks: simple mode has 2 blocks, advanced 3; only stable ones cached", () => {
    const base = { knowledge, advanced: files[ADVANCED_KNOWLEDGE], icons: ["whale", "ready"],
                   editorCode: { wand: "def play(nfc, leds, buz, accel, i2c, enow, batt=None):\n    pass", icon: "" } };
    const simple = buildSystemBlocks({ ...base, advancedMode: false });
    assert.equal(simple.length, 2);
    assert.ok(simple[0].cache_control && !simple[1].cache_control);
    assert.ok(simple[1].text.includes("whale, ready"));
    assert.ok(simple[1].text.includes("[DEVICE: wand]"));
    assert.ok(!simple[1].text.includes("[DEVICE: icon]"), "empty roles are not sent");
    const adv = buildSystemBlocks({ ...base, advancedMode: true });
    assert.equal(adv.length, 3);
    assert.ok(adv[1].cache_control && adv[1].text.includes("# Advanced mode"));
});

await test("empty editor says so", () => {
    const b = buildSystemBlocks({ knowledge, advanced: "", advancedMode: false, icons: [], editorCode: {} });
    assert.ok(b[1].text.includes("The editor is empty"));
});

await test("history window starts on a user turn", () => {
    const h = [];
    for (let i = 0; i < 11; i++) h.push({ role: i % 2 ? "assistant" : "user", content: String(i) });
    const w = historyWindow(h, 10, 5);
    assert.equal(w[0].role, "user");
    assert.equal(w.at(-1).content, "10");
    assert.match(w[0].content, /^\[6 earlier messages in this chat are not shown\./);
    assert.equal(h[1].content, "1");
    assert.equal(historyWindow(h.slice(0, 3), 10, 5)[0].content, "0");
    // The window's first message holds still while it grows.
    const long = [];
    for (let i = 0; i < 60; i++) long.push({ role: i % 2 ? "assistant" : "user", content: String(i) });
    const firsts = [31, 35, 44].map((n) => historyWindow(long.slice(0, n), 30, 15)[0].content);
    assert.deepEqual(firsts.map((c) => c.split("\n\n").at(-1)), ["16", "16", "16"]);
    assert.equal(historyWindow(long.slice(0, 45), 30, 15).length, 15);
    assert.equal(historyWindow(long.slice(0, 30), 30, 15).length, 30);
    const body = buildRequestBody({ system: [], history: h });
    assert.equal(body.model, CLAUDE_MODEL);
    assert.equal(body.stream, true);
    assert.equal(body.messages[0].role, "user");
});

function sseResponse(events) {
    const text = events.map(e => `event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`).join("");
    // Split mid-event to exercise buffering across chunks.
    const bytes = new TextEncoder().encode(text);
    const cut = Math.floor(bytes.length / 3);
    const chunks = [bytes.slice(0, cut), bytes.slice(cut, cut * 2), bytes.slice(cut * 2)];
    return new Response(new ReadableStream({
        start(c) { for (const ch of chunks) c.enqueue(ch); c.close(); },
    }));
}

await test("SSE reader accumulates text, stop reason and usage", async () => {
    const seen = [];
    const r = await readMessageStream(sseResponse([
        { type: "message_start", message: { usage: { input_tokens: 10, cache_read_input_tokens: 9000 } } },
        { type: "content_block_start", index: 0, content_block: { type: "thinking", thinking: "" } },
        { type: "content_block_stop", index: 0 },
        { type: "content_block_start", index: 1, content_block: { type: "text", text: "" } },
        { type: "content_block_delta", index: 1, delta: { type: "text_delta", text: "**Jump** " } },
        { type: "content_block_delta", index: 1, delta: { type: "text_delta", text: "game" } },
        { type: "message_delta", delta: { stop_reason: "end_turn" }, usage: { output_tokens: 5 } },
        { type: "message_stop" },
    ]), t => seen.push(t));
    assert.equal(r.text, "**Jump** game");
    assert.equal(r.stopReason, "end_turn");
    assert.equal(r.usage.cache_read_input_tokens, 9000);
    assert.equal(r.usage.output_tokens, 5);
    assert.deepEqual(seen, ["**Jump** ", "**Jump** game"]);
    assert.equal(r.error, null);
});

await test("SSE reader surfaces an error event", async () => {
    const r = await readMessageStream(sseResponse([
        { type: "error", error: { type: "overloaded_error", message: "Overloaded" } },
    ]));
    assert.equal(r.error.type, "overloaded_error");
});

const WAND_GAME = [
    "import time",
    "def play(nfc, leds, buz, accel, i2c, enow, batt=None):",
    "    pass",
].join("\n");

await test("complete game passes; snippet and wrong-device code do not", () => {
    assert.ok(validateGameSignature(WAND_GAME, "wand")[0]);
    assert.ok(!validateGameSignature("leds.fill(RED)", "wand")[0]);
    assert.ok(!validateGameSignature("def play(nfc, panel, enow):\n    pass", "wand")[0]);
    assert.ok(validateGameSignature("def play(nfc, panel, enow):\n    pass", "icon")[0]);
});

await test("over-size wand game passes the signature check but not the send check", () => {
    const big = WAND_GAME + "\n" + "# x\n".repeat(MAX_WAND_GAME_BYTES / 4 + 10);
    assert.ok(validateGameSignature(big, "wand")[0]);
    assert.ok(!validateGameCode(big, "wand")[0]);
});

await test("markers parse and strip", () => {
    const reply = [
        "**Frogs hop!**",
        "[DEVICE: wand]",
        "```python", WAND_GAME, "```",
        '[NFC_CARDS: "red", "blue"]',
        "[GAME_NAME: Jumping Frogs]",
        '[CHOICES: "Make it slower", "Add a winning song"]',
    ].join("\n");
    assert.deepEqual(parseNfcCards(reply), ["red", "blue"]);
    assert.equal(parseGameName(reply), "Jumping Frogs");
    assert.deepEqual(parseChoices(reply), ["Make it slower", "Add a winning song"]);
    const shown = stripAllMarkers(reply);
    assert.ok(!/\[(DEVICE|NFC_CARDS|GAME_NAME|CHOICES):/.test(shown));
    const blocks = extractCodeBlocks(reply);
    assert.equal(blocks.length, 1);
    assert.equal(blocks[0].role, "wand");
});

await test("[GAME_SETTINGS:] is read for the simulator and hidden from the chat", () => {
    const reply = [
        "Here it is.",
        "[DEVICE: wand]",
        "```python",
        "def play(nfc, leds, buz, accel, i2c, enow, batt=None):",
        "    pass",
        "```",
        "[GAME_NAME: Light the Splat]",
        '[GAME_SETTINGS: {"splats": 2, "wands": 1}]',
    ].join("\n");
    assert.deepEqual(parseGameSettings(reply), { splats: 2, wands: 1 });
    const shown = stripAllMarkers(reply);
    assert.ok(!shown.includes("GAME_SETTINGS"));
    assert.equal(extractCodeBlocks(reply).length, 1);
    // Out-of-range or non-integer fields are dropped; bad JSON is no settings.
    assert.deepEqual(parseGameSettings('[GAME_SETTINGS: {"splats": 5, "wands": 2}]'), { wands: 2 });
    assert.equal(parseGameSettings('[GAME_SETTINGS: {"splats": "two"}]'), null);
    assert.equal(parseGameSettings("[GAME_SETTINGS: {splats: 2}]"), null);
    assert.equal(parseGameSettings("no marker"), null);
    // The tag tray's groups; anything that is not a list of words is dropped.
    const tagged = 'Done.\n[GAME_SETTINGS: {"wands": 2, "tag_groups": [["caller", "player"], ["go", 3], [], "x"]}]';
    assert.deepEqual(parseGameSettings(tagged), { wands: 2, tag_groups: [["caller", "player"], ["go"]] });
    assert.equal(stripAllMarkers(tagged), "Done.");
    assert.equal(parseGameSettings('[GAME_SETTINGS: {"tag_groups": "red"}]'), null);
    // Half-streamed: the line is hidden before its bracket arrives.
    assert.equal(stripAllMarkers('Done.\n[GAME_SETTINGS: {"wand_spl'), "Done.");
});

await test("starter draws: one question then two games, one beyond the wand; ideas name real roles", () => {
    const keys = new Set(ROLES.map(r => r.key));
    for (const idea of STARTER_IDEAS) for (const r of idea.roles) assert.ok(keys.has(r), `${idea.text}: ${r}`);
    let seed = 1;
    const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    for (let i = 0; i < 500; i++) {
        const d = drawStarterIdeas(rand);
        assert.equal(d.length, 3);
        assert.equal(new Set(d).size, 3);
        assert.deepEqual(d.map(x => !!x.question), [true, false, false]);
        assert.ok(d.some(x => x.roles.some(r => r !== "wand")));
    }
});

await test("guided prompt uses every answer", () => {
    const p = guidedPrompt(GUIDED_STEPS.map(s => s.options[1]));
    for (const s of GUIDED_STEPS) assert.ok(p.includes(s.options[1].says));
});

await test("interview blocks: knowledge and interview cached, status last", () => {
    const b = buildInterviewSystemBlocks({ knowledge, interview: files[INTERVIEW_KNOWLEDGE], asked: 3 });
    assert.equal(b.length, 3);
    assert.ok(b[0].cache_control && b[1].cache_control && !b[2].cache_control);
    assert.ok(b[1].text.includes("[GAME_BRIEF]"));
    assert.ok(b[2].text.includes(`3 of ${INTERVIEW_MAX_QUESTIONS}`));
    assert.ok(!b[2].text.includes("last turn"));
});

await test("interview status forces the brief at the limit or on request", () => {
    assert.ok(interviewStatusText(INTERVIEW_MAX_QUESTIONS).includes("last turn"));
    assert.ok(interviewStatusText(2, true).includes("asked to stop"));
});

await test("interview messages open with the title question and are not windowed", () => {
    const turns = [];
    for (let i = 0; i < 19; i++) turns.push({ role: i % 2 ? "assistant" : "user", content: String(i) });
    const m = interviewMessages(turns);
    assert.equal(m[0].role, "user");
    assert.equal(m[1].content, INTERVIEW_FIRST_QUESTION);
    const body = buildRequestBody({ system: [], history: m, stream: false, windowed: false });
    assert.equal(body.messages.length, 21);
    assert.equal(body.stream, false);
});

await test("last interview turn is constrained to the brief schema", () => {
    const body = buildRequestBody({ system: [], history: [], stream: false, windowed: false, format: briefFormat() });
    assert.equal(body.output_config.effort, "low");
    assert.equal(body.output_config.format.type, "json_schema");
    const s = body.output_config.format.schema;
    assert.equal(s.additionalProperties, false);
    assert.deepEqual(s.required, Object.keys(s.properties));
    assert.equal(buildRequestBody({ system: [], history: [] }).output_config.format, undefined);
});

await test("brief JSON becomes a bulleted brief; empty fields are left out", () => {
    const { message, brief } = briefFromJson(JSON.stringify({
        message: "I have what I need.", title: "Frog Hop", wands: "1-4", play: "", extras: "",
        how_to_play: "Hop to a card", what_happens: "", start_and_end: "", cards: "", defaults: "Green lights",
    }));
    assert.equal(message, "I have what I need.");
    assert.equal(brief, "- Title: Frog Hop\n- Wands: 1-4\n- How to play: Hop to a card\n- Defaults I chose: Green lights");
    const tagged = briefFromJson(JSON.stringify({ title: "Tag", classes: "Yes: our class only" }));
    assert.equal(tagged.brief, "- Title: Tag\n- Other classes nearby: Yes: our class only");
    assert.ok(briefFormat().schema.required.includes("classes"));
    assert.throws(() => briefFromJson("What do the frogs do?"));
    assert.throws(() => briefFromJson(JSON.stringify({ title: " " })), /no title/);
});

await test("game brief parses and strips", () => {
    const r = "I have what I need.\n[GAME_BRIEF]\n- Title: Frog Hop\n[/GAME_BRIEF]";
    assert.equal(parseGameBrief(r), "- Title: Frog Hop");
    assert.equal(stripGameBrief(r), "I have what I need.");
    assert.equal(parseGameBrief("What do the frogs do?"), null);
    const open_ = "I have what I need.\n\n[GAME_BRIEF]\n\nTitle: Memory\nWands: 2–2";
    assert.equal(parseGameBrief(open_), "Title: Memory\nWands: 2–2");
    assert.equal(stripGameBrief(open_), "I have what I need.");
});

console.log(`\n${passed} checks passed`);
