/**
 * cropModal.js -- crop / scale / frame an imported image before it enters
 * the pipeline.
 *
 * Cropper.js (vendored, see vendor/README.md) provides the INTERACTION
 * only: drag, zoom, 1:1 aspect lock, handles, guides, keyboard. The actual
 * resampling is NOT done with getCroppedCanvas() -- we take the crop
 * rectangle from getData() and hand it to decode.js:renderWorking(), so the
 * smoothing policy stays under our control (nearest-neighbour when
 * upscaling keeps flat-colour art on the exact-fill segmentation path).
 *
 * The live 16x16 panel is the point of this dialog: at this resolution the
 * only question that matters is whether the subject still reads once it's
 * 16 pixels wide, and that is impossible to judge from the full-size image.
 * It is a box-average of the crop -- honest about framing and silhouette,
 * but NOT the final segmented colours (labelled as such in the UI).
 */

import { W, H, WORK } from "../pipeline/constants.js";
import { computeRects } from "../pipeline/decode.js";
import { state } from "../state/store.js";

/** Inside ChatBroadcast's Icons tab the frame is narrower than this dialog, so
 *  while it is open the frame covers the whole window and the editor behind it
 *  stays where it was. Returns the undo; does nothing on the Maker's own page. */
function coverHostWindow() {
  let frame = null;
  try {
    frame = document.body.classList.contains("embed") ? window.frameElement : null;
  } catch {
    // a host on another origin: keep the dialog inside the frame
  }
  if (!frame) return () => {};
  const root = document.getElementById("root");
  const r = frame.getBoundingClientRect();
  const before = [frame.style.cssText, root.style.cssText];
  root.style.cssText = `position:absolute;left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px`;
  frame.style.cssText += ";position:fixed;inset:0;width:100vw;height:100vh;z-index:1000";
  return () => ([frame.style.cssText, root.style.cssText] = before);
}

export class CropModal {
  constructor() {
    this.el = null;
    this.cropper = null;
    this.source = null;
    this.onApply = null;
    this._raf = 0;
  }

