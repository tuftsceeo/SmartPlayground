# CoderKit: what depends on this folder

Paths start at `Bag3/Code/`. `CoderKit/skill/` and `CoderKit/artifact/` are built from ChatBroadcast by `CoderKit/tools/build_skill.mjs`: rebuild after any change to the knowledge, never edit them by hand.

- **Docs:** `CoderKit/README.md`, `CoderKit/skill/SKILL.md` (hand-written)
- If you change `CoderKit/tools/build_skill.mjs`: check `ChatBroadcast/tools/pending_test.mjs`
- If you change `CoderKit/coderkit.js`: check `CoderKit/tools/kit_test.mjs`, `ChatBroadcast/js/prompt/buildRequest.js`, `CoderKit/skill/SKILL.md`
- If you change `CoderKit/sim.js`, `CoderKit/sim-core.js`: check `Simulator/README.md`
