import { VERSIONS, REPO, DEVICES, getDeviceById, getDeviceByHubType } from "./devices.js";
import { fetchManifestFiles, fetchListManifestFiles, fetchJsManifestFiles, listBranchesAndTags } from "./github.js";
import { loadManifest } from "./manifest.js";
import { SerialEngine } from "./serial.js";
import {
  parseDeviceType,
  applyHubMainPyPatches,
  showAntennaOption,
} from "./hubConfig.js";
import { deviceIcon, statusIcon } from "./icons.js";

// ─── State ───────────────────────────────────────────────────────────────────
let selectedRef = VERSIONS.find((v) => v.recommended)?.ref ?? VERSIONS[0].ref;
let useAdvancedRef = false;
let selectedDeviceId = null;
let detectedHubType = null;
let detectedWandId = null; // "wand" or "wand3"; null if not a wand or not known
let deviceRead = false; // the connected device has been asked what it is
let installAnyway = false; // the person accepted the warning for this connection and choice
let deviceHubName = null;
let boardType = null;
let boardInfoRaw = null;
let fetchedFiles = {};

const serial = new SerialEngine({ log });

// ─── UI helpers ──────────────────────────────────────────────────────────────
/** Show a message in a status box. A leading ✅ ⏳ ⚠ ❌ is drawn as the box's icon instead. */
function paintStatus(el, msg, kind = "info") {
  const working = msg.startsWith("⏳");
  const icon =
    kind === "success" ? "success" : kind === "warn" || kind === "error" ? "alert" : working ? "working" : null;
  const text = document.createElement("span");
  text.textContent = msg.replace(/^[✅⏳⚠❌]\s*/u, "");
  el.dataset.kind = kind;
  el.innerHTML = icon ? statusIcon(icon) : "";
  el.appendChild(text);
}

function setStatus(id, msg, kind = "info") {
  const el = document.getElementById(id);
  if (!el) return;
  paintStatus(el, msg, kind);
  updateSteps();
}

/** A finished step shows a check mark in place of its number. */
function updateSteps() {
  const typedRef = document.getElementById("advanced-version-input").value.trim();
  const done = [
    !useAdvancedRef || !!typedRef,
    !!selectedDeviceId,
    !document.getElementById("btn-disconnect").disabled,
    document.getElementById("upload-status").dataset.kind === "success",
  ];
  done.forEach((isDone, i) => {
    const step = document.getElementById(`step-${i + 1}`);
    step.classList.toggle("done", isDone);
    step.setAttribute("aria-label", `Step 0${i + 1}${isDone ? ", done" : ""}`);
  });
}

function log(msg, cls = "") {
  document.getElementById("log-wrap").classList.remove("hidden");
  const box = document.getElementById("serial-log");
  const line = document.createElement("div");
  line.className = cls;
  line.textContent = msg;
  box.appendChild(line);
  box.scrollTop = box.scrollHeight;
}

function setProgress(pct) {
  const wrap = document.getElementById("progress-wrap");
  const bar = document.getElementById("progress-bar");
  if (pct === null) {
    wrap.classList.add("hidden");
    bar.style.width = "0%";
    wrap.setAttribute("aria-valuenow", 0);
    return;
  }
  wrap.classList.remove("hidden");
  bar.style.width = pct + "%";
  wrap.setAttribute("aria-valuenow", pct);
}

function getSelectedDevice() {
  return DEVICES.find((d) => d.id === selectedDeviceId) ?? null;
}

function getActiveRef() {
  if (useAdvancedRef) {
    const v = document.getElementById("advanced-version-input").value.trim();
    return v || selectedRef;
  }
  return selectedRef;
}

function updateUploadButton() {
  const device = getSelectedDevice();
  const ref = getActiveRef();
  const ready = serial.isConnected() && deviceRead && device && ref && (installAnyway || !getMismatch());
  document.getElementById("btn-upload").disabled = !ready;
  updateSteps();
}

