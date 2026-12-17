/**
 * distribute_screens.mjs — the device list (js/distribute.js) in headless
 * Chromium with a fake controller: Mine / Not assigned / Other controller
 * headings, row details, "Needs update", the edit pop-up and its fleet.set,
 * Start (fleet.start), the warning before picking another controller's
 * device and its fleet.distribute `unlabelled`, and a partial rescan. No hardware.
 *
 * The page is the real css/app.css plus the overlay markup cut from
 * index.html; the fake device answers sendCmd and the test pushes
 * status_report / status_done events into it.
 *
 * From ChatBroadcast/:  node tools/distribute_screens.mjs [--screenshot DIR]
 * (Playwright and Chromium preinstalled; set NODE_PATH=$(npm root -g) if needed.)
 * Exits non-zero on the first failure.
 */
import { createServer } from "node:http";
import { readFile, mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve, extname } from "node:path";
import { createRequire } from "node:module";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");                     // ChatBroadcast
const shotArg = process.argv.indexOf("--screenshot");
const SHOT_DIR = shotArg >= 0 ? process.argv[shotArg + 1] : null;

const index = await readFile(resolve(ROOT, "index.html"), "utf8");
const start = index.indexOf('<div id="distribute-overlay"');
const end = index.indexOf("<!-- My Box overlay -->");
assert.ok(start > 0 && end > start, "overlay markup found in index.html");
const overlay = index.slice(start, end);

const HARNESS = `<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="css/app.css"></head><body class="ui-simple">
<div id="toast-log" hidden></div>${overlay}
<script type="module">
import { DistributeOverlay } from "./js/distribute.js";
import { iconSvg } from "./js/icons.js";
for (const el of document.querySelectorAll("[data-icon]")) {
  el.innerHTML = iconSvg(el.dataset.icon, { size: Number(el.dataset.iconSize) || 15 });
}
const handlers = {};
const device = {
  deviceInfo: { device: "broadcast_dial", host_id: "7a3f" },
  sent: [],
  isRunning: () => true,
  on(type, fn) { (handlers[type] ||= []).push(fn); return () => {}; },
  emit(type, obj) { for (const fn of handlers[type] || []) fn({ type, ...obj }); },
  async sendCmd(cmd) {
    this.sent.push(cmd);
    if (cmd.cmd === "fleet.start") return { type: "ok", cmd: cmd.cmd, acked: cmd.macs };
    if (cmd.cmd === "games.list") return { type: "ok", cmd: cmd.cmd, list: [] };
    if (cmd.cmd === "fleet.set") return { type: "ok", cmd: cmd.cmd, mac: cmd.mac, acked: true };
    return { type: "ok", cmd: cmd.cmd };
  },
};
const toasts = [];
window.confirms = [];          // confirmDialog calls; answered with window.confirmAnswer
window.confirmAnswer = false;
window.device = device;
window.toasts = toasts;
window.dist = new DistributeOverlay({
  app: { device, link: { state: "live", deviceInfo: device.deviceInfo }, _boxGames: [],
         confirmDialog: async (o) => { window.confirms.push(o); return window.confirmAnswer; } },
  showOverlay: (id) => document.getElementById(id).classList.remove("hidden"),
  hideOverlay: (id) => document.getElementById(id).classList.add("hidden"),
  toast: (m, bad) => toasts.push([m, bad]),
});
window.ready = true;
</script></body></html>`;

const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
               ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2" };
const server = createServer(async (req, res) => {
  const url = decodeURIComponent(req.url.split("?")[0]);
  if (url === "/harness.html") {
    res.writeHead(200, { "Content-Type": "text/html" });
    res.end(HARNESS);
    return;
  }
  const path = resolve(ROOT, "." + url);
  if (!path.startsWith(ROOT)) { res.writeHead(403); res.end(); return; }
  try {
    const body = await readFile(path);
    res.writeHead(200, { "Content-Type": MIME[extname(path)] || "application/octet-stream" });
    res.end(body);
  } catch {
    res.writeHead(404); res.end();
  }
});
await new Promise((r) => server.listen(0, r));
const ORIGIN = `http://localhost:${server.address().port}`;

