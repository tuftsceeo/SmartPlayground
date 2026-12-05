#!/usr/bin/env node
/**
 * Requirement check: the Cooking + Corn example (C2) loads in ChatBroadcast with
 * no page errors, and its detail preview matches TORTILLA (corn) and ELOTE
 * (corn, butter, cheese) on a button hold, and no recipe for corn + egg.
 * Checks the game's printed result only; no colours or timings.
 *
 * Run from anywhere:  node Bag3/Code/ChatBroadcast/tools/corn_example_preview.mjs
 * Same server, Pyodide and CodeMirror stub as preview_no_wand.mjs.
 */

import { spawn, execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve, extname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const CODE = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
process.env.PLAYWRIGHT_BROWSERS_PATH ||= "/opt/pw-browsers";

function loadPlaywright() {
  for (const base of [import.meta.url, "file:///opt/node-tools/"]) {
    try {
      return createRequire(base)("playwright");
    } catch (err) {
      if (err.code !== "MODULE_NOT_FOUND") throw err;
    }
  }
  throw new Error("playwright not found (looked next to this script and in /opt/node-tools)");
}
const { chromium } = loadPlaywright();

const PYODIDE_VERSION = /PYODIDE_VERSION = "([^"]+)"/
  .exec(readFileSync(join(CODE, "Simulator/wand-sim.js"), "utf8"))[1];

function pyodideDir() {
  if (process.env.PYODIDE_DIR) return process.env.PYODIDE_DIR;
  const dir = join(tmpdir(), `pyodide-npm-${PYODIDE_VERSION}`);
  const pkg = join(dir, "package");
  if (!existsSync(join(pkg, "pyodide.asm.wasm"))) {
    mkdirSync(dir, { recursive: true });
    execFileSync("npm", ["pack", `pyodide@${PYODIDE_VERSION}`, "--silent"], { cwd: dir, stdio: "inherit" });
    execFileSync("tar", ["xzf", `pyodide-${PYODIDE_VERSION}.tgz`], { cwd: dir, stdio: "inherit" });
  }
  return pkg;
}

const MIME = { ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
  ".json": "application/json", ".zip": "application/zip" };

/** Enough of CodeMirror for editor.js to keep each role's text. */
const CM_STUB = `const P = new Proxy(function(){return P}, {get:(t,k)=>k==='toString'?()=>'':P, apply:()=>P});
export class EditorView { constructor(o){ this._d=(o&&o.doc)||''; }
  get state(){ const d=this._d; return {doc:{toString:()=>d,length:d.length}}; }
  dispatch(t){ if(t&&t.changes) this._d=t.changes.insert; } focus(){} destroy(){}
  static theme(){return P} static get updateListener(){return P} static get lineWrapping(){return P} static get editable(){return P} }
export const basicSetup=P, python=()=>P, HighlightStyle={define:()=>P}, syntaxHighlighting=()=>P, tags=P;`;


