/**
 * ingredient_example_test.mjs -- adding an ingredient to Cooking is a
 * supported path (task C2, plan 2026-12-04): the Cooking + Corn example
 * passes the send checks in js/upload.js, declares its new ingredient tag,
 * and the icons the corn demo names (corn, tortillas, elote) exist in
 * js/ledicons/defaultIcons.js, so a generated game may use them.
 *
 * Usage, from ChatBroadcast/: node tools/ingredient_example_test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { validateGameCode } from "../js/upload.js";
import { EXAMPLES } from "../js/examples.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const CODE = resolve(HERE, "../..");

let failed = 0;
function t(name, fn) {
  try {
    fn();
    console.log(`ok   ${name}`);
  } catch (e) {
    failed++;
    console.log(`FAIL ${name}\n     ${e.message.split("\n").join("\n     ")}`);
  }
}

const ex = EXAMPLES.find((e) => e.id === "cooking_corn");
const code = ex && readFileSync(resolve(CODE, ex.wandFile), "utf8");

t("the Cooking + Corn example exists and points at a wand file", () => {
  assert.ok(ex, "no example with id cooking_corn");
  assert.ok(code && code.length > 0);
});

t("its wand file passes the send checks", () => {
  assert.deepEqual(validateGameCode(code, "wand"), [true, null]);
});

t("corn is a tag the game reads and an ingredient it collects", () => {
  assert.match(code, /COMMANDS\s*=\s*\{[^}]*"corn"/);
  assert.match(code, /INGREDIENT_ORDER\s*=\s*\[[^\]]*"corn"/);
  assert.ok(ex.tags.includes("corn"));
  assert.ok(ex.simProfile.nfcTags.includes("corn"));
});

t("a recipe uses corn", () => {
  assert.match(code, /frozenset\(\[[^\]]*"corn"[^\]]*\]\)\s*:/);
});

t("the corn demo's icons are in defaultIcons.js", () => {
  const icons = readFileSync(resolve(HERE, "../js/ledicons/defaultIcons.js"), "utf8");
  for (const name of ["corn", "tortillas", "elote"]) {
    assert.match(icons, new RegExp(`["']?\\b${name}\\b["']?\\s*:`), `${name} missing`);
  }
});

if (failed) {
  console.log(`\n${failed} failed`);
  process.exit(1);
}
console.log("\nall passed");
