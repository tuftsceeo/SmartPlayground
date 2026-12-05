#!/usr/bin/env node
/**
 * Requirement check: a reload in the same tab keeps the magic-code unlock
 * (sessionStorage); a new tab (new browser context) still asks for it.
 * The WebSerial reconnect after a reload cannot be tested headless.
 *
 * Run:  NODE_PATH=$(npm root -g) node Bag3/Code/ChatBroadcast/tools/reload_unlock_test.mjs
 *
 * Serves Bag3/Code with `python3 -m http.server`. The encrypted key is
 * answered with a fake one made here; CDN imports get the CodeMirror stub.
 */
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const CODE = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
process.env.PLAYWRIGHT_BROWSERS_PATH ||= "/opt/pw-browsers";
const { chromium } = (() => {
  for (const base of [import.meta.url, "file:///opt/node-tools/"]) {
    try { return createRequire(base)("playwright"); } catch (e) { if (e.code !== "MODULE_NOT_FOUND") throw e; }
  }
  throw new Error("playwright not found");
})();

const CM_STUB = `const P = new Proxy(function(){return P}, {get:(t,k)=>k==='toString'?()=>'':P, apply:()=>P});
export class EditorView { constructor(o){ this._d=(o&&o.doc)||''; }
  get state(){ const d=this._d; return {doc:{toString:()=>d,length:d.length}}; }
  dispatch(t){ if(t&&t.changes) this._d=t.changes.insert; } focus(){} destroy(){}
  static theme(){return P} static get updateListener(){return P} static get lineWrapping(){return P} static get editable(){return P} }
export const basicSetup=P, python=()=>P, HighlightStyle={define:()=>P}, syntaxHighlighting=()=>P, tags=P;`;

const PASS = "testcode";
const KEY = "sk-ant-fake-key-for-reload-test";
const ENC = Buffer.from([...KEY].map((c, i) => c.charCodeAt(0) ^ PASS.charCodeAt(i % PASS.length))).toString("base64");

const port = 8800 + Math.floor(Math.random() * 900);
const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1"],
  { cwd: CODE, stdio: ["ignore", "ignore", "pipe"] });
const origin = `http://127.0.0.1:${port}`;
for (let i = 0; i < 50; i++) {
  try { if ((await fetch(`${origin}/ChatBroadcast/index.html`)).ok) break; } catch { /* not yet */ }
  await new Promise((r) => setTimeout(r, 100));
}

const browser = await chromium.launch();
async function newPage() {
  const ctx = await browser.newContext();
  await ctx.route("https://raw.githubusercontent.com/**/encrypted_key.txt", (r) => r.fulfill({ status: 200, body: ENC }));
  await ctx.route("https://esm.sh/**", (r) => r.fulfill({ status: 200, body: CM_STUB, contentType: "text/javascript" }));
  const page = await ctx.newPage();
  return page;
}
const modalShown = (page) => page.evaluate(() => !document.getElementById("modal-overlay").classList.contains("hidden"));
const load = async (page, how) => { await how(); await page.waitForFunction(() => document.getElementById("modal-overlay")); await page.waitForTimeout(1500); };

let failed = 0;
async function t(name, fn) {
  try { await fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message}`); }
}

try {
  const page = await newPage();
  await load(page, () => page.goto(`${origin}/ChatBroadcast/index.html`));
  await t("first load shows the magic-code screen", async () => assert.equal(await modalShown(page), true));
  await page.fill("#modal-passphrase", PASS);
  await page.click("#btn-modal-unlock");
  await t("unlock hides it", async () => assert.equal(await modalShown(page), false));
  await load(page, () => page.reload());
  await t("a reload after unlock shows no magic-code screen", async () => {
    assert.equal(await modalShown(page), false);
    assert.equal(await page.inputValue("#modal-passphrase"), PASS); // resolveApiKey() reads it here
  });
  const other = await newPage();
  await load(other, () => other.goto(`${origin}/ChatBroadcast/index.html`));
  await t("a new tab (new context) still shows it", async () => assert.equal(await modalShown(other), true));
} finally {
  await browser.close();
  server.kill();
}
console.log("note: serial reconnect after reload is not testable headless (no WebSerial device).");
process.exit(failed ? 1 : 0);
