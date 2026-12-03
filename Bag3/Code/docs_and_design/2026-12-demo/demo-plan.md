# Demo prep plan (12/2 evening, 2 hours)

Branch `demo-12-2` (from `joint-claim-splat` b7c942e3 + the hardware-run fixes, 08c8efa2).
Fallback: `joint-claim-splat` at b7c942e3. Each cloud session works on `demo-<name>`, branched
from `demo-12-2`; oversight merges into `demo-12-2`. No pull requests.

## Must-have order (user)
1. Device updates + one real test game (local).
2. Controller menu + remote tag-writing UI (app + controller firmware).
3. 4 demo games.
4. Slideshow (nice to have).

## Who does what
| Work | Who | Branch |
|---|---|---|
| App: hide Wand connect (advanced only); pre-tick only Mine; controller first page (Games / Devices / Make tags); Devices page; Make-tags walkthrough; Paper remote rows + "Push games" | Cloud **D1 app** | `demo-app` |
| Controller firmware: `tags.*` commands (regular Dial first, then Box, then emulator Dial, CrowPanel if time); `fleet.set` passes `gm`; refuse game slugs over 16 letters | Cloud **D2 controllers** | `demo-ctrl` |
| Splat companion on M5 Capsule (ESP32-S3): its one LED cycles the ID code | Cloud **D3 capsule** | `demo-capsule` |
| M5Paper remote: status reply, pushed game names become start buttons (send to all) | Cloud **D4 remote** | `demo-remote` |
| 4 demo games + 3-slot check on wand, display, companion | Cloud **D5 games** | `demo-games` |
| Slideshow of component capabilities | Cloud **D6 slides** | `demo-slides` |
| Update 12 wands, 2 Capsules, Paper remote, CrowPanel; remove old test games from controllers; run a test game; later deploy merged firmware | Local agent | `joint-hw-run` results |

## Message formats (fixed by oversight; additive)
**App → controller (JSON over USB, same framing as `fleet.*`):**
- `{"cmd":"tags.games"}` → `{"type":"ok","cmd":"tags.games","games":[{"slug","name","tags":[{"label","text"}]}],"mode":"write"|"emulate"}`. Built from the controller's existing per-game tag groups (`_groups`) plus the Utilities group.
- `{"cmd":"tags.write","label":L,"text":T}` → `ok`, then events `{"type":"tag_write","label":L,"state":"waiting"|"written"|"failed"|"showing","why"?}`. Writer controllers: screen shows "Tap a tag: L"; `written` after verify. Emulator Dial: it emulates T and reports `showing`; the app's Next ends it.
- `{"cmd":"tags.cancel"}` → `ok`; controller returns to home and its radio serves again.
- While a tag step is open the controller may answer `fleet.*` with `not_serving` (known issue); the app's Done/cancel always sends `tags.cancel`.

**Paper remote:**
- Status reply `kind` = `"paper_remote"`, letter **R**, with `v`. Unclaimed; never filters by `cls`.
- App pushes names with `fleet.set {mac, gm:[slug,...]}` → `set_config {mac, cls, gm}`. The remote stores them in `/remote_games.json` (at most 8, slugs at most 16 letters) and shows one start button each; a press broadcasts `{"type":"start_game","name":slug}` with no `cls` (everyone nearby).

**Capsule companion:** reports `kind` `"splat_companion"` like the XIAO companion (letter S). Its single LED shows c1 → c2 → c3 in turn (about 0.7 s each), breathing when paired; low battery = 3 red blinks, as on the XIAO.

## Rules
Minimal diffs. No hardware in cloud sessions. No physical assumptions: pins come from repo code or vendor docs and are listed for the user to confirm before deploy. Memory rule: nothing new imported or allocated before the radio. Teacher text under 5 words. Report to oversight (session_014nmW9kwgyGouF7rfbCkBXr) with the four headings.
