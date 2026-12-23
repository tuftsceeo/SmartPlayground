// Run: node --test tests/js/*.test.mjs
//
// The Splat model (js/splats.js) against vendor/lib/splat_api.py, which the
// Splat companions run (py/companion_host.py).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { COLOR_RGB, NOTE_VALUES, NOTE_OCTAVE, ANIMAL_SOUNDS, createSplat, noteFreq } from "../../js/splats.js";
import { spinnerLed, createVoice } from "../../js/panels/splats.js";

const SIM = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

test("splats.js action names and values match splat_api.py", () => {
  const src = readFileSync(join(SIM, "vendor/lib/splat_api.py"), "utf8");
  const block = (name) => src.slice(src.indexOf(`${name} = {`), src.indexOf("}", src.indexOf(`${name} = {`)));
  const keys = (name) => [...block(name).matchAll(/"([a-z_]+)":/g)].map((m) => m[1]).sort();
  assert.deepEqual(Object.keys(COLOR_RGB).sort(), keys("COLOR_RGB"));
  assert.deepEqual(Object.keys(NOTE_VALUES).sort(), keys("NOTE_VALUES"));
  assert.deepEqual(Object.keys(ANIMAL_SOUNDS).sort(), keys("ANIMAL_SOUNDS"));
  for (const [, name, r, g, b] of block("COLOR_RGB").matchAll(/"([a-z_]+)": \((\d+), (\d+), (\d+)\)/g)) {
    assert.deepEqual(COLOR_RGB[name], [+r, +g, +b], name);   // the same values, whatever they are
  }
  const notes = Object.fromEntries([...block("NOTE_VALUES").matchAll(/"([a-z_]+)": \((\d+), (\d+)\)/g)]
    .map(([, name, v, o]) => [name, [+v, +o]]));
  assert.deepEqual(NOTE_VALUES, notes);
  const sounds = Object.fromEntries([...block("ANIMAL_SOUNDS").matchAll(/"([a-z_]+)": (\d+)/g)]
    .map(([, name, v]) => [name, +v]));
  assert.deepEqual(ANIMAL_SOUNDS, sounds);
  assert.equal(NOTE_OCTAVE, +src.match(/^NOTE_OCTAVE = (\d+)/m)[1]);
});

test("a companion's link writes (py/shims/splat_hub.py) color the Splat model", () => {
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  s.applyWrite("leds", [0, 12, 24]);
  assert.deepEqual(s.rgb, [0, 12, 24]);
  s.applyWrite("ledsOff", []);
  assert.deepEqual(s.rgb, [0, 0, 0]);
});

test("a companion's volume write (sent on every connect) is accepted (P9)", () => {
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  assert.doesNotThrow(() => s.applyWrite("volume", [10]));
});

test("a companion's note writes: noteOn sets the note, noteOff clears it", () => {
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  for (const [name, [v, o]] of Object.entries(NOTE_VALUES)) {
    if (name === "playnote") continue;        // the same note as note_c
    s.applyWrite("noteOn", [v, NOTE_OCTAVE + o]);
    assert.equal(s.note, name);
    s.applyWrite("noteOff", [v, NOTE_OCTAVE + o]);
    assert.equal(s.note, null);
  }
  assert.equal(s.sounds, 8);
});

test("the note cards sound as a C major scale", () => {
  const hz = ["note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high"]
    .map((n) => Math.round(noteFreq(n)));
  assert.deepEqual(hz, [262, 294, 330, 349, 392, 440, 494, 523]);
  assert.equal(noteFreq("playnote"), noteFreq("note_c"));
  assert.equal(noteFreq("note 2/4"), null);
});

test("soundOff and tasksOff mute notes until the next sound, also across a reconnect", () => {
  for (const op of ["soundOff", "tasksOff"]) {
    const s = createSplat({ mac: "5A:00:0E:01:00:00" });
    s.applyWrite("noteOn", [1, 4]);
    s.applyWrite(op, []);
    assert.equal(s.note, null);
    s.applyWrite("noteOn", [1, 4]);
    s.applyWrite("volume", [255]);
    s.setReady(false);
    s.setReady(true);
    s.applyWrite("noteOn", [3, 4]);
    s.applyAction("note", "note_e");
    assert.deepEqual([s.muted, s.note, s.sounds], [true, null, 1], op);
    s.applyWrite("sound", [19]);
    s.applyWrite("noteOn", [3, 4]);
    assert.deepEqual([s.muted, s.note, s.sounds], [false, "note_d", 3], op);
  }
});

test("there is no \"off\" action, as splat_api has no off()", () => {
  assert.throws(() => createSplat({}).applyAction("off"), /unknown Splat op/);
});

test("a note's tone sounds until noteOff; a new note ends the old tone", () => {
  const tones = [];
  const ctx = {
    currentTime: 0,
    destination: {},
    createGain: () => ({ gain: {}, connect: (x) => x }),
    createOscillator: () => {
      const o = { frequency: {}, stops: [], connect: (x) => x, start() {}, stop(at) { this.stops.push(at); } };
      tones.push(o);
      return o;
    },
  };
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  const voice = createVoice(s, () => ctx);
  s.onChange = voice;
  s.applyWrite("noteOn", [10, 4]);
  assert.equal(Math.round(tones[0].frequency.value), 392);
  assert.deepEqual(tones[0].stops, [], "no time limit on a held note");
  s.applyWrite("leds", [255, 0, 0]);
  assert.equal(tones[0].stops.length, 0);
  s.applyWrite("noteOff", [10, 4]);
  assert.deepEqual(tones[0].stops, [undefined]);   // stopped now
  s.applyWrite("noteOn", [1, 4]);
  s.applyWrite("noteOn", [3, 4]);
  assert.equal(tones.length, 3);
  assert.deepEqual(tones[1].stops, [undefined]);
  assert.equal(tones[2].stops.length, 0);
  voice.stop();                                    // the companion is removed
  assert.deepEqual(tones[2].stops, [undefined]);
});

test("waiting(): one lit inner-ring LED is drawn as the spinner; more than one is not", () => {
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  s.applyWrite("ledsIdx", [[0, 2, 4, 6, 8, 10, 12], 0, 0, 0]);
  s.applyWrite("ledsIdx", [[4], 0, 0, 255]);
  assert.equal(spinnerLed(s), 4);
  s.applyWrite("ledsIdx", [[4], 0, 0, 0]);
  s.applyWrite("ledsIdx", [[6], 0, 0, 255]);
  assert.equal(spinnerLed(s), 6);
  s.applyWrite("leds", [0, 0, 255]);
  assert.equal(spinnerLed(s), null);
});
