# Game types: pick the row first

Before writing any code, **state the row in one line** ("Type 2: one wand and its Splat").
**Pick the simplest row that fits.** Priorities: simple, memorable, consistent, small memory.
A child can recall one or two starting steps, no more.

## Axis 1: who decides

| Value | Players | Joining | Child's start |
|---|---|---|---|
| alone | one child, or every child separately | none | tap the game card |
| leader | whole class; one wand or station sends, the rest follow | open | tap the game card |
| equal | whole class; every wand broadcasts | open | tap the game card |

## Axis 2: stations used

None, or one or more stations. A **Splat is a station**: each Splat has its own Splat
Companion, which runs the game's `[DEVICE: splat]` file (that device's section). A wand never
drives a Splat itself; the wand and the Splats talk over ESP-NOW.

## Modifier: teams

None, a team **NFC card**, or a **teacher command**. Never assigned by join order.

## Types

| # | Example | Who decides | Stations | Notes |
|---|---|---|---|---|
| 1 | solo wand game | alone | none | default |
| 2 | press the Splat, the wand reacts | alone or equal | 1-4 Splats, each with its companion | default when Splats are mentioned: a wand file plus a splat file |
| 3 | melody | alone | shared station, last write wins | not available yet: do not write |
| 4 | freeze dance | leader (teacher wand) | none | |
| 5 | freeze dance with music | equal, or the station leads | speaker or display | |
| 6 | team games | leader or equal | optional | plus teams |
| 8 | group game at a station | host = the station | that station | teams optional |

Every type uses the ordinary wand template. Groups, lobbies and Splat hosts are gone: a game
that needs several players uses role cards and, if it cannot start with fewer than N, the
waiting screen (game patterns section). Never declare `SPLATS_LOCAL`, `SPLATS_MIN`,
`SPLAT_HOST` or `PLAYERS_MIN` in a wand file: the wand refuses it.

## Not supported

- A Splat on a wand, or a wand pairing with Splats: each Splat plays from its own companion.
- Lobbies and hosts (a closed group chosen at one device).