function refreshFileList() {
  const keys = Object.keys(fetchedFiles);
  const wrap = document.getElementById("file-list-wrap");
  const container = document.getElementById("file-list");
  if (!keys.length) {
    wrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");
  container.innerHTML = keys
    .map(
      (f) =>
        `<div><span>${f}</span><span>${fetchedFiles[f].length.toLocaleString()} B</span></div>`
    )
    .join("");
}

function updateHubAntennaPanel() {
  const device = getSelectedDevice();
  const panel = document.getElementById("hub-antenna-panel");
  if (device?.hubConfig && boardType && showAntennaOption(boardType)) {
    panel.classList.remove("hidden");
  } else {
    panel.classList.add("hidden");
  }
}

/** The device card that matches what is plugged in, or null. */
function getDetectedDevice() {
  if (detectedHubType === "wand") return getDeviceById(detectedWandId);
  return getDeviceByHubType(detectedHubType);
}

/** Why what is plugged in may not be the chosen device, or "" when nothing says so. */
function getMismatch() {
  const device = getSelectedDevice();
  if (!device || !deviceRead) return "";
  if (!detectedHubType) {
    return device.hubTypeValue || device.hubTypeAlias
      ? `Can't tell what is plugged in: it does not report a type. You selected ${device.label}.`
      : ""; // Box, Dial and CrowPanel never report a type
  }
  const sameType = [device.hubTypeValue, device.hubTypeAlias, device.ownHubType].includes(detectedHubType);
  if (sameType && (!detectedWandId || detectedWandId === device.id)) return "";
  if (sameType && detectedWandId === "wand") {
    return `Device looks like it is running Bag2 Wand software but you selected ${device.label}. Only continue if this is a Bag3 wand.`;
  }
  const reports =
    detectedWandId === "wand3"
      ? `is running ${getDeviceById("wand3").label} software`
      : `reports hubType "${detectedHubType}"`;
  return `Device ${reports} but you selected ${device.label}.`;
}

/** Show the mismatch warning, with "Install anyway" until the person presses it. */
function paintMismatch(mismatch) {
  const detectWarn = document.getElementById("detect-warn");
  detectWarn.classList.toggle("hidden", !mismatch);
  if (!mismatch) return;
  paintStatus(detectWarn, `${mismatch} Upload will use your selection.`, "warn");
  if (installAnyway) return;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "btn-install-anyway";
  btn.className = "act btn btn-plain";
  btn.textContent = "Install anyway";
  btn.addEventListener("click", () => {
    installAnyway = true;
    paintMismatch(mismatch);
    updateUploadButton();
    // The button is gone. Focus stays here, not on Upload, so a held Enter key can't start it.
    detectWarn.focus();
  });
  detectWarn.appendChild(btn);
}

function updateDetectionUI() {
  const device = getSelectedDevice();
  const provisionNote = document.getElementById("provision-note");
  provisionNote.classList.add("hidden");
  paintMismatch(getMismatch());

  const detected = getDetectedDevice();

  if (!detectedHubType && device?.writeHubType) {
    paintStatus(provisionNote, `No hubType.txt found — "${device.hubTypeValue}" will be written during upload.`);
    provisionNote.classList.remove("hidden");
  }

  document.querySelectorAll("[data-device-id]").forEach((card) => {
    const id = card.dataset.deviceId;
    const badge = card.querySelector(".detected-badge");
    const isDetected = detected?.id === id;
    if (isDetected) {
      badge?.classList.remove("hidden");
      if (!selectedDeviceId) {
        selectDevice(id, false);
      }
    } else {
      badge?.classList.add("hidden");
    }
  });

  updateHubAntennaPanel();
  updateUploadButton();
}

// ─── Version UI ──────────────────────────────────────────────────────────────
function renderVersions() {
  const container = document.getElementById("version-buttons");
  // Redrawing replaces the buttons, so keyboard focus is put back afterwards.
  const focused = [...container.children].indexOf(document.activeElement);
  container.innerHTML = "";
  VERSIONS.forEach((v) => {
    const btn = document.createElement("button");
    btn.type = "button";
    const active = !useAdvancedRef && selectedRef === v.ref;
    btn.className = "act version";
    btn.setAttribute("aria-pressed", active);
    btn.textContent = v.label + (v.recommended ? " ★" : "");
    btn.addEventListener("click", () => {
      useAdvancedRef = false;
      selectedRef = v.ref;
      renderVersions();
      setStatus("version-status", `Selected: ${v.label} (${v.ref})`, "success");
      updateUploadButton();
    });
    container.appendChild(btn);
  });
  container.children[focused]?.focus();
  const v = VERSIONS.find((x) => x.ref === selectedRef);
  if (v && !useAdvancedRef) {
    setStatus("version-status", `Selected: ${v.label} (${v.ref})`, "success");
  }
}

// ─── Device UI ───────────────────────────────────────────────────────────────
function renderDevices() {
  const grid = document.getElementById("device-grid");
  const focused = [...grid.children].indexOf(document.activeElement);
  grid.innerHTML = "";
  DEVICES.forEach((d) => {
    const card = document.createElement("button");
    card.type = "button";
    card.dataset.deviceId = d.id;
    const active = selectedDeviceId === d.id;
    card.className = "act device";
    card.setAttribute("aria-pressed", active);
    card.innerHTML = `
      <span class="detected-badge hidden tag">detected</span>
      <span class="device-icon">${deviceIcon(d.icon)}</span>
      <span class="device-text">
        <span class="device-name">${d.label}</span>
        <span class="device-blurb">${d.blurb}</span>
      </span>
    `;
    card.addEventListener("click", () => selectDevice(d.id, true));
    grid.appendChild(card);
  });
  grid.children[focused]?.focus();
}

function selectDevice(id, userInitiated) {
  selectedDeviceId = id;
  installAnyway = false;
  const device = getSelectedDevice();
  renderDevices();
  if (userInitiated && device) {
    setStatus("device-status", `Selected: ${device.label}`, "success");
  }
  updateDetectionUI();
}

// ─── Connect / disconnect ────────────────────────────────────────────────────
async function handleConnect() {
  const device = getSelectedDevice();
  if (!device) {
    setStatus("connect-status", "⚠ Select a device first.", "warn");
    return;
  }

  document.getElementById("btn-connect").disabled = true;
  deviceRead = false;
  installAnyway = false;
  setStatus("connect-status", "⏳ Connecting…", "info");

  try {
    serial.setOnDisconnect(() => {
      handleDisconnectState();
      setStatus("connect-status", "⚠ Device was unplugged.", "warn");
    });

    await serial.connect(device.baudRate);

    setStatus("connect-status", "⏳ Reading device info…", "info");
    const info = await serial.readDeviceInfo(device.devicePathRoot);
    detectedHubType = info.hubType;
    deviceHubName = info.hubName;
    detectedWandId = info.hubType === "wand" ? await serial.readWandDeviceId(info.root) : null;

    document.getElementById("device-info").classList.remove("hidden");
    document.getElementById("info-type").textContent = info.hubType || "—";
    document.getElementById("info-name").textContent = info.hubName || "—";

    if (device.hubConfig) {
      setStatus("connect-status", "⏳ Detecting board type…", "info");
      try {
        boardInfoRaw = await serial.readBoardInfo();
        boardType = parseDeviceType(boardInfoRaw);
        document.getElementById("board-chip").classList.remove("hidden");
        document.getElementById("info-board").textContent = boardType;
      } catch (e) {
        boardType = null;
        boardInfoRaw = null;
        log(`  ⚠ Board detect failed: ${e.message}`, "warn");
      }
    } else {
      boardType = null;
      boardInfoRaw = null;
      document.getElementById("board-chip").classList.add("hidden");
    }

    document.getElementById("btn-connect").disabled = true;
    document.getElementById("btn-disconnect").disabled = false;

    if (info.hubType) {
      setStatus(
        "connect-status",
        `✅ Connected — ${info.hubName || "unnamed"} (${info.hubType})`,
        "success"
      );
    } else {
      setStatus("connect-status", "✅ Connected", "success");
    }

    deviceRead = true;
    updateDetectionUI();
  } catch (e) {
    setStatus("connect-status", `❌ ${e.message}`, "error");
    document.getElementById("btn-connect").disabled = false;
  }
}

function handleDisconnectState() {
  detectedHubType = null;
  detectedWandId = null;
  deviceHubName = null;
  boardType = null;
  boardInfoRaw = null;
  deviceRead = false;
  installAnyway = false;
  document.getElementById("device-info").classList.add("hidden");
  document.getElementById("btn-connect").disabled = false;
  document.getElementById("btn-disconnect").disabled = true;
  document.getElementById("hub-antenna-panel").classList.add("hidden");
  updateDetectionUI();
}

async function handleDisconnect() {
  await serial.disconnect();
  handleDisconnectState();
  setStatus("connect-status", "Disconnected.", "info");
}

// ─── Upload ──────────────────────────────────────────────────────────────────
async function handleUpload() {
  let device = getSelectedDevice();
  const ref = getActiveRef();
  if (!device || !ref || !serial.isConnected()) return;

  document.getElementById("btn-upload").disabled = true;
  fetchedFiles = {};
  setProgress(0);
  refreshFileList();
  const t0 = performance.now();

  try {
    const localBase = new URLSearchParams(location.search).get("source") === "local" ? "/" : null;
    if (device.jsManifest) {
      // Firmware manifest.js committed beside the firmware (Box, Dial) — the
      // same file list ChatBroadcast's installer uses, fetched at this ref.
      log(`── Manifest ${device.jsManifest} ──`);
      setStatus("upload-status", "⏳ Fetching files…", "info");
      const listed = await fetchJsManifestFiles(REPO, ref, device.jsManifest, device.devicePathRoot, {
        log,
        localBase,
        onProgress: (f) => setStatus("upload-status", `⏳ Fetching ${f}…`, "info"),
      });
      fetchedFiles = listed.files;
      device = { ...device, removeBeforeUpload: listed.removeBeforeUpload };
    } else if (device.repoManifest) {
      // Pre-built list manifest committed in the repo (fetched at the same ref).
      log(`── Manifest ${device.repoManifest} ──`);
      setStatus("upload-status", "⏳ Fetching files…", "info");
      const listed = await fetchListManifestFiles(REPO, ref, device.repoManifest, {
        log,
        localBase,
        onProgress: (f) => setStatus("upload-status", `⏳ Fetching ${f}…`, "info"),
      });
      fetchedFiles = listed.files;
      device = { ...device, removeBeforeUpload: listed.removeBeforeUpload };
    } else {
      setStatus("upload-status", "⏳ Loading manifest…", "info");
      const manifest = await loadManifest(device.manifest);
      log(`── Manifest ${device.manifest}: ${manifest.sources.map((s) => s.repoPath).join(" + ")} ──`);

      setStatus("upload-status", "⏳ Fetching files from GitHub…", "info");
      fetchedFiles = await fetchManifestFiles(REPO, ref, manifest, {
        log,
        onProgress: (f) => setStatus("upload-status", `⏳ Fetching ${f}…`, "info"),
      });
    }

    if (device.hubConfig && fetchedFiles["main.py"]) {
      const hasExternalAntenna =
        document.getElementById("external-antenna").checked;
      fetchedFiles["main.py"] = applyHubMainPyPatches(
        fetchedFiles["main.py"],
        boardType || "C6",
        hasExternalAntenna
      );
      log(`  Patched main.py for board ${boardType || "C6"}`, "dim");
    }

    refreshFileList();
    log(`Fetched ${Object.keys(fetchedFiles).length} file(s).`, "dim");
    setProgress(10);

    if (device.writeHubType) {
      const needsProvision =
        !detectedHubType || detectedHubType !== device.hubTypeValue;
      if (needsProvision) {
        setStatus("upload-status", "⏳ Provisioning hubType.txt…", "info");
        await serial.writeHubType(
          device.hubTypeValue,
          deviceHubName || "",
          device.devicePathRoot
        );
        detectedHubType = device.hubTypeValue;
        document.getElementById("info-type").textContent = device.hubTypeValue;
        log(`  Wrote hubType.txt = "${device.hubTypeValue}"`, "dim");
      }
    }

    const result = await serial.uploadWithRetry(fetchedFiles, device, {
      onProgress: setProgress,
      onStatus: (msg) => setStatus("upload-status", msg, "info"),
    });

    setStatus(
      "upload-status",
      `✅ ${result.total} file(s) uploaded to ${device.label} in ${((performance.now() - t0) / 1000).toFixed(0)} s — rebooted` +
        (device.afterUploadNote ? `. ${device.afterUploadNote}` : ""),
      "success"
    );
    setTimeout(() => setProgress(null), 1000);
  } catch (e) {
    setStatus("upload-status", `❌ ${e.message}`, "error");
    log(`❌ ${e.message}`, "err");
    setProgress(null);
  } finally {
    updateUploadButton();
  }
}

// ─── Init ────────────────────────────────────────────────────────────────────
function init() {
  if (!("serial" in navigator)) {
    document.getElementById("browser-warn").classList.remove("hidden");
    document.getElementById("btn-connect").disabled = true;
  }

  // ?version=<ref>&device=<id> preselects; values not on the page's own lists are ignored.
  const link = new URLSearchParams(location.search);
  const linkVersion = VERSIONS.find((v) => v.ref === link.get("version"));
  const linkDevice = getDeviceById(link.get("device"));
  if (linkVersion) selectedRef = linkVersion.ref;

  renderVersions();
  renderDevices();
  if (linkDevice) selectDevice(linkDevice.id, true);

  document.getElementById("toggle-advanced-version").addEventListener("click", () => {
    const panel = document.getElementById("advanced-version-panel");
    const btn = document.getElementById("toggle-advanced-version");
    const hidden = panel.classList.toggle("hidden");
    btn.textContent = hidden
      ? "▸ Advanced: type a branch or tag"
      : "▾ Advanced: type a branch or tag";
    btn.setAttribute("aria-expanded", !hidden);
    if (!hidden) {
      useAdvancedRef = true;
      renderVersions();
      updateSteps();
    }
  });

  document.getElementById("advanced-version-input").addEventListener("input", () => {
    useAdvancedRef = true;
    renderVersions();
    const ref = document.getElementById("advanced-version-input").value.trim();
    if (ref) setStatus("version-status", `Advanced ref: ${ref}`, "info");
    updateUploadButton();
  });

  document.getElementById("btn-load-branches").addEventListener("click", async () => {
    const sel = document.getElementById("branch-select");
    setStatus("version-status", "⏳ Loading branches…", "info");
    try {
      const names = await listBranchesAndTags(REPO);
      sel.innerHTML = '<option value="">— pick a branch/tag —</option>';
      names.forEach((n) => {
        const opt = document.createElement("option");
        opt.value = n;
        opt.textContent = n;
        sel.appendChild(opt);
      });
      sel.classList.remove("hidden");
      setStatus("version-status", `Loaded ${names.length} branches/tags.`, "success");
    } catch (e) {
      setStatus("version-status", `❌ ${e.message}`, "error");
    }
  });

  document.getElementById("branch-select").addEventListener("change", (e) => {
    if (e.target.value) {
      document.getElementById("advanced-version-input").value = e.target.value;
      useAdvancedRef = true;
      renderVersions();
      setStatus("version-status", `Advanced ref: ${e.target.value}`, "info");
      updateUploadButton();
    }
  });

  document.getElementById("btn-connect").addEventListener("click", handleConnect);
  document.getElementById("btn-disconnect").addEventListener("click", handleDisconnect);
  document.getElementById("btn-upload").addEventListener("click", handleUpload);
  document.getElementById("external-antenna").addEventListener("change", updateUploadButton);
}

init();
