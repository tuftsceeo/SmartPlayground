/**
 * distribute_test.mjs — DistributeState and labels for the Dial
 * "Distribute code" overlay. Run from TeacherApp/:
 *   node tools/distribute_test.mjs
 */
import assert from "node:assert/strict";
import { DistributeState, deviceLabel, signalLevel, deviceNoun, slotsText, displayName,
  cleanNick, versionOld, companionCode, cleanSlug, kindName,
  scanLeavingCardScreen, isNotServing, CARD_SCREEN_TEXT, flasherPicks, DistributeOverlay } from "../js/distribute.js";

let failed = 0;
function t(name, fn) {
  try { fn(); console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
}

// Rows below are claimed by this controller (Mine) unless a test says otherwise:
// only Mine rows start selected.
const HM = "7a3f";
const A = "AA:BB:CC:DD:00:01", B = "AA:BB:CC:DD:00:02", C = "AA:BB:CC:DD:00:03";

t("labels by kind", () => {
  assert.equal(deviceLabel(A, "wand"), "W-DD0001");
  assert.equal(deviceLabel(B, "icon_display"), "D-DD0002");
  assert.equal(deviceLabel(C, "splat_companion"), "S-DD0003");
  assert.equal(deviceLabel(C, "splat_mini"), "S-DD0003");
  assert.equal(deviceLabel(C, "paper_remote"), "R-DD0003");
  assert.equal(deviceLabel(C, null), "X-DD0003");
  assert.equal(deviceLabel("aa:bb:cc:85:f0:6c", "something_new"), "X-85F06C");
});
t("signal thresholds", () => {
  assert.deepEqual([null, -50, -60, -75, -90].map(signalLevel), [-1, 3, 2, 1, 0]);
});
t("scan upserts and selects new rows", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  s.upsertReport({ mac: A, cls: HM, kind: "wand", g: [], battery: 80, rssi: -50 });
  s.upsertReport({ mac: A.toLowerCase(), cls: HM, kind: "wand", g: [], battery: 79, rssi: -52 });
  s.upsertReport({ mac: B, cls: HM, kind: "icon_display", g: [], battery: null, rssi: -70 });
  assert.equal(s.rows.length, 2);
  assert.equal(s.rows[0].battery, 79);
  assert.deepEqual(s.selectedMacs(), [A, B]);
  s.endScan();
  assert.equal(s.scanning, false);
});
t("selection, distribute and progress", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  for (const m of [A, B, C]) s.upsertReport({ mac: m, cls: HM, kind: "wand", g: [] });
  s.toggle(B, false);
  const macs = s.startDistribute();
  assert.deepEqual(macs, [A, C]);
  assert.equal(s.rows[1].status, "");
  s.toggle(A, false);                       // locked while running
  assert.equal(s.rows[0].selected, true);
  s.applyProgress({ mac: A, ok: null, done: 0, total: 2, why: "pushed" });
  assert.equal(s.rows[0].status, "pulling");
  s.applyProgress({ mac: A, ok: true, done: 1, total: 2 });
  s.applyProgress({ mac: C, ok: false, done: 2, total: 2, why: "timeout" });
  assert.deepEqual(s.rows.map((r) => [r.status, r.why]),
    [["done", null], ["", null], ["failed", "timeout"]]);
  s.finish({ done: 2, total: 2, ok: 1 });
  assert.equal(s.running, false);
  assert.equal(s.done, 2);
});
t("abort fails unfinished rows only", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  for (const m of [A, B]) s.upsertReport({ mac: m, cls: HM, kind: "wand", g: [] });
  s.startDistribute();
  s.applyProgress({ mac: A, ok: true, done: 1, total: 2 });
  s.abort("not_serving");
  assert.deepEqual(s.rows.map((r) => r.status), ["done", "failed"]);
  assert.equal(s.rows[1].why, "not_serving");
});
t("every reported device starts selected", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  s.upsertReport({ mac: A, cls: HM, kind: "wand", g: [], battery: 5 });
  s.upsertReport({ mac: B, cls: HM, kind: "wand", g: [], battery: 80 });
  s.upsertReport({ mac: C, cls: HM, kind: "icon_display", g: [], battery: null });
  assert.deepEqual(s.selectedMacs(), [A, B, C]);
});
t("old firmware (no g): unselected, refused, and its ok counts as failed", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  s.upsertReport({ mac: A, cls: HM, kind: "wand", g: [] });
  s.upsertReport({ mac: B, cls: HM, kind: "wand" });              // no g: before game slots
  s.upsertReport({ mac: C, cls: HM, kind: "icon_display" });      // no g
  assert.deepEqual(s.selectedMacs(), [A]);
  s.toggle(B, true);
  assert.equal(s.rows[1].selected, false);
  s.toggle(B, true, true);                               // advanced override
  s.startDistribute();
  s.applyProgress({ mac: A, ok: true, done: 1, total: 2 });
  s.applyProgress({ mac: B, ok: true, done: 2, total: 2 });
  assert.deepEqual(s.rows.slice(0, 2).map((r) => [r.status, r.why]),
    [["done", null], ["failed", "needs_update"]]);
});
t("deviceNoun: wands, stations, else devices", () => {
  assert.equal(deviceNoun([]), "devices");
  assert.equal(deviceNoun([{ kind: "wand" }, { kind: "wand" }]), "wands");
  assert.equal(deviceNoun([{ kind: "icon_display" }]), "stations");
  assert.equal(deviceNoun([{ kind: "wand" }, { kind: "icon_display" }]), "devices");
  assert.equal(deviceNoun([{ kind: null }]), "devices");
});
t("allFinished once every sent row is done or failed", () => {
  const s = new DistributeState(null, HM);
  s.startScan();
  for (const m of [A, B]) s.upsertReport({ mac: m, cls: HM, kind: "wand", g: [], battery: 80 });
  assert.equal(s.allFinished(), false);
  s.startDistribute();
  s.applyProgress({ mac: A, ok: true, done: 1, total: 2 });
  assert.equal(s.allFinished(), false);
  s.applyProgress({ mac: B, ok: false, why: "x", done: 2, total: 2 });
  s.finish({ done: 2 });
  assert.equal(s.allFinished(), true);
});

