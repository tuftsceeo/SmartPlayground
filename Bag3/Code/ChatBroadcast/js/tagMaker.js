/**
 * tagMaker.js — "Make tags" walkthrough (controller menu).
 *
 * The teacher picks a game the controller holds, ticks which of its tags to
 * make, then steps through them one by one with Next. After the last tag comes
 * the closing page: "All tags done" or the count, with Done and Write more.
 * Write more is a page of its own to tick the tags to make next. The app says
 * which tag is written at every step; the only thing done at the hub is
 * touching a tag to it. Wire contract (fixed in
 * docs_and_design/2026-12-demo/demo-plan.md):
 *   {"cmd":"tags.games"} → {games:[{slug, name, tags:[{label, text}]}], mode:"write"|"emulate"}
 *   {"cmd":"tags.write", label, text} → ok, then events
 *     {"type":"tag_write", label, state:"waiting"|"written"|"failed"|"showing", why?}
 *   {"cmd":"tags.cancel"} → ok; the controller goes home and serves again.
 * tags.cancel goes out before the closing page shows, since a failed or shown
 * tag leaves the hub waiting, and on Done or close if it has not already.
 *
 * TagMaker is DOM-free (tools/tag_maker_test.mjs); TagMakerOverlay paints it
 * into #tagmaker-overlay (tools/tag_maker_screens.mjs).
 */

import { iconSvg } from "./icons.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/**
 * Stages: "loading" → "games" (pick one) → "pick" (tick tags) → "step"
 * (one tag at a time) → "done" (the closing page) → "more" (tick tags again)
 * → "step". `step` is null before any write, else "waiting" | "written" |
 * "failed" | "showing". `asked` holds the labels started on since the game was
 * picked, `worked` those whose latest try was written (write mode) or shown
 * (emulate mode).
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
    this.asked = new Set();
    this.worked = new Set();
    this.idle = false;        // tags.cancel went out after the last tags.write
    this.error = null;
    this._off = device?.on?.("tag_write", (o) => this.onEvent(o)) || null;
  }

  get current() {
    return this.steps[this.i] || null;
  }

  get last() {
    return this.i >= this.steps.length - 1;
  }

  get allWorked() {
    return this.worked.size === this.asked.size;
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
    this.asked.clear();
    this.worked.clear();
    this.stage = "pick";
    this._changed();
  }

  toggleTag(label, on) {
    if (on ?? !this.chosen.has(label)) this.chosen.add(label);
    else this.chosen.delete(label);
    this._changed();
  }

  /** From the closing page: tick what to make next; what did not work is ticked. */
  more() {
    if (this.stage !== "done") return;
    this.chosen = new Set([...this.asked].filter((label) => !this.worked.has(label)));
    this.stage = "more";
    this._changed();
  }

  /** Back from the tag list to the game list, or from Write more to the closing page. */
  back() {
    if (this.stage === "more") this.stage = "done";
    else {
      this.game = null;
      this.stage = "games";
    }
    this._changed();
  }

  async begin() {
    this.steps = (this.game?.tags || []).filter((t) => this.chosen.has(t.label));
    if (!this.steps.length) return;
    for (const t of this.steps) this.asked.add(t.label);
    this.i = 0;
    this.stage = "step";
    await this._write();
  }

  async _write() {
    const t = this.current;
    if (!t) return;
    this.step = "waiting";
    this.why = null;
    this.idle = false;
    this._changed();
    try {
      await this.device.sendCmd({ cmd: "tags.write", label: t.label, text: t.text });
    } catch (e) {
      if (this.stage === "step" && this.current === t) this._failed(e.message);
    }
  }

  _failed(why) {
    this.step = "failed";
    this.why = why;
    this.worked.delete(this.current.label);
    this._changed();
  }

  /** tag_write event: only the current tag's counts. */
  onEvent(o) {
    if (this.stage !== "step" || !o || o.label !== this.current?.label) return;
    if (!["waiting", "written", "failed", "showing"].includes(o.state)) return;
    if (o.state === "failed") { this._failed(o.why || null); return; }
    this.step = o.state;
    this.why = null;
    if (o.state === "written" || (o.state === "showing" && this.mode === "emulate")) this.worked.add(o.label);
    this._changed();
  }

  /** The controller went away: a tag it was waiting for will not come. */
  linkLost() {
    if (this.stage !== "step" || !["waiting", "showing"].includes(this.step)) return;
    this._failed("not connected");
  }

  /** Same tag again (Again / Try again). */
  again() {
    return this._write();
  }

  async next() {
    if (this.last) {
      this.stage = "done";
      this.step = null;
      const quiet = this._cancel();
      this._changed();
      await quiet;
      return;
    }
    this.i += 1;
    await this._write();
  }

  /** The controller stops waiting for a tag and serves again. */
  async _cancel() {
    if (this.idle) return;
    this.idle = true;
    try {
      await this.device.sendCmd({ cmd: "tags.cancel" });
    } catch {
      this.idle = false;      // it may be gone; Done or close asks once more
    }
  }

  /** Done or close. */
  async finish() {
    if (this._off) { this._off(); this._off = null; }
    this.stage = "closed";
    await this._cancel();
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
  if (tm.step === "failed") {
    return [{ act: "again", text: "Try again", primary: true }, { act: "next", text: "Next" }, { act: "done", text: "Done" }];
  }
  if (tm.mode === "emulate") return [{ act: "next", text: "Next", primary: true }, { act: "done", text: "Done" }];
  if (tm.step === "written") {
    return [{ act: "next", text: "Next", primary: true }, { act: "again", text: "Again" }, { act: "done", text: "Done" }];
  }
  return [{ act: "done", text: "Done" }];
}

/** The closing page, and the name of its way on: {title, line, more}. */
export function doneText(tm) {
  const word = tm.mode === "emulate" ? "shown" : "written";
  const more = tm.mode === "emulate" ? "Show more" : "Write more";
  if (tm.allWorked) return { title: "All tags done", line: "", more };
  const missing = [...tm.asked].filter((label) => !tm.worked.has(label));
  return { title: `${tm.worked.size} of ${tm.asked.size} tags ${word}`, line: `Not ${word}: ${missing.join(", ")}`, more };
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
    else if (b.dataset.act === "more") tm.more();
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
    const picking = tm.stage === "pick" || tm.stage === "more";
    pic.classList.toggle("hidden", !picking);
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
    } else if (picking) {
      title.textContent = tm.stage === "more" ? doneText(tm).more : tm.game.name || tm.game.slug;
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
      const done = doneText(tm);
      title.textContent = done.title;
      body.innerHTML = (tm.allWorked ? `<span class="tm-glyph">${iconSvg("circle-check", { size: 56, strokeWidth: 1.6 })}</span>` : "")
        + (done.line ? `<p class="tm-missing">${esc(done.line)}</p>` : "");
      foot.innerHTML = btn({ act: "more", text: done.more }) + btn({ act: "done", text: "Done", primary: true });
    }
  }
}
