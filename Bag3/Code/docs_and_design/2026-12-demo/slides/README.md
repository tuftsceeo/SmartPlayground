# Smart Playground demo slides (2026-12)

Teacher-facing capability slides: Icon Display, Splats, Wands, Controllers & ChatBroadcast.

- **Open** `index.html` in any browser (no network needed). ← → / Space / click to move, `f` for full screen.
- `slide-NN.png` are 1920×1080 renders. Regenerate with `node render.js` (Playwright).
- `icons.js` is generated from `Stations/IconDisplay/icons/*.py` by `node gen_icons.mjs icons.js`, using the
  icon editor's LED colour model (`IconEditor/webapp/js/pipeline/ledGamut.js`).
- Icon Display text/number/graph panels and Splat/wand drawings are mock-ups drawn from the code's
  constants (`draw16.py` font, `splat_api.py`, `leds.py`, `SplatCompanions/main.py`), not photos or
  Simulator captures.
