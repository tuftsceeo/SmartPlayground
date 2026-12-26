/**
 * builtinGames.js: the games every Bag3 wand has built in, for the Play page.
 * slug is the name fleet.start sends: a key of GAME_MODULES in the wand's
 * main.py (tools/play_test.mjs checks them). Bench-only games are left out.
 */
export const BUILTIN_GAMES = [
  { slug: "colorquest", name: "Color Quest", info: "Find the color tags in order. Needs a Color Quest station." },
  { slug: "freezedance", name: "Freeze Dance", info: "Dance on green, hold still on red. One wand is the caller." },
  { slug: "jumpin", name: "Jump In", info: "Press the button and the wand blinks green." },
  { slug: "cooking", name: "Cooking", info: "Tap ingredient tags, then hold the button to see the dish." },
  { slug: "melody", name: "Melody Builder", info: "Tap note tags to build a tune. The button plays it." },
  { slug: "shake", name: "Shake Fill", info: "Shake harder to light more of the wand." },
  { slug: "shakerainbow", name: "Shake Rainbow", info: "Shake to climb through the rainbow colors." },
  { slug: "rainbow", name: "Rainbow Show", info: "Shows the battery level, then a rainbow." },
  { slug: "jump", name: "Jump Counter", info: "Each jump lights one more light." },
  { slug: "sound", name: "Bell Choir", info: "Each wand gets a note. Hold the button to ring it." },
  { slug: "nfcsound", name: "Tag Bell Choir", info: "Tap a note tag to pick a note. Hold the button to ring it." },
  { slug: "simpleicecream", name: "Simple Ice Cream", info: "Press to add scoops, then flip the wand to see the flavor." },
  { slug: "multiicecream", name: "Multi Ice Cream", info: "Build up to three scoops. Flip the wand after each one." },
  { slug: "gestures", name: "Gestures", info: "Teach the wand a move, then see if it knows it. Uses color tags." },
];
