# Status note: Bug Review

**Session:** Bug Review. **Branch:** `claude/bug-review` (this note, `REVIEW.md` and `KNOWLEDGE_SYNC_REVIEW.md` only, no code changes).
**Updated:** 2026-12-25

## Commits under review

| Part | Branch | Commit |
|---|---|---|
| 1. Splat driver | `claude/splat-library-cleanup` | `9b3310b1` (as expected) |
| 1. Hardware results | `claude/super-splat-bench-results` | `15326696` (moved on from `5c556912`) |
| 2. Splat Bar | `claude/splat-control-bar` | `b85685ea` (as expected; has since moved on, not reviewed) |
| 3. ChatBroadcast 2.0 | `design-2` | `16d69238` (as expected) |
| 4. Knowledge Sync (added by the coordinator) | `claude/knowledge-sync` | `ac047d24` |

## Done

- [REVIEW.md](REVIEW.md) part 1, Splat driver: 12 bugs, 2 of them medium, none high. Every finding was checked by a second reviewer.
- [REVIEW.md](REVIEW.md) part 2, Splat Bar: 8 code bugs, 8 design faults, 1 older bug. Every finding was checked by a second reviewer.
- [REVIEW.md](REVIEW.md) part 3, ChatBroadcast 2.0 without the hub connection: 10 bugs, 2 of them medium, none new in design-2.
- [REVIEW.md](REVIEW.md) part 3, hub connection: 9 bugs, 1 high (H1), 2 medium (H2, H5). None new in design-2.
- [REVIEW.md](REVIEW.md) closing sections: bench checks in order, and what was not reviewed.
- [KNOWLEDGE_SYNC_REVIEW.md](KNOWLEDGE_SYNC_REVIEW.md): facts, merges, tests and the copy into TeacherApp. 12 findings: 1 high (K1), 6 medium, 5 low.

## Next

- Nothing planned. Splat Bar's code after `b85685ea` is not reviewed; that needs Jenn's word.

## Needs from others

- **Knowledge Sync:** K12 first, then the text fixes K1 to K11.
- **Teacher App:** `briefSummary()` when the knowledge is copied (KNOWLEDGE_SYNC_REVIEW.md, section 4).
- **Icon display firmware, no owner:** K1, catch an error when a just-sent game starts.
- **Splat Bar:** nothing new. Its note says B1 to B8 are fixed and D2 to D5, D7 and D8 are in its spec. I have not checked that. Its request to review the newer code waits for Jenn.
- **Splat Testing, if there is time:** the knob switch check for B2.
- **Splat Testing:** S12 (bench tool), and bench check 1: a press tool that runs with the companion's own `main.py` and ESP-NOW on.
- **Teacher App:** S7 (the send check refuses some correct Splat games), A1 and A2, and the hub section first: H1 (port the fix from `fix-hub-state`), then H5 and H2.
- **Nobody owns these:** the Splat driver bugs S1 to S6 and S8 to S11, wand code for D1, Dial and Box code for D6 and H9, `SplatCompanions/lib/nfc_reader.py` for O1.
- **Jenn:** D1 needs a decision, because its fix means new firmware on every wand near a bar.

## Knowledge impact

- `SplatControlBar/GAMES.md` will change with B4 (how often a game must call `tick()`) and B7 (which releases are kept). Bar game guidance should wait for both.
- `SplatCompanions/README.md:61` and `:148`: a note's stop is not "never lost" (S3).
- Splat guidance for the chat (Knowledge Sync): the Simulator shows a last color and sound that a real Splat mostly drops (S6).
