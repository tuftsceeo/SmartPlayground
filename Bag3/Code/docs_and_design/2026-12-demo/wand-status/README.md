# Reading the wand's lights (2026-12)

Teacher page: wand boot ladder, card-tap and game-download signs, battery (waiting screen and battery
card), Icon Display boot/idle, Splat companion status lights. Same look and controls as `../slides/`.

- **Open** `index.html` (offline). ← → / Space / click; `f` for full screen.
- `ws-NN.png` are 1920×1080 renders: `node render.js` (Playwright; loads `index.html?still`, which stops
  the blink animations so each PNG shows the lit frame).
- Every 5×5 picture is drawn from the LED indices and colour tuples in `Wand Module/lib/leds.py`
  (colours scaled up for a screen). The Simulator was not used: it runs games, not the wand's boot or
  idle code. Each status has a `file:line` citation in an HTML comment (paths relative to `Bag3/Code/`).
