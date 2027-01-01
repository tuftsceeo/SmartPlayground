/**
 * Wand renderer — builds the wand in CSS/DOM as the design boards draw it: a
 * white face in a mint frame, carrying a mic dot, the small button, a dark 5x5 LED
 * panel and the round button, with a "BUZZ" badge for the vibration motor.
 *
 * Incoming LED bytes are the wand's actual NeoPixel duty cycle — leds.py
 * has already applied brightness.MULTIPLIER (max 0.5, see brightness.py)
 * before emit_led_frame() sends them here. A WS2812's duty cycle is a
 * *linear* light quantity, but a CSS color is sRGB-encoded (gamma ~2.2), so
 * using the duty byte directly reads far dimmer than the real LED looks.
 * Converting it through the same linear -> sRGB curve the Icon Display
 * Station pipeline uses (webapp/js/pipeline/ledcolor.js's linearToSrgb,
 * ledDisplay.js's authoredToDisplay) shows the color the LED actually
 * appears to emit.
 */

export function linearToSrgb(c) {
  // c in [0,1] linear -> [0,1] sRGB-encoded (IEC 61966-2-1).
  const v = c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055;
  return Math.min(1, Math.max(0, v));
}

export function dutyToDisplayByte(duty, gain = 1) {
  const linear = Math.min(1, Math.max(0, (duty * gain) / 255));
  return Math.round(linearToSrgb(linear) * 255);
}

export function dutyRgbToCss([r, g, b], gain = 1) {
  return `rgb(${dutyToDisplayByte(r, gain)},${dutyToDisplayByte(g, gain)},${dutyToDisplayByte(b, gain)})`;
}

// An unlit pixel stays visible on the panel.
const LED_OFF = "#2a272f";

// Marks thrown off the case while the motor runs ("agitrons", the comic
// convention for a vibrating object).
const AGITRON_MARKS = ["≡", "≈", "~", "∴", "·"];

/** Keyframe + easing per gesture, from the artboard's playAnim() calls. */
const GESTURE_ANIM = {
  jump: ["wandJump", "cubic-bezier(.3,.7,.4,1)"],
  shake: ["wandShake", "ease-in-out"],
  flip: ["wandFlip", "cubic-bezier(.4,.05,.3,1)"],
};

/**
 * Shadow-DOM CSS for everything this module builds. wand-sim.js
 * concatenates it into its own <style> so the rules live next to the DOM
 * that uses them.
 */
