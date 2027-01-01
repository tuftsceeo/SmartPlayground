/**
 * Inline stroke icons for the simulator panel.
 *
 * Drawn from the design boards, as ChatBroadcast/js/icons.js is, but kept
 * here rather than imported from it: ChatBroadcast depends on this directory
 * (it imports sim-room.js), so the dependency may not run the other way, and
 * the Simulator has to stand alone when served on its own. `mop-sparkles`
 * and `shuffle` are Lucide (ISC, https://lucide.dev).
 *
 * 24x24 viewBox, no fill, currentColor stroke at 2, round caps and joins.
 */

/** Inner path markup keyed by name. */
const PATHS = {
  // ── Panel chrome ────────────────────────────────────────────────────
  music:
    '<path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z"/>',
  musicOff:
    '<path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM2 2l20 20"/>',
  "mop-sparkles":
    '<path d="M10 22a3 3 0 0 1-3-3"/><path d="M10 22c2.761 0 5-1.79 5-4-4.42 0-4.08-5-8.5-5a4.501 4.501 0 0 0 0 9z"/><path d="M10 3H8"/><path d="M12.5 11.5 22 2"/><path d="M20 13v4"/><path d="M22 15h-4"/><path d="M4 5v4"/><path d="M6 7H2"/><path d="m6.98 13.02 2.665-2.664a1.21 1.21 0 0 1 1.71 0l2.29 2.288a1.21 1.21 0 0 1 0 1.712l-2.088 2.087"/><path d="M9 2v2"/>',
  wandDevice:
    '<path d="M8 2h8a3 3 0 0 1 3 3v14a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V5a3 3 0 0 1 3-3zM9 6h6v5H9zM12 17h.01"/>',
  close:
    '<path d="M18 6 6 18M6 6l12 12"/>',
  minimize:
    '<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>',

  // ── Gestures ────────────────────────────────────────────────────────
  flip:
    '<path d="M7 4h10a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM5 12h14"/>',
  "arrow-up":
    '<path d="M12 19V5M5 12l7-7 7 7"/>',
  shake:
    '<path d="M8 5h8v14H8zM4 8v8M20 8v8"/>',
  shuffle:
    '<path d="M2 18h1.4a4 4 0 0 0 3.3-1.7l6.6-9.6a4 4 0 0 1 3.3-1.7H22"/><path d="M18 2l4 4-4 4"/><path d="M2 6h1.9a4 4 0 0 1 3.3 1.7l.7 1"/><path d="M22 18h-5.9a4 4 0 0 1-3.3-1.7l-.7-1"/><path d="M18 14l4 4-4 4"/>',

  // ── Tags and pop-ups ────────────────────────────────────────────────
  tag:
    '<path d="M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM8 9a4 4 0 0 1 0 6M11 8a6 6 0 0 1 0 8M14 7a8 8 0 0 1 0 10"/>',
  nfc:
    '<path d="M18.79 20.14A10.6 10.6 0 0 1 5.21 20.14M3.86 18.79A10.6 10.6 0 0 1 3.86 5.21M5.21 3.86A10.6 10.6 0 0 1 18.79 3.86M20.14 5.21A10.6 10.6 0 0 1 20.14 18.79M16.38 17.72A7.2 7.2 0 0 1 7.62 17.72M6.28 16.38A7.2 7.2 0 0 1 6.28 7.62M7.62 6.28A7.2 7.2 0 0 1 16.38 6.28M17.72 7.62A7.2 7.2 0 0 1 17.72 16.38M13.94 15.27A3.8 3.8 0 0 1 10.06 15.27M8.73 13.94A3.8 3.8 0 0 1 8.73 10.06M10.06 8.73A3.8 3.8 0 0 1 13.94 8.73M15.27 10.06A3.8 3.8 0 0 1 15.27 13.94"/>',
  play:
    '<path d="M6 4l14 8-14 8z"/>',
};

/**
 * Inline <svg> markup for `name` at `size` px. Unknown names throw rather
 * than render an empty box — a typo'd icon should surface at the call site,
 * not turn into a silent gap in the panel.
 */
export function icon(name, size = 18) {
  const paths = PATHS[name];
  if (!paths) throw new Error(`icons.js: no icon named "${name}"`);
  return `<svg class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}
