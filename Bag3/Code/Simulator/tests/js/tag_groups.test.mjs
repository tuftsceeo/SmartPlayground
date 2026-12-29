// Run: node --test tests/js/*.test.mjs
//
// The tag tray's groups (js/tag_groups.js).
import test from "node:test";
import assert from "node:assert/strict";
import { groupTags, mergeProfile } from "../../js/tag_groups.js";

test("groups as given; unknown and repeated tags drop; the rest come last", () => {
  const tags = ["go", "red", "caller", "player", "blue"];
  assert.deepEqual(groupTags(tags, [["caller", "player"], ["gone"], ["go", "caller"]]),
    [["caller", "player"], ["go"], ["red", "blue"]]);
});

test("no groups: one group in the given order", () => {
  for (const none of [null, undefined, [], "x", [null]]) assert.deepEqual(groupTags(["b", "a"], none), [["b", "a"]]);
  assert.deepEqual(groupTags([], [["a"]]), []);
});

test("a source-loaded example gets its own tag back, while its code still reads it", () => {
  const caps = { button: "tap", nfcTags: ["egg"], ownTag: "cooking", resetTag: null, tagGroups: null };
  const profile = { button: "hold", tagGroups: [["egg"], ["cooking"]], resetTag: "cooking" };
  const on = mergeProfile(caps, profile);
  assert.deepEqual([on.button, on.nfcTags, on.resetTag], ["hold", ["egg", "cooking"], "cooking"]);
  const off = mergeProfile({ ...caps, ownTag: null }, profile);
  assert.deepEqual([off.nfcTags, off.resetTag], [["egg"], null]);
  assert.deepEqual(mergeProfile(caps, null).nfcTags, ["egg"]);
});
