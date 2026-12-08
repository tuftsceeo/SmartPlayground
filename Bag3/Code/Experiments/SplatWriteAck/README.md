# SplatWriteAck (temporary experiment, 2026-12-04)

Do companion-to-Splat BLE commands get acknowledged, and are some dropped?

`lib/ble_splat.py` is `SplatCompanions/lib/ble_splat.py` at `a1dfd703` with two changes:

- `_write_command` writes with response (`gattc_write(..., data, 1)`), so the stack raises
  `_IRQ_GATTC_WRITE_DONE` with a status for every command. Stock code writes without
  response, so it gets no delivery signal and its `BLE write error` print can never fire.
- The WRITE_DONE handler counts status-0 acks and prints `ACK writes=N acked=N errs=N` every
  50 writes.

Copied to `/lib/ble_splat.py` on three companions only. To undo, copy the stock
`SplatCompanions/lib/ble_splat.py` back and reset.

## Round 2: 100 ms pacing

Result of round 1 (user report + logs): the red (C) and blue note Splats misbehaved while their
companions logged every write acked (status 0, errs=0). Delivery is fine; the Splat drops or
overrides commands it has accepted.

`lib/splat_link.py` is the stock copy with `ble_splat._WRITE_PACE_MS = 100` (stock 50), to see
whether more spacing between commands stops it.

## Round 3: note-deal logging

Round 2 (100 ms pacing): still all writes acked, but on these 3 boards the hint was off (no note
received) or two showed C/red (each dealt to itself). `splat_piano.py` here is the a1dfd703 copy
with two prints: `PIANO rx` for every splat_piano message heard (sender src, whether it carries a
deal, this board's note in it) and `PIANO tx` for every broadcast (dealer or not, srcs seen,
own note). Copied to `/splat_piano.py` on the 3 boards.

## Note for later (2026-12-04, not part of this test)

`SplatCompanions/splat_piano.py` sends a "here" broadcast every `SAY_MS` = 1000 ms. With 8
companions, each board reads about 8 ESP-NOW messages a second, which is a lot for the rare case
where a companion drops out. The user suggests one every 5 s instead. `GONE_MS` (2000) would have
to grow with it, to at least 2–3 × `SAY_MS`, so that one lost message doesn't drop a board.
Not changed yet.
