# Cloud status (12_3_fixes)

Updated: 2026-12-04 10:45 UTC

| Task | State | Notes |
|---|---|---|
| C1 game tags check | done | merged; `tools/check_game_tags.py` reports drift in NFC Station and Live_Page copies (not fixed) |
| C2 add an ingredient (corn) | done | merged; corn icon (291 icons), Cooking + Corn example, room test OK; icon not seen on hardware |
| C3 Find Me keeps running game | **ready for H5** | merged. Copy ONLY `Bag3/Code/Wand Module/flash_bundle/wand_main.mpy` (from origin/12_3_fixes) to the spare wand as `/wand_main.mpy`; keep its one-line `/main.py` stub. Don't copy `main.py` source (compiling on the wand fragments the radio's memory). sha256 starts `abe4618e642f9cd3`. Pass = log shows `findme: kept <game>`, no `finddevice` start, no game exit. Companion `main.py` also changed; not part of H5. |
| C4 check_tags fix | done | merged; check_tags.mjs passes |
| C5 remote pages | done | merged daa5feda; remote off-device tests 0 failures |
| C6 pairing doc | done | first come, first served recorded as the design |
| C7 (stretch) card-mode scans | done | merged; `card.exit` on Box and Dial, app retries scan once; not on hardware |

H5 reads the C3 row. When it says **ready for H5**, it lists the exact device files to copy.
