/**
 * tag_maker_test.mjs — the "Make tags" walkthrough (js/tagMaker.js) against a
 * fake controller speaking tags.games / tags.write / tags.cancel
 * (docs_and_design/2026-12-demo/demo-plan.md). No DOM, no hardware.
 * Run from ChatBroadcast/:  node tools/tag_maker_test.mjs
 */
import assert from "node:assert/strict";
import { TagMaker, stepText, stepButtons, doneText } from "../js/tagMaker.js";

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

await t("writer: waiting → written → Next / Again / Done, on the last tag too", async () => {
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
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["next", "again", "done"]);
  await tm.next();
  assert.equal(tm.stage, "done");
  assert.deepEqual(doneText(tm), { title: "All tags done", line: "", more: "Write more" });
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
  assert.deepEqual(stepButtons(tm).map((b) => [b.act, b.text]), [["again", "Try again"], ["next", "Next"], ["done", "Done"]]);
  await tm.again();
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Claim", text: "claim" });
  d.emit({ type: "tag_write", label: "Claim", state: "failed" });
  await tm.next();
  assert.deepEqual([tm.stage, doneText(tm).title], ["done", "0 of 1 tags written"]);
});

await t("closing page: the count and what is missing; Write more ticks those, then All tags done", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load("freeze");
  await tm.begin();
  for (const [label, state] of [["Pickup", "written"], ["Play", "failed"], ["Red", "written"]]) {
    d.emit({ type: "tag_write", label, state });
    await tm.next();
  }
  assert.deepEqual(doneText(tm), { title: "2 of 3 tags written", line: "Not written: Play", more: "Write more" });
  // The hub was still waiting for Play or a new tag: stopped before the page shows.
  assert.deepEqual(cmds(d).slice(-2), ["tags.write", "tags.cancel"]);
  d.emit({ type: "tag_write", label: "Red", state: "failed" });          // late: the page is closed for events
  assert.equal(doneText(tm).title, "2 of 3 tags written");
  tm.more();
  assert.deepEqual([tm.stage, [...tm.chosen]], ["more", ["Play"]]);
  tm.back();
  assert.equal(tm.stage, "done");
  tm.more();
  await tm.begin();
  assert.deepEqual([tm.stage, tm.steps.length, tm.step], ["step", 1, "waiting"]);
  assert.deepEqual(d.sent.at(-1), { cmd: "tags.write", label: "Play", text: "freeze" });
  d.emit({ type: "tag_write", label: "Play", state: "written" });
  await tm.next();
  assert.deepEqual(doneText(tm), { title: "All tags done", line: "", more: "Write more" });
  assert.equal(cmds(d).at(-1), "tags.cancel");
  const n = d.sent.length;
  await tm.finish();                                                     // nothing is waiting: not sent again
  assert.equal(d.sent.length, n);
});

await t("Write more after all worked: nothing ticked; any of the game's tags; the latest try counts", async () => {
  const d = fakeController();
  const tm = new TagMaker(d);
  await tm.load("freeze");
  tm.toggleTag("Red", false);
  await tm.begin();
  for (const label of ["Pickup", "Play"]) {
    d.emit({ type: "tag_write", label, state: "written" });
    await tm.next();
  }
  tm.more();
  assert.equal(tm.chosen.size, 0);
  await tm.begin();                                                      // nothing ticked: stays
  assert.equal(tm.stage, "more");
  tm.toggleTag("Red", true);
  tm.toggleTag("Pickup", true);
  await tm.begin();
  assert.deepEqual(tm.steps.map((s) => s.label), ["Pickup", "Red"]);
  d.emit({ type: "tag_write", label: "Pickup", state: "failed" });
  await tm.next();
  d.emit({ type: "tag_write", label: "Red", state: "written" });
  await tm.next();
  assert.deepEqual([doneText(tm).title, doneText(tm).line], ["2 of 3 tags written", "Not written: Pickup"]);
});

await t("tags.cancel fails before the closing page: Done sends it again", async () => {
  const fail = { "tags.cancel": "timeout" };
  const d = fakeController({ fail });
  const tm = new TagMaker(d);
  await tm.load("utilities");
  await tm.begin();
  await tm.next();
  assert.equal(tm.stage, "done");
  delete fail["tags.cancel"];
  await tm.finish();
  assert.equal(cmds(d).filter((c) => c === "tags.cancel").length, 2);
});

await t("a refusal that comes back late does not fail the next tag", async () => {
  const d = fakeController({ mode: "emulate" });
  const tm = new TagMaker(d);
  await tm.load("freeze");
  let refuse;
  const send = d.sendCmd;
  d.sendCmd = () => new Promise((_, no) => { refuse = no; });
  const first = tm.begin();
  d.sendCmd = send;
  await tm.next();
  refuse(new Error("timeout"));
  await first;
  assert.deepEqual([tm.current.label, tm.step], ["Play", "waiting"]);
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

await t("emulate: 'Tap wand on teacher hub' with Next, on the last tag too, then what was shown", async () => {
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
  assert.deepEqual(stepButtons(tm).map((b) => b.act), ["next", "done"]);
  await tm.next();                                                       // before the hub showed it
  assert.equal(tm.stage, "done");
  assert.equal(cmds(d).at(-1), "tags.cancel");                           // the hub stops showing it
  assert.deepEqual(doneText(tm), { title: "1 of 2 tags shown", line: "Not shown: Play", more: "Show more" });
  tm.more();
  await tm.begin();
  d.emit({ type: "tag_write", label: "Play", state: "showing" });
  await tm.next();
  assert.equal(doneText(tm).title, "All tags done");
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