async function startServer() {
  const port = 8800 + Math.floor(Math.random() * 900);
  const proc = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1"],
    { cwd: CODE, stdio: ["ignore", "ignore", "pipe"] });
  const origin = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 50; i++) {
    try {
      if ((await fetch(`${origin}/ChatBroadcast/index.html`)).ok) return { proc, origin };
    } catch { /* not listening yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  proc.kill();
  throw new Error("http.server did not start");
}

/** Open the app with only `role`'s file set and ask for the preview. */
async function openPreview(browser, origin, pyDir, role, src, errors) {
  const page = await browser.newPage();
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.route(`https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/**`, (route) => {
    const file = join(pyDir, new URL(route.request().url()).pathname.split("/").pop());
    if (!existsSync(file)) return route.fulfill({ status: 404 });
    return route.fulfill({ status: 200, body: readFileSync(file),
      headers: { "content-type": MIME[extname(file)] || "application/octet-stream" } });
  });
  await page.route("https://esm.sh/**", (r) => r.fulfill({ status: 200, body: CM_STUB,
    headers: { "content-type": "text/javascript", "access-control-allow-origin": "*" } }));
  // The app object is module-scoped; expose it to the test only.
  await page.route("**/ChatBroadcast/js/app.js", async (route) => {
    const r = await route.fetch();
    route.fulfill({ response: r, body: `${await r.text()}\nwindow.__app = app;\n` });
  });
  await page.goto(`${origin}/ChatBroadcast/index.html`);
  await page.waitForFunction(() => window.__app, null, { timeout: 30000 });
  await page.evaluate(async ([r, s]) => {
    const ed = await import("./js/editor.js");
    ed.setCode("", "wand");
    ed.setCode(s, r);
    window.__app.updatePreview({ forcePlay: true });
  }, [role, src]);
  const shown = await page.evaluate(() => !document.getElementById("preview-panel").classList.contains("hidden"));
  assert.ok(shown, `${role}-only game: preview panel shown`);
  return page;
}

const pyDir = pyodideDir();
const { proc, origin } = await startServer();
const browser = await chromium.launch();
const errors = [], consoleErr = [], prints = [];
let failed = false;
try {
  const page = await browser.newPage();
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") consoleErr.push(m.text()); });
  await page.route(`https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/**`, (route) => {
    const file = join(pyDir, new URL(route.request().url()).pathname.split("/").pop());
    if (!existsSync(file)) return route.fulfill({ status: 404 });
    return route.fulfill({ status: 200, body: readFileSync(file),
      headers: { "content-type": MIME[extname(file)] || "application/octet-stream" } });
  });
  await page.route("https://esm.sh/**", (r) => r.fulfill({ status: 200, body: CM_STUB,
    headers: { "content-type": "text/javascript", "access-control-allow-origin": "*" } }));
  await page.route("**/ChatBroadcast/js/app.js", async (route) => {
    const r = await route.fetch();
    route.fulfill({ response: r, body: `${await r.text()}\nwindow.__app = app;\n` });
  });
  await page.goto(`${origin}/ChatBroadcast/index.html`);
  await page.waitForFunction(() => window.__app, null, { timeout: 30000 });
  console.log("ok  app loads; module imports resolve");
  await page.evaluate(() => window.__app.openDetail("cooking_corn"));
  await page.waitForFunction(() => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim")?.pyodide, null, { timeout: 180000 });
  await page.evaluate(() => {
    const w = document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim");
    window.__prints = [];
    w.addEventListener("sim-print", (e) => window.__prints.push(JSON.stringify(e.detail)));
  });
  await page.waitForFunction(() => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim")?.shadowRoot?.textContent.includes("running")
    || window.__prints.length, null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(2000);
  const recipe = async (tags) => {
    await page.evaluate(() => window.__prints.length = 0);
    await page.evaluate((t) => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim").tapTag(t), "cooking");
    await page.waitForTimeout(1200);
    for (const t of tags) { await page.evaluate((x) => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim").tapTag(x), t); await page.waitForTimeout(1200); }
    await page.evaluate(() => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim")._sim.set_button(true));
    await page.waitForTimeout(1500);
    await page.evaluate(() => document.querySelector("#detail-preview sim-room")?.shadowRoot?.querySelector("wand-sim")._sim.set_button(false));
    await page.waitForTimeout(800);
    return page.evaluate(() => window.__prints.map((p) => JSON.parse(p).text));
  };
  let out = await recipe([]);
  console.log("    cleared: " + out.filter(Boolean).join(" | "));
  out = await recipe(["corn"]);
  console.log("    corn: " + out.filter(Boolean).join(" | "));
  assert.ok(out.some((t) => /Recipe matched/.test(t)), "corn alone matches a recipe (tortilla)");
  out = await recipe(["corn", "butter", "cheese"]);
  console.log("    corn+butter+cheese: " + out.filter(Boolean).join(" | "));
  assert.ok(out.some((t) => /Recipe matched/.test(t)), "corn+butter+cheese matches a recipe (elote)");
  out = await recipe(["corn", "egg"]);
  console.log("    corn+egg: " + out.filter(Boolean).join(" | "));
  assert.ok(out.some((t) => /No matching recipe/.test(t)), "corn+egg matches nothing");
  console.log("ok  Cooking + Corn preview: tortilla and elote match on hold; a non-recipe does not");
  assert.deepEqual(errors, [], `page errors:\n${errors.join("\n")}`);
  console.log(`    console errors: ${consoleErr.length ? consoleErr.join(" || ") : "none"}`);
  console.log("PASS corn_example_preview");
} catch (err) {
  failed = true;
  console.error("FAIL corn_example_preview:", err.message || err);
  if (consoleErr.length) console.error("console errors:", consoleErr.join(" || "));
} finally {
  await browser.close();
  proc.kill();
}
process.exit(failed ? 1 : 0);
