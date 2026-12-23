/**
 * tagMaker.js — "Make tags" walkthrough (controller menu).
 *
 * The teacher picks a game the controller holds, ticks which of its tags to
 * make, then steps through them one by one. Wire contract (fixed in
 * docs_and_design/2026-12-demo/demo-plan.md):
 *   {"cmd":"tags.games"} → {games:[{slug, name, tags:[{label, text}]}], mode:"write"|"emulate"}
 *   {"cmd":"tags.write", label, text} → ok, then events
 *     {"type":"tag_write", label, state:"waiting"|"written"|"failed"|"showing", why?}
 *   {"cmd":"tags.cancel"} → ok; the controller goes home and serves again.
 * Done and close always send tags.cancel.
 *
 * TagMaker is DOM-free (tools/tag_maker_test.mjs); TagMakerOverlay paints it
 * into #tagmaker-overlay (tools/tag_maker_screens.mjs).
 */

import { iconSvg } from "./icons.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/**
 * Stages: "loading" → "games" (pick one) → "pick" (tick tags) → "step"
 * (one tag at a time) → "done". `step` is null before any write, else
 * "waiting" | "written" | "failed" | "showing".
 */
export class TagMaker {
  constructor(device, onChange = () => {}) {
    this.device = device;
    this.onChange = onChange;
    this.stage = "loading";
    this.games = [];
    this.mode = "write";
    this.game = null;
    this.chosen = new Set();
    this.steps = [];
    this.i = 0;
    this.step = null;
    this.why = null;
    this.error = null;
    this._off = device?.on?.("tag_write", (o) => this.onEvent(o)) || null;
  }

  get current() {
    return this.steps[this.i] || null;
  }

  get last() {
    return this.i >= this.steps.length - 1;
  }

  _changed() {
    this.onChange(this);
  }

  /** slug: the game just sent, opened at once if the controller holds it. */
  async load(slug = null) {
    this.stage = "loading";
    this.error = null;
    this._changed();
    try {
      const res = await this.device.sendCmd({ cmd: "tags.games" });
      this.games = Array.isArray(res?.games) ? res.games : [];
      this.mode = res?.mode === "emulate" ? "emulate" : "write";
      this.stage = "games";
    } catch (e) {
      this.error = e.message;
      this.stage = "games";
    }
    if (slug && this.games.some((g) => g.slug === slug)) this.pickGame(slug);
    else this._changed();
  }

  pickGame(slug) {
    this.game = this.games.find((g) => g.slug === slug) || null;
    if (!this.game) return;
    this.chosen = new Set((this.game.tags || []).map((t) => t.label));
    this.stage = "pick";
    this._changed();
  }

  toggleTag(label, on) {
    if (on ?? !this.chosen.has(label)) this.chosen.add(label);
    else this.chosen.delete(label);
    this._changed();
  }

  /** Back from the tag list to the game list. */
  back() {
    this.game = null;
    this.stage = "games";
    this._changed();
  }

  async begin() {
    this.steps = (this.game?.tags || []).filter((t) => this.chosen.has(t.label));
    if (!this.steps.length) return;
    this.i = 0;
    this.stage = "step";
    await this._write();
  }

  async _write() {
    const t = this.current;
    if (!t) return;
    this.step = "waiting";
    this.why = null;
    this._changed();
    try {
      await this.device.sendCmd({ cmd: "tags.write", label: t.label, text: t.text });
    } catch (e) {
      this.step = "failed";
      this.why = e.message;
      this._changed();
    }
  }

  /** tag_write event: only the current tag's counts. */
  onEvent(o) {
    if (this.stage !== "step" || !o || o.label !== this.current?.label) return;
    if (!["waiting", "written", "failed", "showing"].includes(o.state)) return;
    this.step = o.state;
    this.why = o.why || null;
    this._changed();
  }

  /** The controller went away: a tag it was waiting for will not come. */
  linkLost() {
    if (this.stage !== "step" || !["waiting", "showing"].includes(this.step)) return;
    this.step = "failed";
    this.why = "not connected";
    this._changed();
  }

