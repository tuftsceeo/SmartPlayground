export const MAX_UPLOAD_RETRIES = 3;

const EXEC_END = "\x04\x04";
/** Match WebApp2 repl_controller — pace serial writes on large scripts. */
const SERIAL_CHUNK = 256;
const SERIAL_CHUNK_DELAY_MS = 10;
/** Raw bytes per on-device write (base64-encoded per chunk; avoids quote/escape bugs). */
const BYTE_UPLOAD_CHUNK = 768;

function normalizeRoot(root) {
  if (!root || root === "/") return "/";
  return root.replace(/\/$/, "");
}

/** Device path for open() — e.g. root="/flash", rel="main.py" → "/flash/main.py" */
export function deviceFilePath(devicePathRoot, relPath) {
  const root = normalizeRoot(devicePathRoot);
  const rel = relPath.replace(/^\//, "");
  if (root === "/") return rel;
  return `${root}/${rel}`;
}

function bytesToBase64(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

function uploadSortKey(relPath) {
  if (relPath === "main.py") return "0";
  if (relPath === "boot.py") return "1";
  if (relPath.startsWith("lib/")) return "2" + relPath;
  return "3" + relPath;
}

export class SerialEngine {
  constructor({ log = () => {} } = {}) {
    this.log = log;
    this.serialPort = null;
    this.connected = false; // serialPort stays set after an unplug or a failed connect
    this.serialWriter = null;
    this.serialReader = null;
    this.readBuf = "";
    this.readWaiters = [];
    this._onDisconnect = null;
  }

  isConnected() {
    return this.connected;
  }

  setOnDisconnect(fn) {
    this._onDisconnect = fn;
  }

  notifyWaiters() {
    this.readWaiters = this.readWaiters.filter((w) => {
      const idx = this.readBuf.indexOf(w.pattern);
      if (idx === -1) return true;
      const result = this.readBuf.slice(0, idx + w.pattern.length);
      this.readBuf = this.readBuf.slice(idx + w.pattern.length);
      clearTimeout(w.timer);
      w.resolve(result);
      return false;
    });
  }

  readUntil(pattern, timeoutMs = 2000) {
    return new Promise((resolve) => {
      const w = {
        pattern,
        resolve,
        timer: setTimeout(() => {
          this.readWaiters = this.readWaiters.filter((x) => x !== w);
          const result = this.readBuf;
          this.readBuf = "";
          resolve(result);
        }, timeoutMs),
      };
      this.readWaiters.push(w);
      this.notifyWaiters();
    });
  }

  flushBuf() {
    this.readBuf = "";
  }

  sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }

  async serialWrite(text) {
    await this.serialWriter.write(new TextEncoder().encode(text));
  }

  async ctrl(char, pauseMs = 100) {
    await this.serialWrite(char);
    await this.sleep(pauseMs);
  }

  /**
   * Execute Python in raw REPL. Large scripts are sent in paced chunks
   * (same strategy as WebApp2 mpy/repl_controller.py).
   */
  async execScript(script, timeoutMs = 4000) {
    const useChunks = script.length > 2048;
    if (useChunks) {
      for (let i = 0; i < script.length; i += SERIAL_CHUNK) {
        await this.serialWrite(script.slice(i, i + SERIAL_CHUNK));
        await this.sleep(SERIAL_CHUNK_DELAY_MS);
      }
    } else {
      await this.serialWrite(script);
    }

    await this.ctrl("\x04");
    const resp = await this.readUntil(EXEC_END, timeoutMs);
    const body = resp.startsWith("OK") ? resp.slice(2) : resp;
    const parts = body.split("\x04");
    const stdout = (parts[0] || "").trim();
    const stderr = (parts[1] || "").trim();

    if (resp.includes("Traceback") || stderr.includes("Traceback")) {
      return [stdout, stderr || "Traceback on device"];
    }
    return [stdout, stderr];
  }

  async enterRawRepl() {
    this.flushBuf();
    for (let i = 0; i < 3; i++) {
      await this.ctrl("\x03", 50);
    }
    await this.sleep(200);
    this.flushBuf();

    await this.ctrl("\x01", 300);
    const banner = await this.readUntil("raw REPL", 5000);
    if (!banner.includes("raw REPL")) {
      await this.readUntil(">", 2000);
    }
    this.flushBuf();
  }

  async exitRawRepl() {
    await this.ctrl("\x02", 200);
    await this.sleep(200);
    this.flushBuf();
  }

  async connect(baudRate) {
    this.connected = false;
    if (!("serial" in navigator)) {
      throw new Error("Web Serial not supported. Use Chrome or Edge.");
    }

    this.serialPort = await navigator.serial.requestPort();
    await this.serialPort.open({ baudRate });
    const dec = new TextDecoder();

    const startReadLoop = () => {
      this.serialWriter = this.serialPort.writable.getWriter();
      this.readBuf = "";
      this.serialReader = this.serialPort.readable.getReader();
      let reenumDetected = false;
      (async () => {
        try {
          while (true) {
            const { value, done } = await this.serialReader.read();
            if (done) {
              reenumDetected = true;
              break;
            }
            this.readBuf += dec.decode(value, { stream: true });
            this.notifyWaiters();
          }
        } catch (_) {
          reenumDetected = true;
        }
      })();
      return () => reenumDetected;
    };

    let wasReenumed = startReadLoop();
    await this.sleep(1500);

    if (wasReenumed() || !this.readBuf) {
      this.log("⏳ USB re-enumeration detected — waiting for MicroPython CDC…", "info");
      try {
        await this.serialReader.cancel();
      } catch (_) {}
      try {
        this.serialReader.releaseLock();
      } catch (_) {}
      this.serialReader = null;
      try {
        this.serialWriter.releaseLock();
      } catch (_) {}
      this.serialWriter = null;
      try {
        await this.serialPort.close();
      } catch (_) {}
      await this.sleep(2500);
      await this.serialPort.open({ baudRate });
      startReadLoop();
      await this.sleep(500);
    }
    this.flushBuf();

    const port = this.serialPort;
    port.addEventListener("disconnect", () => {
      if (port === this.serialPort) this.connected = false;
      this._onDisconnect?.();
    });
    this.connected = true;

    this.log(`Connected at ${baudRate} baud.`, "dim");
  }

  async disconnect() {
    this.connected = false;
    this.readWaiters.forEach((w) => {
      clearTimeout(w.timer);
      w.resolve("");
    });
    this.readWaiters = [];
    try {
      if (this.serialReader) {
        await this.serialReader.cancel();
        this.serialReader.releaseLock();
        this.serialReader = null;
      }
      if (this.serialWriter) {
        this.serialWriter.releaseLock();
        this.serialWriter = null;
      }
      if (this.serialPort) {
        await this.serialPort.close();
        this.serialPort = null;
      }
    } catch (_) {}
    this.readBuf = "";
    this.log("Disconnected.");
  }

  /**
   * hubtype.txt and hubname.txt, looked for in the chosen device's folder, then the other one:
   * what is plugged in may not be the chosen device. root is where the type was found.
   */
  async readDeviceInfo(devicePathRoot = "/") {
    const roots = normalizeRoot(devicePathRoot) === "/" ? ["/", "/flash"] : ["/flash", "/"];
    await this.enterRawRepl();
    const [stdout, stderr] = await this.execScript(
      `import os\nt=n=r=""\n` +
        `def rd(k):\n` +
        `  try:\n` +
        `    with open(r.rstrip("/")+"/"+files[k]) as f: return f.read().strip()\n` +
        `  except: return ""\n` +
        `for r in ${JSON.stringify(roots)}:\n` +
        `  try: files={f.lower():f for f in os.listdir(r)}\n` +
        `  except OSError: continue\n` +
        `  t=rd("hubtype.txt");n=rd("hubname.txt") or n\n` +
        `  if t: break\n` +
        `print("type="+t+"\\nname="+n+"\\nroot="+r)\n`,
      3000
    );
    await this.exitRawRepl();
    if (stderr) {
      this.log(`  ⚠ ${stderr}`, "err");
      return { hubType: null, hubName: null };
    }
    const field = (key) => stdout.match(new RegExp(`^${key}=(.*)$`, "m"))?.[1].trim() || null;
    const hubType = field("type");
    const hubName = field("name");
    this.log(`  hubType: "${hubType}", hubName: "${hubName}"`, "dim");
    return { hubType, hubName, root: field("root") ?? devicePathRoot };
  }

  /**
   * Bag2 and Bag3 wands both report hubType "wand", so look at main.py: Bag3's is either the
   * one-line "import wand_main" or mentions boot_ok; Bag2's has neither. Other files don't tell
   * them apart, because installs leave old files behind.
   * Returns a device id from devices.js, or null if main.py is missing, empty or unreadable.
   */
  async readWandDeviceId(devicePathRoot = "/") {
    const path = JSON.stringify(deviceFilePath(devicePathRoot, "main.py"));
    await this.enterRawRepl();
    const [stdout] = await this.execScript(
      `r=""\ntry:\n with open(${path}) as f:\n  for l in f:\n` +
        `   r="wand3" if l.startswith("import wand_main") or "boot_ok" in l else "wand"\n` +
        `   if r=="wand3": break\nexcept OSError:\n r=""\nprint("wand="+r)\n`,
      4000
    );
    await this.exitRawRepl();
    const id = stdout.match(/^wand=(wand3?)$/m)?.[1] ?? null;
    this.log(`  wand software: ${id === "wand3" ? "Bag3" : id ? "Bag2" : "unknown"}`, "dim");
    return id;
  }

  async readBoardInfo() {
    await this.enterRawRepl();
    const [stdout, stderr] = await this.execScript(
      `import os\nu=os.uname()\nprint("MicroPython "+u.version+"; "+u.machine)\n`,
      4000
    );
    await this.exitRawRepl();
    if (stderr) throw new Error(stderr);
    const line = stdout.split("\n").find((l) => l.trim().startsWith("MicroPython "));
    if (!line) throw new Error("Could not read board info from device");
    this.log(`  board: ${line.trim()}`, "dim");
    return line.trim();
  }

  async writeHubType(hubType, hubName, devicePathRoot = "/") {
    const hubPath = deviceFilePath(devicePathRoot, "hubType.txt");
    const namePath = deviceFilePath(devicePathRoot, "hubName.txt");
    await this.enterRawRepl();
    const [, e1] = await this.execScript(
      `f=open(${JSON.stringify(hubPath)},"w")\nf.write(${JSON.stringify(hubType)})\nf.close()\nprint('OK')\n`,
      3000
    );
    if (e1) throw new Error(e1);
    if (hubName) {
      const [, e2] = await this.execScript(
        `f=open(${JSON.stringify(namePath)},"w")\nf.write(${JSON.stringify(hubName)})\nf.close()\nprint('OK')\n`,
        3000
      );
      if (e2) throw new Error(e2);
    }
    await this.exitRawRepl();
  }

  async ensureDirectory(dirPath) {
    if (!dirPath || dirPath === "/" || dirPath === ".") return true;
    const [, stderr] = await this.execScript(
      `import os\ntry:\n os.mkdir(${JSON.stringify(dirPath)})\nexcept OSError:\n pass\nprint('OK')\n`,
      3000
    );
    if (stderr) {
      this.log(`  mkdir '${dirPath}' → err: ${stderr}`, "err");
      return false;
    }
    return true;
  }

  /**
   * Upload via chunked base64 + ubinascii (binary-safe; no triple-quote edge cases).
   * First chunk opens 'wb' (truncates); rest append with 'ab'.
   * Serial pacing for large scripts still uses WebApp2-style 256-byte chunks in execScript.
   */
  async uploadOne(devicePath, content) {
    const bytes = content instanceof Uint8Array
      ? content
      : new TextEncoder().encode(content);
    this.log(`  → '${devicePath}' (${bytes.length.toLocaleString()} bytes) …`);
    const pathLit = JSON.stringify(devicePath);

    if (bytes.length === 0) {
      const [, stderr] = await this.execScript(
        `f=open(${pathLit},'wb')\nf.close()\nprint('OK')\n`,
        4000
      );
      if (stderr) {
        this.log(`    ✗ ${stderr}`, "err");
        return false;
      }
      this.log("    ✓ ok", "dim");
      return true;
    }

    for (let i = 0; i < bytes.length; i += BYTE_UPLOAD_CHUNK) {
      const slice = bytes.slice(i, i + BYTE_UPLOAD_CHUNK);
      const b64 = bytesToBase64(slice);
      const mode = i === 0 ? "wb" : "ab";
      const script =
        `import ubinascii\n` +
        `f=open(${pathLit},'${mode}')\n` +
        `f.write(ubinascii.a2b_base64('${b64}'))\n` +
        `f.close()\nprint('OK')\n`;
      const timeoutMs = Math.max(8000, b64.length * 4);
      const [, stderr] = await this.execScript(script, timeoutMs);
      if (stderr) {
        this.log(`    ✗ ${stderr}`, "err");
        return false;
      }
    }
    this.log("    ✓ ok", "dim");
    return true;
  }

  async softReset() {
    this.log("🔄 Rebooting …");
    await this.exitRawRepl();
    this.flushBuf();
    await this.ctrl("\x04", 300);
    await this.sleep(1500);
    const resp = await this.readUntil(">>>", 4000);
    this.log(`Boot: ${resp.slice(0, 80).replace(/\r\n/g, " ")}`, "dim");
    this.log("✅ Running main.py");
  }

  /**
   * EN reset by pulsing RTS, the way esptool resets a board through a USB-serial
   * bridge's auto-reset circuit (DTR held low so the chip boots normally).
   * Used where a soft reset (Ctrl-D) is unsafe, e.g. CrowPanel: Ctrl-D re-runs
   * main.py over a live display, and only an EN reset frees its touch bus pins.
   */
  async hardReset() {
    this.log("🔄 Hardware reset (RTS pulse) …");
    await this.exitRawRepl();
    this.flushBuf();
    await this.serialPort.setSignals({ dataTerminalReady: false, requestToSend: true });
    await this.sleep(100);
    await this.serialPort.setSignals({ requestToSend: false });
    this.log("✅ Reset sent — main.py runs on boot");
  }

  getDirsToCreate(relPaths) {
    const dirs = new Set();
    for (const p of relPaths) {
      const parts = p.split("/");
      for (let i = 1; i < parts.length; i++) {
        dirs.add(parts.slice(0, i).join("/"));
      }
    }
    return [...dirs].sort((a, b) => a.split("/").length - b.split("/").length);
  }

  async attemptUpload(fetchedFiles, device) {
    this.log("── Starting upload (WebApp2-style, no wipe) ──");
    await this.enterRawRepl();

    // keepOrder: the manifest already lists files in a safe order (Bag3 wand:
    // boot.py, wand_main.mpy, then the main.py stub that imports it).
    const relPaths = device.keepOrder
      ? Object.keys(fetchedFiles)
      : Object.keys(fetchedFiles).sort((a, b) =>
          uploadSortKey(a).localeCompare(uploadSortKey(b))
        );

    for (const rm of device.removeBeforeUpload || []) {
      const absRm = deviceFilePath(device.devicePathRoot, rm);
      await this.execScript(
        `import os\ntry:\n os.remove(${JSON.stringify(absRm)})\nexcept OSError:\n pass\nprint('OK')\n`,
        3000
      );
      this.log(`  🗑 removed '${absRm}' (if present)`, "dim");
    }

    const dirs = this.getDirsToCreate(relPaths);
    if (dirs.length) {
      this.log(`📁 Creating dirs: ${dirs.join(", ")}`, "dim");
      for (const d of dirs) {
        const absDir = deviceFilePath(device.devicePathRoot, d);
        if (!(await this.ensureDirectory(absDir))) {
          await this.exitRawRepl();
          return { success: false, index: 0, total: relPaths.length };
        }
      }
    }

    for (let i = 0; i < relPaths.length; i++) {
      const relPath = relPaths[i];
      const absPath = deviceFilePath(device.devicePathRoot, relPath);
      if (!(await this.uploadOne(absPath, fetchedFiles[relPath]))) {
        this.log(`  ✗ Failed on '${relPath}', will retry.`, "err");
        await this.exitRawRepl();
        return { success: false, index: i, total: relPaths.length };
      }
    }

    if (device.reset === "rts") await this.hardReset();
    else await this.softReset();
    this.log(`✅ ${relPaths.length} file(s) uploaded.`);
    return { success: true, total: relPaths.length };
  }

  async uploadWithRetry(fetchedFiles, device, { onProgress, onStatus } = {}) {
    let attempt = 0;
    while (attempt <= MAX_UPLOAD_RETRIES) {
      if (attempt > 0) {
        this.log(
          `⚠ Retrying upload (attempt ${attempt}/${MAX_UPLOAD_RETRIES}) …`,
          "err"
        );
        onStatus?.("⏳ Resetting device before retry …");
        await this.exitRawRepl();
        this.flushBuf();
        await this.ctrl("\x04", 300);
        await this.sleep(2000);
        await this.readUntil(">>>", 4000);
        this.flushBuf();
      }

      onProgress?.(15);
      onStatus?.("⏳ Uploading files …");
      const result = await this.attemptUpload(fetchedFiles, device);
      if (result.success) {
        onProgress?.(100);
        return result;
      }
      attempt++;
    }
    throw new Error("Upload failed after retries");
  }
}
