/**
 * pending_test.mjs -- knowledge/PENDING.md (unfinished work) never reaches the
 * chat model or CoderKit. No device, no API key, no browser.
 *
 * Usage, from ChatBroadcast/: node tools/pending_test.mjs
 */
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve } from "node:path";
import { buildInterviewSystemBlocks, buildSystemBlocks, knowledgePaths, knowledgeText } from "../js/prompt/buildRequest.js";
import { listSplatActions } from "../js/splat/splatActionCheck.js";
import { ROLES } from "../js/roles.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const KIT = resolve(ROOT, "../CoderKit");
const MARK = /NEVER-SEND-PENDING|Pending: do not teach yet/;
const SIM = "knowledge/simulator.md";
let failed = 0;
function t(name, fn) {
    try { fn(); console.log(`ok   ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message.split("\n")[0]}`); }
}
function walk(dir, out = []) {
    for (const f of readdirSync(dir)) {
        if (f === "node_modules") continue;
        const p = join(dir, f);
        if (statSync(p).isDirectory()) walk(p, out); else out.push(p);
    }
    return out;
}

t("PENDING.md exists and carries the marker this test looks for", () => {
    assert.match(readFileSync(resolve(ROOT, "knowledge/PENDING.md"), "utf8"), /NEVER-SEND-PENDING/);
});

t("no prompt the app can build contains it (chat, Advanced, simulator notes, interview)", () => {
    assert.ok(!knowledgePaths().some((p) => /pending/i.test(p)));
    const files = Object.fromEntries([...knowledgePaths(), SIM].map((p) => [p, readFileSync(resolve(ROOT, p), "utf8")]));
    const knowledge = knowledgeText(files, listSplatActions());
    const editorCode = Object.fromEntries(ROLES.map((r) => [r.key, "x = 1"]));
    const prompts = [
        buildSystemBlocks({ knowledge, advanced: files["knowledge/advanced.md"], advancedMode: true, icons: ["whale"], editorCode, simNotes: files[SIM] }),
        buildInterviewSystemBlocks({ knowledge, interview: files["knowledge/interview.md"], asked: 2 }),
    ];
    for (const p of prompts) assert.doesNotMatch(JSON.stringify(p), MARK);
});

t("no app or CoderKit code names it", () => {
    const code = [...walk(join(ROOT, "js")), join(ROOT, "index.html"), ...readdirSync(KIT).filter((f) => f.endsWith(".js")).map((f) => join(KIT, f))];
    for (const f of code.filter((p) => /\.(js|html)$/.test(p) && !p.endsWith("auth.js"))) {
        assert.ok(!/PENDING\.md/.test(readFileSync(f, "utf8")), f);
    }
});

t("CoderKit's built files do not contain it, zip included", () => {
    for (const f of walk(KIT)) {
        assert.ok(!f.endsWith("PENDING.md"), f);
        if (/\.(md|js|json|html)$/.test(f)) assert.ok(!MARK.test(readFileSync(f, "utf8")), f);
    }
    assert.ok(existsSync(join(KIT, "skill.zip")));
    const py = "import json,sys,zipfile\nz=zipfile.ZipFile(sys.argv[1])\n"
        + "print(json.dumps({n: z.read(n).decode('utf8','ignore') for n in z.namelist()}))";
    const zip = JSON.parse(execFileSync("python3", ["-c", py, join(KIT, "skill.zip")], { encoding: "utf8", maxBuffer: 1 << 28 }));
    assert.ok(Object.keys(zip).includes("priming.md"), "skill.zip was not read");
    for (const [n, text] of Object.entries(zip)) assert.ok(!n.endsWith("PENDING.md") && !MARK.test(text), `skill.zip: ${n}`);
});

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
