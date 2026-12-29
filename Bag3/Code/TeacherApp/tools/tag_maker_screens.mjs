/**
 * tag_maker_screens.mjs — the "Make tags" walkthrough (js/tagMaker.js) in
 * headless Chromium with a fake controller: pick a game, tick tags, step
 * through written / failed to the closing page, and tags.cancel on Done and on the close X.
 * Also checks the controller menu tiles are in index.html. No hardware.
 *
 * From TeacherApp/:  node tools/tag_maker_screens.mjs [--screenshot DIR]
 * (Playwright and Chromium preinstalled; set NODE_PATH=$(npm root -g) if needed.)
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
const ROOT = resolve(HERE, "..");
const shotArg = process.argv.indexOf("--screenshot");
const SHOT_DIR = shotArg >= 0 ? process.argv[shotArg + 1] : null;

const index = await readFile(resolve(ROOT, "index.html"), "utf8");
const cut = (from, to) => {
  const a = index.indexOf(from), b = index.indexOf(to, a);
  assert.ok(a > 0 && b > a, `${from} found in index.html`);
  return index.slice(a, b);
};
const menu = cut('<div id="controller-menu-overlay"', "<!-- Make tags walkthrough");
const overlay = cut('<div id="tagmaker-overlay"', "<!-- My Box overlay -->");

const HARNESS = `<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="css/app.css"></head><body class="ui-simple">
${menu}${overlay}
<script type="module">
import { TagMakerOverlay } from "./js/tagMaker.js";
import { iconSvg } from "./js/icons.js";
for (const el of document.querySelectorAll("[data-icon]")) {
  el.innerHTML = iconSvg(el.dataset.icon, { size: Number(el.dataset.iconSize) || 15 });
}
const handlers = {};
const device = {
  sent: [], mode: "write",
  on(type, fn) { (handlers[type] ||= new Set()).add(fn); return () => handlers[type].delete(fn); },
  emit(obj) { for (const fn of handlers[obj.type] || []) fn(obj); },
  async sendCmd(cmd) {
    this.sent.push(cmd);
    if (cmd.cmd === "tags.games") return { type: "ok", cmd: cmd.cmd, mode: this.mode, games: [
      { slug: "freeze", name: "Freeze", tags: [{ label: "Pickup", text: "getcode:freeze" },
        { label: "Play", text: "freeze" }, { label: "Red", text: "red" }] },
      { slug: "utilities", name: "Utilities", tags: [{ label: "Claim", text: "claim" }] }] };
    return { type: "ok", cmd: cmd.cmd };
  },
};
window.device = device;
window.tmo = new TagMakerOverlay({
  app: { device },
  showOverlay: (id) => document.getElementById(id).classList.remove("hidden"),
  hideOverlay: (id) => document.getElementById(id).classList.add("hidden"),
  toast: () => {},
});
window.ready = true;
</script></body></html>`;

const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
               ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2" };
const server = createServer(async (req, res) => {
  const url = decodeURIComponent(req.url.split("?")[0]);
  if (url === "/harness.html") { res.writeHead(200, { "Content-Type": "text/html" }); res.end(HARNESS); return; }
  const path = resolve(ROOT, "." + url);
  if (!path.startsWith(ROOT)) { res.writeHead(403); res.end(); return; }
  try {
    const body = await readFile(path);
    res.writeHead(200, { "Content-Type": MIME[extname(path)] || "application/octet-stream" });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, r));
const ORIGIN = `http://localhost:${server.address().port}`;

let failed = 0;
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 760, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(`${ORIGIN}/harness.html`);
  await page.waitForFunction(() => window.ready);
  if (SHOT_DIR) await mkdir(SHOT_DIR, { recursive: true });
  const shot = async (name, sel = ".overlay-card-tagmaker") => {
    if (!SHOT_DIR) return;
    await page.locator(sel).screenshot({ path: resolve(SHOT_DIR, `${name}.png`) });
    console.log(`     shot ${name}.png`);
  };
  const step = async (name, fn) => {
    try { await fn(); console.log(`ok   ${name}`); }
    catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
  };
  const sent = () => page.evaluate(() => window.device.sent.map((c) => c.cmd));
  const foot = () => page.locator("#tm-foot button").allInnerTexts();

  await step("controller menu: Play, Games, Devices, Make tags", async () => {
    await page.evaluate(() => document.getElementById("controller-menu-overlay").classList.remove("hidden"));
    const tiles = await page.locator("#controller-menu-overlay .hub-tile").allInnerTexts();
    assert.deepEqual(tiles.map((s) => s.trim()), ["Play", "Games", "Devices", "Make tags"]);
    await shot("0-controller-menu", "#controller-menu-overlay .overlay-card");
    await page.evaluate(() => document.getElementById("controller-menu-overlay").classList.add("hidden"));
  });
  await step("open: tags.games, then the game list", async () => {
    await page.evaluate(() => window.tmo.open());
    await page.waitForSelector(".tm-game");
    assert.equal(await page.locator("#tm-title").innerText(), "Pick a game");
    assert.deepEqual(await page.locator(".tm-game b").allInnerTexts(), ["Freeze", "Utilities"]);
    assert.deepEqual(await sent(), ["tags.games"]);
  });
  await shot("1-pick-game");
  await step("pick Freeze: all tags ticked; untick Red", async () => {
    await page.locator('.tm-game[data-game="freeze"]').click();
    assert.equal(await page.locator(".tm-check:checked").count(), 3);
    await page.locator('.tm-check[data-label="Red"]').uncheck();
    assert.equal(await page.locator(".tm-check:checked").count(), 2);
    assert.deepEqual(await foot(), ["Back", "Start"]);
  });
  await shot("2-which-tags");
  await step("Start: Tap a tag: Pickup, then written ✓ with Next / Again / Done", async () => {
    await page.locator('#tm-foot [data-act="start"]').click();
    assert.equal(await page.locator("#tm-title").innerText(), "Tag 1 of 2");
    assert.equal(await page.locator(".tm-line").innerText(), "Tap a tag: Pickup");
    await page.evaluate(() => window.device.emit({ type: "tag_write", label: "Pickup", state: "written" }));
    assert.equal(await page.locator(".tm-line").innerText(), "Written ✓");
    assert.deepEqual(await foot(), ["Next", "Again", "Done"]);
  });
  await shot("3-written");
  await step("Next: Play; failed shows Try again and Next", async () => {
    await page.locator('#tm-foot [data-act="next"]').click();
    assert.equal(await page.locator(".tm-label").innerText(), "Play");
    await page.evaluate(() => window.device.emit({ type: "tag_write", label: "Play", state: "failed", why: "verify" }));
    assert.equal(await page.locator(".tm-line").innerText(), "Didn't work.");
    assert.deepEqual(await foot(), ["Try again", "Next", "Done"]);
  });
  await shot("4-failed");
  await step("Done sends tags.cancel and closes", async () => {
    await page.locator('#tm-foot [data-act="done"]').click();
    assert.deepEqual(await sent(), ["tags.games", "tags.write", "tags.write", "tags.cancel"]);
    assert.equal(await page.locator("#tagmaker-overlay").isHidden(), true);
  });
  await step("emulate mode: Tap wand on teacher hub with Next; close X sends tags.cancel", async () => {
    await page.evaluate(() => { window.device.sent = []; window.device.mode = "emulate"; return window.tmo.open(); });
    await page.locator('.tm-game[data-game="utilities"]').click();
    await page.locator('#tm-foot [data-act="start"]').click();
    await page.evaluate(() => window.device.emit({ type: "tag_write", label: "Claim", state: "showing" }));
    assert.equal(await page.locator(".tm-line").innerText(), "Tap wand on teacher hub");
    assert.deepEqual(await foot(), ["Next", "Done"]);
    await shot("5-emulate");
    await page.locator('#tm-foot [data-act="next"]').click();
    assert.equal(await page.locator("#tm-title").innerText(), "All tags done");
    assert.deepEqual(await foot(), ["Show more", "Done"]);
    await shot("6-all-done");
    await page.locator("#btn-tm-close-x").click();
    assert.deepEqual(await sent(), ["tags.games", "tags.write", "tags.cancel"]);
  });
  await step("no page errors", async () => { assert.deepEqual(errors, []); });
} finally {
  await browser.close();
  server.close();
}
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
