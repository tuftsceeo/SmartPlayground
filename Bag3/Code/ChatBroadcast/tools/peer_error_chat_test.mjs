#!/usr/bin/env node
/**
 * Requirement check (C9): when the simulated icon display or Splat companion
 * raises after its game starts, the teacher is offered Fix in chat naming that
 * device, and the message the chat gets carries the traceback's last line.
 *   1. Display file that raises a couple of seconds after start.
 *   2. Splat file that raises after start.
 * Server, Pyodide and CodeMirror stub are copied from preview_no_wand.mjs.
 *
 * Run from anywhere:  node Bag3/Code/ChatBroadcast/tools/peer_error_chat_test.mjs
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

const DISPLAY_BAD = `import time

def play(nfc, panel, enow):
    t0 = time.ticks_ms()
    while True:
        enow.poll()
        if time.ticks_diff(time.ticks_ms(), t0) > 2000:
            raise ValueError("c9_display_boom")
        time.sleep_ms(20)
`;
const SPLAT_BAD = `import time

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    t0 = time.ticks_ms()
    while True:
        enow.poll()
        if time.ticks_diff(time.ticks_ms(), t0) > 1500:
            raise KeyError("c9_splat_boom")
        time.sleep_ms(20)
`;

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
  // Any code will do: the chat only asks for one when the field is empty.
  await page.evaluate(() => { document.getElementById("modal-passphrase").value = "testcode"; });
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


async function check(page, device, lastLine) {
  // The app opens on the splash; show the workspace the preview lives in.
  await page.evaluate(async () => (await import("./js/router.js")).showView("workspace"));
  // The pop-up appears, names the device, and offers Fix in chat.
  const btn = page.locator("#wand-sim").locator('[data-action="debug-in-chat"]');
  await btn.waitFor({ timeout: 180000 });
  const card = await page.locator("#wand-sim").locator(".ov-card").innerText();
  assert.match(card, new RegExp(device, "i"), `pop-up names the ${device}: ${card}`);
  assert.equal(await page.locator("#wand-sim").locator(".ov-card").count(), 1, "one pop-up");
  // Let the traceback lines arrive, then press Fix in chat with callClaude stubbed.
  await page.waitForFunction((l) => (window.__app._simPeerFail?.lines || []).join("\n").includes(l),
    lastLine, { timeout: 30000 });
  await page.evaluate(() => { window.__app.callClaude = async (m) => { window.__sent = m; }; });
  await btn.dispatchEvent("click");  // the API-key modal sits over the page in tests
  await page.waitForFunction(() => window.__sent, null, { timeout: 30000 });
  const sent = await page.evaluate(() => window.__sent);
  assert.match(sent, new RegExp(device, "i"), "chat message names the device");
  assert.ok(sent.includes(lastLine), `chat message has the traceback's last line:\n${sent}`);
  console.log(`ok  ${device}: Fix in chat offered and message carries "${lastLine}"`);
}

const pyDir = pyodideDir();
const { proc, origin } = await startServer();
const browser = await chromium.launch();
const errors = [];
let failed = false;
try {
  let page = await openPreview(browser, origin, pyDir, "icon", DISPLAY_BAD, errors);
  await check(page, "icon display", "ValueError: c9_display_boom");
  await page.close();
  page = await openPreview(browser, origin, pyDir, "splat", SPLAT_BAD, errors);
  await check(page, "Splat companion", "KeyError: 'c9_splat_boom'");
  await page.close();
  assert.deepEqual(errors, [], `page errors:\n${errors.join("\n")}`);
  console.log("PASS peer_error_chat_test");
} catch (err) {
  failed = true;
  console.error("FAIL peer_error_chat_test:", err.message || err);
} finally {
  await browser.close();
  proc.kill();
}
process.exit(failed ? 1 : 0);
