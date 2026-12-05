# Architecture Pattern (Dual-Track v0.3)

## Track A — Greenfield (Four-Scale Pipeline + Typed IR Compiler)
- **E1 (`research_dossier.md`):** Historical facts vs. dramatic license, valid patch civs, biome anchors.
- **E2 (`campaign_manifest.yaml` + `map_spec.yaml` + Mission Cards + Beat Graphs):** Narrative/tactical beats, 6-level difficulty pacing, diplomacy matrix, `ruins_whitelist`, `scale_policy`, `waivers.yaml`.
- **E3 + Settlement (`terrain/` + `settlement/` -> `.npz` + `map_manifest.yaml`):**
  1. `build_skeleton_from_spec` (Euclidean/chamfer 3-4, fBm pad edges, separate `corridor_mask` vs `road_center_mask` `1–2` tiles, no silent fallback to Anshan).
  2. `_build_elevation` & `_paint_terrain_and_layer` (scaled flat band + fBm, zero-step `shore_lock`).
  3. `SettlementPlanner.plan` (shared `OccupancyGrid`: `colliding_static`, `chainable`, `non_colliding`, `FOOTPRINT_TABLE` parity anchoring, walls + gates, urban jitter).
  4. `_place_gaia_ecology` (continuous `CLIFF_*` polylines, `starter`/`exploration` resources, `ruins_whitelist`, optional trees within `gaia_optional_budget <= max_total_objects`).
  5. Persist `.npz` (`allow_pickle=False`) with `occupancy_kind` and `footprint_owner`.
- **E4 (`compiler/` + `ADR-11`):** Validate strict `ScenarioIR` + `signals` + manifest parity; emit to staging candidate; reopen in isolated subprocess (`.npz` sidecar transport for `480×480`); run `audit_scope="greenfield_strict"` + mandatory `RT-01`; promote atomically (`os.replace`) preserving prior release on failure; write `build_manifest.json` (`input_hash`, `artifact_hash`, `seed_bundle`).

## Track B — Repair & Rebalance (Transactional / Strangler)
- **E1 (`scenario_audit.yaml`):** Isolated read + reference graph + `RT-01` zero-diff round-trip qualification.
- **E2 (`repair_patch_spec.yaml`):** Chooses *Surgical*, *Strangler*, or *Clean Rebuild*; never mixes bug-fix with version migration.
- **E3/E4 (`repair/`):** Respects contractual mask, neutralizes triggers (`[DEPRECATED]`), preserves `unit_reference_id`, verifies via `audit_scope="legacy_static"` + `RT-01`.

## Shared E5 — Static Eligibility vs. Playtest Acceptance
- Static eligibility (`release_eligible`) requires zero HARD failures and `rt01_pass is True` on the reopened binary.
- Human acceptance (`playtest_report.yaml`) tracks `build_hash`, `input_hash`, `seed_bundle`, `scores`, and structured `functional_checks` (`HARD` failure blocks acceptance).
