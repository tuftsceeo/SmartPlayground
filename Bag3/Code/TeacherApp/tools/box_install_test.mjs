/**
 * box_install_test.mjs: files the app writes straight to a Box, and the old
 * ones it removes (js/device/boxFirmwareInstaller.js). The scripts really run,
 * in python3, on a temporary folder in place of /flash. No hardware.
 *
 * Usage, from TeacherApp/: node tools/box_install_test.mjs
 */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { installBoxFirmware, pushPayload, removeOldModules } from "../js/device/boxFirmwareInstaller.js";

let failed = 0;
async function t(name, fn) {
  const root = mkdtempSync(join(tmpdir(), "box-"));
  try { await fn(root); console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n  ${e.message}`); }
  finally { rmSync(root, { recursive: true, force: true }); }
}
const put = (root, ...names) => {
  mkdirSync(join(root, "games", "tag_icons"), { recursive: true });
  for (const n of names) writeFileSync(join(root, n), "old");
};
const list = (root) => readdirSync(root, { recursive: true }).filter((n) => /\./.test(n)).sort();

/** A Box: uploadFile writes under `root`, execScript runs there. `fail` breaks one upload. */
function box(root, { fail, scripts = true } = {}) {
  const repl = {
    adapter: { isConnected: () => true, write: async () => {} },
    enterRepl: async () => {}, enterRawRepl: async () => {}, exitRawRepl: async () => {}, softReset: async () => {},
    ensureDirectory: async (p) => { mkdirSync(p.replace("/flash", root), { recursive: true }); },
    uploadFile: async (p, content) => {
      if (fail && p.endsWith(fail)) throw new Error("no space");
      writeFileSync(p.replace("/flash", root), content);
    },
    execScript: async (code) => {
      if (!scripts) throw new Error("device raised: MemoryError");
      execFileSync("python3", ["-c", code.replaceAll("/flash", root)]);
    },
  };
  return [repl, { readUntil: async () => ({ found: true }) }];
}
const GAME = { destPath: "/flash/games/tag.py", slug: "tag", tags: ["go"] };
const OLD = ["games/tag.py", "games/tag.tags.json", "games/tag_icon.py", "games/tag_splat.py", "games/tag_icons/sun.py",
  "games/tag_icons/moon.py", "games/tag_two.py", "games/tag_two_icon.py", "games/other.py", "main.py"];
const KEPT = ["games/other.py", "games/tag.py", "games/tag.tags.json", "games/tag_two.py", "games/tag_two_icon.py", "main.py"];

await t("sent again without its display and Splat parts: only those go, other games stay", async (root) => {
  put(root, ...OLD);
  assert.equal((await pushPayload(...box(root), "new", null, GAME)).ok, true);
  assert.deepEqual(list(root), KEPT);
  assert.ok(!existsSync(join(root, "games/tag_icons")));
});

await t("the parts and icons of this send stay; an icon it no longer uses goes", async (root) => {
  put(root, ...OLD);
  await pushPayload(...box(root), "new", null, { ...GAME, extraFiles: [
    { path: "/flash/games/tag_icon.py", content: "new" }, { path: "/flash/games/tag_icons/sun.py", content: "new" }] });
  assert.deepEqual(list(root), [...KEPT, "games/tag_icon.py", "games/tag_icons/sun.py"].sort());
});

await t("no tags this time: the old tag list goes", async (root) => {
  put(root, ...OLD);
  await pushPayload(...box(root), "new", null, { ...GAME, tags: [] });
  assert.ok(!existsSync(join(root, "games/tag.tags.json")));
});

await t("a game with only a display part leaves no old wand part", async (root) => {
  put(root, ...OLD);
  await pushPayload(...box(root), "new", null, { slug: "tag", destPath: "/flash/games/tag_icon.py" });
  assert.deepEqual(list(root).filter((n) => /tag(_icon|_splat)?\./.test(n)), ["games/tag_icon.py"]);
});

await t("a send that fails removes nothing", async (root) => {
  put(root, ...OLD);
  await assert.rejects(pushPayload(...box(root, { fail: "tag_icon.py" }), "new", null,
    { ...GAME, extraFiles: [{ path: "/flash/games/tag_icon.py", content: "new" }] }), /could not save/);
  assert.deepEqual(list(root), [...OLD].sort());
});

await t("the clean-up failing does not call a finished send failed", async (root) => {
  put(root, ...OLD);
  assert.equal((await pushPayload(...box(root, { scripts: false }), "new", null, GAME)).ok, true);
});

await t("a legacy payload.py send removes nothing", async (root) => {
  put(root, ...OLD);
  await pushPayload(...box(root), "new", null, {});
  assert.deepEqual(list(root), [...OLD, "payload.py"].sort());
});

await t("a module installed as .mpy takes its old .py away; a .py install removes nothing", async (root) => {
  put(root, "main.py", "fleet.py", "fleet.mpy", "json_link.py");
  await removeOldModules(box(root)[0], [{ path: "/flash/main.py" }, { path: "/flash/fleet.mpy" }, { path: "/flash/new.mpy" }]);
  assert.deepEqual(list(root), ["fleet.mpy", "json_link.py", "main.py"]);
  await removeOldModules({ execScript: () => assert.fail("nothing to run") }, [{ path: "/flash/main.py" }]);
});

await t("firmware install refuses a hub it does not know", async (root) => {
  await assert.rejects(installBoxFirmware(...box(root), null, null), /Not sure which device/);
});

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
