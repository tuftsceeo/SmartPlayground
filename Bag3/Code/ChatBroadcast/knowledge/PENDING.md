# Pending: do not teach yet

<!-- NEVER-SEND-PENDING: tools/pending_test.mjs fails if this file reaches the chat model or CoderKit. -->

Work that is not finished, so the other knowledge files must not mention it. When an item lands and
Jenn has cleared it, teach it in the files named here and delete the item, in the same commit.
"Hub" here means the Box, Dial or CrowPanel, never WebApp2's own hub.

| What is changing | Branch | Knowledge files it will affect | Before it is taught |
|---|---|---|---|
| **Splat bar, shared:** wands or displays ask it for a number of Splats; it assigns free ones and passes messages, or says there are not enough | `claude/splat-control-bar` | `game_types.md`, `game_patterns.md`, `troubleshooting.md`, a new `devices/` file | Works on hardware; Splat driver cleared; Jenn clears it |
| **Splat bar, whole class:** the bar runs the game for up to 12 Splats | `claude/splat-control-bar` | same as above | Same, and the 12-connection firmware |
| **12-connection firmware** for the bar | `claude/splat-control-bar` | none by itself | 12 Splats held on one board on hardware |
| **What replaces Splat tags**, including how a Splat joins a class | none yet | `platform.md` (`CLASS_ONLY`), `game_types.md` | Jenn decides; built; works on hardware |
| **New Splat driver** | `claude/splat-library-cleanup` | `devices/splat.md`, `game_patterns.md` (Splat notes), `troubleshooting.md` (no Splat Companion section yet), `simulator.md` | Jenn clears the driver; then close the rows marked "HELD: Splat driver" in the v2 review |
| **Teacher App:** live controls and a "Play" tile, one hub connection | `claude/teacher-app` | `policy.md`, `troubleshooting.md` | Stage 1 lands; then close the "HELD: Teacher App" rows |
| **CrowPanel Start and Stop from the app** | `claude/hub-firmware`, `claude/teacher-app` | `policy.md`, `troubleshooting.md` | Both sides land; works on hardware |
| **Hub firmware:** CrowPanel keeps to its own class, the Box clears the picked game, old game parts removed on a re-send | `claude/hub-firmware` | `troubleshooting.md`, `platform.md` | Plan approved, built, works on hardware |
| **Icon display button** | none yet ([design](../../docs_and_design/2026-12-17-icon-display-button-design.md)) | `devices/icon_display.md`, `game_patterns.md` | Display firmware reads it; works on hardware |
| **Rule board** | `claude/rule-board` | `game_types.md`, a new `devices/` file | Built, works on hardware, and Jenn clears it |
| **Games with no wand** | in `ed8c249c` (on this branch) | `interview.md`, `game_types.md`, `platform.md` (start signature), `policy.md` | A display-only and a Splat-only game sent from the hub to the device on hardware. The Dial lists them; sending has not been retried since that commit |
