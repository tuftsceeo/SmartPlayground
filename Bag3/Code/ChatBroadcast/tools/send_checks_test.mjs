/**
 * send_checks_test.mjs -- the send-time rules in js/upload.js that hold
 * across games (fix plan 2026-12-04, "The rules"): a deciding file carries
 * "src", nothing is handed out by MAC byte modulo N, and every message type
 * a file sends is read by some file of the game.
 *
 * Usage, from ChatBroadcast/: node tools/send_checks_test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { validateGameCode, oneFileProblems, gameFilesProblems, uploadPayload } from "../js/upload.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const CODE = resolve(HERE, "../..");
const read = (p) => readFileSync(resolve(CODE, p), "utf8");

let failed = 0;
async function t(name, fn) {
  try {
    await fn();
    console.log(`ok   ${name}`);
  } catch (e) {
    failed++;
    console.log(`FAIL ${name}\n     ${e.message.split("\n").join("\n     ")}`);
  }
}

const ICON = "def play(nfc, panel, enow):\n";
const SPLAT = "SPLATS_LOCAL = 1\ndef play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):\n";
const WAND = "def play(nfc, leds, buz, accel, i2c, enow, batt=None):\n";

await t("a display that picks with random and broadcasts without src is refused", () => {
  const code = `import random\n${ICON}    h = random.choice([1, 2])\n    enow.broadcast({"type": "g", "h": h})\n`;
  const [ok, err] = validateGameCode(code, "icon");
  assert.equal(ok, false);
  assert.match(err, /src/);
});

await t("the same display with src passes", () => {
  const code = `import random\n${ICON}    h = random.choice([1, 2])\n    enow.broadcast({"type": "g", "h": h, "src": 5})\n`;
  assert.deepEqual(oneFileProblems(code, "icon"), []);
});

await t("a Splat that picks at random but sends nothing is not a decider", () => {
  const code = `import random\n${SPLAT}    pad = splats.unit(0)\n    pad.color(random.choice(["turnred"]))\n`;
  assert.deepEqual(oneFileProblems(code, "splat"), []);
});

await t("a caller wand that picks at random without src is refused; a player wand is not", () => {
  const body = `    if cmd == "caller":\n        e = random.choice(["go", "freeze"])\n        enow.broadcast({"type": "g", "e": e})\n`;
  assert.equal(oneFileProblems(`import random\n${WAND}${body}`, "wand").length, 1);
  assert.deepEqual(oneFileProblems(`import random\n${WAND}${body.replace("caller", "red")}`, "wand"), []);
});

await t("random and src in comments or docstrings do not count", () => {
  const code = `"""Uses random.choice, sends "src": me"""\n${ICON}    # random.choice\n    enow.broadcast({"type": "g"})\n`;
  assert.deepEqual(oneFileProblems(code, "icon"), []);
});

await t("a note from a MAC byte modulo N is refused (the 12-04 Splat Piano rerun)", () => {
  const code = read("DemoGames/tests/room_fixtures/splat_piano_mac7.py");
  const [ok, err] = validateGameCode(code, "splat");
  assert.equal(ok, false);
  assert.match(err, /MAC/);
  for (const line of ["i = mac[-1] % 7", "k = machine.unique_id()[-1] % 8",
                      'n = network.WLAN(network.STA_IF).config("mac")[5] % 7']) {
    assert.equal(oneFileProblems(`${SPLAT}    ${line}\n`, "splat").length, 1, line);
  }
});

await t("an ID from the radio address, or any other list modulo N, passes", () => {
  for (const line of ['me = int.from_bytes(get_unique_id()[-3:], "big") + 1',
                      "i = order[0] % 8", "c = COLORS[frame % 7]"]) {
    assert.deepEqual(oneFileProblems(`${SPLAT}    ${line}\n`, "splat"), [], line);
  }
});

await t("the saved Splat Piano reply passes the send checks", () => {
  const code = read("Experiments/JointPlanHardwareRun/logs/2026-12-04-splat-piano-game-v2.py");
  assert.deepEqual(validateGameCode(code, "splat"), [true, null]);
  assert.deepEqual(gameFilesProblems({ splat: code }), []);
});

await t("a message type no file reads is reported", () => {
  const wand = `${WAND}    enow.broadcast({"type": "frogs", "e": "go"})\n`;
  const icon = `${ICON}    if data.get("type") == "toads":\n        pass\n`;
  const probs = gameFilesProblems({ wand, icon });
  assert.equal(probs.length, 1);
  assert.match(probs[0], /"frogs"/);
  assert.deepEqual(gameFilesProblems({ wand, icon: icon.replace("toads", "frogs") }), []);
});

await t("with only one file, an unread type says the other file is missing", () => {
  const [p] = gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "zap"})\n`, icon: "", splat: null });
  assert.match(p, /never written/);
  assert.doesNotMatch(p, /same message type/);
  const [q] = gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "zap"})\n`, icon: `${ICON}    pass\n` });
  assert.match(q, /same message type/);
});

await t("a display game may take the wand's arguments (it reads its own tags), but not half of them", () => {
  const body = "    pass\n";
  for (const sig of ["nfc, leds, buz, accel, i2c, enow", "nfc, leds, buz, accel, i2c, enow, batt=None", "nfc, panel, enow"]) {
    assert.deepEqual(validateGameCode(`def play(${sig}):\n${body}`, "icon"), [true, null], sig);
  }
  for (const sig of ["nfc, leds, enow", "nfc, leds, buz, accel, enow", "panel, enow"]) {
    assert.equal(validateGameCode(`def play(${sig}):\n${body}`, "icon")[0], false, sig);
  }
  assert.deepEqual(validateGameCode(read("Stations/IconDisplay/games/codebreakers.py"), "icon"), [true, null]);
  assert.equal(validateGameCode(`def play(nfc, panel, enow):\n${body}`, "wand")[0], false);
});

await t("a wand game marked as a display game is refused", () => {
  const sig = "def play(nfc, leds, buz, accel, i2c, enow, batt=None):\n    pass\n";
  for (const imp of ["from leds import OFF, RED", "from game_tags import exit_tags_excluding", "import leds", "import time, leds"]) {
    const [ok, msg] = validateGameCode(`${imp}\n\n${sig}`, "icon");
    assert.equal(ok, false, imp);
    assert.match(msg, /wand game/, imp);
    assert.deepEqual(validateGameCode(`${imp}\n\n${sig}`, "wand"), [true, null], imp);
  }
  for (const f of ["Wand Module/games/colorsays.py", "Wand Module/games/picturemoves.py", "DemoGames/vote/vote.py", "DemoGames/twodisplays/twodisplays.py"]) {
    assert.equal(validateGameCode(read(f), "icon")[0], false, f);
  }
  for (const imp of ["from display_tags import exit_tags_excluding", "# from leds import OFF", "import time  # not leds"]) {
    assert.deepEqual(validateGameCode(`${imp}\n\n${sig}`, "icon"), [true, null], imp);
  }
});

await t("a type read only by other copies of the sending file counts as read", () => {
  const wand = `${WAND}    enow.broadcast({"type": "pass", "e": "here"})\n    if data.get("type") == "pass":\n        pass\n`;
  assert.deepEqual(gameFilesProblems({ wand }), []);
});

await t("reserved types need no reader", () => {
  assert.deepEqual(gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "score", "n": 1})\n` }), []);
});

await t("wand-only game sending display station-mode show passes", () => {
  assert.deepEqual(gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "show", "icon": "star"})\n` }), []);
});

await t("wand-only game sending display station-mode dance passes", () => {
  assert.deepEqual(gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "dance", "s": ["jump", "spin"]})\n` }), []);
});

await t("wand-only game sending an unread made-up type is still refused", () => {
  assert.ok(gameFilesProblems({ wand: `${WAND}    enow.broadcast({"type": "zap"})\n` }).length > 0);
});

await t("every demo game passes the checks across its files", () => {
  for (const [slug, roles] of Object.entries({
    hot_potato: { wand: "hot_potato.py", icon: "hot_potato_icon.py" },
    hotpotato: { wand: "hotpotato.py" },
    splatgame: { wand: "splatgame.py", splat: "splatgame_splat.py" },
    twodisplays: { wand: "twodisplays.py", icon: "twodisplays_icon.py" },
    vote: { wand: "vote.py", icon: "vote_icon.py" },
  })) {
    const files = Object.fromEntries(Object.entries(roles).map(([r, f]) => [r, read(`DemoGames/${slug}/${f}`)]));
    assert.deepEqual(gameFilesProblems(files), [], slug);
  }
});

await t("uploadPayload refuses on opts.files before sending", async () => {
  let sent = false;
  const device = { isConnected: () => true, sendGame: async () => { sent = true; return { ok: true }; } };
  const wand = `${WAND}    enow.broadcast({"type": "frogs"})\n`;
  const r = await uploadPayload(device, wand, null, { files: { wand, icon: `${ICON}    pass\n` } });
  assert.equal(r.ok, false);
  assert.equal(sent, false);
  assert.ok((await uploadPayload(device, wand, null, {})).ok);
});

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
