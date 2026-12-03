# ChatBroadcast Quick Start for Teachers

Captured 2026-12-03 on branch `demo-12-2`, Chrome at 1440×900 and 100 % zoom, with a Broadcast Box as the controller (the teacher hub).

## 1. Open the app

![Main screen](01-open-app.png)

**Click Start from scratch.**
First you type the class's magic code; you'll see the three choices after that.

## 2. Connect a controller

![Connect overlay](02-connect.png)

**Plug in, click Connect.**
Pick **Teacher hub**, then choose its port from the browser's list.

## 3. Open the teacher hub

![Teacher hub tiles](03-controller.png)

**Click Teacher hub ready.**
Three tiles: Games, Devices, Make tags.

## 4. See your devices

![Devices list](04-devices.png)

**Click Devices.**
Devices are grouped under Mine, Not assigned or Other controller. The coloured dots tell the companions apart, and Find Me makes a device flash.

## 5. Claim a device

**Tap wand on claim tag.**
On the controller, open Utilities → claim, then tap the wand on it. The wand then shows under Mine. (No picture yet.)

## 6. Make a game

![Chat reply and code](06-make-game.png)

**Type your game idea.**
Example: "a wand game where tapping a red card turns the wand red". Click **See the code** to view the code.

## 7. Try it

![Simulator](07-simulator.png)

**Click the red tag.**
The simulated wand lights up red.

## 8. Send it

![Send dialog and device list](08-send.png)

**Click Send to teacher hub.**
Then click Choose devices. Only devices under Mine are ticked. Press Start to play.

## 9. Make the cards

![Make tags](09-make-tags.png)

**Make tags, pick game.**
Tick the tags you need, press Start, then tap each blank card when asked to tap a tag.

## 11. For experts: Advanced mode

![Advanced mode](11-advanced.png)

**⋮ → Advanced mode.**
Adds a Wand tile to Connect, plus tilt and dial controls on the simulator.

## 12. Update a device (Flasher)

![Flasher](12-flasher.png)

**Pick device, then Upload.**
Open `localhost:8000/Live_Page/Flasher/`. Under "Advanced: type a branch or tag" enter `demo-12-2`, pick the device, click Connect, then **Upload & Run**.

---

## Skipped steps

- **5. Claim a device**: text only. No photo of the claim step was provided.
- **8. Start**: no device was under Mine, so nothing was ticked and Start wasn't pressed. Red Card was stored on the Box but not sent to any device.
- **9. "Tap a tag"**: the screen after Start wasn't captured, and no tags were written.
- **10. Paper remote (Push games)**: there was no Push games button anywhere, with no Paper remote in range.