  /** Same tag again (Again / Try again). */
  again() {
    return this._write();
  }

  async next() {
    if (this.last) {
      this.stage = "done";
      this.step = null;
      this._changed();
      return;
    }
    this.i += 1;
    await this._write();
  }

  /** Done or close: always tags.cancel, so the controller serves again. */
  async finish() {
    if (this._off) { this._off(); this._off = null; }
    this.stage = "closed";
    try {
      await this.device.sendCmd({ cmd: "tags.cancel" });
    } catch {
      // the controller may be gone; nothing to undo here
    }
  }
}

/** Short teacher text for the step screen (under 5 words each). */
export function stepText(tm) {
  const t = tm.current;
  if (!t) return { head: "", line: "" };
  if (tm.mode === "emulate") {
    return { head: t.label, line: tm.step === "failed" ? "Didn't work." : "Tap wand on teacher hub" };
  }
  const line = { waiting: `Tap a tag: ${t.label}`, written: "Written ✓", failed: "Didn't work.",
    showing: `Tap a tag: ${t.label}` }[tm.step] || `Tap a tag: ${t.label}`;
  return { head: t.label, line };
}

/** Buttons for the step screen: [{act, text, primary}]. */
export function stepButtons(tm) {
  if (tm.step === "failed") return [{ act: "again", text: "Try again", primary: true }, { act: "done", text: "Done" }];
  if (tm.mode === "emulate") {
    return tm.last ? [{ act: "done", text: "Done", primary: true }]
      : [{ act: "next", text: "Next", primary: true }, { act: "done", text: "Done" }];
  }
  if (tm.step === "written") {
    return (tm.last ? [] : [{ act: "next", text: "Next", primary: true }])
      .concat([{ act: "again", text: "Again" }, { act: "done", text: "Done", primary: tm.last }]);
  }
  return [{ act: "done", text: "Done" }];
}

/** DOM painter for #tagmaker-overlay. `app` supplies `device`. */
export class TagMakerOverlay {
  constructor({ app, showOverlay, hideOverlay, toast }) {
    this.app = app;
    this.showOverlay = showOverlay;
    this.hideOverlay = hideOverlay;
    this.toast = toast;
    this.tm = null;
    this.el = (id) => document.getElementById(id);
    this.el("btn-tm-close-x").addEventListener("click", () => this.close());
    this.el("tm-body").addEventListener("click", (e) => this._onClick(e));
    this.el("tm-foot").addEventListener("click", (e) => this._onClick(e));
  }

  async open() {
    if (this.tm) this.tm.finish();
    this.tm = new TagMaker(this.app.device, () => this.render());
    this.showOverlay("tagmaker-overlay");
    await this.tm.load(this.app._lastSentSlug);
  }

  close() {
    this.tm?.finish();
    this.tm = null;
    this.hideOverlay("tagmaker-overlay");
  }

  /** The hub went away (up = false) or came back while this is open. */
  linkChanged(up) {
    if (!up) this.tm?.linkLost();
    else if (this.tm?.error) this.tm.load(this.app._lastSentSlug);
  }

  _onClick(e) {
    const tm = this.tm;
    if (!tm) return;
    const b = e.target.closest("button, input");
    if (!b) return;
    if (b.dataset.game) tm.pickGame(b.dataset.game);
    else if (b.matches("input.tm-check")) tm.toggleTag(b.dataset.label, b.checked);
    else if (b.dataset.act === "start") tm.begin();
    else if (b.dataset.act === "back") tm.back();
    else if (b.dataset.act === "again") tm.again();
    else if (b.dataset.act === "next") tm.next();
    else if (b.dataset.act === "done") this.close();
  }