export const WAND_STYLE = `
/* ── Stage: gesture animation outside, 3D tilt inside, so a tilt change
   mid-gesture doesn't restart the keyframes ───────────────────────────── */
.wand-stage { position: relative; display: flex; align-items: center; justify-content: center; }
.wand-gesture { will-change: transform; }
.wand-tilt {
  transition: transform .22s cubic-bezier(.3,1.2,.5,1);
  transform-style: preserve-3d;
}
.wand-body { position: relative; pointer-events: auto; }

/* ── Case ─────────────────────────────────────────────────────────────
   Drawn at 194x388, from the 41x82 mm CAD, and scaled by --u, one drawn
   pixel, with every size rounded down to whole pixels as the boards are.
   --art sets the scale, 236px being full size (js/controls.js sets it for
   each layout); --wand-frame is the frame color. */
.wand-case {
  --u: calc(var(--art, 236px) / 236);
  position: relative; box-sizing: border-box;
  --w: round(down, calc(194.05 * var(--u)), 1px);
  width: var(--w); height: calc(2 * var(--w));
  padding-top: round(down, calc(75.05 * var(--u)), 1px);
  border: round(down, calc(10.05 * var(--u)), 1px) solid var(--wand-frame, #4fd4ba);
  border-radius: round(down, calc(20.05 * var(--u)), 1px);
  background: #fff; box-shadow: 0 12px 14px rgba(43,37,35,.12);
  display: flex; flex-direction: column; align-items: center;
  gap: round(down, calc(26.05 * var(--u)), 1px);
}
.wand-mic {
  position: absolute; border-radius: 50%; background: #2b2523;
  left: round(down, calc(79.05 * var(--u)), 1px); top: round(down, calc(36.05 * var(--u)), 1px);
  width: max(6px, round(down, calc(10.05 * var(--u)), 1px)); aspect-ratio: 1;
}
.wand-speaker {
  position: absolute; border-radius: 50%; background: #2b2523;
  right: round(down, calc(10.05 * var(--u)), 1px); top: round(down, calc(28.05 * var(--u)), 1px);
  width: round(down, calc(34.05 * var(--u)), 1px); aspect-ratio: 1;
  box-shadow: 0 0 0 round(down, calc(4.05 * var(--u)), 1px) #e8f4fd;
  display: flex; align-items: center; justify-content: center;
}
/* A melody.py note is ~150ms, so the dot fades rather than snapping. The
   LED panel deliberately gets a much shorter transition: game state (shake
   level, gesture training) should update as crisply as the real LEDs do. */
.wand-speaker-dot {
  width: 46%; height: 46%; border-radius: 50%;
  transition: background .4s ease-out, box-shadow .4s ease-out;
}
.wand-panel {
  flex: none; display: grid; background: #1d1b20;
  grid-template-columns: repeat(5, round(down, calc(20.05 * var(--u)), 1px));
  gap: round(down, calc(5.05 * var(--u)), 1px);
  padding: round(down, calc(8.05 * var(--u)), 1px);
  border-radius: round(down, calc(14.05 * var(--u)), 1px);
}
.wand-led {
  aspect-ratio: 1; border-radius: round(down, calc(3.05 * var(--u)), 1px);
  transition: background .1s; background: ${LED_OFF};
}
.wand-btn {
  flex: none; width: round(down, calc(84.05 * var(--u)), 1px); aspect-ratio: 1;
  border-radius: 50%; border: 0; padding: 0; background: #2b2523; cursor: pointer;
  box-shadow: 0 0 0 round(down, calc(9.05 * var(--u)), 1px) #e8f4fd,
    0 round(down, calc(6.05 * var(--u)), 1px) 0 round(down, calc(9.05 * var(--u)), 1px) #c9dbea;
  transition: transform .07s;
}
.wand-btn.is-down { transform: scale(.94); }
.wand-btn:focus-visible { outline: 3px solid #004591; outline-offset: 3px; }

/* ── Motor + buzzer feedback ─────────────────────────────────────────── */
.wand-buzz {
  position: absolute; left: 0; right: 0; bottom: -4%;
  display: flex; justify-content: center; pointer-events: none;
}
.wand-buzz > span {
  padding: 3px 11px; border-radius: 999px; background: #fff;
  border: 1.5px solid #c9dbea; color: #17527f;
  font: 800 9px 'Nunito', system-ui, sans-serif; letter-spacing: .1em;
  transition: opacity .2s; opacity: 0;
}
.wand-agitron {
  position: absolute; pointer-events: none; font-weight: 800; color: #5f5753;
  animation: agitron .5s ease-out forwards;
}
.wand-ping {
  position: absolute; pointer-events: none; border-radius: 50%;
  right: 4.5%; top: 7%; width: 29%; aspect-ratio: 1;
  animation: ping .55s ease-out forwards;
}

@keyframes wandJump {
  0%   { transform: translateY(0) }
  22%  { transform: translateY(-46px) scaleY(1.04) }
  45%  { transform: translateY(2px) scaleY(.96) }
  62%  { transform: translateY(-14px) }
  80%  { transform: translateY(0) scaleY(1.02) }
  100% { transform: translateY(0) }
}
@keyframes wandShake {
  0%,100% { transform: translateX(0) rotate(0deg) }
  12% { transform: translateX(-13px) rotate(-4deg) }
  25% { transform: translateX(12px) rotate(4deg) }
  37% { transform: translateX(-11px) rotate(-3.4deg) }
  50% { transform: translateX(10px) rotate(3deg) }
  62% { transform: translateX(-7px) rotate(-2deg) }
  75% { transform: translateX(6px) rotate(1.6deg) }
  88% { transform: translateX(-3px) rotate(-.8deg) }
}
@keyframes wandFlip { 0% { transform: rotateY(0deg) } 100% { transform: rotateY(360deg) } }
@keyframes agitron {
  0%   { opacity: 0; transform: translate(0,0) scale(.5) }
  25%  { opacity: 1 }
  100% { opacity: 0; transform: translate(var(--dx), var(--dy)) scale(1.15) }
}
@keyframes ping {
  0%   { opacity: .85; transform: scale(.55) }
  100% { opacity: 0; transform: scale(1.5) }
}
@media (prefers-reduced-motion: reduce) {
  .wand-gesture { animation: none !important; }
  .wand-agitron, .wand-ping { animation-duration: .01ms; }
}
`;

