/**
 * boxFirmwareInstaller.js — push payload.py via raw REPL, soft reset.
 * Waits for any JSON line with "type" after Ctrl-D (not identity specifically).
 *
 * Firmware manifest is loaded lazily so the chat UI can boot when BBoxFirmware
 * is not on the static server path (e.g. serving ChatBroadcast alone).
 * Dial, Emulated Tag Dial or Box is chosen from the link's stored identity.
 * With no identity yet it refuses: guessing Box has put Box firmware on a Dial.
 */

async function loadFirmwareFiles(device) {
  // import() resolves against this module (ChatBroadcast/js/device/); the
  // base passed to the loader is used by fetch(), which resolves against the
  // page (ChatBroadcast/index.html). Both firmware trees are in
  // Bag3/Code/TeacherTools/.
  if (device === "broadcast_dial") {
    const { loadDialFiles } = await import(
      "../../../TeacherTools/BroadcastDial/BDialFirmware/manifest.js"
    );
    return loadDialFiles("../TeacherTools/BroadcastDial/BDialFirmware/");
  }
  if (device === "emulated_tag_dial") {
    // EmulatedTagDial/ sits in Bag3/Code/, beside ChatBroadcast/ and TeacherTools/.
    const { loadDialFiles } = await import(
      "../../../EmulatedTagDial/ETDialFirmware/manifest.js"
    );
    return loadDialFiles("../EmulatedTagDial/ETDialFirmware/");
  }
  const { loadBoxFiles } = await import("../../../TeacherTools/BroadcastBox/BBoxFirmware/manifest.js");
  return loadBoxFiles("../TeacherTools/BroadcastBox/BBoxFirmware/");
}

export const FIRMWARE_DEVICES = ["broadcast_box", "broadcast_dial", "emulated_tag_dial"];

export async function installBoxFirmware(repl, adapter, onProgress, device = null) {
  if (!FIRMWARE_DEVICES.includes(device)) {
    throw new Error("Not sure which device this is. Reconnect, then try again.");
  }
  const files = await loadFirmwareFiles(device);

  await repl.enterRepl();
  await repl.enterRawRepl();

  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    onProgress?.({ current: i + 1, total: files.length, file: f.localPath, status: "uploading" });
    await repl.uploadFile(f.path, f.content);
    onProgress?.({ current: i + 1, total: files.length, file: f.localPath, status: "uploaded" });
  }
  await removeOldModules(repl, files);

  await repl.exitRawRepl();
  await repl.softReset();
  const ok = await waitForTypedMessage(adapter, 10000);
  if (!ok) {
    throw new Error(
      `Files uploaded, but the teacher hub firmware did not confirm restart. Try Restart firmware, or power-cycle and reconnect.`
    );
  }
}

/**
 * MicroPython imports foo.py ahead of foo.mpy: delete the .py of every module
 * installed precompiled, or the hub keeps running the old one.
 */
export async function removeOldModules(repl, files) {
  const old = files.filter((f) => f.path.endsWith(".mpy")).map((f) => f.path.slice(0, -4) + ".py");
  if (!old.length) return;
  await repl.execScript(`import os\nfor p in ${JSON.stringify(old)}:\n try:\n  os.remove(p)\n except OSError:\n  pass\n`);
}

/**
 * Script that removes the parts of game `slug` that this send left out, so no
 * device pulls a display or Splat part the teacher took away. The Dial does
 * the same by itself (game_upload.py prune()); a Box cannot.
 */
export function pruneScript(slug, sent) {
  const parts = ["", "_icon", "_splat"].flatMap((s) => [".py", ".tags.json"].map((x) => `/flash/games/${slug}${s}${x}`));
  const icons = `/flash/games/${slug}_icons`;
  return `import os\nsent = ${JSON.stringify(sent)}\nold = ${JSON.stringify(parts)}\n`
    + `try:\n old += ['${icons}/' + n for n in os.listdir('${icons}')]\nexcept OSError:\n pass\n`
    + `for p in old:\n if p not in sent:\n  try:\n   os.remove(p)\n  except OSError:\n   pass\n`
    + `try:\n os.rmdir('${icons}')\nexcept OSError:\n pass\n`;   // only if it is empty now
}

/**
 * Push a game file and reset. Destination defaults to /flash/payload.py for
 * legacy callers; P4 passes /flash/games/<slug>.py. The box boot-scans the
 * games directory and updates index.json / active.txt on reboot.
 *
 * When meta.tags is a non-empty array it is written beside the game as
 * <slug>.tags.json, in the same raw-REPL session so it costs no extra reset.
 * The Box reads that file at boot to build its writable-tag menu, so a
 * missing one leaves a game whose cards cannot be written — the write is not
 * swallowed.
 */
