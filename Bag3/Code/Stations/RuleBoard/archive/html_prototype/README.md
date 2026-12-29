# Archived: Rule Board HTML prototype

Archived 2026-12-26 at Jenn's request. The look and the child's steps have known problems and are being redesigned in another session. Kept for reference; not maintained.

- `rule-board.html`: the page. `pictures/`: six screenshots of it.
- `web/`: its source. `web/build.py` built the page from the firmware files of that time.
- `tests/page.mjs`: its test.
- `first_drawings.py`: the first version's display drawings. The firmware now shows placeholders.
- The firmware has moved on, so `web/build.py` and `tests/page.mjs` only fit commit `53b76393`. `rule-board.html` itself still opens and works.
- **Still in use:** `web/vendor/` (MicroPython) runs the firmware tests in `../../tests/`.

## Open the page

Download `rule-board.html` and double-click it. It needs no internet. It runs the same MicroPython files as the wand and the board.

1. **Click** "Touch the wand here".
2. **Click** "Lay it flat", then the red button.
3. **Click** "Hold it upright", then the red button.
4. **Drag** "Point up": the lights go from blue to red.
5. **Move** the sliders and touch again to add a second rule.

"Set the ends by" at the top switches between showing it and the knob.

## Try it with a few children (10 minutes)

One tablet or laptop, one adult, 2 or 3 children, one at a time. Use "showing it". Set light to brightness before starting. Hide the lower part of the page.

| Minutes | Do | Watch for |
|---|---|---|
| 0–1 | Say "This makes the wand do things." Nothing else | What they touch first |
| 1–3 | Point at each slider picture: "What is this?" | Which pictures are misread |
| 3–6 | "Can you make the wand change color when you tip it?" | Do they set both sliders? Do they get the two ends? |
| 6–8 | "Can you make it play a sound too?" | Do they expect the first rule to stay? |
| 8–10 | Switch to "the knob", same color task | Which way needs fewer hints |

Write down each hint you give. A step that needs a hint from most children needs a redesign. A screen cannot show whether children can hold a real wand still while pressing; that needs hardware.
