# Hardware run — joint plan (final phase)

Status: ready (2026-12-02). All off-device checks pass on `joint-claim-splat`.
Run order, who does each part, and USB port use: [hardware-run-plan.md](hardware-run-plan.md).
The steps below are the checks it runs (R1–R13).

The one hardware session for the joint plan, on staging branch `joint-claim-splat`. Everything here
has passed off-device tests only. Follow `Bag3/Code/HARDWARE_PROTOCOL.md` for every USB step
(`mpremote ... resume`). Tick each box and note what you saw; that record is what oversight signs
off on.

Allow about 90 minutes. The Splat companion part has its own sheet:
[hardware-run-companion.md](hardware-run-companion.md) (do it at step 9).

## What you need
- [ ] Two controllers: **A** and **B** (Broadcast Dial and/or Broadcast Box), each on USB to a laptop.
- [ ] 3 or more Bag3 wands, plus **1 wand left on its current firmware** (not reflashed) for step 10.
- [ ] 1 Icon Display (optional; steps marked "display").
- [ ] 1 Splat companion board and 1 Splat (see the companion sheet).
- [ ] 2 blank NFC tags for the claim tags, plus your usual game cards.
- [ ] ChatBroadcast opened from the staging branch (`Bag3/Code/ChatBroadcast/`, served locally),
  not the hosted Live_Page copy, which doesn't have these changes yet.

## Questions to settle before you start
- [ ] Is **MicroPython v1.28.0** on the companion board? The Flasher copies files only.
- [ ] Can the other Splats stay off while the companion first boots? It keeps the first Splat it
  finds.

## Steps

1. **Flash the controllers.** Deploy the staging `BDialFirmware/` or `BBoxFirmware/` to A and B the
   usual way (HARDWARE_PROTOCOL.md "Routine updates").
   - **You should see:** each controller boots normally and ChatBroadcast connects to it.
   - [ ] A  - [ ] B  Notes:

2. **Flash the wands and display.** Open the Flasher from the staging branch
   (`Live_Page/Flasher/`), set its **advanced ref** to `joint-claim-splat`, and flash each wand
   (Bag3 Wand) and the Icon Display. Leave one wand unflashed.
   - **You should see:** each device boots to its normal idle screen.
   - [ ] Done  Notes:

3. **Write each controller's claim tag.** On controller A, open Utility Tags, choose **claim** and
   write it to a blank tag; label the tag "A". Repeat on B.
   - **You should see:** a normal write confirmation.
   - [ ] A tag  - [ ] B tag

4. **Claim devices.** Tap two wands (and the display) on tag A, and one wand on tag B.
   - **You should see:** a green check and the success beep on each device.
   - [ ] Done  Notes:

5. **Device list, three headings.** In ChatBroadcast connected to A, open the device list and scan.
   - **You should see:** A's devices under **Mine**, B's wand under **Other controller** (with
     "Tap tag to claim" and no Find or Edit), and any unclaimed device under **Not assigned**.
     The unflashed wand shows **Needs update**.
   - [ ] Done  Notes:

6. **Scan reliability (the 11-18 problem).** With games running on some wands, press Rescan on A
   and B about every second for 15 seconds, at the same time.
   - **You should see:** each list keeps every device ("Heard N of N"). No game stops.
   - [ ] Done  Count on A: ___ of ___  Count on B: ___ of ___

7. **Find Me.** On A, start a game on a Mine wand, then press Find Me on it.
   - **You should see:** the wand shows its ID (last 6 address digits one at a time, in one colour),
     beeps, then the game starts again from its beginning. Find Me isn't offered for B's wand.
   - [ ] Done  Notes:

8. **Edit a device.** On A, edit a Mine wand: nickname, shape and colour. Then Find Me again.
   - **You should see:** the list shows the nickname; Find Me shows the nickname letters in the
     chosen colour, then the shape. On B, the same wand can't be edited.
   - [ ] Done  Notes:

9. **Splat companion.** Work through [hardware-run-companion.md](hardware-run-companion.md).
   - [ ] Done  Notes:

10. **Old wand still works.** Tap the unflashed wand on a game card from A (getcode card), then
    play.
    - **You should see:** it downloads and plays as it did before.
    - [ ] Done  Notes:

11. **Card start, not installed.** On a flashed wand, tap a start card for a game it doesn't have.
    - **You should see:** the load-failure display (red X), then idle.
    - [ ] Done  Notes:

12. **Our class only.** In ChatBroadcast on A, make a small game where wands signal each other
    (for example "every button press adds one to a shared count"). When it asks "Other classes
    nearby?", choose **Yes, keep us apart**. Send it to A's Mine wands. Do the same on B and
    choose **No, just us**. (Optional: try both games in the Simulator first.)
    Play both at once, side by side.
    - **You should see:** A's wands ignore B's presses. B's wands react to everyone's.
    - [ ] Done  Notes:

13. **Controller start.** On A, choose a game and press **Start on N** for the Mine wands.
    - **You should see:** those wands start it; B's devices don't.
    - [ ] Done  Notes:

## After the run
Send oversight your ticks and notes (or paste them into this file and push). Oversight fixes what
failed through the sessions, then signs off and merges `joint-claim-splat` into
`Chat_to_Tap_Doggle`.