  /**
   * @param {object} source  from decode.js:loadSource()
   * @param {object} transform  current transform (mode/crop/smoothing)
   * @param {(t:object)=>void} onApply
   */
  open(source, transform, onApply) {
    if (!window.Cropper) {
      alert("Cropper.js failed to load (vendor/cropper.min.js). Crop tool unavailable.");
      return;
    }
    this.source = source;
    this.onApply = onApply;
    this.transform = { ...transform };
    this.uncover = coverHostWindow();
    const simple = state.uiMode === "simple";

    const el = document.createElement("div");
    el.className = "modal-overlay";
    el.innerHTML = `
      <div class="modal-card" role="dialog" aria-label="Crop &amp; scale">
        <div class="crop-head">
          <span class="crop-chip"><i data-lucide="crop" class="w-5 h-5"></i></span>
          <h2>Crop &amp; scale</h2>
          <span class="crop-sub">frame the photo before it enters the icon</span>
        </div>

        <div class="crop-body">
          <div class="crop-main">
            <div class="crop-photo">
              <img id="cmImage" src="${source.objectUrl}" alt="" style="max-width:100%; display:block" />
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" data-preset="contain" class="btn-pill act">Whole image</button>
              <button type="button" data-preset="cover" class="btn-pill act">Fill square</button>
              <button type="button" data-preset="reset" class="btn-pill act">Reset crop</button>
              ${
                simple
                  ? ""
                  : `<label class="flex items-center gap-1.5 font-semibold text-[11.5px] text-[var(--muted)] ml-2 cursor-pointer">
                <input type="checkbox" id="cmSquare" checked class="accent-[var(--teal)]" /> lock to square
              </label>
              <label class="flex items-center gap-1.5 font-semibold text-[11.5px] text-[var(--muted)]">
                smoothing
                <select id="cmSmooth" class="select-themed text-[11.5px] py-1 px-1.5">
                  <option value="auto">auto</option>
                  <option value="on">on (blend)</option>
                  <option value="off">off (nearest)</option>
                </select>
              </label>`
              }
            </div>
            ${simple ? "" : `<div class="font-semibold text-[11px] text-[var(--muted2)] leading-snug" id="cmHint"></div>`}
          </div>

          <div class="crop-side">
            <div>
              <span class="panel-label">framing preview</span>
              <canvas id="cmPreview" class="pixelated"
                      width="${W}" height="${H}"></canvas>
              <div class="hand-note">
                shows silhouette &amp; framing only — final colours come from segmentation after you apply
              </div>
            </div>
            <div>
              <span class="panel-label">at actual size</span>
              <canvas id="cmTiny" class="pixelated"
                      width="${W}" height="${H}"
                      style="width:${W * 2 + 4}px;height:${H * 2 + 4}px"></canvas>
            </div>
            ${simple ? "" : `<div id="cmStats" class="font-semibold text-[11px] text-[var(--muted)] leading-snug border-t border-dashed border-[var(--border-soft)] pt-2"></div>`}
          </div>
        </div>

        <div class="crop-foot">
          <button type="button" id="cmCancel" class="btn-secondary act">Cancel</button>
          <button type="button" id="cmApply" class="btn-primary">Apply</button>
        </div>
      </div>
      <button type="button" id="cmClose" aria-label="Close" title="Close" class="crop-close act"><i data-lucide="x" class="w-5 h-5"></i></button>
    `;
    document.body.appendChild(el);
    this.el = el;
    window.lucide?.createIcons?.();

    this.previewCtx = el.querySelector("#cmPreview").getContext("2d", { willReadFrequently: true });
    this.tinyCtx = el.querySelector("#cmTiny").getContext("2d");
    this.statsEl = el.querySelector("#cmStats");
    this.hintEl = el.querySelector("#cmHint");

    const img = el.querySelector("#cmImage");
    const squareBox = el.querySelector("#cmSquare");
    const smoothSel = el.querySelector("#cmSmooth");
    if (smoothSel) smoothSel.value = this.transform.smoothing || "auto";

    this.cropper = new window.Cropper(img, {
      viewMode: 1, // crop box stays within the image
      aspectRatio: 1,
      autoCropArea: 1,
      background: false,
      responsive: true,
      guides: false,
      center: false,
      dragMode: "move", // drag pans the image; handles resize the box
      toggleDragModeOnDblclick: false,
      ready: () => {
        const box = el.querySelector(".cropper-crop-box");
        box.setAttribute("role", "group");
        box.setAttribute("aria-label", "Crop box");
        if (this.transform.crop) this.cropper.setData(this.transform.crop);
        else this._applyPreset(this.transform.mode === "cover" ? "cover" : "contain");
        this._schedulePreview();
      },
      crop: () => this._schedulePreview(),
      zoom: () => this._schedulePreview(),
    });

    squareBox?.addEventListener("change", (e) => {
      this.cropper.setAspectRatio(e.target.checked ? 1 : NaN);
      this._schedulePreview();
    });
    smoothSel?.addEventListener("change", (e) => {
      this.transform.smoothing = e.target.value;
      this._schedulePreview();
    });
    el.querySelectorAll("[data-preset]").forEach((b) =>
      b.addEventListener("click", () => this._applyPreset(b.dataset.preset))
    );

    el.querySelector("#cmApply").addEventListener("click", () => this._apply());
    el.querySelector("#cmCancel").addEventListener("click", () => this.close());
    el.querySelector("#cmClose").addEventListener("click", () => this.close());
    el.addEventListener("mousedown", (e) => {
      if (e.target === el) this.close();
    });
    this._keyHandler = (e) => {
      if (e.key === "Escape") this.close();
      // Not from a dialog button, which does its own thing; and don't let Enter
      // press the "crop & scale" button behind the dialog, which reopens it.
      if (e.key === "Enter" && !e.target.closest?.(".modal-overlay button")) {
        e.preventDefault();
        this._apply();
      }
    };
    window.addEventListener("keydown", this._keyHandler);
  }

