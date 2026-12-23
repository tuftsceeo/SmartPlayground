/**
 * main.js -- App shell. Persistent canvases (source/segmented/preview/grid)
 * are built once and painted imperatively; everything else rebuilds via
 * innerHTML on state changes. See plan §App architecture for the tier
 * rationale (T0-T5) and why color/priority edits get fast local paths.
 */

import { state, setState, onStateChange } from "./state/store.js";
import { doc, resetDoc, releaseSource, overlayToObject, overlayFromObject, pushUndoSnapshot, popUndo, markKept } from "./state/doc.js";

import {
  decodeToWorking,
  decodeUrlToWorking,
  loadSource,
  renderWorking,
  defaultTransform,
} from "./pipeline/decode.js";
import { histogramFills } from "./pipeline/histogram.js";
import { labelMap, computeSegmentStats, buildCoverageBySeg, buildOpaqueCoverage, autoPropose } from "./pipeline/segment.js";
import { buildDecisions, toMapObj, serializeMap } from "./pipeline/mapio.js";
import { rasterize, applyOverlay, cellsWon, effectiveColor } from "./pipeline/raster.js";
import { enforceFloor, iconText, lint } from "./pipeline/emit.js";
import { renderPreview, previewToBlob } from "./pipeline/preview.js";
import { W, H, WORK, DEFAULT_MAX_SEGMENTS, applyProfile } from "./pipeline/constants.js";
import { getProfile, setProfile, profileForHello, listProfiles } from "./pipeline/profiles.js";
import { authoredToDisplay } from "./pipeline/ledDisplay.js";
import { parseIconJson } from "./pipeline/jsonIcon.js";
import { ledSwatchHex, ledDeltaE, JND, isOff } from "./pipeline/ledGamut.js";

import { createTopBar } from "./components/topBar.js";
import { createSimpleTopBar } from "./components/simple/simpleTopBar.js";
import { createSegmentList } from "./components/segmentList.js";
import { createSimpleSegmentList } from "./components/simple/simpleSegmentList.js";
import { createProblemsPanel } from "./components/problemsPanel.js";
import { createDeviceBar } from "./components/deviceBar.js";
import { createSimpleDeviceBar } from "./components/simple/simpleDeviceBar.js";
import { createBrightnessControls } from "./components/previewPane.js";
import { createImportControls } from "./components/sourcePane.js";
import { createToolRow } from "./components/toolRow.js";
import { createDocumentSwatches } from "./components/documentSwatches.js";
import { CropModal } from "./components/cropModal.js";
import { PalettePicker } from "./components/palettePicker.js";
import { showToast } from "./components/toast.js";
// Save/open against ChatBroadcast's named-icon library. See libraryBridge.js:
// the rest of this app does not know it exists.
import { attachLibraryBar, saveToLibrary, onLibraryBackendChange, flatToPixels } from "./libraryBridge.js";
import { DEFAULT_ICONS } from "../../../ChatBroadcast/js/ledicons/defaultIcons.js";
import { createIconMakerApi, attachMessageBridge } from "./api.js";
import { OFF_DUTY } from "./pipeline/ledGamut.js";
import { advancedLayoutHtml } from "./layouts/advancedLayout.js";
import { simpleLayoutHtml } from "./layouts/simpleLayout.js";

import { DeviceLink } from "./device/deviceLink.js";
import { FrameThrottle, suggestSafeIntensity } from "./device/frameThrottle.js";
import { SerialMonitor } from "./components/serialMonitor.js";
import { logInfo, logError } from "./device/serialLog.js";

const GRID_BACKING = 640;

/**
 * Embedded mode: the Maker is running inside a host's panel
 * (`IconEditor/webapp/?embed=1`) rather than as its own page.
 *
 * Reported through the API as `embedded` and nothing more -- this flag does
 * not itself hide anything. It is here so a UI can decide what a panel-sized,
 * host-owned context should show. The case that matters is the hardware plug:
 * ChatBroadcast owns the serial port, so a second link opened from inside its
 * drawer would be two apps contending for one device.
 *
 * Opt-in by query string rather than an iframe check, so nothing changes for
 * anyone who embeds the page without asking for it.
 */
const EMBED = new URLSearchParams(location.search).get("embed") === "1";
if (EMBED) document.body.classList.add("embed");

function downloadText(filename, text, mime) {
  downloadBlob(filename, new Blob([text], { type: mime }));
}

/** Array<[r,g,b]> (256 entries) -> Uint8Array(768), row-major -- the wire frame shape. */
function flattenPixels(pixels) {
  const out = new Uint8Array(768);
  for (let i = 0; i < 256; i++) {
    const [r, g, b] = pixels[i];
    out[i * 3] = r;
    out[i * 3 + 1] = g;
    out[i * 3 + 2] = b;
  }
  return out;
}

function describeTransform(t) {
  if (!t) return "";
  if (t.crop) return `crop ${Math.round(t.crop.width)}×${Math.round(t.crop.height)}`;
  return { contain: "whole image", cover: "fill square", stretch: "stretched" }[t.mode] || t.mode;
}

