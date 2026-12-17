# Smart Playground

Smart Playground is a research project of the FET Lab at the Tufts University Center for Engineering
Education and Outreach (CEEO). Children use handheld wands and other small devices on a playground.
They start games and build short programs by tapping NFC cards on a wand. Teachers run and change
the games from a browser.

This repository holds the device software and the web apps used in the project. It is a research
prototype: things change often, and some features are unfinished.

## Web apps

All apps are on the project site: **<https://tuftsceeo.github.io/SmartPlayground/>**. To connect to
a device you need Chrome or Edge on a computer, and a USB cable.

| To…                                     | Open                                                                                    |
| --------------------------------------- | --------------------------------------------------------------------------------------- |
| Make or change a game by chatting       | [Playground Coder](https://tuftsceeo.github.io/SmartPlayground/ChatBroadcast/) (in testing) |
| Try a wand game without a device        | [Simulator](https://tuftsceeo.github.io/SmartPlayground/Simulator/)                     |
| Install or update a device's software   | [Flasher](https://tuftsceeo.github.io/SmartPlayground/Flasher/)                         |
| Run games on wands from a computer      | [WebApp2](https://tuftsceeo.github.io/SmartPlayground/WebApp2/)                         |
| Draw or edit LED icons                  | [Icon Maker](https://tuftsceeo.github.io/SmartPlayground/IconEditor/webapp/)            |
| Look up what a wand icon means          | [Wand Icon Reference](https://tuftsceeo.github.io/SmartPlayground/wand_icons.html)      |

## About the project

- **Project site:** <https://sites.tufts.edu/smartplayground/>
- **Problems and questions:** open an [issue](https://github.com/tuftsceeo/SmartPlayground/issues).

## Repository map

| Path                       | Contents                                                                           |
| -------------------------- | ---------------------------------------------------------------------------------- |
| `Bag1/`, `Bag2/`, `Bag3/`  | Device software, one folder per hardware generation ("Bag"); higher numbers are newer |
| `Live_Page/`               | The web apps published on the project site                                         |
| `ChatApp/`                 | A preliminary prototype of Playground Coder                                        |
| `docs/`                    | Notes on system capabilities, the hardware inventory and known issues              |
| `old_stuff/`, `WebAppDocs/` | Archived; not maintained                                                          |
| [`AGENTS.md`](AGENTS.md)   | Notes for developers and AI coding agents: terms, branches and hardware rules      |

## Acknowledgments

Developed by the Future Education Technology (FET) Lab at the Tufts University Center for
Engineering Education and Outreach.

This material is based upon work supported by the National Science Foundation under Grant No. 2301249. Any opinions, findings, and conclusions or recommendations expressed in this material are those of the author(s) and do not necessarily reflect the views of the National Science Foundation.
