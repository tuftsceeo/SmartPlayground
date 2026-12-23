/**
 * The row above a device drawn beside others: its name and Minimize, used for
 * the wand and icon displays beside each other and for every card in the
 * all-wands dialog.
 *
 * A minimized device keeps only this row. A minimized wand in the dialog also
 * gets `minimized` on its <wand-sim>. State lives on the card, so a redraw
 * keeps it.
 */

import { icon } from "../icons.js";

export const DEVICE_STYLE = `
.dev-head { display: flex; align-items: center; gap: 8px; position: relative; z-index: 1; }
.dev-name { box-sizing: border-box; height: 34px; padding: 0 14px; border-radius: 999px; white-space: nowrap;
  background: #fff; border: 1.5px solid #c9dbea; color: #2b2523; font: 800 14px/29px 'Nunito', system-ui, sans-serif; }
.dev-btn { flex: none; box-sizing: border-box; width: 36px; height: 36px; padding: 0; border-radius: 999px;
  background: #fff; border: 1.5px solid #c9dbea; color: #17527f; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  transition: transform .3s cubic-bezier(.3,1.7,.5,1); }
.dev-btn:hover { transform: translateY(-2px); }
.dev-btn:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }
@media (prefers-reduced-motion: reduce) {
  .dev-btn { transition: none; }
  .dev-btn:hover { transform: none; }
}
`;

/** Name a minimize button for what it does next. */
export function labelMinButton(btn, minimized) {
  const label = minimized ? "Expand" : "Minimize";
  btn.setAttribute("aria-label", label);
  btn.title = label;
  btn.setAttribute("aria-expanded", String(!minimized));
}

/** Set a card minimized or expanded and sync its button and <wand-sim>. */
export function setMinimized(card, on) {
  card.classList.toggle("min", on);
  card.querySelector("wand-sim")?.toggleAttribute("minimized", on);
  labelMinButton(card.querySelector(".min-btn"), on);
}

/** A card's row: its name and the toggle button. */
export function deviceHead(card, name) {
  const head = document.createElement("div");
  head.className = "dev-head";
  const label = document.createElement("span");
  label.className = "dev-name";
  label.textContent = name;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "dev-btn min-btn";
  btn.innerHTML = icon("minimize");
  labelMinButton(btn, false);
  btn.addEventListener("click", () => setMinimized(card, !card.classList.contains("min")));
  head.append(label, btn);
  return head;
}
