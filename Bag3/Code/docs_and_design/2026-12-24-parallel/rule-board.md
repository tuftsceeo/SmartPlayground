# Status note: Rule Board

**Session:** Rule Board. **Branch:** `claude/rule-board`, from `midDecember-additions` `f1b5fbbc`. **Updated:** 2026-12-26.
**NOT TESTED ON HARDWARE.** Files: `Bag3/Code/Stations/RuleBoard/`. Start with its `README.md`; design in `DESIGN.md`.

**On hold (Jenn, 2026-12-26):** the look and the child's steps come first, in another session. This session is firmware only and starts no hardware work until then.

## Done

- **Web page, archived** in `archive/html_prototype/`: one file, no downloads. Both sliders, both displays, a wand to tilt, lean, shake, press and light. Touch to pull works. Both ways to set the ends. Runs the real wand and board files in MicroPython.
- **Rule engine** `wand/ruleboard.py`: six inputs, six outputs, one rule per output, several at once. At most 16.3 KB while running (64-bit upper bound).
- **Draft firmware** `board/`, tested on fakes. `gather.py` collects each panel's files.
- **Getting the rule:** today's `getcode` tag and pull path. No wand change needed.
- **Tests:** 30 engine, 2 firmware, 4 against the repo's own code (real wand receiver and Dial sender with lost packets), and one page run with sound, knob, three rules, lost answers and phone size. Existing Simulator tests: 99 + 16 pass, before and after.

## Next

1. Wait for the new design, then list what it changes in `board/` and `wand/`.
2. After that, and only when Jenn asks: confirm pins, check the `Epaper` driver, try one CrowPanel.

## Guesses

- Every pin and I2C address, the display commands, and how the display's two halves split.
- That Elecrow uses the Good Display panel whose limits the design follows.
- Loudness steps, LED look, and whether the light sensor sees the wand's own LEDs.
- That children read these pictures. Tilt and pitch look alike and are the likeliest mix-up.

## Questions for Jenn (work goes on with the recommendation)

1. **Which reader is on the slider prototypes, PN532 or WS1850S?** Built for PN532. WS1850S needs a small change in `main.py`.
2. **Sound while the button is held, or on and off with each press?** Built: while held. *Recommendation:* keep; a child sees at once what it does.
3. **If-else for other inputs, such as "bright: sound on"?** Only the button has it. *Recommendation:* decide after the first try with children.
4. **How should a child clear all rules?** Today: stop card or power off. *Recommendation:* keep.
5. **Will it be used below freezing?** The display is rated from 0 °C.
6. **Can elecrow.com be allowed for cloud sessions?** It holds the pin map and example code.

## Needs from others

- **Wand (no owner):** nothing. The game uses one of the three custom game places, so a wand with three other games drops one.
- **Splat Bar:** tell us when wand-to-Splat messages are fixed. "A Splat" is kept free as a later output.
- **Dial and CrowPanel (no owner):** `code_link.py`, `code_sender.py`, `stats_log.py` and `pn532_bus.py` are used as they are; please keep `CodeSender` and `NativeManager` calls stable.
- **Knowledge Sync:** see below.

## Knowledge impact

| Item | State |
|---|---|
| Messages `rb_ask`, `rb_rule`, `rb_pick` | Coded, simulated only |
| Tag text `rbi:<input>`, `rbo:<output>` (slider stickers) | Coded, simulated only |
| Tag text `getcode:ruleboard@rule1` | Today's tag form, new slug `ruleboard` |
| Station "Rule Board" | Draft, no board built |

No clash with names on the other session branches or the Splat Bar's `SPEC.md` (searched 2026-12-25). **Do not teach any of these to the chat model yet.**

## Seen on the way, not changed

- `code_link.py` and `code_sender.py` differ between `BroadcastDial/BDialFirmware/` and `Experiments/CrowPanel5_Display/`. The Dial's copies are used here.