/**
 * Builds the wand into `container` and returns handles for driving it.
 *
 * opts.displayGain — gain applied in linear space before sRGB encoding
 *   (physically what running the LED harder would do). Defaults to 1 since
 *   the gamma correction above already renders duty values at their real
 *   perceived brightness.
 * opts.onButtonTap(down) — fires from a real press on the drawn button.
 */
export function createRenderer(container, opts = {}) {
  const root = container;
  root.classList.add("wand-stage");

  let displayGain = opts.displayGain != null ? opts.displayGain : 1;

  root.innerHTML = `
    <div class="wand-gesture" data-el="gesture">
      <div class="wand-tilt" data-el="tilt">
        <div class="wand-body" data-el="body">
          <div class="wand-case">
            <div class="wand-mic"></div>
            <div class="wand-speaker"><div class="wand-speaker-dot" data-el="speaker"></div></div>
            <div class="wand-panel" role="img" aria-label="Wand lights">${'<div class="wand-led"></div>'.repeat(25)}</div>
            <button type="button" class="wand-btn" aria-label="Wand button — tap, or hold for 0.45s"
                    title="Tap, or hold for 0.45s"></button>
            <div class="wand-buzz"><span data-el="buzz">≋ BUZZ</span></div>
          </div>
        </div>
      </div>
    </div>`;

  const gestureEl = root.querySelector('[data-el="gesture"]');
  const tiltEl = root.querySelector('[data-el="tilt"]');
  const bodyEl = root.querySelector('[data-el="body"]');
  const buzzEl = root.querySelector('[data-el="buzz"]');
  const btnEl = root.querySelector(".wand-btn");
  const speakerEl = root.querySelector('[data-el="speaker"]');
  const ledEls = [...root.querySelectorAll(".wand-led")];

  const timers = {};
  let seq = 0;
  let tapPressed = false;

  /** De-duped so a stray extra pointerdown/pointerup pair from the pointer
   * capture dance doesn't double-fire into the Python side. */
  function setTapPressed(down) {
    if (tapPressed === down) return;
    tapPressed = down;
    opts.onButtonTap?.(down);
  }

  btnEl.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    setTapPressed(true);
  });
  // Released window-wide: the pointer may well be off the button (or the
  // wand mid-animation) by the time it comes up.
  const release = () => setTapPressed(false);
  window.addEventListener("pointerup", release);
  window.addEventListener("pointercancel", release);
  // Keyboard activation has no pointerdown/up pair of its own, so a press
  // and its release are synthesised around the click.
  btnEl.addEventListener("keydown", (e) => {
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      setTapPressed(true);
    }
  });
  btnEl.addEventListener("keyup", (e) => {
    if (e.key === " " || e.key === "Enter") setTapPressed(false);
  });

  function applyFrame(pixels) {
    const list = pixels || [];
    for (let i = 0; i < 25; i++) {
      const p = list[i] || [0, 0, 0];
      const lit = (p[0] || 0) + (p[1] || 0) + (p[2] || 0) > 0;
      ledEls[i].style.background = lit ? dutyRgbToCss(p, displayGain) : LED_OFF;
    }
  }

  function setDisplayGain(g) {
    displayGain = Number(g) || 1;
  }

  function setButtonDown(down) {
    btnEl.classList.toggle("is-down", down);
  }

  /** cssColor: a CSS color while the buzzer plays, or null/falsy for idle. */
  function setSpeakerColor(cssColor) {
    speakerEl.style.background = cssColor || "transparent";
    speakerEl.style.boxShadow = cssColor ? `0 0 16px ${cssColor}` : "none";
  }

  /** 3D tilt from the pad's -100..100 coordinates. */
  // Screen-up is up (see js/motion.js's setPadTilt): left/right on the pad
  // rolls the wand up to 90deg in the screen plane toward the pointer,
  // clockwise toward Right Up and counterclockwise toward Left Up, and up/down tips its face toward
  // the top or bottom of the screen. Pitch stops short of 90deg so the face
  // stays in view. The wand keeps one size throughout.
  let roll = 0;
  let pitch = 0;
  let inverted = false;
  function applyTilt() {
    tiltEl.style.transform =
      `perspective(950px) rotateZ(${roll}deg) rotateX(${pitch}deg) rotateZ(${inverted ? 180 : 0}deg)`;
  }

  /** `slow`: drift there, as when the pointer lets go of the wand. */
  function setTilt3d(ax, ay, slow) {
    roll = ax * 0.9;
    pitch = -ay * 0.7;
    if (slow) easeNext();
    applyTilt();
  }

  function easeNext() {
    clearTimeout(timers.face);
    tiltEl.style.transition = "transform .6s cubic-bezier(.4,.1,.3,1)";
    timers.face = setTimeout(() => { tiltEl.style.transition = ""; }, 650);
  }

  /** Turn the wand upside down: a half turn in the screen plane. */
  function setFaceDown(down) {
    inverted = !!down;
    easeNext();
    applyTilt();
  }

  /**
   * Play a gesture animation for `ms`. The duration is the motion
   * program's own (js/motion.js's fireMove returns it), not a fixed
   * design value — the wand should stop moving when the accelerometer
   * stops reporting movement.
   */
  function playGesture(kind, ms) {
    const spec = GESTURE_ANIM[kind];
    if (!spec) return;
    const [name, easing] = spec;
    // Clearing and re-setting on a later frame is what restarts a
    // same-named animation; assigning over itself is a no-op.
    gestureEl.style.animation = "none";
    clearTimeout(timers.animOn);
    clearTimeout(timers.animOff);
    timers.animOn = setTimeout(() => {
      gestureEl.style.animation = `${name} ${ms}ms ${easing}`;
    }, 20);
    timers.animOff = setTimeout(() => {
      gestureEl.style.animation = "none";
    }, ms + 60);
  }

  /** Motor state: the BUZZ badge, plus agitrons for as long as it runs.
   * main.py's on_scan_complete() buzz is ~60ms and a game's can be much
   * longer, so this re-spawns rather than firing once on the rising edge. */
  function setMotor(on) {
    buzzEl.style.opacity = on ? "1" : "0";
    clearInterval(timers.agitron);
    if (!on) return;
    spawnAgitrons();
    timers.agitron = setInterval(spawnAgitrons, 240);
  }

  function spawnAgitrons() {
    const made = [];
    for (let k = 0; k < 7; k++) {
      const id = ++seq;
      const side = k % 2 ? 1 : -1;
      const up = k < 4 ? -1 : 1;
      const el = document.createElement("div");
      el.className = "wand-agitron";
      el.textContent = AGITRON_MARKS[k % AGITRON_MARKS.length];
      el.style.left = `${side < 0 ? -6 + Math.random() * 8 : 96 + Math.random() * 8}%`;
      el.style.top = `${10 + Math.random() * 72}%`;
      el.style.fontSize = `${11 + Math.random() * 8}px`;
      el.style.transform = `rotate(${Math.round(-30 + Math.random() * 60)}deg)`;
      el.style.setProperty("--dx", `${Math.round(side * (12 + Math.random() * 16))}px`);
      el.style.setProperty("--dy", `${Math.round(up * (6 + Math.random() * 14))}px`);
      el.dataset.id = String(id);
      bodyEl.appendChild(el);
      made.push(el);
    }
    setTimeout(() => made.forEach((el) => el.remove()), 520);
  }

  /** An expanding ring, one per note, in that note's speaker color. */
  function ping(color) {
    const el = document.createElement("div");
    el.className = "wand-ping";
    el.style.border = `3px solid ${color}`;
    bodyEl.appendChild(el);
    setTimeout(() => el.remove(), 560);
  }

  /** Drop the window-level listeners and pending timers. */
  function dispose() {
    window.removeEventListener("pointerup", release);
    window.removeEventListener("pointercancel", release);
    clearInterval(timers.agitron);
    Object.keys(timers).forEach((k) => clearTimeout(timers[k]));
  }

  return {
    applyFrame, setDisplayGain, setButtonDown, setSpeakerColor,
    setTilt3d, setFaceDown, playGesture, setMotor, spawnAgitrons, ping,
    dispose,
  };
}