t("slots: role and g kept from status_report", () => {
  const s = new DistributeState(null, HM);
  s.upsertReport({ mac: A, cls: HM, kind: "wand", role: "splat_host", g: [["hostgame", "h"]] });
  s.upsertReport({ mac: A, cls: HM, kind: "wand", battery: 50 });       // older report shape
  assert.equal(s.rows[0].role, "splat_host");
  assert.deepEqual(s.rows[0].games, [["hostgame", "h"]]);
});
t("slots: replace needed only for full selected devices lacking the game", () => {
  const s = new DistributeState(null, HM);
  s.upsertReport({ mac: A, cls: HM, kind: "wand", g: [["a", "o"], ["b", "s"], ["c", "h"]] });
  s.upsertReport({ mac: B, cls: HM, kind: "wand", g: [["b", "s"], ["d", "o"], ["e", "o"]] });
  s.upsertReport({ mac: C, cls: HM, kind: "wand", g: [["new", "o"], ["b", "s"], ["c", "h"]] });
  assert.deepEqual(s.fullRows("new").map((r) => r.mac), [A, B]);
  const opts = s.slotOptions("new");
  assert.deepEqual(opts.map((o) => o.index), [0, 1, 2]);
  assert.deepEqual(opts[0].games.map((g) => [g.slug, g.macs]), [["a", [A]], ["b", [B]]]);
  assert.deepEqual(opts[1].games.map((g) => g.slug), ["b", "d"]);
  assert.deepEqual(s.replaceFor("new", 0), { [A]: "a", [B]: "b" });
  assert.deepEqual(s.replaceFor("new", 2), { [A]: "c", [B]: "e" });
  s.toggle(A, false); s.toggle(B, false);
  assert.deepEqual(s.slotOptions("new"), []);
});
t("slots: no g (old firmware) or not full never asks", () => {
  const s = new DistributeState(null, HM);
  s.upsertReport({ mac: A, cls: HM, kind: "wand" });
  s.upsertReport({ mac: B, cls: HM, kind: "icon_display", g: [["a", "o"]] });
  assert.deepEqual(s.slotOptions("new"), []);
});
t("kinds: devices the game has no code for start unselected", () => {
  const s = new DistributeState(["wand"], HM);
  s.upsertReport({ mac: A, cls: HM, kind: "wand", g: [] });
  s.upsertReport({ mac: B, cls: HM, kind: "icon_display", g: [] });
  s.upsertReport({ mac: C, cls: HM, kind: null });
  assert.deepEqual(s.selectedMacs(), [A]);
  s.toggle(B, true);                        // simple mode: refused
  assert.deepEqual(s.selectedMacs(), [A]);
  s.toggle(B, true, true);                  // advanced override
  assert.deepEqual(s.selectedMacs(), [A, B]);
  s.toggle(A, false);                       // deselecting always works
  assert.deepEqual(s.selectedMacs(), [B]);
});
t("kinds: unknown (null) means no filter", () => {
  const s = new DistributeState(null, HM);
  s.upsertReport({ mac: B, cls: HM, kind: "icon_display", g: [] });
  assert.deepEqual(s.selectedMacs(), [B]);
});
t("slots: card text", () => {
  assert.equal(slotsText(null, "x"), "");
  assert.equal(slotsText([], "x"), "Games 0 of 3");
  assert.equal(slotsText([["a", "h"], ["x", "o"], ["b", "x"]], "x"),
    "Games 3 of 3: a (host game), x ✓, b (won't load)");
});

