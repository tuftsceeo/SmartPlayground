/**
 * splat_game_check_test.mjs -- send-time checks for Splat declarations
 * (js/splat/splatGameCheck.js and splatActionCheck.js, wired into
 * upload.js validateGameCode). The wand refuses lobby, Splat host and
 * wand Splat games; a Splat plays from its companion's `splat` file.
 * Also runs the template in knowledge/devices/splat.md through the full
 * splat check.
 *
 * Usage, from TeacherApp/: node tools/splat_game_check_test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { validateGameCode } from "../js/upload.js";
import { signatureFor } from "../js/roles.js";
import { splatGameProblems, companionGameProblems, LOBBY_KEYS } from "../js/splat/splatGameCheck.js";
import { unknownSplatActionsIn } from "../js/splat/splatActionCheck.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const WAND_MODULE = resolve(ROOT, "../Wand Module");

const SIG7 = "def play(nfc, leds, buz, accel, i2c, enow, batt=None):\n";
const SIG_NET = "def play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):\n";
const SIG_SPLATS = "def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):\n";

let failed = 0;
function t(name, fn) {
  try { fn(); console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
}
const one = (p, re) => {
  assert.equal(p.length, 1, p.join(" | ") || "no problem reported");
  assert.match(p[0], re);
};

// --- wand file ---------------------------------------------------------------

t("ordinary wand game: no problems", () =>
  assert.deepEqual(splatGameProblems(SIG7 + "    network = 1\n    # net.poll()\n    print('net splats')\n    t, d, m = enow.poll()\n"), []));
for (const k of LOBBY_KEYS) {
  t(`wand: ${k} is refused`, () => one(splatGameProblems(`${k} = 1\n` + SIG7), new RegExp(`refuses games that declare ${k}.*\\[DEVICE: splat\\]`)));
}
t("wand: several declarations are named in one problem", () =>
  one(splatGameProblems("SPLAT_HOST = True\nSPLATS_MIN = 2\n" + SIG_NET), /SPLAT_HOST, SPLATS_MIN/));
t("wand: net is always None", () => one(splatGameProblems(SIG_NET + "    ev = net.poll()\n"), /uses `net`, which is always None/));
t("wand: splats is always None", () => one(splatGameProblems(SIG_SPLATS + "    splats.unit(0).off()\n"), /uses `splats`, which is always None/));
t("wand send check refuses SPLATS_LOCAL", () => assert.equal(validateGameCode("SPLATS_LOCAL = 1\n" + SIG7, "wand")[0], false));
t("wand: LOBBY_KEYS match Wand Module/main.py _LOBBY_KEYS", () => {
  const src = readFileSync(resolve(WAND_MODULE, "main.py"), "utf8");
  const m = src.match(/^_LOBBY_KEYS\s*=\s*\(([^)]*)\)/m);
  assert.deepEqual(m[1].match(/"(\w+)"/g).map(s => s.slice(1, -1)), LOBBY_KEYS);
});
t("wand signature has seven parameters, batt optional", () => {
  assert.equal(signatureFor("wand"), "def play(nfc, leds, buz, accel, i2c, enow, batt=None)");
  assert.ok(validateGameCode("def play(nfc, leds, buz, accel, i2c, enow):\n    pass\n", "wand")[0]);
});

// --- companion (splat) file -------------------------------------------------

const COMP = "SPLATS_LOCAL = 1\n" + SIG_SPLATS + "    pad = splats.unit(0)\n";
t("companion: SPLATS_LOCAL = 1: no problems", () => assert.deepEqual(companionGameProblems(COMP), []));
t("companion: missing SPLATS_LOCAL is refused", () => one(companionGameProblems(SIG_SPLATS), /needs SPLATS_LOCAL = 1 at the top level\./));
t("companion: SPLATS_LOCAL = 2 is refused", () => one(companionGameProblems("SPLATS_LOCAL = 2\n" + SIG_SPLATS), /it is 2/));
t("companion: lobby declarations are refused", () =>
  one(companionGameProblems("SPLAT_HOST = True\nPLAYERS_MIN = 2\n" + COMP), /refuses games that declare SPLAT_HOST, PLAYERS_MIN/));
t("companion: leds use is refused; the name in comments and strings is not", () => {
  one(companionGameProblems(COMP + "    leds.fill(GREEN)\n"), /uses `leds`, which does nothing on the companion/);
  assert.deepEqual(companionGameProblems(COMP + "    # leds.off()\n    print('leds.off')\n    pad.leds = 1\n"), []);
});
t("companion send check: missing splats parameter, bad declaration, bad action name", () => {
  assert.equal(validateGameCode("SPLATS_LOCAL = 1\n" + SIG7, "splat")[0], false);
  assert.equal(validateGameCode(SIG_SPLATS, "splat")[0], false);
  assert.deepEqual(validateGameCode(COMP, "splat"), [true, null]);
});
t("knowledge/devices/splat.md template passes the splat send check", () => {
  const md = readFileSync(resolve(ROOT, "knowledge/devices/splat.md"), "utf8").replace(/\r\n/g, "\n");
  const games = [...md.matchAll(/```python\n([\s\S]*?)```/g)].map(m => m[1]).filter(c => /^SPLATS_LOCAL/m.test(c));
  assert.equal(games.length, 1);
  assert.deepEqual(validateGameCode(games[0], "splat"), [true, null]);
});

// --- Splat action names -----------------------------------------------------

t("splats.unit(i) color/note/sound names are checked", () => {
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).color('turnpurpel')"), ["turnpurpel"]);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).note('note_z')"), ["note_z"]);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).sound('mooo')"), ["mooo"]);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).color('turnred', 'middle')"), ["middle"]);
});
t("waiting(color) is accepted and its color name checked", () => {
  assert.deepEqual(unknownSplatActionsIn("pad = splats.unit(0)\npad.waiting('turnblue')\npad.waiting()\n"), []);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).waiting('turnpinc')"), ["turnpinc"]);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).waiting('note_c')"), ["note_c"]);
});
t("splats.unit(i).play([...]) names are checked", () => {
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).play(['turnred', 'mooo', 'note_a'])"), ["mooo"]);
  assert.deepEqual(unknownSplatActionsIn("splats.unit(0).play(('turnpurpel',))"), ["turnpurpel"]);
});
t("known names through splats.unit(i) pass", () => {
  const code = "    splats.unit(0).color('turnred', 'inner')\n    splats.unit(0).note('note_a')\n"
    + "    splats.unit(0).sound('cow')\n    splats.unit(0).play(['turnblue', 'note_c', 'cat'])\n";
  assert.deepEqual(unknownSplatActionsIn(code), []);
});

t("only strings that are list items themselves are read as actions", () => {
  const ok = 'pad.play([TURN["red"], "note_c"])\npad.play((names.get("frog"), "cat",))\n'
    + 'pad.play(["turnred",  # the "warm" one\n  "note_a"])\npad.play(["cat" if t == "frog" else "duck"])\n';
  assert.deepEqual(unknownSplatActionsIn(ok), []);
  assert.deepEqual(unknownSplatActionsIn('pad.play([TURN["red"], "mooo"])'), ["mooo"]);
  assert.deepEqual(unknownSplatActionsIn('pad.play(["cat",\n  "blorp",\n])'), ["blorp"]);
});

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
