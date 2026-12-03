# Domain Concepts & Verified AoE2 DE Invariants

- **Map Dimensions:** Standard sweet spot is `144×144` to `240×240` (`20,736` to `57,600` tiles). `480×480` (`230,400` tiles, `5.76×` `200×200`) is exceptional only when distance is the core mechanic, capped at `<= 15k–20k` objects.
- **Elevation (`0–16`):** Valid range in DE is `0..16`. Water and adjacent shore (`>= 2–3` tiles inland) MUST share the same elevation (`0/N` water-land elevation steps).
- **Terrain Layering (`tile.layer`):** Stores `-1` (no overlay) or a numeric `TerrainId` (`6, 9, 41, 70, 71, 78, 102...`), NOT `0–3`. Official baseline `layer` coverage is ~`15%–50%` (e.g., `F7_1_Bukhara` `28.2%`, `Apranik_1` `34.4%`, `K3_Kotyan_1` `24.7%`).
- **Cliffs (`CLIFF_*`):** Placed as Gaia (`PlayerId.GAIA` / P0) `OtherInfo` units (`CLIFF_DEFAULT_1=264..9`, etc.) with `rotation` and `initial_animation_frame`, oriented along DEM gradients. Do NOT spam `1776 BLOCKER` to patch terrain leaks.
- **DifficultyLevel Enum (Inverted):** `EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`. Always reference by enum name.
- **AI–Trigger Bridge:** Passive garrisons use `no_move.per`/`Freeze.per`/`NoneAi.per`. Active AIs use `#load-if-defined DIFFICULTY-*` and synchronize with triggers via `(event-detected trigger X)` / `(set-signal X)`.
- **Campaign Packaging:** `.aoe2campaign` (`2.00` container) + `<name>.json` (`SlideShow` narration/audio `.wem`) + `<name>_layout.json`. `info.json` is Steam mod metadata only, not chapter order.
