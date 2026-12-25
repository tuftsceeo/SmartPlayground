/**
 * check_tags.mjs — verify the tag extractor against every game source.
 *
 * Tag derivation drives both the send checklist and the tags pushed to the
 * Box, so a wrong list here means a teacher writes the wrong cards. Run from
 * this directory:  node tools/check_tags.mjs
 * Exits non-zero on any mismatch.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
import { extractGameTags } from "../js/gameTags.js";
import { buildHardwareReqs } from "../js/hardware.js";
import { EXAMPLES } from "../js/examples.js";

// Expected game-specific tags, from the plan's pinned table.
const EXPECTED = {
    melody: ["note_c","note_d","note_e","note_f","note_g","note_a","note_b","note_c_high","erase","melody","backspace","rest","double_length","halve_length"],
    // nfc_sound's note tags are the keys of its TAG_TO_NOTE map; read them
    // from the source (below) rather than pinning a list that can drift.
    nfc_sound: null,
    cooking: ["tomato","milk","cheese","flour","egg","butter","sugar","cooking"],
    gestures: ["red","green","blue","play"],
    freeze_dance: ["caller","player","go","freeze","rejoin"],
    goalrace: ["teamgreen","teamblue","goal"],
    jump: [], jumpin: [], rainbow: [], shake: [], shake_rainbow: [],
    simpleicecream: [], multiicecream: [], sound: [],
};

const MW = resolve(HERE, "../../Wand Module");

// Game files are moving out of the MockWand root into MockWand/games/,
// which is also where a pulled game lands on the device. Either location
// is a real layout, so read whichever one holds the file rather than
// pinning this tool to one of them.
function gameSource(name) {
    for (const dir of [`${MW}/games`, MW]) {
        try {
            return readFileSync(`${dir}/${name}.py`, "utf8");
        } catch (e) {
            if (e.code !== "ENOENT") throw e;
        }
    }
    throw new Error(`no source for game ${name} in ${MW}/games or ${MW}`);
}
// Keys of a flat Python dict literal `NAME = { "k": ..., }` in `src`.
function dictKeys(src, name) {
    const m = src.match(new RegExp(`^${name}\\s*=\\s*\\{([\\s\\S]*?)^\\}`, "m"));
    if (!m) throw new Error(`no ${name} dict in source`);
    return [...m[1].matchAll(/["']([^"']+)["']\s*:/g)].map((k) => k[1]);
}
EXPECTED.nfc_sound = dictKeys(gameSource("nfc_sound"), "TAG_TO_NOTE");

let fail = 0;
const eq = (a, b) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort());

console.log("== MockWand sources ==");
for (const [name, want] of Object.entries(EXPECTED)) {
    const src = gameSource(name);
    const { declared, tags, unresolved } = extractGameTags(src);
    // A game with no COMMANDS assignment (jumpin) legitimately has no
    // game-specific tags; it is only an error if we expected some.
    const ok = eq(tags, want) && unresolved.length === 0 && (declared || !want.length);
    if (!ok) fail++;
    console.log(`${ok ? "ok  " : "FAIL"} ${name.padEnd(16)} ${JSON.stringify(tags)}` +
        (declared ? "" : "  (no COMMANDS declared)") +
        (unresolved.length ? ` unresolved=${JSON.stringify(unresolved)}` : "") +
        (ok ? "" : `\n     want ${JSON.stringify(want)}`));
}

console.log("\n== example gallery (code now loads from Simulator/vendor/games) ==");
const VENDOR = resolve(HERE, "../../Simulator/vendor/games");
// Same resolution as js/examples.js loadExampleCode: an example is either a
// vendored game (vendorGame) or a repo file (wandFile, e.g. splat_piano).
const CODE = resolve(HERE, "../..");
const exampleSource = (ex) => readFileSync(
    ex.wandFile ? `${CODE}/${ex.wandFile}` : `${VENDOR}/${ex.vendorGame}.py`, "utf8");
for (const ex of EXAMPLES) {
    const src = exampleSource(ex);
    const { declared, tags, unresolved } = extractGameTags(src);
    const reqs = buildHardwareReqs({ code: src, gameName: "My " + ex.name, declared: ex.tags });
    if (unresolved.length) fail++;
    console.log(`${unresolved.length ? "FAIL" : "ok  "} ${ex.id.padEnd(14)} ` +
        `${declared ? JSON.stringify(tags) : "(no COMMANDS declared)"}` +
        (unresolved.length ? ` unresolved=${JSON.stringify(unresolved)}` : ""));
    console.log(`     sent -> ${JSON.stringify(reqs.tags)}`);
}

// A game that declares no COMMANDS falls back to the example's `tags`, which
// name the built-in it was copied from. Writing that card launches the
// built-in, not the teacher's copy -- so it must not reach the checklist.
console.log("\n== wand built-ins never reach the card list ==");
{
    const jumpin = EXAMPLES.find((e) => e.id === "jumpin");
    const src = readFileSync(`${VENDOR}/${jumpin.vendorGame}.py`, "utf8");
    const tags = buildHardwareReqs({
        code: src, gameName: "My Jump In", declared: jumpin.tags,
    }).tags;
    const ok = !tags.includes("jumpin");
    if (!ok) fail++;
    console.log(`${ok ? "ok  " : "FAIL"} jumpin example drops the built-in tag  ${JSON.stringify(tags)}`);

    // ...but a game's own COMMANDS may legitimately name one: melody
    // re-declares "melody" as its in-game erase control.
    const mel = EXAMPLES.find((e) => e.id === "melody");
    const melTags = buildHardwareReqs({
        code: readFileSync(`${VENDOR}/${mel.vendorGame}.py`, "utf8"),
        gameName: "My Melody", declared: mel.tags,
    }).tags;
    const ok2 = melTags.includes("melody") && melTags.includes("erase");
    if (!ok2) fail++;
    console.log(`${ok2 ? "ok  " : "FAIL"} melody keeps its own declared tags`);
}

console.log("\n== comments name no tags ==");
{
    const { tags } = extractGameTags("COMMANDS = _EXIT_TAGS | {\"go\"}  # add this game's own tags: {\"red\", \"blue\"}\n"
        + "X = 'stop'\n");
    const multi = extractGameTags("COMMANDS = {\n    'go',  # don't use \"red\"\n    '#1',\n}\n").tags;
    const ok = JSON.stringify([tags, multi]) === '[["go"],["go","#1"]]';
    if (!ok) fail++;
    console.log(`${ok ? "ok  " : "FAIL"} a comment on or in COMMANDS  ${JSON.stringify([tags, multi])}`);
}

console.log(fail ? `\n${fail} FAILURES` : "\nall expectations met");
process.exit(fail ? 1 : 0);