function downloadBlob(filename, blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

class App {
  constructor() {
    this.root = document.getElementById("root");
    this.painting = false;
    this.device = new DeviceLink();
    this.throttle = new FrameThrottle(this.device);
    this.throttle.setProfile(getProfile());
    this._intensityInFlight = false;
    this._intensityLatest = null;
    this.crop = new CropModal();
    this.palette = new PalettePicker();
    this.monitor = new SerialMonitor({
      onProbe: () => this.probeDevice(),
      onSendRaw: (text) => this.sendRawToDevice(text),
      onRestart: () => this.restartDeviceFirmware(),
      onConnect: () => this.connectDevice(),
      onDisconnect: () => this.disconnectDevice(),
      onInstall: () => this.installDeviceFirmware(),
      onToggleTwelveV: (on) => this.toggleTwelveV(on),
    });
    this.wireDevice();
    this.createCanvases();
    this.buildShell();
    this.applyDrawerVisibility();
    onStateChange(() => this.renderReactive());
    this.renderReactive();
    // The game-library row belongs to embedded (teacher) mode only: standalone
    // there is no open game, and Save writes the repo library instead.
    if (EMBED) this.attachLibrary();
    else this.showDevBadge();
    this.loadFixture("apple").catch((e) => showToast(String(e.message || e), { kind: "error" }));
  }

  /** Wire the game-library row: browse and reopen what has been saved.
   *  Writing to the library is saveIcon()'s job, via the top bar's Save. */
  attachLibrary() {
    onLibraryBackendChange(() => this.library?.refreshList?.());
    this.library = attachLibraryBar(this.root, {
      loadDoc: (name, pixels) => this.loadFromLibrary(name, pixels),
      say: (msg, isError) => showToast(msg, isError ? { kind: "error" } : {}),
    });
  }

  /**
   * Replace the document with an icon from the library.
   *
   * The pixels become the raster and the overlay is dropped, so the grid
   * shows exactly what was stored and every later edit is an overlay on top
   * of it -- the same shape an imported image produces.
   */
  loadFromLibrary(name, pixels) {
    doc.rasterPixels = pixels.map((p) => p.slice());
    doc.overlay.clear();
    doc.undoStack = []; // the last icon's strokes are not this one's to undo
    doc.source = null;
    // A stored icon is a map, not a photo. Without clearing these the panel
    // keeps showing -- and offering to crop -- whichever image happened to be
    // segmented before, which has nothing to do with the icon now open.
    doc.imageData = null;
    setState({
      mode: "exact",
      iconName: name,
      fills: [],
      decisions: [],
      problems: [],
      sourceInfo: null,
      transformLabel: "",
      sourcePath: `library:${name}`,
      // Custom colours belong to the icon they were added for. Every open --
      // New, a saved/library icon, a JSON icon, the API -- comes through here
      // (image import clears them in loadFile).
      customPaletteColors: [],
    });
    this.recomputePixelsFromOverlay();
    markKept();
  }

  /** Back to the pixels as opened or last saved. */
  discardChanges() {
    if (doc.keptPixels) this.loadFromLibrary(state.iconName, doc.keptPixels);
  }

  // ── device wiring ───────────────────────────────────────────────────
  // Connection is event-driven, not request/reply -- see deviceLink.js's
  // docstring. connect() only opens the port; whether icon_server.py is
  // actually running is reported later, asynchronously, via 'hello'
  // (mirrors Live_Page/WebApp2's mpy/hub_serial.py + main.py "ready"
  // handshake pattern -- never block the UI on a synchronous probe that
  // can race a device reset).
  wireDevice() {
    this.device.on("hello", (info) => {
      setState({ deviceRunning: true, deviceCapabilities: this.device.capabilities });
      // The board reports its own geometry, so connecting one generally
      // selects the right profile without the user choosing.
      const match = profileForHello(info);
      if (match && match.id !== getProfile().id) {
        logInfo(`device reports ${info.w}x${info.h} -- switching profile to ${match.label}`);
        this.changeProfile(match.id);
      }
      this.refreshDeviceIcons();
    });
    this.device.on("heartbeat", (obj) => setState({ deviceMemFree: obj.mem }));
    this.device.on("fatal", (obj) => showToast(`device error: ${obj.msg}`, { kind: "error" }));
    this.device.on("bye", () =>
      setState({ deviceRunning: false, devicePushEnabled: false, deviceAtRepl: true })
    );
    // Board parked at the MicroPython prompt: firmware isn't running, so it
    // will only echo commands. deviceLink attempts one automatic restart;
    // the UI shows a manual button either way.
    this.device.on("repl", () => setState({ deviceRunning: false, devicePushEnabled: false, deviceAtRepl: true }));
    this.device.on("hello", () => setState({ deviceAtRepl: false }));
    this.device.on("error", (obj) => {
      if (obj.code) showToast(`device: ${obj.code}`, { kind: "error" });
    });
  }

  async connectDevice() {
    try {
      await this.device.connect();
      // deviceRunning stays false until 'hello' actually arrives (wireDevice
      // above) -- could be near-instant (device reset on connect) or take a
      // few seconds (already running, answering the proactive probe).
      setState({ deviceConnected: true, deviceRunning: false });
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  async installDeviceFirmware() {
    setState({ deviceInstalling: true, deviceInstallProgress: null });
    try {
      await this.device.installFirmware((progress) => setState({ deviceInstallProgress: progress }));
      // deviceRunning flips via the 'hello' listener once the freshly
      // rebooted firmware announces itself -- just clear the progress UI here.
      setState({ deviceInstalling: false, deviceInstallProgress: null });
      showToast("Firmware installed", { kind: "success" });
    } catch (e) {
      setState({ deviceInstalling: false, deviceInstallProgress: null });
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  async restartDeviceFirmware() {
    if (!this.device.isConnected()) {
      logError("Restart: not connected -- click 'Connect device' first.");
      return;
    }
    setState({ deviceRestarting: true });
    try {
      const ok = await this.device.restartFirmware();
      setState({ deviceRestarting: false });
      showToast(ok ? "Firmware restarted" : "No response after restart -- see Serial Monitor", {
        kind: ok ? "success" : "error",
      });
    } catch (e) {
      setState({ deviceRestarting: false });
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  /**
   * Switch target hardware. Geometry constants are live bindings, but
   * nothing recomputes on its own: the persistent canvases are sized in
   * WORK/grid units and the pipeline has to re-run from the decoded source.
   */
  changeProfile(id) {
    const p = setProfile(id);
    applyProfile(p);
    this.throttle.setProfile(p);
    this.palette.invalidate();

    // Persistent canvases were sized for the old profile.
    for (const c of [this.sourceCanvas, this.segmentedCanvas]) {
      c.width = WORK;
      c.height = WORK;
    }
    this.resizeGridCanvas();

    setState({ profileId: p.id, maxSegments: p.maxSegments });

    if (doc.source) {
      doc.transform = doc.transform || defaultTransform(doc.source);
      const { imageData } = renderWorking(doc.source, doc.transform);
      this.applyLoad(imageData, null, p.maxSegments, state.iconName, state.sourcePath);
    } else {
      this.loadFixture("apple").catch((e) => showToast(String(e.message || e), { kind: "error" }));
    }
  }

  async probeDevice() {
    if (!this.device.isConnected()) {
      logError("Probe: not connected -- click 'Connect device' first.");
      return;
    }
    try {
      await this.device.probe();
    } catch (e) {
      logError(`probe failed: ${e.message}`);
    }
  }

  async sendRawToDevice(text) {
    if (!this.device.isConnected()) {
      logError("Send: not connected -- click 'Connect device' first.");
      return;
    }
    try {
      await this.device.sendRaw(text);
    } catch (e) {
      logError(`send failed: ${e.message}`);
    }
  }

  async disconnectDevice() {
    await this.device.disconnect();
    setState({
      deviceConnected: false,
      deviceRunning: false,
      devicePushEnabled: false,
      deviceCapabilities: { liveFrames: false, fileOps: false },
      deviceIcons: [],
      deviceLastRefusal: null,
      deviceLastCurrentMa: null,
    });
  }

  toggleLivePush(on) {
    setState({ devicePushEnabled: on, deviceLastRefusal: null });
    if (on) this.maybePushLiveFrame(true);
  }

  toggleTwelveV(on) {
    this.throttle.setTwelveVMode(on);
    setState({ deviceTwelveV: on, deviceLastRefusal: null });
  }

  async refreshDeviceIcons() {
    try {
      const list = await this.device.listIcons();
      setState({ deviceIcons: list });
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  async loadFromDevice(name) {
    try {
      // Ask the device to draw it (so what you're editing matches what's
      // shown), then pull it in as an overlay-only "imported" document --
      // there's no source PNG for an on-device icon, only its 256 pixels.
      await this.device.showIcon(name);
      showToast(`showing ${name} on the device`, { kind: "success" });
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  async deleteFromDevice(name) {
    try {
      await this.device.deleteIcon(name);
      this.refreshDeviceIcons();
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  async saveCurrentToDevice() {
    if (!doc.pixels) return;
    try {
      const frame = flattenPixels(doc.pixels);
      await this.device.saveIcon(state.iconName || "icon", frame, { overwrite: true });
      showToast(`saved ${state.iconName} to device`, { kind: "success" });
      this.refreshDeviceIcons();
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
    }
  }

  /**
   * Save the icon where it is actually useful, from one button.
   *
   * The Maker has three export paths -- a .json segment map, a downloaded
   * .py, and a push over USB -- and a fourth destination that matters more
   * than any of them here: ChatBroadcast's named-icon library, which is what
   * lets a generated display game refer to the picture BY NAME and what the
   * send path pushes to the Box. Downloading a .py leaves the icon in the
   * teacher's downloads folder, where nothing reads it.
   *
   * So Save writes the library always, and the device too when one is
   * attached, and says which. The .py, the map and the preview stay
   * available under Export for the cases that want a file.
   */
  async saveIcon() {
    if (!doc.pixels) {
      showToast("Nothing to save yet -- import or open an icon first.", { kind: "error" });
      return;
    }
    if (!EMBED) return this.saveToRepo();
    let saved;
    try {
      saved = saveToLibrary(state.iconName, doc.pixels);
    } catch (e) {
      showToast(String(e.message || e), { kind: "error" });
      return;
    }
    markKept();
    this.library?.refreshList?.(saved);

    // Embedded, saving means "into the open game" and stops there: the only
    // route to hardware is the host's own Send to Box/Dial, which writes the
    // game's icons under /flash/games/<slug>_icons/ and never to a wand.
    if (EMBED || !state.deviceRunning) {
      showToast(`saved ${saved} to the game library`, { kind: "success" });
      return;
    }
    // The library save already happened, so a device failure is reported as
    // exactly that rather than as "save failed".
    try {
      await this.device.saveIcon(saved, flattenPixels(doc.pixels), { overwrite: true });
      this.refreshDeviceIcons();
      showToast(`saved ${saved} to the game library and the device`, { kind: "success" });
    } catch (e) {
      showToast(`saved ${saved} to the game library, but the device refused it: `
                + String(e.message || e), { kind: "error" });
    }
  }

  /** Standalone (dev) mode's top-left label, so the two modes can't be confused. */
  showDevBadge() {
    const b = document.createElement("div");
    b.className = "dev-badge";
    b.textContent = "Icon library (dev)";
    b.title = "Save writes Stations/IconDisplay/icons/ and regenerates defaultIcons.js (via serve.py)";
    document.body.appendChild(b);
  }

  /**
   * Dev-mode Save: write the icon into the repo library
   * (Stations/IconDisplay/icons/<name>.py), which serve.py follows with
   * sync_icons.py so ChatBroadcast's defaultIcons.js -- the samples overlay
   * and the starter library -- picks it up. Then the device too, when one is
   * running. An existing icon is only replaced after a confirm: the library
   * holds hand-redrawn icons.
   *
   * Not served by serve.py (no /api/icon): falls back to downloading the .py.
   */
  async saveToRepo() {
    const name = String(state.iconName || "").trim().toLowerCase().replace(/[^a-z0-9_]+/g, "_");
    if (!name) {
      showToast("Name the icon before saving.", { kind: "error" });
      return;
    }
    const text = iconText(doc.pixels, "Generated by Icon Maker (web) from " + (state.sourcePath || "an imported image"));
    const post = (overwrite) => fetch("/api/icon", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, text, overwrite }),
    });
    let res;
    try {
      res = await post(false);
      if (res.status === 409) {
        if (!confirm(`"${name}" is already in the icon library. Replace it?`)) return;
        res = await post(true);
      }
    } catch (e) {
      res = null;
    }
    if (!res || res.status === 404 || res.status === 501) {
      this.exportIcon();
      showToast("Not served by IconEditor/serve.py, so the .py was downloaded instead. Copy it into Stations/IconDisplay/icons/ and run ChatBroadcast/tools/sync_icons.py.", { kind: "error" });
      return;
    }
    const reply = await res.json().catch(() => ({}));
    if (!res.ok) {
      showToast(`Library save failed: ${reply.error || res.status}`, { kind: "error" });
      return;
    }
    markKept();
    let where = `saved ${name} to the icon library`;
    if (state.deviceRunning) {
      try {
        await this.device.saveIcon(name, flattenPixels(doc.pixels), { overwrite: true });
        this.refreshDeviceIcons();
        where += " and the device";
      } catch (e) {
        showToast(`${where}, but the device refused it: ${e.message || e}`, { kind: "error" });
        return;
      }
    }
    showToast(where, { kind: "success" });
  }

  // ── live push ───────────────────────────────────────────────────────
  maybePushLiveFrame(force = false) {
    if (!doc.pixels) return;
    if (!state.deviceRunning || !state.devicePushEnabled) return;
    if (!this.device.capabilities.liveFrames) return;
    const authored = flattenPixels(doc.pixels);
    const scaled = authored.map((c) => Math.trunc(c * state.intensity));
    const result = this.throttle.request(authored, scaled);
    if (result.refused) {
      const now = Date.now();
      if (force || !this._lastRefusalToast || now - this._lastRefusalToast > 3000) {
        this._lastRefusalToast = now;
        setState({
          deviceLastRefusal: {
            estimatedMa: result.estimatedMa,
            ceilingMa: result.ceilingMa,
            suggestedIntensity: suggestSafeIntensity(authored, result.ceilingMa, state.intensity),
          },
        });
      }
    } else {
      setState({ deviceLastCurrentMa: result.estimatedMa, deviceLastRefusal: null });
    }
  }

  applySuggestedIntensity(v) {
    this.commitIntensity(v);
    setState({ deviceLastRefusal: null });
  }

  flashAnyway() {
    if (!doc.pixels) return;
    const authored = flattenPixels(doc.pixels);
    this.throttle.flashAnyway(authored, null);
  }

  pushIntensityToDevice(v) {
    if (!state.deviceRunning || !this.device.capabilities.liveFrames) return;
    if (this._intensityInFlight) {
      this._intensityLatest = v;
      return;
    }
    this._intensityInFlight = true;
    this.device
      .setIntensity(v)
      .catch(() => {})
      .finally(() => {
        this._intensityInFlight = false;
        if (this._intensityLatest !== null && this._intensityLatest !== v) {
          const next = this._intensityLatest;
          this._intensityLatest = null;
          this.pushIntensityToDevice(next);
        } else {
          this._intensityLatest = null;
        }
      });
  }

  // ── shell: layout rebuilds on mode switch; canvases persist ─────────────
  createCanvases() {
    this.sourceCanvas = document.createElement("canvas");
    this.sourceCanvas.id = "sourceCanvas";
    this.sourceCanvas.className = "pixelated canvas-source";
    this.sourceCanvas.width = WORK;
    this.sourceCanvas.height = WORK;

    this.segmentedCanvas = document.createElement("canvas");
    this.segmentedCanvas.id = "segmentedCanvas";
    this.segmentedCanvas.className = "pixelated";
    this.segmentedCanvas.width = WORK;
    this.segmentedCanvas.height = WORK;

    this.previewCanvas = document.createElement("canvas");
    this.previewCanvas.id = "previewCanvas";
    this.previewCanvas.className = "pixelated canvas-preview";
    this.previewCanvas.width = 384;
    this.previewCanvas.height = 384;

    this.gridCanvas = document.createElement("canvas");
    this.gridCanvas.id = "gridCanvas";
    this.gridCanvas.className = "pixelated";
    this.resizeGridCanvas();

    this.wireGridCanvas();
  }

  resizeGridCanvas() {
    this.gridCanvas.width = GRID_BACKING;
    this.gridCanvas.height = GRID_BACKING;
  }

  buildShell() {
    const html = state.uiMode === "simple" ? simpleLayoutHtml() : advancedLayoutHtml();
    this.root.innerHTML = html;

    this.topBarMount = this.root.querySelector("#topBarMount");
    this.importMount = this.root.querySelector("#importMount");
    this.toolRowMount = this.root.querySelector("#toolRowMount");
    this.paletteMount = this.root.querySelector("#paletteMount");
    this.segmentListMount = this.root.querySelector("#segmentListMount");
    this.brightnessMount = this.root.querySelector("#brightnessMount");
    this.gridControlsMount = this.root.querySelector("#gridControlsMount");
    this.problemsMount = this.root.querySelector("#problemsMount");
    this.deviceMount = this.root.querySelector("#deviceMount");
    this.hwDrawerMount = this.root.querySelector("#hwDrawerMount");

    this.adoptCanvases();
    this.wireDrawerToggles();
    if (state.uiMode === "advanced") {
      this.monitor?.mount(this.hwDrawerMount);
    }
  }

  wireDrawerToggles() {
    this.root.querySelector("#adjustDrawerToggle")?.addEventListener("click", () => {
      setState({ showAdjust: !state.showAdjust });
    });
    this.root.querySelector("#hwDrawerToggle")?.addEventListener("click", () => {
      setState({ hwDrawerOpen: !state.hwDrawerOpen });
    });
  }

  adoptCanvases() {
    this.root.querySelector('[data-canvas-slot="source"]')?.appendChild(this.sourceCanvas);
    this.root.querySelector('[data-canvas-slot="segmented"]')?.appendChild(this.segmentedCanvas);
    this.root.querySelector('[data-canvas-slot="preview"]')?.appendChild(this.previewCanvas);
    this.root.querySelector('[data-canvas-slot="grid"]')?.appendChild(this.gridCanvas);
  }

  setUiMode(next) {
    if (next === state.uiMode) return;
    if (this.crop.el) return;
    if (EMBED) return; // ChatBroadcast's editor stays in simple mode
    localStorage.setItem("iconmaker.uiMode", next);
    state.uiMode = next;
    state.devicePanelOpen = false;
    this.palette.close();
    this.buildShell();
    this.renderReactive();
    this.applyDrawerVisibility();
    this.paintAll();
  }

  applyDrawerVisibility() {
    const adjustBody = this.root?.querySelector("#adjustDrawerBody");
    const adjustWrap = this.root?.querySelector(".adjust-chevron-wrap");
    if (adjustBody) {
      adjustBody.classList.toggle("hidden", !state.showAdjust);
    }
    if (adjustWrap) {
      adjustWrap.innerHTML = `<i data-lucide="${state.showAdjust ? "chevron-up" : "chevron-down"}" class="w-4 h-4"></i>`;
    }

    const hwMount = this.hwDrawerMount;
    const hwWrap = this.root?.querySelector(".hw-chevron-wrap");
    const showHw = state.uiMode === "advanced" && state.hwDrawerOpen;
    if (hwMount) {
      hwMount.classList.toggle("hidden", !showHw);
    }
    if (hwWrap) {
      hwWrap.innerHTML = `<i data-lucide="${showHw ? "chevron-down" : "chevron-right"}" class="w-3.5 h-3.5"></i>`;
    }
    this.monitor?.setOpen(showHw);
    document.body.style.paddingBottom = "";
  }

  confirmNewIcon() {
    if (!confirm("Clear the current icon and start fresh with the apple sample?")) return;
    this.loadFixture("apple").catch((e) => showToast(String(e.message || e), { kind: "error" }));
  }

  // ── reactive panels: rebuilt on every setState ─────────────────────────
  renderReactive() {
    const simple = state.uiMode === "simple";
    const cropOpen = !!this.crop.el;
    const brushPalette = (anchor) =>
      this.palette.open(anchor, state.brushColor, state.intensity, (duty) => {
        setState({ brushColor: duty, activeTool: "pencil" });
        this.addCustomPaletteColor(duty);
      });
    const segmentPalette = (i, anchor) =>
      this.palette.open(anchor, state.decisions[i]?.color, state.intensity, (duty) =>
        this.commitDecisionPatch(i, { color: duty })
      );

    const fileOpen = (file) => {
      if (file instanceof File) {
        this.loadFile(file).catch((e) => showToast(String(e.message || e), { kind: "error" }));
      }
    };

    const canUndo = doc.undoStack.length > 0;

    this.topBarMount.innerHTML = "";
    this.topBarMount.appendChild(
      simple
        ? createSimpleTopBar(state, {
            onMaxSegmentsChange: (n) => this.changeMaxSegments(n),
            onExportIcon: () => this.exportIcon(),
            onProfileChange: (id) => this.changeProfile(id),
            onIconNameChange: (name) => setState({ iconName: name }),
            onUiModeChange: (mode) => this.setUiMode(mode),
            onNew: () => this.confirmNewIcon(),
            onOpen: fileOpen,
            onSave: () => this.saveIcon(),
            onSaveMap: () => this.exportMap(),
            onToggleAdjust: () => setState({ showAdjust: !state.showAdjust }),
            onUndo: () => this.undo(),
            canUndo,
            cropOpen,
          })
        : createTopBar(state, {
            onMaxSegmentsChange: (n) => this.changeMaxSegments(n),
            onSave: () => this.saveIcon(),
            onSaveMap: () => this.exportMap(),
            onExportIcon: () => this.exportIcon(),
            onDownloadPreview: () => this.exportPreview(),
            onProfileChange: (id) => this.changeProfile(id),
            onLoadFixture: (name) => this.loadFixture(name).catch((e) => showToast(String(e.message || e), { kind: "error" })),
            onUiModeChange: (mode) => this.setUiMode(mode),
            onNew: () => this.confirmNewIcon(),
            onOpen: fileOpen,
            onToggleAdjust: () => setState({ showAdjust: !state.showAdjust }),
            onUndo: () => this.undo(),
            canUndo,
            cropOpen,
          })
    );

    // Advanced top bar name input → iconName
    this.topBarMount.querySelector("#iconNameInput")?.addEventListener("change", (e) => {
      const name = e.target.value.trim().replace(/[^a-z0-9_]+/gi, "_").toLowerCase();
      if (name) {
        e.target.value = name;
        setState({ iconName: name });
      }
    });

    this.importMount.innerHTML = "";
    this.importMount.appendChild(
      createImportControls(state, {
        onFilePicked: (file) => this.loadFile(file).catch((e) => showToast(String(e.message || e), { kind: "error" })),
        onOpenCrop: () => this.openCropTool(),
        onLoadFixture: (name) => this.loadFixture(name).catch((e) => showToast(String(e.message || e), { kind: "error" })),
      })
    );

    if (this.toolRowMount) {
      this.toolRowMount.innerHTML = "";
      this.toolRowMount.appendChild(
        createToolRow(state, {
          onToolChange: (tool) => setState({ activeTool: tool }),
          onOpenBrushPalette: brushPalette,
        })
      );
    }

    if (this.paletteMount) {
      this.paletteMount.innerHTML = "";
      this.paletteMount.appendChild(
        createDocumentSwatches(state, {
          onPick: (duty) => setState({ brushColor: duty, activeTool: "pencil" }),
          onAddColor: brushPalette,
        })
      );
    }

    this.segmentListMount.innerHTML = "";
    this.segmentListMount.appendChild(
      simple
        ? createSimpleSegmentList(state, {
            onRoleChange: (i, role) => this.onRoleChange(i, role),
            onOpenPalette: segmentPalette,
          })
        : createSegmentList(state, {
            onRoleChange: (i, role) => this.onRoleChange(i, role),
            onMergeChange: (i, target) => this.commitDecisionPatch(i, { merge_into: target }),
            onOpenPalette: segmentPalette,
            onPriorityInput: (i, val) => this.livePriorityInput(i, val),
            onPriorityCommit: (i, val) => this.commitDecisionPatch(i, { priority: val }),
          })
    );
    this.segmentListMount.querySelector("#drawerSegSlider")?.addEventListener("change", (e) => {
      this.changeMaxSegments(Number(e.target.value));
    });

    this.brightnessMount.innerHTML = "";
    this.brightnessMount.appendChild(
      createBrightnessControls(state, {
        onIntensityInput: (v) => this.liveIntensityInput(v),
        onIntensityCommit: (v) => this.commitIntensity(v),
      })
    );

    // Legacy hidden mount kept for layout id compatibility
    if (this.gridControlsMount) this.gridControlsMount.innerHTML = "";

    if (this.problemsMount) {
      this.problemsMount.innerHTML = "";
      this.problemsMount.appendChild(createProblemsPanel(state));
    }

    this.deviceMount.innerHTML = "";
    // Embedded, the host owns the serial port -- see EMBED above. No plug.
    if (!EMBED) this.deviceMount.appendChild(
      simple
        ? createSimpleDeviceBar(state, {
            onTogglePanel: () => setState({ devicePanelOpen: !state.devicePanelOpen }),
            onConnect: () => this.connectDevice(),
            onDisconnect: () => this.disconnectDevice(),
            onToggleLivePush: (on) => this.toggleLivePush(on),
            onRefreshIcons: () => this.refreshDeviceIcons(),
            onLoadFromDevice: (name) => this.loadFromDevice(name),
            onDeleteFromDevice: (name) => this.deleteFromDevice(name),
            onSaveToDevice: () => this.saveCurrentToDevice(),
            onApplySuggestedIntensity: (v) => this.applySuggestedIntensity(v),
          })
        : createDeviceBar(state, {
            onTogglePanel: () => setState({ devicePanelOpen: !state.devicePanelOpen }),
            onConnect: () => this.connectDevice(),
            onInstall: () => this.installDeviceFirmware(),
            onRestart: () => this.restartDeviceFirmware(),
            onDisconnect: () => this.disconnectDevice(),
            onToggleLivePush: (on) => this.toggleLivePush(on),
            onToggleTwelveV: (on) => this.toggleTwelveV(on),
            onRefreshIcons: () => this.refreshDeviceIcons(),
            onLoadFromDevice: (name) => this.loadFromDevice(name),
            onDeleteFromDevice: (name) => this.deleteFromDevice(name),
            onSaveToDevice: () => this.saveCurrentToDevice(),
            onApplySuggestedIntensity: (v) => this.applySuggestedIntensity(v),
            onFlashAnyway: () => this.flashAnyway(),
          })
    );

    this.monitor?.setDeviceState({
      connected: state.deviceConnected,
      running: state.deviceRunning,
      atRepl: state.deviceAtRepl,
    });
    const profile = getProfile();
    this.monitor?.setPowerState({
      twelveV: state.deviceTwelveV,
      currentMa: state.deviceLastCurrentMa,
      ceilingMa: state.deviceTwelveV ? profile.ceiling12vMa : profile.ceilingMa,
    });

    document.body.classList.toggle("no-source", !state.sourceInfo);
    this.applyDrawerVisibility();
    window.lucide?.createIcons?.();
  }

  // ── tiers ───────────────────────────────────────────────────────────
  runTier2(maxSegments) {
    const { fills, mode } = histogramFills(doc.imageData, { maxSegments });
    const nSegs = fills.length;
    const labels = labelMap(doc.imageData, fills);
    const stats = computeSegmentStats(labels, nSegs);
    doc.labels = labels;
    doc.coverageBySeg = buildCoverageBySeg(stats.covCounts, nSegs);
    doc.opaqueCoverage = buildOpaqueCoverage(stats.opaqueCounts);
    doc.ringMatch = stats.ringMatch;
    doc.ringTotal = stats.ringTotal;
    doc.bgMatch = stats.bgMatch;
    return { fills, mode, nSegs };
  }

  runTier4() {
    const { winner, pixels: rasterPixels } = rasterize(doc.coverageBySeg, state.decisions);
    doc.winner = winner;
    doc.rasterPixels = rasterPixels;
    const overlaid = applyOverlay(rasterPixels, doc.overlay);
    doc.pixels = enforceFloor(overlaid);
  }

  runTier5() {
    const won = cellsWon(doc.coverageBySeg, state.decisions);
    const problems = lint(doc.pixels, state.fills, state.decisions, won, state.intensity);
    return { won, problems };
  }

  /** Color-only fast path: doesn't touch winner-take-all, just re-maps winner->color. */
  rebuildPixelsFromWinner() {
    const pixels = new Array(W * H);
    for (let c = 0; c < W * H; c++) {
      const seg = doc.winner[c];
      pixels[c] = seg === -1 ? [0, 0, 0] : effectiveColor(state.decisions, seg) || [0, 0, 0];
    }
    doc.rasterPixels = pixels;
    const overlaid = applyOverlay(pixels, doc.overlay);
    doc.pixels = enforceFloor(overlaid);
  }

  // ── load / resegment ────────────────────────────────────────────────
  /** Open a saved device icon (defaultIcons.js, from IconDisplay/icons/).
   *  The source photos in assets/ are never reconverted: they predate the
   *  current designs and the measured white. */
  async loadFixture(name) {
    const flat = DEFAULT_ICONS[name];
    if (!flat) throw new Error(`No saved icon named "${name}".`);
    releaseSource();
    this.loadFromLibrary(name, flatToPixels(flat));
  }

  /** Open a rows+pal JSON icon pixel-for-pixel (no segmentation). See pipeline/jsonIcon.js. */
  async loadJsonFile(file) {
    const parsed = parseIconJson(await file.text());
    let id = null;
    if (parsed.multi) {
      id = window.prompt(`${file.name} holds ${parsed.ids.length} icons. Open which id?\n(${parsed.ids.slice(0, 8).join(", ")}, ...)`, parsed.ids[0]);
      if (id === null) return;
      id = id.trim();
    }
    const icon = parsed.get(id || undefined);
    if (icon.w !== W || icon.h !== H) {
      const target = listProfiles().find((p) => p.w === icon.w && p.h === icon.h);
      if (!target) throw new Error(`No hardware profile is ${icon.w}x${icon.h}.`);
      this.changeProfile(target.id);
    }
    releaseSource();
    const base = file.name.replace(/\.[^.]+$/, "");
    const name = (icon.id || base).replace(/[^a-z0-9_]+/gi, "_").toLowerCase();
    this.loadFromLibrary(name, icon.pixels);
    showToast(`Opened ${name} from JSON (${icon.w}x${icon.h})`, { kind: "success" });
  }

  async loadFile(file) {
    if (/\.json$/i.test(file.name) || file.type === "application/json") return this.loadJsonFile(file);
    setState({ loading: true, statusText: `loading ${file.name}…`, customPaletteColors: [] });
    releaseSource();
    const source = await loadSource(file);
    doc.source = source;
    const name = file.name.replace(/\.[^.]+$/, "").replace(/[^a-z0-9_]+/gi, "_").toLowerCase();

    // A non-square import has to be framed somehow; open the crop tool right
    // away rather than silently letterboxing and letting the user discover it.
    const needsFraming = source.width !== source.height;
    const xform = defaultTransform(source);
    if (needsFraming) {
      xform.mode = "cover"; // sensible starting point the dialog can override
    }
    doc.transform = xform;
    const { imageData } = renderWorking(source, xform);
    this.applyLoad(imageData, null, DEFAULT_MAX_SEGMENTS, name, null);
    markKept();

    if (needsFraming) this.openCropTool();
  }

  /** Re-frame the already-decoded source; re-runs the pipeline on Apply. */
  openCropTool() {
    if (!doc.source) {
      showToast("Load an image first", { kind: "error" });
      return;
    }
    this.crop.open(doc.source, doc.transform || defaultTransform(doc.source), (xform) => {
      doc.transform = xform;
      const { imageData } = renderWorking(doc.source, xform);
      // Keep the current decisions/overlay across a re-crop where possible:
      // segment RGB keys often survive a reframing of the same artwork.
      const pseudoMap = state.mode
        ? toMapObj(state.sourcePath, state.fills, state.decisions, overlayToObject(doc.overlay), state.intensity, state.maxSegments, false)
        : null;
      this.applyLoad(imageData, pseudoMap, state.maxSegments, state.iconName, state.sourcePath);
    });
  }

  changeMaxSegments(n) {
    if (!doc.imageData) return;
    const pseudoMap = toMapObj(state.sourcePath, state.fills, state.decisions, overlayToObject(doc.overlay), state.intensity, n, false);
    this.applyLoad(doc.imageData, pseudoMap, n, state.iconName, state.sourcePath);
  }

  applyLoad(imageData, existingMap, maxSegmentsOverride, name, sourcePath) {
    resetDoc();
    doc.imageData = imageData;
    doc.existingMap = existingMap;
    const maxSegments = maxSegmentsOverride ?? existingMap?.max_segments ?? DEFAULT_MAX_SEGMENTS;

    const { fills, mode, nSegs } = this.runTier2(maxSegments);
    const proposed = autoPropose(fills, nSegs, doc.ringMatch, doc.ringTotal, doc.bgMatch);
    const { decisions, overlay, intensity } = buildDecisions(fills, proposed, existingMap);
    doc.overlay = overlayFromObject(overlay);

    state.fills = fills;
    state.decisions = decisions;
    this.runTier4();
    const { won, problems } = this.runTier5();

    setState({
      iconName: name,
      sourcePath,
      mode,
      maxSegments,
      intensity,
      fills,
      decisions,
      cellsWon: won,
      problems,
      loading: false,
      loadError: null,
      statusText: `loaded ${name}`,
      sourceInfo: doc.source ? { width: doc.source.width, height: doc.source.height } : null,
      transformLabel: describeTransform(doc.transform),
    });
    this.paintAll();
  }

  // ── decision edits ──────────────────────────────────────────────────
  onRoleChange(i, role) {
    const d = state.decisions[i];
    const patch = { role };
    if (role === "color" && !d.color) patch.color = state.fills[i].rgb.slice();
    if (role === "merge" && (d.merge_into === undefined || d.merge_into === i)) {
      patch.merge_into = i === 0 ? (state.fills.length > 1 ? 1 : 0) : 0;
    }
    this.commitDecisionPatch(i, patch);
  }

  commitDecisionPatch(i, patch) {
    state.decisions[i] = { ...state.decisions[i], ...patch };
    this.runTier4();
    const { won, problems } = this.runTier5();
    setState({ decisions: state.decisions, cellsWon: won, problems });
    this.paintAll();
  }

  liveColorInput(i, rgb) {
    state.decisions[i] = { ...state.decisions[i], color: rgb };
    this.rebuildPixelsFromWinner();
    this.refreshOutputs();
  }

  livePriorityInput(i, val) {
    state.decisions[i] = { ...state.decisions[i], priority: val };
    this.runTier4();
    this.refreshOutputs();
  }

  liveIntensityInput(v) {
    state.intensity = v;
    this.paintPreview();
    this.pushIntensityToDevice(v);
    this.maybePushLiveFrame(); // re-check the power gate at the new brightness
  }

  commitIntensity(v) {
    state.intensity = v;
    this.palette.invalidate(); // fewer colours are distinguishable when dimmer
    const { problems } = this.runTier5();
    setState({ intensity: v, problems });
    this.pushIntensityToDevice(v);
  }

  /** Repaint preview+grid and push a live frame if the device link is armed. */
  refreshOutputs() {
    this.paintPreview();
    this.paintGrid();
    this.maybePushLiveFrame();
  }

  // ── grid painting ───────────────────────────────────────────────────
  applyTool(idx) {
    const t = state.activeTool;
    if (t === "revert") doc.overlay.delete(idx);
    else if (t === "eraser") doc.overlay.set(idx, OFF_DUTY.slice());
    else doc.overlay.set(idx, state.brushColor.slice());
    this.recomputePixelsFromOverlay();
  }

  wireGridCanvas() {
    const canvas = this.gridCanvas;
    const cellAt = (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = ((e.clientX - rect.left) / rect.width) * W;
      const y = ((e.clientY - rect.top) / rect.height) * H;
      const col = Math.max(0, Math.min(W - 1, Math.floor(x)));
      const row = Math.max(0, Math.min(H - 1, Math.floor(y)));
      return row * W + col;
    };

    canvas.addEventListener("mousedown", (e) => {
      if (!doc.pixels) return;
      this.painting = true;
      pushUndoSnapshot();
      this.applyTool(cellAt(e));
    });
    canvas.addEventListener("mousemove", (e) => {
      if (!this.painting || !doc.pixels) return;
      this.applyTool(cellAt(e));
    });
    window.addEventListener("mouseup", () => {
      if (this.painting) {
        this.painting = false;
        const { problems } = this.runTier5();
        setState({ problems });
      }
    });
    canvas.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      if (!doc.pixels) return;
      pushUndoSnapshot();
      doc.overlay.delete(cellAt(e));
      this.recomputePixelsFromOverlay();
      const { problems } = this.runTier5();
      setState({ problems });
    });
  }

  recomputePixelsFromOverlay() {
    const overlaid = applyOverlay(doc.rasterPixels, doc.overlay);
    doc.pixels = enforceFloor(overlaid);
    this.refreshOutputs();
  }

  undo() {
    if (!popUndo()) return;
    this.recomputePixelsFromOverlay();
    const { problems } = this.runTier5();
    setState({ problems });
  }

  /** Persist a brush-picked colour into the Palette panel. Exact-match dedup
   *  only: a deliberately chosen colour stays, however close to another. */
  addCustomPaletteColor(duty) {
    if (!duty || isOff(duty)) return;
    const list = state.customPaletteColors || [];
    const dup = list.some((c) => c[0] === duty[0] && c[1] === duty[1] && c[2] === duty[2]);
    if (dup) return;
    setState({ customPaletteColors: [...list, duty.slice()] });
  }

  // ── canvas painting ─────────────────────────────────────────────────
  paintAll() {
    this.paintSource();
    this.paintSegmented();
    this.paintPreview();
    this.paintGrid();
    this.maybePushLiveFrame();
  }

  paintSource() {
    const ctx = this.sourceCanvas.getContext("2d");
    if (!doc.imageData) {
      ctx.clearRect(0, 0, WORK, WORK);
      return;
    }
    ctx.putImageData(doc.imageData, 0, 0);
  }

  paintSegmented() {
    const ctx = this.segmentedCanvas.getContext("2d");
    if (!doc.labels || !doc.imageData) {
      ctx.clearRect(0, 0, WORK, WORK);
      return;
    }
    const { data } = doc.imageData;
    const out = new Uint8ClampedArray(WORK * WORK * 4);
    // Paint each segment in its OWN source colour, not an arbitrary per-index
    // debug swatch. With many near-identical segments the swatch version gave
    // adjacent pixels wildly different colours, rendering a flat region as
    // multicoloured confetti that looked like a pipeline failure when the
    // underlying output was fine. Source colours make genuine mis-segmentation
    // visible instead of hiding it in noise.
    const segRgb = state.fills.map((f) => f.rgb);
    for (let i = 0; i < WORK * WORK; i++) {
      const lbl = doc.labels[i];
      const o = i * 4;
      if (lbl === -1) continue; // stays transparent
      const rgb = segRgb[lbl] || [255, 0, 255]; // magenta = label with no fill (a bug)
      out[o] = rgb[0];
      out[o + 1] = rgb[1];
      out[o + 2] = rgb[2];
      out[o + 3] = data[o + 3];
    }
    ctx.putImageData(new ImageData(out, WORK, WORK), 0, 0);
  }

  paintPreview() {
    if (!doc.pixels) {
      const ctx = this.previewCanvas.getContext("2d");
      ctx.clearRect(0, 0, this.previewCanvas.width, this.previewCanvas.height);
      return;
    }
    renderPreview(doc.pixels, state.intensity, this.previewCanvas);
  }

  paintGrid() {
    const ctx = this.gridCanvas.getContext("2d");
    const size = this.gridCanvas.width;
    const cell = size / W;
    if (!doc.pixels) {
      ctx.clearRect(0, 0, size, size);
      return;
    }
    for (let row = 0; row < H; row++) {
      for (let col = 0; col < W; col++) {
        ctx.fillStyle = ledSwatchHex(doc.pixels[row * W + col]);
        ctx.fillRect(col * cell, row * cell, cell, cell);
      }
    }
    ctx.strokeStyle = "rgba(255,255,255,0.08)";
    ctx.lineWidth = 1;
    for (let i = 0; i <= W; i++) {
      ctx.beginPath();
      ctx.moveTo(i * cell, 0);
      ctx.lineTo(i * cell, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i * cell);
      ctx.lineTo(size, i * cell);
      ctx.stroke();
    }
  }

  // ── export ──────────────────────────────────────────────────────────
  exportMap() {
    if (!state.mode) return;
    const mapObj = toMapObj(state.sourcePath, state.fills, state.decisions, overlayToObject(doc.overlay), state.intensity, state.maxSegments);
    downloadText(`${state.iconName}.json`, serializeMap(mapObj), "application/json");
  }

  exportIcon() {
    if (!state.mode) return;
    const text = iconText(doc.pixels, `Generated by Icon Maker (web) from ${state.sourcePath || "an imported image"}`);
    downloadText(`${state.iconName}.py`, text, "text/x-python");
  }

  async exportPreview() {
    if (!state.mode) return;
    const blob = await previewToBlob(this.previewCanvas);
    downloadBlob(`${state.iconName}_preview.png`, blob);
  }
}

const app = new App();

/* The editor's capabilities, reachable without its chrome -- see api.js.
   Additive: no existing button goes through this. */
window.iconMaker = createIconMakerApi(app, { embedded: EMBED });
attachMessageBridge(window.iconMaker);
window.dispatchEvent(new CustomEvent("iconmaker:ready", { detail: { version: window.iconMaker.version } }));
if (window.parent && window.parent !== window) {
    window.parent.postMessage({ type: "iconmaker:event", name: "ready", detail: { version: window.iconMaker.version } }, "*");
}
