/**
 * Tag checklist modal — Box writes cards; app only lists what's needed.
 *
 * Shown AFTER a successful send: at that point the game is on the Box and the
 * list is a genuine to-do ("go write these"). It ticks live from the Box's
 * `card_written` events while the overlay is open; the durable per-game view
 * lives in the My Box overlay.
 */

import { iconSvg } from "./icons.js";
import { showOverlay, hideOverlay } from "./router.js";

let _live = null; // { tags, render } while the overlay is open
let _cardWriter = null; // { write(tag, { game, index, total }) => Promise, cancel() }; set while a device that writes on request is linked
let _writing = null; // tag the device is waiting to write; its row shows Cancel

/** Device that writes a card on request (CrowPanel `card.write`); null hides the Write buttons. */
export function setCardWriter(w) {
    _cardWriter = w;
    _writing = null;
    _live?.rerender();
}

/** The device finished, failed or canceled the requested write. */
export function cardWriteEnded() {
    _writing = null;
    _live?.rerender();
}

export function showTagChecklist({ title, subtitle, tags, written }) {
    return new Promise((resolve) => {
        const overlay = document.getElementById("tag-checklist-overlay");
        const list = document.getElementById("tag-checklist-list");
        const bars = document.getElementById("tag-checklist-bars");
        const titleEl = document.getElementById("tag-checklist-title");
        const subEl = document.getElementById("tag-checklist-subtitle");

        titleEl.textContent = title;
        subEl.textContent = subtitle || "";

        let last = written || {};
        function render(counts) {
            last = counts;
            const done = (t) => (counts && counts[t] > 0);
            const nextIdx = tags.findIndex((t) => !done(t));
            const focused = list.contains(document.activeElement) ? document.activeElement.dataset.tag : null;
            list.innerHTML = "";
            bars.innerHTML = "";
            tags.forEach((tag, i) => {
                const isDone = done(tag);
                const isNext = i === nextIdx;
                const bar = document.createElement("div");
                bar.className = "tag-bar" + (isDone ? " done" : isNext ? " next" : "");
                bars.appendChild(bar);

                const row = document.createElement("div");
                row.className = "tag-row" + (isDone ? " done" : isNext ? " next" : "");
                const statusHtml = isDone
                    ? `<span class="tag-status" role="img" aria-label="done">${iconSvg("circle-check", { size: 20 })}</span>`
                    : isNext
                      ? `<span class="tag-status">next</span>`
                      : `<span class="tag-status">not yet</span>`;
                row.innerHTML =
                    iconSvg("nfcCard", { size: 20 }) +
                    `<span class="tag-name">${escapeHtml(tag)}</span>` +
                    statusHtml;
                if (_cardWriter) {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "tag-write-btn";
                    btn.dataset.tag = tag;
                    const mine = _writing === tag;
                    btn.textContent = mine ? "Cancel" : "Write";
                    btn.disabled = _writing !== null && !mine;
                    btn.addEventListener("click", () => {
                        if (mine) {
                            _cardWriter.cancel();
                            cardWriteEnded();
                            return;
                        }
                        _writing = tag;
                        render(last);
                        _cardWriter.write(tag, { game: title, index: i + 1, total: tags.length }).catch(cardWriteEnded);
                    });
                    row.appendChild(btn);
                }
                list.appendChild(row);
            });
            if (focused) [...list.querySelectorAll(".tag-write-btn")].find((b) => b.dataset.tag === focused)?.focus();
        }

        render(written || {});
        _live = { tags, render, rerender: () => render(last) };
        showOverlay(overlay.id);

        function cleanup() {
            _live = null;
            document.getElementById("tag-checklist-continue").removeEventListener("click", onContinue);
            document.getElementById("tag-checklist-back")?.removeEventListener("click", onBack);
            document.getElementById("tag-checklist-close-x")?.removeEventListener("click", onDismiss);
        }
        function onContinue() {
            cleanup();
            hideOverlay(overlay.id);
            resolve({ action: "continue" });
        }
        function onBack() {
            cleanup();
            hideOverlay(overlay.id);
            resolve({ action: "back" });
        }
        // Kill switch: always available, independent of the tag-writing
        // to-do list's own state -- this overlay has no busy-lock today,
        // but the X is here so one added later can't remove the only exit.
        function onDismiss() {
            cleanup();
            hideOverlay(overlay.id);
            resolve({ action: "dismiss" });
        }

        document.getElementById("tag-checklist-continue").addEventListener("click", onContinue);
        document.getElementById("tag-checklist-back")?.addEventListener("click", onBack);
        document.getElementById("tag-checklist-close-x")?.addEventListener("click", onDismiss);
    });
}

/** Re-tick an open checklist from a live {tagLabel: count} map. No-op when closed. */
export function updateTagChecklist(counts) {
    if (_live) _live.render(counts || {});
}

function escapeHtml(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
