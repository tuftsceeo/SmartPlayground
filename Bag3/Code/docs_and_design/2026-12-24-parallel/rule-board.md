# Status note: Rule Board

**Session:** Rule Board. **Branch:** `claude/rule-board`, from `midDecember-additions` `f1b5fbbc`. **Updated:** 2026-12-29.
**NOT TESTED ON HARDWARE.** Files: `Bag3/Code/Stations/RuleBoard/`. Start with its `README.md`; design in `DESIGN.md`.

This session is **firmware only**. The design (r24) and the icons come from another session.

## Done (design r24)

- **Rules and wand game:** six inputs, six outputs, both pairs of ends, one rule per output, several at once.
- **Four buttons and their lights:** a press during a tag read or a screen refresh is not lost; a long press counts once.
- **Placeholder screens:** words, replaced one by one by icon files with no code change.
- **Speaker** on screen 2: a click at each new stop, a chime when a wand is given a rule.
- **Recovery:** lost messages, one screen restarting, a slider reader that fails.
- **Getting the rule:** today's `getcode` tag and pull path. No wand change needed.
- **Display driver** checked against Elecrow's code (commit `4a33ac0`) and the chip's datasheet, and fixed: the right half was mirrored, black and white were swapped, the picture was flipped top to bottom. Not run on a panel.
- **Tests:** 39 rule and board, 5 display, 2 start-up, 2 screens, 4 against the repo's own code. Simulator tests unchanged: 99 + 16 pass.

## Not done

- **Splat** as input or output: a named stop with no rule.
- **Icons:** none yet.
- Everything under "Only a real wand or board can confirm" in the `README.md`, axis directions first.

## Next

1. Put the icons in when they arrive.
2. Try one CrowPanel, only when Jenn asks: "First test on one display" in the `README.md`.

## Questions for Jenn (work goes on with the default)

1. **A wand has both a count and a number rule; both use all its lights. Which shows?** Default: the newer one.
2. **Which side is 1 and which is 6?** Default: 1 face up, 6 face down.
3. **Will it be used below freezing?** The display is rated from 0 °C.

## Needs from others

- **Wand (no owner):** nothing. The game uses one of the three custom game places, so a wand with three other games drops one.
- **Splat Bar:** tell us when wand-to-Splat messages are fixed.
- **Dial and CrowPanel (no owner):** `code_link.py`, `code_sender.py`, `stats_log.py` and `pn532_bus.py` are used as they are; please keep their calls stable.

## Knowledge impact

| Item | State |
|---|---|
| Messages `rb_ask`, `rb_rule`, `rb_pick` (`rb_rule` and `rb_pick` changed 2026-12-29) | Coded, simulated only |
| Tag text `rbi:<input>`, `rbo:<output>` (slider coins; names changed 2026-12-29) | Coded, simulated only |
| Tag text `getcode:ruleboard@rule1` | Today's tag form, slug `ruleboard` |
| Station "Rule Board" | Draft, no board built |

No clash with names on the other session branches or the Splat Bar's `SPEC.md` (searched 2026-12-29). **Do not teach any of these to the chat model yet.**

## Seen on the way, not changed

- `code_link.py` and `code_sender.py` differ between `BroadcastDial/BDialFirmware/` and `Experiments/CrowPanel5_Display/`. The Dial's copies are used here.
