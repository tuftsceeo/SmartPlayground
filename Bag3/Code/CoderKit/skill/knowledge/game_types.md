# Game types: pick the row first

Choose the row for yourself before writing any code; don't write it in the reply.
**Pick the simplest row that fits.** Priorities: simple, memorable, consistent, small memory.
A child can recall one or two starting steps, no more.

## Axis 1: who decides

| Value | Players | Joining | Child's start |
|---|---|---|---|
| alone | one child, or every child separately | none | tap the Play tag |
| leader | whole class; one wand or display sends, the rest follow | open | tap the Play tag |
| equal | whole class; every wand broadcasts | open | tap the Play tag |

## Axis 2: other devices

None, icon displays, Splats, or both. Each Splat has its own Splat
Companion, which runs the game's `[DEVICE: splat]` file (that device's section). A wand never
drives a Splat itself; the wand and the Splats talk over ESP-NOW.

## Modifier: teams

None, a team **NFC tag**, or a **teacher command**. Never assigned by join order.

## Types

| # | Example | Who decides | Other devices | Notes |
|---|---|---|---|---|
| 1 | solo wand game | alone | none | default |
| 2 | press the Splat, the wand reacts | alone or equal | 1-4 Splats, each with its companion | default when Splats are mentioned: a wand file plus a splat file |
| 3 | freeze dance | leader (teacher wand) | none, or a display that shows the state | |
| 4 | team games | leader, equal, or a display as referee | optional | plus teams |

Every type uses the ordinary wand template. Groups, lobbies and Splat hosts are gone: a game
that needs several players uses role tags and, if it cannot start with fewer than N, the
waiting screen (game patterns section). Never declare `SPLATS_LOCAL`, `SPLATS_MIN`,
`SPLAT_HOST` or `PLAYERS_MIN` in a wand file: the wand refuses it.

## Not supported

- A Splat on a wand, or a wand pairing with Splats: each Splat plays from its own companion.
- Lobbies and hosts (a closed group chosen at one device).
- Music from a speaker: no device in this app plays songs. Wands and Splats play short sounds.
