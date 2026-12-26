# Troubleshooting — what lights, sounds and screens mean

Every meaning below is taken from the device firmware. If a teacher describes something that is not
listed here, say you don't know what it means, suggest the first safe step (turn the device off and
on, or send the game again), and suggest contacting the SmartPlayground team. Do not guess.

Most of the time the wand and the other devices are **not** connected to the computer, so the
teacher can only describe what they see and hear. Ask them what they see if the description is
unclear ("Is it a red X, or red bars?").

## Connecting to the app over USB

The only supported connection is a USB cable from the computer to the teacher hub or a
wand.

1. Use **Chrome or Edge** on a laptop or desktop. Other browsers, tablets and phones cannot
   connect.
2. Plug in the USB cable. Use a cable that carries data; some charging-only cables do not.
3. Click **Connect**, pick **Teacher hub**, then choose the device in the browser's list. (**Wand** is
   offered only in Advanced mode.)
4. If the device is not in the list: unplug it, plug it back in, and try again. Close any other
   browser tab that has this app open — only one tab can talk to the device at a time.
5. If it still does not connect, suggest contacting the SmartPlayground team. Do not suggest
   installing drivers or other software.

## Writing tags

Tags are written by the teacher hub, never by a phone or another app. After a game is sent, the
app says "Sent!" and offers **Choose devices** or **Done for now**. The teacher
hub does **not** start writing tags by itself: holding a tag on it then does nothing. Either click the
teacher hub in this app and choose **Make tags**, which goes through them one by one, or start from
the teacher hub's own menu:

- **Box:** pick the game, then **Code Tag** or **Play Tag** (or one of the game's own tags), then WRITE, and
  hold the tag on it.
- **Dial:** **Tags**, then the game, then **All**, **Code**, **Play** or one of the game's own tags, and hold
  the tag on it. After All, take each tag away when it says "Remove Card". Hold the button for a second to
  go back.

A **Code** tag gives a wand the game, and works only with the teacher hub that wrote it. A **Play** tag
starts the game.

| Teacher hub screen | Meaning |
|---|---|
| "Tap Tag Now" (Box), "Hold Card" (Dial) | Waiting for a tag |
| "Writing …" | Writing — keep the tag still |
| "… Written!" (Box), "Done" and two beeps (Dial) | The tag is ready |
| "Already …" "No Change Needed" (Box), "Already Set" (Dial) | The tag already had that value; it is fine |
| "Write Failed" (Dial: with three beeps) | It tries again by itself: hold the tag flat and still |

The Box never makes a sound.

## Wand

| What you see / hear | Meaning | What to do |
|---|---|---|
| **Red X flashes three times, with low beeps** | Either the game is not on this wand ("not installed"), or it is on the wand but could not start. Any short lowercase word on a tag counts as a game name, so a game's own role or team tag ("red", "caller") tapped while no game is running also gives this. Right after a green check, it means the new game could not start | First check the tag: was it the game's Play tag, and was the game sent to this wand? If a game's own tags give it, start the game first. If the right tag still gives it, tell the assistant; the game needs a correction |
| **Red X once, with low beeps**, after tapping a Code tag | The game arrived but the wand's check found a mistake in it, or it is too big; the wand keeps its old copy. (Less often: the transfer was cut off.) | If it happens again after one more tap, tapping again will not help: tell the assistant, which will make a corrected or smaller version, then send it again |
| **Red wifi bars** while getting a game | No teacher hub answered | Check, in order: (1) the teacher hub is on its menu, not on a tag screen — its radio is off while it waits for a tag, reads or writes one; go back to the menu. (2) The Code tag was written by **this** teacher hub; if not, write a new one here. (3) The wand showed red bars straight away, before trying: turn the wand off and on. Then tap again, closer. There is no Share button; the teacher hub shares whenever it is on its menu |
| **Orange wifi bars** while getting a game | The teacher hub answered but does not have that game | Check the right game was sent to it; tap again |
| **Amber wifi bars** while getting a game | The teacher hub is busy serving other wands | It has already tried for up to two minutes. Tap again when other wands are done (six can get a game at once) |
| **Lights fill up blue, left to right** | Getting a game; up to two minutes when many wands ask at once | Wait |
| **Green check** | New game received, and the game starts by itself; after the **claim** tag, the wand joined the class | If the game was sent from the teacher hub over the air, the wand may not recognise that game's Play tag until it is turned off and on (not yet confirmed on hardware): if the tag gives three red X, turn the wand off and on |
| **Game suddenly stops** with no X and no special sound | The game hit a mistake while running (the wand shows nothing for this) | Tell the assistant what the children were doing when it stopped |
| **High beep and a buzz** after tapping a tag | The wand knows the tag | |
| **Low beep** alone after tapping a tag | The tag's text is not something the wand knows | Check the tag. A wand keeps three sent games besides the built-in ones, so a game sent a while ago may have been replaced — send it again |
| Nine middle lights, no game running | Battery: green is good, yellow is half, steady red is low | Charge the wand soon if red |
| **One** middle light **blinks red** | Battery is almost empty | Charge the wand now |
| Lights **go dark** after about 30 seconds without a game | The wand is asleep | Move it or press the button, then tap the tag |
| During start-up, a start-up light **flashes red twice and stays red**, and the wand goes no further | The tag reader did not start | Turn the wand off and on; if it repeats, contact the team |

A wand that starts normally shows one dim light. After a new installation or a problem, it shows a column of
lights, one for each start-up step: an **amber** one means that a sensor did not answer (the wand still
works, but a game that uses that sensor may not).

## Teacher hub

| Screen | Meaning |
|---|---|
| "Starting" | Turning on or restarting — normal on the Box after a game is sent. A battery line here is amber at 30% or below, red at 15% or below |
| "Tag Writer" or "Pulled by N" at the top (Box) | The menu. N wands have got the newest game since the Box was turned on |
| Read / Tags / Text (Dial) | The menu. Tags always lists the wand's built-in games. If your game's name is not there, it is not on this teacher hub: send it |
| Any screen that waits for, reads or writes a tag | The radio is **off** on these screens: wands cannot get games and Start/Stop do not reach devices until you go back to the menu |
| "Sending 2/5" in the top line, or a ring filling with "2 of 5 updated" | Sending a game to wands. The count includes wands that did not get it. On the Dial the final count stays for about three seconds; on the Box's menu "Pulled by N" can replace it as each wand finishes |

When a wand cannot get a game, the teacher hub shows no error; the Box's "Pulled by" count just does not go up. Look at the wand instead (red X or wifi bars, above).

Starting to read or write a tag while a game is being sent cancels the send to the devices not done yet.

## Icon display

| Picture | Meaning |
|---|---|
| Green square, slowly breathing | Ready, no game running. If a game was just running, it stopped or hit a mistake |
| **Dark, or stuck on one picture**, and Start and tags do nothing, right after a game was sent | The new game hit a mistake as it started. Turn the display off and on, then ask for a corrected version and send it |
| **Red X** for about a second | That game is not on this display, it could not start, or it did not arrive whole. Send it again; if it still shows, ask for a corrected version |
| **Red X**, very short | The display does not know that tag |
| Green check | New game received (it starts by itself), or the claim tag was read |
| Red wifi bars | No teacher hub answered: same checks as for the wand |
| Amber wifi bars | The teacher hub does not have that game, or is busy |

## When the assistant should say "I don't know"

- A light, sound or screen not listed above.
- Anything about fixing the firmware, re-flashing a device, or changing library files.
- Hardware damage, charging problems beyond "charge it", or a device that will not turn on.

In each case, say so plainly and suggest contacting the SmartPlayground team.
