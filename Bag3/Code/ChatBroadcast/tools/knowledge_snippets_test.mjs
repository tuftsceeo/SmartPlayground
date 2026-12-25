/**
 * knowledge_snippets_test.mjs -- every ```python block in the knowledge the
 * chat model is sent runs (tools/knowledge_snippets.py), and every whole game
 * among them passes the send checks. The wand template puts no tag of its own
 * on the teacher's list. Needs python3; no device, no API key.
 *
 * Usage, from ChatBroadcast/: node tools/knowledge_snippets_test.mjs
 */
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { knowledgePaths } from "../js/prompt/buildRequest.js";
import { ROLES } from "../js/roles.js";
import { validateGameCode } from "../js/upload.js";
import { extractGameTags } from "../js/gameTags.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const paths = [...knowledgePaths(), "knowledge/simulator.md"];

const run = spawnSync("python3", [resolve(ROOT, "tools/knowledge_snippets.py"), ...paths.map((p) => resolve(ROOT, p))],
    { encoding: "utf8", env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } });
process.stdout.write(run.stdout + run.stderr);
let failed = run.status === 0 ? 0 : 1;

for (const role of ROLES) {
    const md = readFileSync(resolve(ROOT, role.knowledgeFile), "utf8").replace(/\r\n/g, "\n");
    const games = [...md.matchAll(/^```python\n([\s\S]*?)^```/gm)].map((m) => m[1]).filter((c) => /^def play\([^)]*\):\n +\S/m.test(c));
    if (!games.length) { failed++; console.log(`FAIL ${role.key}: no whole game in ${role.knowledgeFile}`); }
    for (const code of games) {
        const [ok, err] = validateGameCode(code, role.key);
        if (!ok) failed++;
        console.log(`${ok ? "ok  " : "FAIL"} ${role.key} game passes the send checks${ok ? "" : `: ${err}`}`);
        if (role.key === "wand" && code.includes('"your_game"')) {
            const { tags } = extractGameTags(code.replace("COMMANDS = _EXIT_TAGS\n", 'COMMANDS = _EXIT_TAGS | {"go"}\n'));
            const clean = tags.filter((t) => t !== "stop").join() === "go";
            if (!clean) failed++;
            console.log(`${clean ? "ok  " : "FAIL"} the wand template lists only the game's own tags${clean ? "" : `: ${tags}`}`);
        }
    }
}
process.exit(failed ? 1 : 0);
