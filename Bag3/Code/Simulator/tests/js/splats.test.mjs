// Run: node --test tests/js/*.test.mjs
//
// The Splat model (js/splats.js) against vendor/lib/splat_api.py, which the
// Splat companions run (py/companion_host.py).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { COLOR_RGB, NOTE_VALUES, ANIMAL_SOUNDS, createSplat } from "../../js/splats.js";
import { spinnerLed } from "../../js/panels/splats.js";

const SIM = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

test("splats.js action names match splat_api.py", () => {
  const src = readFileSync(join(SIM, "vendor/lib/splat_api.py"), "utf8");
  const block = (name) => src.slice(src.indexOf(`${name} = {`), src.indexOf("}", src.indexOf(`${name} = {`)));
  const keys = (name) => [...block(name).matchAll(/"([a-z_]+)":/g)].map((m) => m[1]).sort();
  assert.deepEqual(Object.keys(COLOR_RGB).sort(), keys("COLOR_RGB"));
  assert.deepEqual(Object.keys(NOTE_VALUES).sort(), keys("NOTE_VALUES"));
  assert.deepEqual(Object.keys(ANIMAL_SOUNDS).sort(), keys("ANIMAL_SOUNDS"));
  for (const [, name, r, g, b] of block("COLOR_RGB").matchAll(/"([a-z_]+)": \((\d+), (\d+), (\d+)\)/g)) {
    assert.deepEqual(COLOR_RGB[name], [+r, +g, +b], name);   // the same values, whatever they are
  }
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

test("a companion's note writes: noteOn sets the note, soundOff clears it", () => {
  const s = createSplat({ mac: "5A:00:0E:01:00:00" });
  s.applyWrite("noteOn", [0, 4]);
  assert.equal(s.note, "note_c");
  s.applyWrite("noteOff", [0, 4]);
  s.applyWrite("soundOff", []);
  assert.equal(s.note, null);
  s.applyWrite("noteOn", [0, 4]);
  assert.equal(s.note, "note_c");
  assert.equal(s.sounds, 2);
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
