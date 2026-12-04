import { readFileSync, readdirSync } from "node:fs";
const HERE = new URL(".", import.meta.url).pathname;
const CB = HERE + "../../ChatBroadcast/js/";
const { validateGameCode, gameFilesProblems } = await import(CB + "upload.js");
const { unknownSplatActionsIn } = await import(CB + "splat/splatActionCheck.js");
const { splatGameProblems, companionGameProblems } = await import(CB + "splat/splatGameCheck.js");
const lib = await import(CB + "ledicons/iconLibrary.js");
const { DEFAULT_ICONS } = await import(CB + "ledicons/defaultIcons.js");
const known = new Set(Object.keys(DEFAULT_ICONS));
const D = HERE + "../";
let bad = 0;
for (const g of readdirSync(D).filter(g => !["tests", "README.md"].includes(g))) {
  const files = {};
  for (const f of readdirSync(D + g).filter(f => f.endsWith(".py"))) {
    const code = readFileSync(D + g + "/" + f, "utf8");
    const role = f.endsWith("_icon.py") ? "icon" : f.endsWith("_splat.py") ? "splat" : "wand";
    const v = validateGameCode(code, role);
    const probs = [...(role === "wand" ? splatGameProblems(code) : []), ...(role === "splat" ? companionGameProblems(code) : [])];
    const acts = unknownSplatActionsIn(code);
    let missing = [];
    if (role === "icon") for (const m of code.matchAll(/read_icon\s*\(\s*["']([a-z0-9_]+)["']/g)) if (!known.has(m[1])) missing.push(m[1]);
    // icon names in STORY tables
    const iconsUsed = role === "icon" ? [...code.matchAll(/["']([a-z_][a-z0-9_]{0,23})["']/g)].map(m => m[1]).filter(n => known.has(n)) : [];
    const fstr = /\bf["']/.test(code);
    const ok = v[0] && !probs.length && !acts.length && !missing.length && !fstr;
    if (!ok) bad++;
    files[role] = code;
    console.log(`${ok ? "PASS" : "FAIL"} ${g}/${f} role=${role} bytes=${code.length} validate=${JSON.stringify(v)} probs=${probs} actions=${acts} missingIcons=${missing} fstring=${fstr} icons=[${[...new Set(iconsUsed)]}]`);
  }
  const across = gameFilesProblems(files);
  if (across.length) bad++;
  console.log(`${across.length ? "FAIL" : "PASS"} ${g} across files ${across.join(" ")}`);
}
process.exit(bad ? 1 : 0);
