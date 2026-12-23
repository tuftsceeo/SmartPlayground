/**
 * documentSwatches.js -- the "Palette": colours from the current
 * segmentation, plus any manually added via the brush dropper / "+" button.
 * In simple mode each swatch is drawn as an actual Crayon.svg with its
 * MainColor group recoloured, standing in a tray -- a box of crayons.
 */
import { ledDeltaE, JND, OFF_DUTY, isOff, swatchStyle } from "../pipeline/ledGamut.js";
import { doc } from "../state/doc.js";
import { crayonSwatchHtml } from "../utils/toolArt.js";

function collectDocumentColors(decisions, overlay, intensity, customColors) {
  const out = [];

  // Colours the user chose are kept exactly: they are never merged into, or
  // hidden behind, a perceptually close swatch. Derived colours (segments,
  // pixels, painted cells) still merge among themselves within one JND.
  const same = (a, b) => a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
  const custom = [];
  function alreadySeen(duty) {
    if (custom.some((c) => same(c, duty))) return true;
    return out.some((e) => !e.custom && !e.off && !isOff(e.duty) && ledDeltaE(e.duty, duty, intensity) < JND);
  }

  for (const duty of customColors || []) {
    if (isOff(duty) || custom.some((c) => same(c, duty))) continue;
    custom.push(duty);
    out.push({ duty: duty.slice(), off: false, custom: true });
  }

  const segmentColors = decisions.filter((d) => d.role === "color" && d.color && !isOff(d.color));
  if (segmentColors.length) {
    for (const d of segmentColors) {
      if (!alreadySeen(d.color)) out.push({ duty: d.color.slice(), off: false });
    }
  } else if (doc.pixels) {
    // An icon opened from the library arrives as finished pixels with no
    // segmentation behind them, so there are no decisions to read. Its
    // palette is simply the colours it is drawn with -- exactly those, not a
    // leftover set from whatever was segmented before it.
    for (const px of doc.pixels) {
      if (isOff(px)) continue;
      if (!alreadySeen(px)) out.push({ duty: px.slice(), off: false });
    }
  }

  for (const duty of overlay.values()) {
    if (isOff(duty)) continue;
    if (!alreadySeen(duty)) out.push({ duty: duty.slice(), off: false });
  }

  // "Off" is a real colour to paint with -- the unlit pixel. It counts
  // whether it came from a brush stroke or from the icon as drawn.
  let hasOff = false;
  for (const duty of overlay.values()) {
    if (isOff(duty)) {
      hasOff = true;
      break;
    }
  }
  if (!hasOff && !segmentColors.length && doc.pixels) {
    hasOff = doc.pixels.some((px) => isOff(px));
  }
  if (hasOff) out.push({ duty: OFF_DUTY.slice(), off: true });

  return out;
}

/* The box always holds at least a dozen crayons: the icon's own colours
   first, then these as far as they fit, leaving out the ones most like the
   icon's own, then "off". Duties whose on-screen colour is the design's. */
const BOX_SIZE = 12;
const CRAYON_NAMES = {
  orange: [180, 105, 0], yellow: [210, 225, 0], red: [201, 55, 20], pink: [190, 135, 120],
  purple: [93, 56, 176], "sky blue": [70, 144, 166], blue: [24, 53, 80], mint: [86, 224, 105],
  green: [55, 155, 15], brown: [45, 40, 5], white: [185, 255, 150],
};
const BOX_CRAYONS = Object.values(CRAYON_NAMES);

/** "Use orange" and so on, by the closest named crayon; a second orange is
 *  "Use orange 2". */
function crayonLabels(colors, intensity) {
  const used = {};
  return colors.map((c) => {
    const name = c.off
      ? "black"
      : Object.keys(CRAYON_NAMES)
          .map((n) => [ledDeltaE(CRAYON_NAMES[n], c.duty, intensity), n])
          .sort((a, b) => a[0] - b[0])[0][1];
    used[name] = (used[name] || 0) + 1;
    return `Use ${name}${used[name] > 1 ? ` ${used[name]}` : ""}`;
  });
}