export async function pushPayload(repl, adapter, code, onProgress, meta = {}) {
  const destPath = meta.destPath || "/flash/payload.py";
  const label = meta.destLabel || destPath.split("/").pop() || "payload.py";
  // A multi-device game is several files -- the wand's, the display's, and
  // the display's named icons. All of them go in ONE raw-REPL session so the
  // whole game costs a single reset.
  const extras = Array.isArray(meta.extraFiles) ? meta.extraFiles : [];
  const total = 1 + extras.length;
  onProgress?.({ current: 1, total, file: label, status: "uploading" });
  try {
    await repl.enterRepl();
    await repl.enterRawRepl();
    // Ensure /flash/games exists when pushing into the library.
    if (destPath.startsWith("/flash/games/")) {
      await repl.ensureDirectory("/flash/games");
    }
    // uploadFile() throws if the device doesn't echo "OK" -- reaching the
    // line after it IS the device's confirmation that the file is written.
    // That is the real "receipt confirmed" moment; everything below is a
    // best-effort reboot, not a condition of success.
    await repl.uploadFile(destPath, code);
    const sent = [destPath];
    if (Array.isArray(meta.tags) && meta.tags.length) {
      const tagsPath = destPath.replace(/\.py$/, "") + ".tags.json";
      await repl.uploadFile(tagsPath, JSON.stringify(meta.tags));
      sent.push(tagsPath);
    }
    let done = 1;
    for (const extra of extras) {
      if (!extra?.path || extra.content === undefined) continue;
      const dir = extra.path.slice(0, extra.path.lastIndexOf("/"));
      if (dir && dir !== "/flash") await repl.ensureDirectory(dir);
      done++;
      const name = extra.path.split("/").pop();
      onProgress?.({ current: done, total, file: name, status: "uploading" });
      await repl.uploadFile(extra.path, extra.content);
      sent.push(extra.path);
    }
    // Last, so a send that fails removes nothing. The game is there by now:
    // a failure here must not call the send failed.
    if (meta.slug) await repl.execScript(pruneScript(meta.slug, sent)).catch((e) => console.warn(`old parts: ${e.message}`));
  } catch (e) {
    // The hub's program is stopped by now. Start it again, or wands get no
    // games; a failure here must not hide the first one.
    console.warn(`pushPayload: ${e.message}`);
    if (!repl.adapter.isConnected()) throw new Error("The connection to the teacher hub was lost during the send. Check the cable, then send again.");
    await startAgain(repl, meta);
    throw new Error("The teacher hub could not save the game, so it is restarting. Send again when it is connected. If it fails again, delete some old games from the teacher hub first.");
  }
  onProgress?.({ current: total, total, file: label, status: "uploaded" });
  // Confirmed on hardware (both Box and Dial): exitRawRepl()+softReset()'s
  // Ctrl-D reliably reboots the board's native USB CDC, which drops the
  // serial connection before any post-reset message can arrive -- every
  // time, not as a rare edge case. Treating that expected drop as a send
  // failure was reporting real, completed sends (the files ARE on flash) as
  // errors. So the reboot is now fire-and-forget: any error here (write
  // failing because the port already died under it, etc.) is logged, not
  // thrown, and never turns a completed write into a reported failure.
  await startAgain(repl, meta);
  // Best-effort only, per the above -- if the device is still attached and
  // happens to answer quickly, `restarted` says so, but nothing below
  // depends on it.
  const restarted = await waitForTypedMessage(adapter, 3000).catch(() => false);
  onProgress?.({ current: total, total, file: label, status: "done" });
  return { ok: true, restarted };
}

/** Leave the raw REPL and start the hub's program again. Never throws. */
async function startAgain(repl, meta) {
  try {
    if (!meta.resume) meta.onRestart?.(); // the USB drop that follows is expected
    await repl.exitRawRepl();
    if (meta.resume) {
      // CrowPanel: Ctrl-C stopped its loop at the REPL; resume it (it rescans its games).
      await repl.adapter.write("import panel; panel.run()\r");
    } else {
      await repl.softReset();
    }
  } catch (e) {
    console.warn(`pushPayload: reset step raised (expected on reboot): ${e.message}`);
  }
}

async function waitForTypedMessage(adapter, timeoutMs) {
  const { found } = await adapter.readUntil('"type":', timeoutMs);
  return found;
}