  /** Every render makes new controls, so the focused one is found again. */
  render() {
    const card = this.el("tagmaker-overlay").querySelector(".overlay-card");
    const on = document.activeElement;
    const had = card.contains(on);
    const attr = ["data-label", "data-game", "data-act"].find((a) => on?.hasAttribute(a));
    const same = attr && `[${attr}="${CSS.escape(on.getAttribute(attr))}"]`;
    const top = card.querySelector(".tm-tags")?.scrollTop || 0;
    this._paint();
    const tags = card.querySelector(".tm-tags");
    if (tags) tags.scrollTop = top;
    if (had && !card.contains(document.activeElement)) {
      const next = same && card.querySelector(same);
      (next && !next.disabled ? next : card).focus({ preventScroll: true });
    }
  }

  _paint() {
    const tm = this.tm;
    if (!tm) return;
    const title = this.el("tm-title");
    const body = this.el("tm-body");
    const foot = this.el("tm-foot");
    const pic = this.el("tm-pic");
    const single = tm.stage === "step" || tm.stage === "done";
    body.closest(".overlay-card").classList.toggle("tm-single", single);
    body.setAttribute("aria-live", single ? "polite" : "off");
    pic.classList.toggle("hidden", tm.stage !== "pick");
    const btn = (b) => `<button type="button" class="${b.primary ? "btn-primary" : "btn-secondary"}" data-act="${b.act}">${esc(b.text)}</button>`;
    if (tm.stage === "loading") {
      title.textContent = "Make tags";
      body.innerHTML = `<p>Loading…</p>`;
      foot.innerHTML = "";
    } else if (tm.stage === "games") {
      title.textContent = "Pick a game";
      body.innerHTML = tm.error ? `<p class="tm-bad">Can't load games.</p>`
        : !tm.games.length ? `<p>No games yet.</p>`
        : `<div class="tm-games">${tm.games.map((g) => `<button type="button" class="tm-game" data-game="${esc(g.slug)}">`
          + `${iconSvg("nfcCard", { size: 18 })}<b>${esc(g.name || g.slug)}</b>`
          + `<span>${(g.tags || []).length}</span></button>`).join("")}</div>`;
      foot.innerHTML = btn({ act: "done", text: "Close" });
    } else if (tm.stage === "pick") {
      title.textContent = tm.game.name || tm.game.slug;
      // The drawn tags say GO, FREEZE, DANCE, RESET: right for that game only.
      pic.src = `assets/characters/${tm.game.slug === "freeze_dance" ? "freeze-dance-tags" : "wand-with-two-tags"}.png`;
      body.innerHTML = `<p>Which tags?</p><div class="tm-tags">`
        + (tm.game.tags || []).map((t) => `<label class="tm-tag"><input type="checkbox" class="tm-check"`
          + ` data-label="${esc(t.label)}" ${tm.chosen.has(t.label) ? "checked" : ""}>`
          + `${iconSvg("nfcCard", { size: 18 })}<span>${esc(t.label)}</span></label>`).join("")
        + `</div>`;
      foot.innerHTML = btn({ act: "back", text: "Back" })
        + `<button type="button" class="btn-primary" data-act="start" ${tm.chosen.size ? "" : "disabled"}>Start</button>`;
    } else if (tm.stage === "step") {
      const { head, line } = stepText(tm);
      title.textContent = `Tag ${tm.i + 1} of ${tm.steps.length}`;
      body.innerHTML = `<div class="tm-step tm-${tm.step || "waiting"}">`
        + `<span class="tm-pic-hub"><img src="assets/characters/teacher-hub-writing-tag.png" alt="" width="244" height="173"></span>`
        + `<b class="tm-label">${esc(head)}</b><p class="tm-line">${esc(line)}</p></div>`;
      foot.innerHTML = stepButtons(tm).map(btn).join("");
    } else if (tm.stage === "done") {
      title.textContent = "All done";
      body.innerHTML = `<div class="tm-step tm-written"><span class="tm-glyph">${iconSvg("circle-check", { size: 56, strokeWidth: 1.6 })}</span></div>`;
      foot.innerHTML = btn({ act: "done", text: "Done", primary: true });
    }
  }
}
