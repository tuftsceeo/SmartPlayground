/**
 * splat_game_check_test.mjs -- send-time checks for Splat declarations
 * (js/splat/splatGameCheck.js and splatActionCheck.js, wired into
 * upload.js validateGameCode). The wand refuses lobby, Splat host and
 * wand Splat games; a Splat plays from its companion's `splat` file.
 * Also runs the template in knowledge/devices/splat.md through the full
 * splat check.
 *
 * Usage, from ChatBroadcast/: node tools/splat_game_check_test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { validateGameCode } from "../js/upload.js";
import { signatureFor } from "../js/roles.js";
import { splatGameProblems, companionGameProblems, LOBBY_KEYS } from "../js/splat/splatGameCheck.js";
import { COMPANION_BUILTINS, validateGameName } from "../js/gameName.js";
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
t("companion: an unknown color, note or sound is refused, in every kind of call", () => {
  for (const [call, name] of [["pad.note('note_zz')", "note_zz"], ["pad.color('turnpurpel')", "turnpurpel"],
    ["pad.sound('mooo')", "mooo"], ["pad.play(['cat', 'note_x'])", "note_x"], ["pad.waiting('blue')", "blue"],
    ["splats.unit(0).note('note_q', hold=True)", "note_q"]]) {
    const [ok, err] = validateGameCode(`${COMP}    ${call}\n`, "splat");
    assert.equal(ok, false, call);
    assert.match(err, new RegExp(`does not have: ${name}\\.`));
  }
  assert.deepEqual(validateGameCode(COMP + "    # pad.note('note_zz')\n    pad.note('note_c', hold=True)\n    pad.note_off()\n", "splat"), [true, null]);
});
t("companion: off() on the Splat is refused, however it is reached", () => {
  for (const code of [
    COMP + "    pad.off()\n",
    COMP + "    splats.unit(0).off()\n",
    COMP + "    splats.off()\n",
    COMP + "    p = pad\n    p.off()\n",
    COMP + "    pads = [splats.unit(i) for i in range(splats.count)]\n    pads[0].off()\n    for q in pads:\n        q.off()\n",
    "def _stop(p):\n    p.off()\n\n" + COMP + "    _stop(pad)\n",
    "def _stop(n, p=None):\n    p.off()\n\n" + COMP + "    _stop(1, p=splats.unit(0))\n",
    "class G:\n    def __init__(self, splats):\n        self.pad = splats.unit(0)\n    def end(self):\n        self.pad.off()\n\n" + COMP,
  ]) {
    one(companionGameProblems(code), /calls `off\(\)` on the Splat.*note_off\(\).*color\("turnoff"\)/);
    assert.equal(validateGameCode(code, "splat")[0], false);
  }
});
t("companion: off() on something else is not the Splat's", () => {
  assert.deepEqual(companionGameProblems(COMP + "    buz.off()\n    lamp = Pin(4)\n    lamp.off()\n    self.relay.off()\n"
    + "    # pad.off()\n    print('pad.off()')\n    pad.note_off()\n"), []);
  assert.deepEqual(companionGameProblems("def dark(x):\n    x.off()\n\n" + COMP + "    dark(lamp)\n"), []);
  assert.deepEqual(validateGameCode(SIG7 + "    leds.off()\n    buz.off()\n", "wand"), [true, null]);
});
t("companion: soundOff, allTasksOff and .link are refused", () => {
  one(companionGameProblems(COMP + "    pad.soundOff()\n"), /`soundOff`, which would silence/);
  one(companionGameProblems(COMP + "    pad.allTasksOff()\n"), /`allTasksOff`, which would silence/);
  one(companionGameProblems(COMP + "    pad.link.noteOff(1, 255, 4, 16)\n"), /uses `\.link`/);
  one(companionGameProblems(COMP + "    raw = pad.link\n"), /uses `\.link`/);
  assert.equal(companionGameProblems(COMP + "    pad.link.soundOff()\n    pad.link.allTasksOff()\n").length, 2);
  assert.deepEqual(companionGameProblems(COMP + "    linked = pad.connected\n    # pad.link.soundOff()\n"), []);
});
t("the companion's built-in games pass the Splat file checks", () => {
  for (const f of ["splat_piano.py", "jumpin.py"]) {
    assert.deepEqual(companionGameProblems(readFileSync(resolve(ROOT, "../SplatCompanions", f), "utf8")), [], f);
  }
});
t("splat.md: a held note has no time limit, as in the driver", () => {
  assert.doesNotMatch(readFileSync(resolve(ROOT, "../SplatCompanions/lib/splat_api.py"), "utf8"), /HOLD_MAX_MS/);
  const md = readFileSync(resolve(ROOT, "knowledge/devices/splat.md"), "utf8");
  assert.match(md, /There is no time limit/);
  assert.doesNotMatch(md, /held note after \d+ seconds/);
});
t("a game named like a companion built-in is refused, saying why", () => {
  const src = readFileSync(resolve(ROOT, "../SplatCompanions/main.py"), "utf8");
  assert.deepEqual(src.match(/^BUILTIN_GAMES = \(([^)]*)\)/m)[1].match(/"(\w+)"/g).map(s => s.slice(1, -1)), COMPANION_BUILTINS);
  for (const n of ["Splat Piano", "splat piano!", "jumpin"]) {
    const r = validateGameName(n);
    assert.equal(r.ok, false);
    assert.match(r.reason, /built into the Splats: they would play that one instead of yours/);
  }
  assert.equal(validateGameName("My Splat Piano").ok, true);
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

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
