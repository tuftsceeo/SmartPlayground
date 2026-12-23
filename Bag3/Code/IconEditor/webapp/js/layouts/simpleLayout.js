/** simpleLayout.js -- teacher-facing card, also ChatBroadcast's Icons tab
 *  (?embed=1); no hardware drawer. */
import { W, H } from "../pipeline/constants.js";

export function simpleLayoutHtml() {
  // ChatBroadcast opens and closes the segments from its More menu, which ticks
  // itself only on its own click, so there the panel's header is just a title.
  const embedded = document.body.classList.contains("embed");
  return `
    <div class="app-card">
      <div class="maker-bar flex items-stretch border-b-2 border-[var(--border)]">
        <div id="topBarMount" class="flex-1 min-w-0"></div>
        <div id="deviceMount" class="relative flex items-center pr-6 flex-none"></div>
      </div>

      <div class="maker-body">
        <div class="maker-row">
          <div class="maker-side">
            <div class="maker-source">
              <span data-source-label class="source-label">source photo</span>
              <div data-canvas-slot="source"></div>
              <div id="importMount" class="w-full"></div>
            </div>
            <div id="toolRowMount"></div>
          </div>

          <div class="maker-main">
            <div data-canvas-slot="grid" class="cell-grid" role="img" aria-label="Drawing grid, ${W} by ${H}"></div>
            <div id="paletteMount"></div>
          </div>

          <div class="maker-extra">
            <div class="panel flex flex-col gap-2 items-center">
              <span class="panel-label self-start">LED preview</span>
              <div data-canvas-slot="preview"></div>
              <div id="brightnessMount" class="w-full"></div>
            </div>
            <div id="gridControlsMount" class="hidden" aria-hidden="true"></div>
            <div id="problemsMount" class="hidden" aria-hidden="true"></div>
          </div>
        </div>

        <div id="adjustDrawer" class="adjust-card">
          <button type="button" id="adjustDrawerToggle" class="adjust-head" ${embedded ? "disabled" : ""}>
            <i data-lucide="wrench" class="w-[18px] h-[18px]"></i>
            <span class="flex-1">Pixelation &amp; segment colours</span>
            <span class="adjust-chevron-wrap"><i data-lucide="chevron-down" class="w-4 h-4"></i></span>
          </button>
          <div id="adjustDrawerBody" class="adjust-body hidden">
            <div class="adjust-result">
              <span class="panel-label">Segmentation result</span>
              <div data-canvas-slot="segmented" class="cell-grid cell-grid-small" role="img" aria-label="Segmentation result"></div>
              <span class="hand-note">the auto colour-fill, before your edits</span>
            </div>
            <div id="segmentListMount" class="flex-1 min-w-0"></div>
          </div>
        </div>
      </div>

      <div id="hwDrawerMount" class="hidden" aria-hidden="true"></div>

      <!-- An unlit pixel is painted black; this makes it see-through so the
           grid's own "off" color shows. Lit pixels are untouched. -->
      <svg width="0" height="0" class="absolute" aria-hidden="true"><filter id="unlitCells" color-interpolation-filters="sRGB">
        <feColorMatrix values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  20 20 20 0 0" />
      </filter></svg>
    </div>
  `;
}

/* Outline the cell under the mouse. Drawing itself is wired in main.js. */
let ring = null;
document.addEventListener("pointermove", (e) => {
  const canvas = e.pointerType === "mouse" && e.target.id === "gridCanvas" ? e.target : null;
  const slot = canvas?.closest(".cell-grid");
  if (!slot) {
    ring?.remove();
    return;
  }
  ring ??= Object.assign(document.createElement("span"), { className: "cell-ring" });
  if (ring.parentElement !== slot) slot.appendChild(ring);
  const r = canvas.getBoundingClientRect();
  const col = Math.max(0, Math.min(W - 1, Math.floor(((e.clientX - r.left) / r.width) * W)));
  const row = Math.max(0, Math.min(H - 1, Math.floor(((e.clientY - r.top) / r.height) * H)));
  ring.style.cssText = `left:${canvas.offsetLeft + (col * canvas.offsetWidth) / W}px;top:${canvas.offsetTop + (row * canvas.offsetHeight) / H}px;width:${canvas.offsetWidth / W}px;height:${canvas.offsetHeight / H}px`;
});
