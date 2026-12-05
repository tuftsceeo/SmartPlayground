# Hot Potato (`hot_potato`)

Wands + one or more Icon Displays. The user's game (2026-12-04), fixed so that
several displays can run it at once.

- **Files:** `hot_potato.py` (wand), `hot_potato_icon.py` (display), `hot_potato.tags.json`.
- **Cards:** `leader` (the wand that holds its button to start a round).
- **Who decides:** one display. Each display adds its `src` (from its address) to
  its messages; the display with the lowest `src` heard in the last 2 s picks the
  holder, and the others copy its screen. Wands obey only that display. If it
  goes quiet for 2 s, the next display takes over.
- **Why:** with two displays, each picked its own holder, so two children held
  the potato at once (the user, 2026-12-04).
- **Test:** `tests/hot_potato_multi.py` runs 2 displays and 3 wands on a fake
  radio: at most one holder, and a round still runs after the deciding display
  is switched off. The pre-fix files fail it (2 holders).
