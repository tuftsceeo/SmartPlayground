// Renders each slide of index.html to slide-NN.png (Playwright, no network).
// Run: node render.js   (from this folder)
const { chromium } = require("playwright");
const path = require("path");
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const errors = [];
  page.on("pageerror", e => errors.push(String(e)));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto("file://" + path.join(__dirname, "index.html") + "?still");
  const n = await page.evaluate(() => document.querySelectorAll(".slide").length);
  for (let i = 0; i < n; i++) {
    await page.evaluate(k => { location.hash = "#" + k; }, i + 1);
    await page.evaluate(k => dispatchEvent(new KeyboardEvent("keydown", { key: "Home" })), 0);
    for (let j = 0; j < i; j++) await page.keyboard.press("ArrowRight");
    await page.waitForTimeout(400);
    const f = `ws-${String(i + 1).padStart(2, "0")}.png`;
    await page.screenshot({ path: path.join(__dirname, f) });
    console.log("wrote", f);
  }
  console.log(errors.length ? "ERRORS:\n" + errors.join("\n") : "no page errors");
  await browser.close();
})();
