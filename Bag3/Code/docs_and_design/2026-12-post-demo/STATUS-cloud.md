# Cloud status (12_3_fixes)

Updated: 2026-12-04 10:35 UTC

| Task | State | Notes |
|---|---|---|
| C1 game tags check | done | merged; `tools/check_game_tags.py` reports drift in NFC Station and Live_Page copies (not fixed) |
| C2 add an ingredient (corn) | done | merged; corn icon (291 icons), Cooking + Corn example, room test OK; icon not seen on hardware |
| C3 Find Me keeps running game | in progress | sub-session, branch pd-c3-findme. **Not ready for H5.** |
| C4 check_tags fix | done | merged; check_tags.mjs passes |
| C5 remote pages | done | merged daa5feda; remote off-device tests 0 failures |
| C6 pairing doc | done | first come, first served recorded as the design |
| C7 (stretch) card-mode scans | done | merged; `card.exit` on Box and Dial, app retries scan once; not on hardware |

H5 reads the C3 row. When it says **ready for H5**, it lists the exact device files to copy.
