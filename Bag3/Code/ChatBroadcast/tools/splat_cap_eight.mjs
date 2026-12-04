#!/usr/bin/env node
/**
 * Splat cap check: settings {splats: 8} with Splat Piano boots 8 companions
 * (each its own Pyodide) and all reach ready. Setup copied from
 * preview_no_wand.mjs. Reports boot time and JS heap (performance.memory).
 *
 * Original header of the copied setup — Requirement check (R5): a game with no wand file previews in ChatBroadcast
 * and runs its own display or Splat file.
 *   1. Display-only game (goalrace's display file): the preview opens and the
 *      icon display draws.
 *   2. Splat-only game (Splat Piano, Experiments/JointPlanHardwareRun): the
 *      preview opens, the Splat companion broadcasts, and a press lights it.
 *
 * Run from anywhere:  node Bag3/Code/ChatBroadcast/tools/preview_no_wand.mjs
 *
 * Serves Bag3/Code with `python3 -m http.server`. Pyodide comes from a local
 * npm copy as in Simulator/tools/room_smoke.mjs (PYODIDE_DIR, or `npm pack`
 * once into the OS temp dir). The CodeMirror CDN imports are answered with a
 * stub so the page loads offline; the editor itself is not under test.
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

const DISPLAY_GAME = readFileSync(join(CODE, "Simulator/vendor/display/games/goalrace.py"), "utf8");
const SPLAT_PIANO = readFileSync(join(CODE,
  "Experiments/JointPlanHardwareRun/logs/2026-12-04-splat-piano-game-v2.py"), "utf8");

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
    window.__app.simSettings = { splats: 8 };
    window.__app.updatePreview({ forcePlay: true });
  }, [role, src]);
  const shown = await page.evaluate(() => !document.getElementById("preview-panel").classList.contains("hidden"));
  assert.ok(shown, `${role}-only game: preview panel shown`);
  return page;
}

const pyDir = pyodideDir();
const { proc, origin } = await startServer();
const browser = await chromium.launch();
const errors = [];
let failed = false;
try {
  const t0 = Date.now();
  const page = await openPreview(browser, origin, pyDir, "splat", SPLAT_PIANO, errors);
  await page.waitForFunction(() => {
    const c = document.querySelector("#wand-sim")?.panel?.("splats")?.companions || [];
    return c.length === 8 && c.every((x) => x.ready);
  }, null, { timeout: 600000, polling: 500 });
  const secs = ((Date.now() - t0) / 1000).toFixed(1);
  const heap = await page.evaluate(() => performance.memory
    ? { used: performance.memory.usedJSHeapSize, total: performance.memory.totalJSHeapSize } : null);
  const mb = (b) => (b / 1048576).toFixed(0) + " MB";
  console.log(`ok  8 companions ready in ${secs} s; JS heap ${heap ? `${mb(heap.used)} used / ${mb(heap.total)} total` : "n/a"}`);
  await page.close();
  assert.deepEqual(errors, [], `page errors:\n${errors.join("\n")}`);
  console.log("PASS splat_cap_eight");
} catch (err) {
  failed = true;
  console.error("FAIL splat_cap_eight:", err.message || err);
} finally {
  await browser.close();
  proc.kill();
}
process.exit(failed ? 1 : 0);