  _applyPreset(preset) {
    const c = this.cropper;
    if (!c) return;
    if (preset === "reset") {
      c.reset();
      c.setAspectRatio(this.el.querySelector("#cmSquare")?.checked === false ? NaN : 1);
    } else if (preset === "cover") {
      // Largest centered square of the source.
      const side = Math.min(this.source.width, this.source.height);
      c.setData({
        x: (this.source.width - side) / 2,
        y: (this.source.height - side) / 2,
        width: side,
        height: side,
      });
    } else if (preset === "contain") {
      // Whole image inside a square box -> letterboxed, matching fit 'contain'.
      const side = Math.max(this.source.width, this.source.height);
      c.setData({
        x: (this.source.width - side) / 2,
        y: (this.source.height - side) / 2,
        width: side,
        height: side,
      });
    }
    this._schedulePreview();
  }

  /** Coalesce preview redraws to one per frame -- crop fires continuously. */
  _schedulePreview() {
    if (this._raf) return;
    this._raf = requestAnimationFrame(() => {
      this._raf = 0;
      this._drawPreview();
    });
  }

  _currentTransform() {
    const d = this.cropper.getData(true); // rounded, source-pixel coords
    return { ...this.transform, mode: "crop", crop: { x: d.x, y: d.y, width: d.width, height: d.height } };
  }

  _drawPreview() {
    if (!this.cropper) return;
    const xform = this._currentTransform();
    const { src } = computeRects(this.source, xform);

    // Box-average the crop straight down to WxH. Deliberately independent of
    // the real pipeline: this is a framing aid that must stay instant, and it
    // renders even for crops the segmenter would later reject.
    const tmp = document.createElement("canvas");
    tmp.width = W;
    tmp.height = H;
    const tctx = tmp.getContext("2d", { willReadFrequently: true });
    tctx.imageSmoothingEnabled = true;
    tctx.imageSmoothingQuality = "high";
    tctx.clearRect(0, 0, W, H);
    try {
      tctx.drawImage(this.source.drawable, src.x, src.y, src.w, src.h, 0, 0, W, H);
    } catch {
      return; // degenerate rect mid-drag
    }

    for (const ctx of [this.previewCtx, this.tinyCtx]) {
      ctx.imageSmoothingEnabled = false;
      ctx.clearRect(0, 0, W, H);
      ctx.drawImage(tmp, 0, 0);
    }

    // Report the effective scale, and warn when upscaling hard -- a 40px
    // source blown up to 512 has no detail to give the segmenter.
    const scale = WORK / src.w;
    const pct = (scale * 100).toFixed(0);
    const d = xform.crop;
    if (this.statsEl) this.statsEl.textContent = `crop ${Math.round(d.width)}×${Math.round(d.height)}px → ${WORK}×${WORK} (${pct}%)`;
    if (this.hintEl) {
      if (src.w < W * 4) {
        this.hintEl.textContent = `Heads up: this crop is only ${Math.round(src.w)}px wide, under ${W * 4}px, so it will be upscaled a lot -- expect soft edges and a noisy segmentation.`;
        this.hintEl.className = "font-semibold text-[11px] text-[#b45309] leading-snug";
      } else {
        this.hintEl.textContent = "Drag to pan, scroll or pinch to zoom, drag the handles to resize the crop box.";
        this.hintEl.className = "font-semibold text-[11px] text-[var(--muted2)] leading-snug";
      }
    }
  }

  _apply() {
    if (!this.cropper) return;
    const xform = this._currentTransform();
    const cb = this.onApply;
    this.close();
    cb?.(xform);
  }

  close() {
    window.removeEventListener("keydown", this._keyHandler);
    if (this._raf) cancelAnimationFrame(this._raf);
    this._raf = 0;
    this.cropper?.destroy();
    this.cropper = null;
    this.el?.remove();
    this.el = null;
    this.uncover?.();
    this.uncover = null;
  }
}
