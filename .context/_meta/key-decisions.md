# Key Decisions Summary (v0.3)

All 11 ADRs are authoritative in `.specify/memory/constitution.md`:
- **ADR-01:** Dual-Track (Typed IR Compiler for Greenfield; Transactional Patcher / Strangler for Repair).
- **ADR-02:** HARD structural/logic/spatial invariants (`greenfield_strict` on reopened binary + `.npz`, zero waivers, `ruins_whitelist` HARD) vs SOFT biome `diagnostic_ranges` (`waivers.yaml`) vs runtime acceptance (`playtest_report.yaml`). Tripartite status; `COBERTURA INDISPONÍVEL` blocks release.
- **ADR-03:** Mission Card + Beat Graph + 6-level difficulty pacing timeline (`EASIEST..EXTREME`) replace rigid `1:1 objective ↔ trigger` parity.
- **ADR-04:** Four-Scale composition (`Skeleton -> Elevation/Terrain -> SettlementPlanner -> Gaia Ecology`) with `scale_policy` (`relative | absolute | clamped`) and shared `OccupancyGrid` (`colliding_static`, `chainable`, `non_colliding`) across square sizes `[120, 144, 168, 200, 220, 240, 480]`.
- **ADR-05:** Repair E3 only touches non-colliding `layer`/decor outside the contractual mask, verified by 8-connected BFS diff with corner rule.
- **ADR-06:** Surgical repair neutralizes triggers (`[DEPRECATED]`) instead of deleting; `unit_reference_id` stays immutable.
- **ADR-07:** Objective boundary between Triggers (visible beats, diplomacy), `.per` (autonomous AI + `DIFFICULTY-EASY/MODERATE/HARD/...`, `immobile_tribe.per`, `(event-detected)` ↔ `AI_SCRIPT_GOAL`), and XS (counters/telemetry under static whitelist).
- **ADR-08:** Disposable subprocess per `(file, operation)` + Patch Canary on every AoE2 DE update (`StartingAge`, `TerrainId`, `WATER_TERRAIN_IDS`, `WallIds`, `GateIds`, `RuinIds`, `FOOTPRINT_TABLE`).
- **ADR-09:** `debug` (with `xsChatData` + beat jumps) vs `release` (`L4-12` zero-debug gate).
- **ADR-10:** All 8 canonical skills in repo `.agents/skills/` (5 Level 1 CLI+Web, 3 Level 2 CLI-only); single deterministic Web export target `exports/web/claude_ai/` via `src/aoe2_factory/exports.py` (`dist/claude_ai_skills/` revoked); zero third-party binaries in Git; no auto-sync into `~/.agents/skills/`.
- **ADR-11:** `Original -> Work -> Candidate` preservation; staging candidate emission + isolated `greenfield_strict` + mandatory `RT-01` before atomic `os.replace` promotion (preserving prior release on failure); `build_manifest.json` with `input_hash`, `artifact_hash`, and `seed_bundle`.
