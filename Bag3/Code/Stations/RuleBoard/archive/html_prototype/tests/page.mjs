// Uses rule-board.html the way a person would, from file:// with the network off.
//   node tests/page.mjs [folder for screenshots]
import assert from "node:assert";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const shots = process.argv[2];
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1360, height: 980 }, deviceScaleFactor: shots ? 2 : 1, offline: true });
const page = await ctx.newPage();
// A failed step must not leave the browser holding this process open.
process.on("uncaughtException", async e => { console.error(e.message); await browser.close(); process.exit(1); });
const errors = [], asked = [];
page.on("pageerror", e => errors.push(e.message));
page.on("console", m => m.type() === "error" && errors.push(m.text()));
page.on("request", r => /^https?:/.test(r.url()) && asked.push(r.url()));
// Keeps the page's sound where the test can read it, and the longest stall.
await page.addInitScript(() => {
  const A = window.AudioContext;
  window.AudioContext = class extends A {
    createGain() { return window.testGain = super.createGain(); }
    createOscillator() { return window.testOsc = super.createOscillator(); } };
  let last = performance.now(); window.longest = 0;
  setInterval(() => { const n = performance.now(); window.longest = Math.max(window.longest, n - last); last = n; }, 20);
});
await page.goto("file://" + path.join(ROOT, "rule-board.html"));
await page.waitForSelector("main:not([hidden])");
const wait = ms => page.waitForTimeout(ms);
const says = t => page.waitForFunction(x => document.getElementById("says").textContent.includes(x), t, { timeout: 8000 });
const slide = (id, v) => page.locator("#" + id).fill(String(v));
const held = () => page.locator("#held li").allTextContents();
const shot = n => shots && page.screenshot({ path: path.join(shots, n + ".png"), fullPage: true });
const t0 = Date.now(), mark = n => process.env.TIMES && console.log(n, Date.now() - t0);
const led = i => page.evaluate(k => document.getElementById("face").children[k].style.background, i);

await wait(shots ? 7500 : 1500);
await shot("1-start");
await page.click("#spot");
await says("first end"); mark("pulled");
await page.click("#flat"); await wait(700);
await shot("2-show-first-end");
await page.click("#press");
await says("other end");
await page.click("#up"); await wait(700);
await page.click("#press");
await says("running"); await wait(900);
assert.deepEqual(await held(), ["tilt → color"]);
assert.match(await led(12), /rgb\(2\d\d, 0, 0\)/);
await page.click("#flat"); await wait(900);
await page.waitForFunction(() => /rgb\(0, \d+, 2\d\d\)/.test(document.getElementById("face").children[12].style.background), null, { timeout: 5000 });
assert.match(await led(12), /rgb\(0, \d+, 2\d\d\)/);

mark("shown"); await page.check("#e-knob");
await slide("s-in", 5); await slide("s-out", 0); await wait(1500);
await page.click("#knob"); await page.click("#k-l"); await wait(600);
await page.click("#spot"); await wait(1500);
assert.deepEqual((await held()).sort(), ["shaking → how many lights", "tilt → color"]);
await slide("shake", 80); await slide("pitch", 50); await wait(1500);
// The knob took the shaken end from 25 lights down one step, to 20.
const lit = await page.evaluate(() => [...document.getElementById("face").children].filter(d => d.style.background.startsWith("rgb(") && d.dataset.look !== "#2a2b28").length);
assert.ok(lit >= 16 && lit <= 20, "knob: " + lit + " lights");
await shot("3-two-rules-and-knob");
await slide("shake", 0);

await slide("s-in", 4); await slide("s-out", 4); await wait(1500);
await page.check("#t-lose");
await page.click("#spot"); await wait(1800);
assert.equal((await held()).length, 3);
const b = await page.locator("#press").boundingBox();
await page.click("#sound");
const loud = () => page.evaluate(() => testGain.gain.value);
await wait(300); assert.ok(await loud() < 0.001, "sound with the button up");
await page.mouse.move(b.x + 40, b.y + 20); await page.mouse.down(); await wait(500);
await says("Playing");
assert.ok(await loud() > 0.001, "no sound with the button down");
assert.ok(await page.evaluate(() => testOsc.frequency.value) > 200);
await page.mouse.up(); await wait(500);
assert.ok(await loud() < 0.001, "sound stays on");

mark("three rules"); await page.click("#stop"); await says("no rules yet");
await page.setViewportSize({ width: 390, height: 844 }); await wait(500);
assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "sideways scroll on a phone");
await shot("4-phone");
const stall = await page.evaluate(() => longest);
assert.ok(stall < 1000, "page froze for " + Math.round(stall) + " ms");
assert.deepEqual(errors, []); assert.deepEqual(asked, []);
console.log("page: all steps work, no downloads, no errors");
await browser.close();