t("paper remote: never a code target; gm kept and updated by fleet.set", () => {
  const s = new DistributeState(null, HM);
  s.upsertReport({ mac: A, kind: "paper_remote", v: "0.1.0", gm: ["freeze"] });
  assert.equal(s.group(s.rows[0]), "free");
  assert.equal(s.fits(s.rows[0]), false);
  assert.deepEqual(s.selectedMacs(), []);
  s.applySet(A, { gm: ["freeze", "tag"] });
  assert.deepEqual(s.rows[0].gm, ["freeze", "tag"]);
});

t("cleanSlug: lower case, letters/digits/_/- only, 16 max", () => {
  assert.equal(cleanSlug("  Duck Hunt! "), "duck_hunt");
  assert.equal(cleanSlug("rain-bow_2"), "rain-bow_2");
  assert.equal(cleanSlug("abcdefghijklmnopqrstu"), "abcdefghijklmnop");
  assert.equal(cleanSlug("!!!"), "");
});

// Joint plan §9: headings by cls, merged scans, fleet.set / fleet.start.
const H = "7a3f";
t("headings: Mine, Not assigned, Other controller by cls vs host_id", () => {
  const s = new DistributeState(null, "7A3F");             // host_id case ignored
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H, v: "1" });
  s.upsertReport({ mac: B, kind: "wand", g: [] });                 // unassigned or old
  s.upsertReport({ mac: C, kind: "wand", g: [], cls: "beef", v: "1" });
  assert.deepEqual(s.rows.map((r) => s.group(r)), ["mine", "free", "other"]);
  assert.deepEqual(s.grouped().map((g) => [g.title, g.rows.length]),
    [["Mine", 1], ["Not assigned", 1], ["Other controller", 1]]);
  assert.equal(s.grouped()[2].note, "Tap tag to claim");
  assert.deepEqual(s.selectedMacs(), [A]);                         // only Mine pre-ticked
  s.toggle(B, true);                                               // Not assigned: tickable
  assert.deepEqual(s.selectedMacs(), [A, B]);
  s.toggle(C, true, true);                                         // other: not even by override
  assert.deepEqual(s.selectedMacs(), [A, B]);
});
t("headings: empty groups left out; unknown host_id puts claimed devices under Other", () => {
  const s = new DistributeState(null, null);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H });
  assert.deepEqual(s.grouped().map((g) => g.key), ["other"]);
  s.hostId = H;
  assert.deepEqual(s.grouped().map((g) => g.key), ["mine"]);
});
t("claimed by another controller mid-session: deselected", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H });
  assert.deepEqual(s.selectedMacs(), [A]);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: "beef" });
  assert.deepEqual(s.selectedMacs(), []);
});
t("report config: nk/sh/co/r/v kept, and cleared when a later report omits them", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H, nk: "BLUE1", sh: "STAR", co: "BLUE", r: "tag", v: "2.0" });
  const r = s.rows[0];
  assert.deepEqual([r.nk, r.sh, r.co, r.r, r.v], ["BLUE1", "STAR", "BLUE", "tag", "2.0"]);
  assert.equal(displayName(r), "BLUE1");
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H, v: "2.0" });
  assert.deepEqual([r.nk, r.sh, r.co, r.r], [null, null, null, null]);
  assert.equal(displayName(r), "W-DD0001");
});
t("needs update: missing v or below 0.2.0", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H });
  s.upsertReport({ mac: B, kind: "wand", g: [], cls: H, v: "0.1.9" });
  s.upsertReport({ mac: C, kind: "wand", g: [], cls: H, v: "0.2.0" });
  assert.deepEqual(s.rows.map((r) => s.outdated(r)), [true, true, false]);
  assert.deepEqual(s.selectedMacs(), [A, B, C]);                  // shown only, still sendable
  assert.equal(versionOld("0.10.0"), false);                       // numeric, not string, compare
  assert.equal(versionOld("1.0.0"), false);
  assert.equal(versionOld("1.2", "1.10"), true);
  assert.equal(versionOld("1.10", "1.2"), false);
  assert.equal(versionOld("2", "2.0"), false);
  assert.equal(versionOld(null, "1"), true);
});
t("merged scans: rescan keeps rows, marks unheard ones, and counts partials", () => {
  const s = new DistributeState();
  s.startScan();
  for (const m of [A, B, C]) s.upsertReport({ mac: m, kind: "wand", g: [] });
  s.endScan();
  assert.deepEqual(s.counts(), { heard: 3, total: 3 });
  s.startScan();
  assert.equal(s.rows.length, 3);                                  // not cleared
  s.upsertReport({ mac: B, kind: "wand", g: [] });
  s.endScan();
  assert.deepEqual(s.counts(), { heard: 1, total: 3 });
  assert.deepEqual(s.rows.map((r) => r.heard), [false, true, false]);
});
t("rescan after a run clears statuses", () => {
  const s = new DistributeState();
  s.upsertReport({ mac: A, kind: "wand", g: [] });
  s.startDistribute();
  s.applyProgress({ mac: A, ok: false, why: "timeout", done: 1, total: 1 });
  s.finish({ done: 1 });
  s.startScan();
  assert.deepEqual([s.rows[0].status, s.rows[0].why], ["", null]);
});
t("trimmed reports: missing role, r, sh, co, nk read as unset", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", role: "splat_host", g: [], cls: H, nk: "BLUE1", sh: "STAR",
    co: "BLUE", r: "tag", v: "0.2.0" });
  s.upsertReport({ mac: A, kind: "wand", battery: 50, g: [["tag", "o"]], cls: H, v: "0.2.0" });
  const r = s.rows[0];
  assert.deepEqual([r.role, r.nk, r.sh, r.co, r.r], [null, null, null, null, null]);
  assert.equal(displayName(r), "W-DD0001");
  assert.equal(s.group(r), "mine");                                // cls, v, g still used
  assert.equal(s.outdated(r), false);
  s.upsertReport({ mac: B, kind: "wand", g: [], v: "0.2.0" });      // new row, no role at all
  assert.equal(s.rows[1].role, null);
});
t("fleet.set: nickname cleaned; applySet updates or clears", () => {
  assert.equal(cleanNick(" blue-1! "), "BLUE1");
  assert.equal(cleanNick("abcdefghij"), "ABCDEFGH");
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H, nk: "OLD", co: "RED" });
  s.applySet(A.toLowerCase(), { nk: "NEW", co: "" });
  assert.deepEqual([s.rows[0].nk, s.rows[0].co], ["NEW", null]);
});
t("fleet.start: selected Mine rows holding the game (or just sent it)", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [["tag", "o"]], cls: H });
  s.upsertReport({ mac: B, kind: "wand", g: [["tag", "o"]] });           // not assigned
  s.upsertReport({ mac: C, kind: "wand", g: [], cls: H });               // lacks it
  assert.deepEqual(s.startMacs("tag"), [A]);
  s.startDistribute();
  s.applyProgress({ mac: C, ok: true, done: 1, total: 3 });
  assert.deepEqual(s.startMacs("tag"), [A, C]);
  s.toggle(A, false);                                                    // running: locked
  assert.deepEqual(s.startMacs("tag"), [A, C]);
});
t("fleet.start: leaves out a row whose send failed in this run", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [["tag", "o"]], cls: H });  // holds an old copy
  s.upsertReport({ mac: C, kind: "wand", g: [], cls: H });
  s.startDistribute();
  s.applyProgress({ mac: A, ok: false, why: "timeout", done: 1, total: 2 });
  s.applyProgress({ mac: C, ok: true, done: 2, total: 2 });
  assert.deepEqual(s.startMacs("tag"), [C]);
});
t("fleet.stop: selected Mine rows only", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "wand", g: [], cls: H });
  s.upsertReport({ mac: B, kind: "wand", g: [] });                       // not assigned
  s.upsertReport({ mac: C, kind: "splat_companion", g: [["tag", "o"]], cls: H });
  assert.deepEqual(s.stopMacs(), [A, C]);
  s.toggle(A, false);
  assert.deepEqual(s.stopMacs(), [C]);
});
t("a device type this app does not know is listed, named Unknown device and never ticked by itself", () => {
  const s = new DistributeState(null, H);
  s.upsertReport({ mac: A, kind: "splat_bar", g: [], cls: H });
  s.upsertReport({ mac: B, kind: "constructor", g: [], cls: H });
  s.upsertReport({ mac: C, cls: H });
  assert.deepEqual(s.selectedMacs(), []);
  assert.deepEqual(s.rows.map((r) => kindName(r.kind)), Array(3).fill("Unknown device"));
});
t("companionCode: last 3 bytes >> 2 as 3 base-8 digits, a repeat steps on (same as the companion)", () => {
  assert.deepEqual(companionCode("00:00:00:00:00:00"), ["RED", "YELLOW", "RED"]);
  assert.deepEqual(companionCode("00:00:00:00:01:00"), ["RED", "YELLOW", "GREEN"]);
  assert.deepEqual(companionCode("00:00:00:FF:FF:FF"), ["PINK", "RED", "PINK"]);
  assert.deepEqual(companionCode("AA:BB:CC:3A:0E:29"), ["GREEN", "YELLOW", "WHITE"]);
  assert.deepEqual(companionCode("aa:bb:cc:55:66:77"), ["PURPLE", "CYAN", "WHITE"]);
  assert.deepEqual(companionCode("B4:3A:45:80:C0:20"), ["RED", "YELLOW", "RED"]);
});

