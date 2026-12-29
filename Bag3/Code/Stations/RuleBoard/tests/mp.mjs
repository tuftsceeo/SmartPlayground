// Runs a Python file in real MicroPython (WebAssembly) with the wand's own
// libraries, the wand game, the board code and the fakes on its path.
//   node tests/mp.mjs tests/test_rules.py [folder for pictures]
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { loadMicroPython } from "../archive/html_prototype/web/vendor/micropython.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.join(HERE, "..");
export const WAND = path.join(ROOT, "../../Wand Module");
export const WAND_LIBS = ["leds", "brightness", "hubtype", "nfc_reader", "pn532",
                          "opt3002", "game_tags"];
export const files = () => [
  ...WAND_LIBS.map(n => [n + ".py", path.join(WAND, "lib", n + ".py")]),
  ["ruleboard.py", path.join(ROOT, "wand/ruleboard.py")],
  ...["config", "rules", "readers", "buttons", "speaker", "epaper", "station", "pictures",
      "board_setup"]
    .map(n => [n + ".py", path.join(ROOT, "board", n + ".py")]),
  ["world.py", path.join(ROOT, "fakes/world.py")],
  ["glass.py", path.join(ROOT, "fakes/glass.py")],
];

// Only for tests/test_main.py and test_epaper.py: the web page does not need them.
const MAIN = [
  ["app/one_panel.py", path.join(ROOT, "tests/one_panel.py")],
  ["app/main.py", path.join(ROOT, "board/main.py")],
  ["app/code_sender.py", path.join(ROOT, "../../TeacherTools/BroadcastDial/BDialFirmware/code_sender.py")],
  ["ruleboard_wand.py", path.join(ROOT, "wand/ruleboard.py")],
];

export async function boot(heapsize = 8 << 20) {
  const mp = await loadMicroPython({ heapsize, linebuffer: true, stdout: s => console.log(s) });
  mp.FS.writeFile("/hubtype.txt", "wand");
  mp.FS.mkdirTree("/app");
  for (const [name, src] of files()) mp.FS.writeFile("/app/" + name, fs.readFileSync(src, "utf8"));
  mp.runPython("import sys\nsys.path.insert(0, '/app')");
  return mp;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const mp = await boot();
  for (const [name, src] of MAIN) mp.FS.writeFile("/" + name, fs.readFileSync(src, "utf8"));
  try {
    mp.runPython(fs.readFileSync(process.argv[2], "utf8"));
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
  // Pictures a test made, if a folder for them was named.
  const made = mp.FS.readdir("/").filter(n => n.endsWith(".pbm"));
  if (process.argv[3]) for (const n of made) fs.writeFileSync(path.join(process.argv[3], n), mp.FS.readFile("/" + n));
}
