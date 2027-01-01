/**
 * Wand renderer — builds the wand in SVG/DOM as the design boards draw it: a
 * white face with a sky blue border, carrying the buzzer, a dark 5x5 LED
 * panel and the green button, with a "BUZZ" badge for the vibration motor.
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

// The wand's front in millimeters: border, flat-shaded face, buzzer, light frame, lights.
const WAND_ART = `<svg class="wand-art" viewBox="0 0 41 82">
              <g aria-hidden="true">
                <rect width="41" height="82" rx="4.6" stroke="#3a3330" stroke-width="1.1" style="fill: var(--wand-frame, #5aaee8)"/>
                <rect x="2.6" y="2.6" width="35.8" height="76.8" rx="2.8" fill="#c9dbea"/>
                <path d="M5.4 2.6H33.9A2.8 2.8 0 0 1 36.7 5.4V74.9A2.8 2.8 0 0 1 33.9 77.7H5.4A2.8 2.8 0 0 1 2.6 74.9V5.4A2.8 2.8 0 0 1 5.4 2.6Z" fill="#fff"/>
                <circle cx="31.2" cy="10.3" r="4.95" fill="#3a3330"/>
                <circle cx="31.2" cy="10.3" r="1" fill="#8a817c"/>
              </g>
              <g class="wand-panel" role="img" aria-label="Wand lights">
                <rect x="5.2" y="17.07" width="30.6" height="30.6" rx="3.4" fill="#1d1b20"/>
                ${Array.from({ length: 25 }, (_, i) =>
    `<rect class="wand-led" x="${8.8 + (i % 5) * 4.875}" y="${20.67 + Math.floor(i / 5) * 4.875}" width="3.9" height="3.9" rx=".6"/>`).join("")}
              </g>
            </svg>`;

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
   The 41x82 mm CAD outline as the boards draw it: bold ink lines, flat
   shading and a solid shadow. --mm is one drawn millimeter. --art sets the
   scale, 236px being full size (js/controls.js sets it for each layout);
   --wand-frame is the border color. */
.wand-case {
  --w: round(down, calc(194.05 * var(--art, 236px) / 236), 1px);
  --mm: calc(var(--w) / 41);
  position: relative; width: var(--w); height: calc(2 * var(--w));
  border-radius: calc(4.6 * var(--mm));
  box-shadow: 0 max(3px, round(down, calc(.95 * var(--mm)), 1px)) 0 calc(.55 * var(--mm)) #3a3330;
}
.wand-art { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.wand-led { transition: fill .1s; fill: ${LED_OFF}; }
/* The buzzer, over its drawing: clear until a note plays. */
.wand-speaker {
  position: absolute; left: calc(26.25 * var(--mm)); top: calc(5.35 * var(--mm)); width: calc(9.9 * var(--mm)); aspect-ratio: 1;
  display: flex; align-items: center; justify-content: center;
}
/* A melody.py note is ~150ms, so the dot fades rather than snapping. The
   LED panel deliberately gets a much shorter transition: game state (shake
   level, gesture training) should update as crisply as the real LEDs do. */
.wand-speaker-dot {
  width: 46%; height: 46%; border-radius: 50%;
  transition: background .4s ease-out, box-shadow .4s ease-out;
}
.wand-btn {
  position: absolute; left: calc(11.75 * var(--mm)); top: calc(52.25 * var(--mm)); width: calc(17.5 * var(--mm)); aspect-ratio: 1;
  box-sizing: border-box; border-radius: 50%; border: calc(2.31 * var(--mm)) solid #3a3330; padding: 0;
  background: #3fb070; box-shadow: inset 0 calc(-1.3 * var(--mm)) 0 #25784a; cursor: pointer; transition: transform .07s;
}
.wand-btn svg { display: block; pointer-events: none; }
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
  right: 9.4%; top: 5.3%; width: 29%; aspect-ratio: 1;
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
            ${WAND_ART}
            <div class="wand-speaker"><div class="wand-speaker-dot" data-el="speaker"></div></div>
            <button type="button" class="wand-btn" aria-label="Wand button — tap, or hold for 0.45s"
                    title="Tap, or hold for 0.45s"><svg width="100%" height="100%" viewBox="-8.4 -8.4 16.8 16.8" aria-hidden="true">
              <path d="M-4.9 -1.4A5.4 5.4 0 0 1 -0.8 -5.2" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round"/></svg></button>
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
      ledEls[i].style.fill = lit ? dutyRgbToCss(p, displayGain) : LED_OFF;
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
