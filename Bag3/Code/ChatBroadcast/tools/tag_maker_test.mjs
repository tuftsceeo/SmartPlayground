/**
 * tag_maker_test.mjs — the "Make tags" walkthrough (js/tagMaker.js) against a
 * fake controller speaking tags.games / tags.write / tags.cancel
 * (docs_and_design/2026-12-demo/demo-plan.md). No DOM, no hardware.
 * Run from ChatBroadcast/:  node tools/tag_maker_test.mjs
 */
import assert from "node:assert/strict";
import { TagMaker, stepText, stepButtons } from "../js/tagMaker.js";

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
}

const GAMES = [
  { slug: "freeze", name: "Freeze", tags: [
    { label: "Pickup", text: "getcode:freeze" }, { label: "Play", text: "freeze" }, { label: "Red", text: "red" }] },
  { slug: "utilities", name: "Utilities", tags: [{ label: "Claim", text: "claim" }] },
];

/** Fake controller: records commands, replies ok, lets the test push events. */
function fakeController({ mode = "write", fail = {} } = {}) {
  const handlers = {};
  return {
    sent: [],
    on(type, fn) { (handlers[type] ||= new Set()).add(fn); return () => handlers[type].delete(fn); },
    emit(obj) { for (const fn of handlers[obj.type] || []) fn(obj); },
    listeners(type) { return handlers[type]?.size || 0; },
    async sendCmd(cmd) {
      this.sent.push(cmd);
      if (fail[cmd.cmd]) throw new Error(fail[cmd.cmd]);
      if (cmd.cmd === "tags.games") return { type: "ok", cmd: cmd.cmd, games: GAMES, mode };
      return { type: "ok", cmd: cmd.cmd };
    },
  };
}
const cmds = (d) => d.sent.map((c) => c.cmd);

await t("tags.games: game list and mode", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load();
  assert.equal(tm.stage, "games");
  assert.deepEqual(tm.games.map((g) => g.slug), ["freeze", "utilities"]);
  assert.equal(tm.mode, "write");
  assert.deepEqual(d.sent, [{ cmd: "tags.games" }]);
});

await t("pick a game: every tag ticked; unticking skips it", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load();
  tm.pickGame("freeze");
  assert.equal(tm.stage, "pick");
  assert.deepEqual([...tm.chosen], ["Pickup", "Play", "Red"]);
  tm.toggleTag("Play", false);
  await tm.begin();
  assert.deepEqual(tm.steps.map((s) => s.label), ["Pickup", "Red"]);
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Pickup", text: "getcode:freeze" });
});

await t("the game just sent opens at once; one the hub does not hold shows the list", async () => {
  const tm = new TagMaker(fakeController());
  await tm.load("utilities");
  assert.deepEqual([tm.stage, tm.game.slug], ["pick", "utilities"]);
  tm.back();
  assert.deepEqual([tm.stage, tm.games.length], ["games", 2]);
  await tm.load("gone");
  assert.equal(tm.stage, "games");
});

await t("the hub goes away: a waiting tag fails, a written one stays written", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load("utilities");
  await tm.begin();
  tm.linkLost();
  assert.equal(tm.step, "failed");
  await tm.again();
  d.emit({ type: "tag_write", label: "Claim", state: "written" });
  tm.linkLost();
  assert.equal(tm.step, "written");
});

await t("writer: waiting → written → Next / Again / Done; last tag has no Next", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load();
  tm.pickGame("freeze");
  tm.toggleTag("Red", false);
  await tm.begin();
  assert.equal(stepText(tm).line, "Tap a tag: Pickup");
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["done"]);
  d.emit({ type: "tag_write", label: "Pickup", state: "waiting" });
  d.emit({ type: "tag_write", label: "Play", state: "written" });       // not the current tag: ignored
  assert.equal(tm.step, "waiting");
  d.emit({ type: "tag_write", label: "Pickup", state: "written" });
  assert.equal(stepText(tm).line, "Written ✓");
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["next", "again", "done"]);
  await tm.again();
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Pickup", text: "getcode:freeze" });
  assert.equal(tm.step, "waiting");
  d.emit({ type: "tag_write", label: "Pickup", state: "written" });
  await tm.next();
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Play", text: "freeze" });
  d.emit({ type: "tag_write", label: "Play", state: "written" });
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["again", "done"]);
  await tm.finish();
  assert.deepEqual(cmds(d), ["tags.games", "tags.write", "tags.write", "tags.write", "tags.cancel"]);
  assert.equal(d.listeners("tag_write"), 0);
});

await t("writer: failed → Try again re-sends the same tag", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load();
  tm.pickGame("utilities");
  await tm.begin();
  d.emit({ type: "tag_write", label: "Claim", state: "failed", why: "verify" });
  assert.equal(stepText(tm).line, "Didn't work.");
  assert.equal(tm.why, "verify");
  assert.deepEqual(stepButtons(tm).map((b) => [b.act, b.text]), [["again", "Try again"], ["done", "Done"]]);
  await tm.again();
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Claim", text: "claim" });
});

await t("tags.write refused by the controller shows failed", async () => {
  const d = fakeController({ fail: { "tags.write": "busy: writing" } });
  const tm = new TagMaker(d);
  await tm.load();
  tm.pickGame("utilities");
  await tm.begin();
  assert.equal(tm.step, "failed");
  assert.match(tm.why, /busy/);
});

await t("emulate: 'Tap wand on teacher hub' with Next; last Next is Done", async () => {
  const d = fakeController({ mode: "emulate" });
  const tm = new TagMaker(d);
  await tm.load();
  assert.equal(tm.mode, "emulate");
  tm.pickGame("freeze");
  tm.toggleTag("Red", false);
  await tm.begin();
  d.emit({ type: "tag_write", label: "Pickup", state: "showing" });
  assert.equal(stepText(tm).line, "Tap wand on teacher hub");
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["next", "done"]);
  await tm.next();
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Play", text: "freeze" });
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["done"]);
  await tm.next();
  assert.equal(tm.stage, "done");
});

await t("tags.games failing: error shown, close still sends tags.cancel", async () => {
  const d = fakeController({ fail: { "tags.games": "unknown_cmd" } });
  const tm = new TagMaker(d);
  await tm.load();
  assert.equal(tm.stage, "games");
  assert.match(tm.error, /unknown_cmd/);
  await tm.finish();
  assert.deepEqual(cmds(d), ["tags.games", "tags.cancel"]);
});

await t("tags.cancel failing (controller gone) does not throw", async () => {
  const d = fakeController({ fail: { "tags.cancel": "not connected" } });
  const tm = new TagMaker(d);
  await tm.finish();
  assert.deepEqual(cmds(d), ["tags.cancel"]);
});

if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
