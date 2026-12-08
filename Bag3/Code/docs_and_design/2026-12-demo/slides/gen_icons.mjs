import fs from "fs";
import path from "path";
// Regenerates icons.js from Stations/IconDisplay/icons/*.py. Run: node gen_icons.mjs icons.js
const root = new URL("../../../", import.meta.url).pathname.replace(/\/$/, "");
const { ledSwatchHex } = await import(root + "/IconEditor/webapp/js/pipeline/ledGamut.js");
const dir = root + "/Stations/IconDisplay/icons";
const out = {};
const cache = {};
for (const f of fs.readdirSync(dir).filter(f => f.endsWith(".py")).sort()) {
  const t = fs.readFileSync(path.join(dir, f), "utf8");
  const tuples = [...t.matchAll(/\((\d+),\s*(\d+),\s*(\d+)\)/g)].map(m => [+m[1], +m[2], +m[3]]);
  if (tuples.length !== 256) { console.error("skip", f, tuples.length); continue; }
  out[f.replace(".py", "")] = tuples.map(c => {
    const k = c.join(","); if (!(k in cache)) cache[k] = (c[0]|c[1]|c[2]) ? ledSwatchHex(c).slice(1) : "000000";
    return cache[k];
  }).join("");
}
// Groups: the app's hand-kept icon categories (ChatBroadcast/js/ledicons/iconCategories.js),
// with anything unlisted under "Other", exactly as its groupIcons() does.
const { groupIcons } = await import(root + "/ChatBroadcast/js/ledicons/iconCategories.js");
const groups = groupIcons(Object.keys(out));
fs.writeFileSync(process.argv[2], "window.ICONS=" + JSON.stringify(out) + ";\nwindow.ICON_GROUPS=" + JSON.stringify(groups) + ";\n");
console.log(groups.map(g => `${g.title} ${g.names.length}`).join(" | "));
console.log(Object.keys(out).length);