function fillCrayonBox(colors, intensity) {
  const own = colors.filter((c) => !c.off);
  const nearest = (duty) => Math.min(Infinity, ...own.map((c) => ledDeltaE(c.duty, duty, intensity)));
  const room = Math.max(0, BOX_SIZE - 1 - own.length);
  const kept = BOX_CRAYONS.filter((duty) => nearest(duty) >= JND)
    .sort((a, b) => nearest(b) - nearest(a))
    .slice(0, room);
  const defaults = BOX_CRAYONS.filter((duty) => kept.includes(duty)).map((duty) => ({ duty: duty.slice(), off: false }));
  return [...own, ...defaults, { duty: OFF_DUTY.slice(), off: true }];
}

/** Simple mode: a tray of Crayon.svg vectors, the brush colour's one raised. */
function createCrayonTray(state, { onPick, onAddColor }) {
  const el = document.createElement("div");
  el.className = "crayon-tray";
  el.setAttribute("role", "group");
  el.setAttribute("aria-label", "Palette: box of crayons");
  const own = state.mode ? collectDocumentColors(state.decisions, doc.overlay, state.intensity, state.customPaletteColors) : [];
  const colors = fillCrayonBox(own, state.intensity);
  const labels = crayonLabels(colors, state.intensity);
  const picked = colors.findIndex((c) => state.brushColor && c.duty.every((v, k) => v === state.brushColor[k]));

  el.innerHTML = `
    <div class="crayon-tray-back"></div>
    <div class="crayon-row">
      ${colors
        .map((c, i) => {
          return `
          <button type="button" data-swatch="${i}" title="${labels[i]}" aria-label="${labels[i]}" aria-pressed="${i === picked}"
                  class="crayon act">${crayonSwatchHtml(c.off ? "var(--ink)" : swatchStyle(c.duty))}</button>`;
        })
        .join("")}
      <button type="button" id="addColorBtn" class="crayon-add act" title="Add a colour" aria-label="Add a colour">
        <i data-lucide="plus" class="w-4 h-4" stroke-width="2.5"></i>
      </button>
    </div>
    <div class="crayon-tray-front" aria-hidden="true"><span>My crayons</span></div>
  `;

  el.querySelectorAll("[data-swatch]").forEach((btn) => {
    btn.addEventListener("click", () => onPick(colors[Number(btn.dataset.swatch)].duty.slice()));
  });
  const addBtn = el.querySelector("#addColorBtn");
  addBtn.addEventListener("click", () => onAddColor?.(addBtn));
  return el;
}

export function createDocumentSwatches(state, { onPick, onAddColor }) {
  if (state.uiMode === "simple") return createCrayonTray(state, { onPick, onAddColor });
  const el = document.createElement("div");
  el.className = "panel flex flex-col gap-2.5";

  if (!state.mode) {
    el.innerHTML = `
      <span class="panel-label">Palette</span>
      <span class="text-[11px] font-semibold text-[var(--muted2)]">Load an icon to see its colours</span>
    `;
    return el;
  }

  const colors = collectDocumentColors(state.decisions, doc.overlay, state.intensity, state.customPaletteColors);
  const brush = state.brushColor;

  el.innerHTML = `
    <span class="panel-label">Palette</span>
    <div class="flex flex-wrap gap-2 justify-center">
      ${colors
        .map((c, i) => {
          const selected =
            !c.off &&
            brush &&
            brush[0] === c.duty[0] &&
            brush[1] === c.duty[1] &&
            brush[2] === c.duty[2];
          return `
          <button type="button" data-swatch="${i}" title="${c.off ? "off" : "Use this colour"}"
                  class="swatch-crayon ${selected ? "is-selected" : ""}"
                  style="background:${swatchStyle(c.duty)}"></button>`;
        })
        .join("")}
      <button type="button" id="addColorBtn" class="swatch-crayon-add" title="Add a colour">
        <i data-lucide="plus" class="w-3.5 h-3.5"></i>
      </button>
    </div>
  `;

  el.querySelectorAll("[data-swatch]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const entry = colors[Number(btn.dataset.swatch)];
      onPick(entry.duty.slice());
    });
  });
  const addBtn = el.querySelector("#addColorBtn");
  addBtn?.addEventListener("click", () => onAddColor?.(addBtn));

  return el;
}