// Known issue 2026-12-02: a controller on a card screen answers not_serving.
// Requirements: card.exit once, scan once more; anything else is not retried.
async function at(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message}`); }
}
const NS = () => new Error("not_serving: radio is off: the Box is reading or writing a card");
function fakeSend(replies) {
  const sent = [];
  const fn = async (cmd) => {
    sent.push(cmd.cmd);
    const r = replies.shift();
    if (r instanceof Error) throw r;
    return r;
  };
  return { sent, fn };
}
await at("scan ok first time: no card.exit", async () => {
  const d = fakeSend([{ type: "ok" }]);
  await scanLeavingCardScreen(d.fn);
  assert.deepEqual(d.sent, ["fleet.scan"]);
});
await at("not_serving: card.exit once, scan retried once, succeeds", async () => {
  const d = fakeSend([NS(), { type: "ok", cmd: "card.exit" }, { type: "ok" }]);
  await scanLeavingCardScreen(d.fn);
  assert.deepEqual(d.sent, ["fleet.scan", "card.exit", "fleet.scan"]);
});
await at("still not_serving after retry: rejects not_serving (no loop)", async () => {
  const d = fakeSend([NS(), { type: "ok" }, NS()]);
  await assert.rejects(scanLeavingCardScreen(d.fn), (e) => isNotServing(e));
  assert.deepEqual(d.sent, ["fleet.scan", "card.exit", "fleet.scan"]);
});
await at("older firmware rejects card.exit: scan still retried once", async () => {
  const d = fakeSend([NS(), new Error("unknown_cmd: card.exit"), NS()]);
  await assert.rejects(scanLeavingCardScreen(d.fn), (e) => isNotServing(e));
  assert.deepEqual(d.sent, ["fleet.scan", "card.exit", "fleet.scan"]);
});
await at("other errors: no card.exit, no retry", async () => {
  const d = fakeSend([new Error("timed out waiting for reply to fleet.scan (id 3)")]);
  await assert.rejects(scanLeavingCardScreen(d.fn), /timed out/);
  assert.deepEqual(d.sent, ["fleet.scan"]);
});
const flasher = await import("../../../../Live_Page/Flasher/js/devices.js");
t("Flasher picks come from Flasher's own lists", () => {
  const wand = flasherPicks("wand", flasher);
  assert.ok(flasher.VERSIONS.some((v) => v.label === wand.version.label && v.ref === wand.version.ref));
  assert.equal(wand.device.id, "wand3");
  assert.equal(wand.device.chip, "XIAO ESP32-C6");
  assert.equal(flasherPicks("icon_display", flasher).device.label, "Icon Display");
  assert.equal(flasherPicks("splat_companion", flasher).device.label, "Splat Companion");
});
t("Flasher picks: null when the lists or the device are not known", () => {
  for (const args of [["wand", null], [null, flasher], ["new_thing", flasher],
    ["wand", { ...flasher, VERSIONS: flasher.VERSIONS.filter((v) => !v.label.startsWith("Bag3")) }]]) {
    assert.equal(flasherPicks(...args), null);
  }
});
t("card-screen message tells the teacher what to do", () => {
  assert.equal(CARD_SCREEN_TEXT, "The teacher hub is on a card screen — press back on it.");
});

t("close() with the link down hides the overlay and doesn't throw", () => {
  const mk = () => ({ classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, before() {}, append() {}, prepend() {}, setAttribute() {}, querySelector: () => null });
  const els = {};
  globalThis.document ??= { getElementById: (id) => (els[id] ??= mk()), createElement: mk, addEventListener() {} };
  const hidden = [];
  const app = { link: { state: "idle" },
    device: { sendCmd() { throw new Error("not connected — call connect() first"); } } };
  const o = new DistributeOverlay({ app, showOverlay() {}, hideOverlay: (id) => hidden.push(id), toast() {} });
  o.state.running = true;
  o.close();
  assert.deepEqual(hidden, ["distribute-overlay"]);
});

if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
