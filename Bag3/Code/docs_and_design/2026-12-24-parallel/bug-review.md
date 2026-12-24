# Status note: Bug Review

**Session:** Bug Review. **Branch:** `claude/bug-review` (this note and `REVIEW.md` only, no code changes).
**Updated:** 2026-12-24

## Commits under review

| Part | Branch | Commit |
|---|---|---|
| 1. Splat driver | `claude/splat-library-cleanup` | `9b3310b1` (as expected) |
| 1. Hardware results | `claude/super-splat-bench-results` | `15326696` (moved on from `5c556912`) |
| 2. Splat Bar | `claude/splat-control-bar` | `b85685ea` (as expected) |
| 3. ChatBroadcast 2.0 | `design-2` | `16d69238` (as expected) |

## Done

- [REVIEW.md](REVIEW.md) part 1, Splat driver: 12 bugs, 2 of them medium, none high. Every finding was checked by a second reviewer.
- [REVIEW.md](REVIEW.md) part 2, Splat Bar: 8 code bugs, 8 design faults, 1 older bug. Every finding was checked by a second reviewer.

## Next

- Part 3 (ChatBroadcast 2.0): findings are being checked. Its hub connection section comes first, for Teacher App.

## Needs from others

- **Splat Bar:** B1 (serial link) before writing either main program, and D1 to D5 before writing the relay.
- **Splat Testing, if there is time:** the knob switch check for B2.
- **Splat Testing:** S12 (bench tool), and the real-press checks listed at the end of the report.
- **Teacher App:** S7 (the send check refuses some correct Splat games).
- **Nobody owns these:** the Splat driver bugs S1 to S6 and S8 to S11, wand code for D1, Dial and Box code for D6, `SplatCompanions/lib/nfc_reader.py` for O1.
- **Jenn:** D1 needs a decision, because its fix means new firmware on every wand near a bar.

## Knowledge impact

- `SplatControlBar/GAMES.md` will change with B4 (how often a game must call `tick()`) and B7 (which releases are kept). Bar game guidance should wait for both.
- `SplatCompanions/README.md:61` and `:148`: a note's stop is not "never lost" (S3).
- Splat guidance for the chat (Knowledge Sync): the Simulator shows a last color and sound that a real Splat mostly drops (S6).
