/**
 * simpleSegmentList.js -- eye, switch + round colour dot; zero-cell rows auto-hide.
 */
import { swatchStyle } from "../../pipeline/ledGamut.js";

function isRowHidden(state, i) {
  const d = state.decisions[i];
  const won = state.cellsWon[i] ?? 0;
  if (d.role === "off") return false;
  return won === 0;
}

export function createSimpleSegmentList(state, callbacks) {
  const el = document.createElement("div");
  el.className = "flex flex-col gap-2";

  if (!state.fills.length) {
    el.innerHTML = `<div class="text-sm font-semibold text-[var(--muted2)]">No icon loaded.</div>`;
    return el;
  }

  state.fills.forEach((fill, i) => {
    if (isRowHidden(state, i)) return;

    const d = state.decisions[i];
    const visible = d.role !== "off";
    const colorStyle = swatchStyle(d.color);

    const row = document.createElement("div");
    row.className = "seg-row";
    row.dataset.segIdx = i;

    row.innerHTML = `
      <button type="button" data-color title="Pick colour" aria-label="Pick colour, seg ${i}"
              class="seg-dot act ${visible ? "" : "is-hidden"}"
              style="background:${colorStyle}"></button>
      <span class="seg-name ${visible ? "" : "is-hidden"}">seg ${i}</span>
      <button type="button" data-eye title="${visible ? "Hide this colour" : "Show this colour"}"
              aria-label="${visible ? "Hide this colour" : "Show this colour"}, seg ${i}" class="round-btn act">
        <i data-lucide="${visible ? "eye" : "eye-off"}" class="w-[18px] h-[18px]"></i>
      </button>
      <button type="button" data-toggle role="switch" aria-checked="${visible}" aria-label="Show seg ${i}"
              class="toggle-switch ${visible ? "is-on" : ""}"></button>
    `;

    row.querySelector("[data-eye]")?.addEventListener("click", () => {
      callbacks.onRoleChange(i, visible ? "off" : "color");
    });
    row.querySelector("[data-toggle]")?.addEventListener("click", () => {
      callbacks.onRoleChange(i, visible ? "off" : "color");
    });
    const colorBtn = row.querySelector("[data-color]");
    colorBtn?.addEventListener("click", () => callbacks.onOpenPalette(i, colorBtn));

    el.appendChild(row);
  });

  return el;
}
