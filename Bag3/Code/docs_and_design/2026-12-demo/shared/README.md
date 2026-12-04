# Shared theme for the 2026-12 demo decks

`sp-theme.css` applies the Smart Playground design system
(`docs_and_design/Smart Playground Design System/`, same tokens as `Live_Page/.design_system/Sept 2026/`)
to `slides/`, `quickstart-slides/` and `wand-status/`. Each deck links it after its own `<style>`.

`fonts/` holds the system's own faces (Nunito variable, Patrick Hand; Latin subset, SIL Open Font
License) as woff2, so the decks work offline. The design system itself loads them from Google Fonts.

LED pictures (icons, 5x5 grids, Splat drawings) keep dark panels on purpose: they show lights.