// Fake status data: two of ours (one named, one playing), an unassigned
// new-firmware wand, an old wand (no v, no g), a Splat companion, and two
// devices claimed by another controller.
const REPORTS = [
  { mac: "AA:BB:CC:85:F0:6C", kind: "wand", battery: 82, rssi: -52, g: [["freeze", "o"], ["tag", "o"]],
    cls: "7a3f", nk: "BLUE1", sh: "STAR", co: "BLUE", r: "freeze", v: "0.2.1" },
  { mac: "AA:BB:CC:12:34:56", kind: "icon_display", battery: 64, rssi: -61, g: [["tag", "o"]], cls: "7a3f", v: "0.2.1" },
  { mac: "AA:BB:CC:9A:BC:DE", kind: "wand", battery: 40, rssi: -74, g: [], v: "0.2.1" },
  { mac: "AA:BB:CC:00:11:22", kind: "wand", battery: 91, rssi: -58 },
  { mac: "AA:BB:CC:55:66:77", kind: "splat_companion", battery: 77, rssi: -66, g: [], v: "0.1" },
  { mac: "AA:BB:CC:AB:CD:EF", kind: "wand", battery: 55, rssi: -70, g: [], cls: "beef", nk: "RED7", v: "0.2.1" },
  { mac: "AA:BB:CC:FE:DC:BA", kind: "icon_display", battery: 23, rssi: -80, g: [], cls: "beef", v: "0.2.1" },
];

let failed = 0;
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 760, height: 1900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(`${ORIGIN}/harness.html`);
  await page.waitForFunction(() => window.ready);
  if (SHOT_DIR) await mkdir(SHOT_DIR, { recursive: true });
  const shot = async (name) => {
    if (!SHOT_DIR) return;
    await page.locator(".overlay-card-distribute").screenshot({ path: resolve(SHOT_DIR, `${name}.png`) });
    console.log(`     shot ${name}.png`);
  };
  const step = async (name, fn) => {
    try { await fn(); console.log(`ok   ${name}`); }
    catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
  };

  await page.evaluate((reports) => {
    window.dist.open("tag", "Tag", ["wand", "icon_display"]);
  }, REPORTS);
  await page.waitForFunction(() => window.device.sent.some((c) => c.cmd === "fleet.scan"));
  await page.evaluate((reports) => {
    for (const r of reports) window.device.emit("status_report", r);
    window.device.emit("status_done", { n: reports.length });
  }, REPORTS);

  await step("three headings with counts and the claim note", async () => {
    const heads = await page.locator(".dist-group").allTextContents();
    assert.deepEqual(heads.map((h) => h.replace(/Tap.*/, "")),
      ["Mine (2)", "Not assigned (3)", "Other controller (2)"]);
    assert.match(heads[2], /Tap tag to claim/);
  });
  await step("labels: nickname or kind letter + 6 digits (S and X kinds)", async () => {
    const names = await page.locator(".dcard .dname-row b").allInnerTexts();
    assert.deepEqual(names, ["BLUE1", "D-123456", "W-9ABCDE", "W-001122", "S-556677", "RED7", "D-FEDCBA"]);
  });
  await step("Find for Mine and Not assigned only; Edit for Mine only", async () => {
    assert.equal(await page.locator(".dcard .dist-find").count(), 5);
    assert.equal(await page.locator(".dcard .dist-edit").count(), 2);
    assert.equal(await page.locator(".dcard.dist-other .dist-find").count(), 0);
    assert.equal(await page.locator(".dcard.dist-other input.dist-check:disabled").count(), 0);
  });
  await step("Needs update on the devices with no v or v below 0.2.0", async () => {
    const card = page.locator('.dcard[data-mac="AA:BB:CC:00:11:22"]');
    assert.equal(await card.locator(".dist-badge", { hasText: "Needs update" }).count(), 1);
    const old = page.locator(".dcard", { has: page.locator(".dist-badge", { hasText: "Needs update" }) });
    assert.deepEqual(await old.evaluateAll((els) => els.map((e) => e.dataset.mac)),
      ["AA:BB:CC:00:11:22", "AA:BB:CC:55:66:77"]);
  });
  await step("Other controller row: picking asks first; Cancel leaves it unpicked", async () => {
    await page.locator('.dcard[data-mac="AA:BB:CC:AB:CD:EF"] .dname').click();
    await page.waitForFunction(() => window.confirms.length === 1);
    assert.match(await page.evaluate(() => window.confirms[0].message), /another classroom/);
    const sel = await page.evaluate(() => window.dist.state.selectedMacs());
    assert.ok(!sel.includes("AA:BB:CC:AB:CD:EF"));
    assert.equal(await page.locator('.dcard[data-mac="AA:BB:CC:AB:CD:EF"] input.dist-check').isChecked(), false);
  });
  await step("details expand: games, playing, version, controller", async () => {
    await page.locator('.dcard[data-mac="AA:BB:CC:85:F0:6C"] .dist-more').click();
    const text = await page.locator(".dist-details").innerText();
    for (const want of ["freeze", "tag ✓", "Playing", "0.2.1", "This one"]) assert.match(text, new RegExp(want));
    await page.locator('.dcard[data-mac="AA:BB:CC:AB:CD:EF"] .dist-more').click();
    const other = await page.locator(".dist-details").nth(1).innerText();
    assert.match(other, /beef/);
    assert.doesNotMatch(other, /Playing/);                         // no r: line left out
  });
  await step("Start on the Mine devices that hold the game", async () => {
    const btn = page.locator("#btn-dist-start");
    assert.equal(await btn.innerText(), "Start on 2");
  });
  await shot("1-headings-details");
  await step("A Splat companion row shows its ID code as 3 dots", async () => {
    const card = page.locator('.dcard[data-mac="AA:BB:CC:55:66:77"]');
    const bg = await card.locator(".dist-code i").evaluateAll((els) => els.map((e) => e.style.background));
    assert.equal(bg.length, 3);
    assert.ok(bg[0] !== bg[1] && bg[1] !== bg[2]);                                         // no colour twice in a row
    const title = await card.locator(".dist-code").getAttribute("title");
    const { companionCode } = await import("../js/distribute.js");
    assert.equal(title, `ID code: ${companionCode("AA:BB:CC:55:66:77").join(", ").toLowerCase()}`);   // its own code
    assert.equal(await page.locator(".dist-code").count(), 1);                              // companions only
    if (SHOT_DIR) await card.screenshot({ path: resolve(SHOT_DIR, "1b-companion-row.png") });
  });

  await step("Start sends fleet.start to those devices", async () => {
    await page.locator("#btn-dist-start").click();
    const cmd = await page.evaluate(() => window.device.sent.find((c) => c.cmd === "fleet.start"));
    assert.deepEqual(cmd, { cmd: "fleet.start", slug: "tag", macs: ["AA:BB:CC:85:F0:6C", "AA:BB:CC:12:34:56"] });
    assert.equal(await page.locator("#dist-status").innerText(), "Started on 2 of 2.");
  });

  await step("edit pop-up: name, shape, colour → fleet.set with changed fields", async () => {
    await page.locator('.dcard[data-mac="AA:BB:CC:12:34:56"] .dist-edit').click();
    assert.equal(await page.locator("#dist-replace h3").innerText(), "Edit D-123456");
    await page.locator("#dist-replace input").fill("frog-2!");
    assert.equal(await page.locator("#dist-replace input").inputValue(), "FROG2");
    await page.locator('#dist-replace [data-shape="HEART"]').click();
    await page.locator('#dist-replace [data-color="GREEN"]').click();
    assert.equal(await page.locator("#btn-dist-send").isHidden(), true);
  });
  await shot("2-edit-popup");
  await step("Save sends fleet.set and the row shows the new name", async () => {
    await page.locator('#dist-replace [data-act="save"]').click();
    const cmd = await page.evaluate(() => window.device.sent.find((c) => c.cmd === "fleet.set"));
    assert.deepEqual(cmd, { cmd: "fleet.set", mac: "AA:BB:CC:12:34:56", nk: "FROG2", sh: "HEART", co: "GREEN" });
    await page.waitForFunction(() => document.querySelector('.dcard[data-mac="AA:BB:CC:12:34:56"] b')?.textContent === "FROG2");
    assert.equal(await page.locator('.dcard[data-mac="AA:BB:CC:12:34:56"] .thumb5').count(), 1);
  });

  await step("rescan merges: list kept, partial count, unheard marked", async () => {
    await page.locator("#btn-dist-rescan").click();
    assert.equal(await page.locator(".dcard").count(), 7);
    await page.evaluate((reports) => {
      for (const r of reports.slice(0, 4)) window.device.emit("status_report", r);
      window.device.emit("status_done", { n: 4 });
    }, REPORTS);
    assert.match(await page.locator("#dist-status").innerText(), /^Heard 4 of 7\./);
    assert.equal(await page.locator(".dist-badge.quiet", { hasText: "Not heard" }).count(), 3);
  });
  await shot("3-partial-rescan");

  await step("Other controller row: confirmed once, then sent unlabelled", async () => {
    await page.evaluate(() => {
      window.dist.edit = null; window.dist.push = null; window.dist.picking = false;
      window.dist.render();
      window.confirmAnswer = true;
    });
    await page.locator('.dcard[data-mac="AA:BB:CC:AB:CD:EF"] input.dist-check').click();
    await page.waitForFunction(() => window.dist.state.selectedMacs().includes("AA:BB:CC:AB:CD:EF"));
    await page.locator('.dcard[data-mac="AA:BB:CC:FE:DC:BA"] .dname').click();      // no second warning
    assert.equal(await page.evaluate(() => window.confirms.length), 2);
    assert.equal(await page.locator('.dcard[data-mac="AA:BB:CC:FE:DC:BA"] .dist-find').count(), 0);
    await shot("5-other-picked");
    await page.locator("#btn-dist-send").click();
    const cmd = await page.evaluate(() => window.device.sent.find((c) => c.cmd === "fleet.distribute"));
    assert.deepEqual(cmd.unlabelled, ["AA:BB:CC:AB:CD:EF", "AA:BB:CC:FE:DC:BA"]);
    for (const m of cmd.unlabelled) assert.ok(cmd.macs.includes(m));
  });

  await step("Devices page (no game): same rows, Find Me/Edit, no checkboxes or Send", async () => {
    await page.evaluate(() => window.dist.open(null, ""));
    await page.evaluate((reports) => {
      for (const r of reports) window.device.emit("status_report", r);
      window.device.emit("status_done", { n: reports.length });
    }, REPORTS);
    assert.equal(await page.locator("#dist-title").innerText(), "Devices");
    assert.equal(await page.locator(".dcard").count(), 7);
    assert.equal(await page.locator(".dcard input.dist-check:visible").count(), 0);
    assert.equal(await page.locator("#btn-dist-send").isHidden(), true);
    assert.equal(await page.locator("#btn-dist-start").isHidden(), true);
    assert.equal(await page.locator(".dcard .dist-find").count(), 5);
    assert.equal(await page.locator(".dcard .dist-edit").count(), 2);
    assert.equal(await page.locator("#dist-status").innerText(), "7 found.");
    const n = await page.evaluate(() => window.device.sent.length);
    await page.locator('.dcard[data-mac="AA:BB:CC:9A:BC:DE"] .dname').click();   // no toggle, no send
    assert.equal(await page.locator(".dcard.sel").count(), 0);
    await page.locator('.dcard[data-mac="AA:BB:CC:9A:BC:DE"] .dist-find').click();
    const sent = await page.evaluate((n) => window.device.sent.slice(n).map((c) => c.cmd), n);
    assert.deepEqual(sent, ["fleet.find"]);
  });
  await shot("4-devices-page");

  await step("paper remote row: R label, tablet icon, Push games → fleet.set gm (max 8, 16 letters)", async () => {
    await page.evaluate(() => {
      const long = "a_very_long_game_name";                            // 21 letters: can't go
      window.dist.app._boxGames = [long, "freeze", "tag", "g3", "g4", "g5", "g6", "g7", "g8", "g9"]
        .map((slug) => ({ slug, name: slug }));
      window.device.emit("status_report", { mac: "AA:BB:CC:70:70:70", kind: "paper_remote", v: "0.1.0", battery: 70, rssi: -60, gm: ["freeze"] });
    });
    const card = page.locator('.dcard[data-mac="AA:BB:CC:70:70:70"]');
    assert.equal(await card.locator(".dname-row b").innerText(), "R-707070");
    assert.equal(await card.locator(".dist-push").count(), 1);
    assert.equal(await card.locator(".dist-badge").count(), 0);                       // no Needs update
    assert.equal(await card.locator(".dist-unfit-note").count(), 0);                  // Devices page: not greyed
    assert.equal(await page.locator(".dcard.dist-other .dist-push").count(), 0);
    await card.locator(".dist-push").click();
    assert.match(await page.locator("#dist-replace h3").innerText(), /Push games to R-707070/);
    assert.equal(await page.locator('.dist-push-opt[data-slug="a_very_long_game_name"]').isDisabled(), true);
    assert.equal(await page.locator(".dist-push-opt.on").count(), 1);                // freeze: already on it
    await page.locator(".dist-push-input").fill("Duck Hunt!");                     // typed: cleaned
    assert.equal(await page.locator(".dist-push-input").inputValue(), "duck_hunt");
    await page.locator(".dist-push-input").press("Enter");
    assert.equal(await page.locator('.dist-push-opt.on[data-slug="duck_hunt"]').count(), 1);
    await page.locator('.dist-push-opt[data-slug="duck_hunt"]').click();             // untick again
    for (const g of ["tag", "g3", "g4", "g5", "g6", "g7", "g8"]) await page.locator(`.dist-push-opt[data-slug="${g}"]`).click();
    assert.equal(await page.locator(".dist-push-opt.on").count(), 8);
    assert.equal(await page.locator('.dist-push-opt[data-slug="g9"]').isDisabled(), true);  // 8 max
    if (SHOT_DIR) await page.locator(".overlay-card-distribute").screenshot({ path: resolve(SHOT_DIR, "5-push-games.png") });
    await page.locator('#dist-replace [data-act="push"]').click();
    const cmd = await page.evaluate(() => window.device.sent.filter((c) => c.cmd === "fleet.set").at(-1));
    assert.deepEqual(cmd, { cmd: "fleet.set", mac: "AA:BB:CC:70:70:70",
      gm: ["freeze", "tag", "g3", "g4", "g5", "g6", "g7", "g8"] });
    assert.equal(await page.locator("#dist-status").innerText(), "Pushed 8 games.");
  });

  await step("no page errors", async () => {
    assert.deepEqual(errors, []);
  });
  await step("old per-browser nicknames removed", async () => {
    assert.equal(await page.evaluate(() => localStorage.getItem("chatbroadcast.deviceNicknames")), null);
  });
} finally {
  await browser.close();
  server.close();
}
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
