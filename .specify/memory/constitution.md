# Constitution — `aoe2-campaign-factory`

> Authoritative over model training knowledge. Moves to `.specify/memory/constitution.md` when Spec Kit (`specify init`) is initialized. Architecture **v0.3**.

## 1. Locked Stack
- **Python `>=3.12`** (`pyproject.toml`, src-layout under `src/aoe2_factory/`)
- **`AoE2ScenarioParser==0.9.1`** as primary reader/writer (`DE:1.59 / trigger 5.0` target format)
- **`AoE2ScenarioParser==0.3.5`** strictly in a separate isolated venv for read-only audit of `1.54 / trigger 3.9` scenarios
- **`PyYAML>=6.0`**, **`numpy>=2.0`** (always `np.load(..., allow_pickle=False)`), **`jsonschema>=4.23`**, **`pytest>=8.0`**

## 2. Verified AoE2 DE Engine Truths (Superseding Legacy `aoe2-skills`)
1. `tile.layer` stores **`-1`** (no overlay) or a numeric **`TerrainId`** (`0`, `3`, `6`, `9`, `41`, `70`, `71`, `78`, `102`...), NOT a legacy `0–3` index heuristic.
2. `tile.elevation` supports **`0–16`** (not `0–7`).
3. Cliffs are Gaia (`PlayerId.GAIA`) `OtherInfo` units (`CLIFF_DEFAULT_1=264`..`9`, etc.) placed via `unit_manager.add_unit` with `rotation` and `initial_animation_frame`, chained in continuous polylines.
4. `DifficultyLevel` in `AoE2ScenarioParser 0.9.1` is **inverted**: `EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`. Always emit/compare via enum names. In `.per` AI scripts, UI `"Standard"` maps to **`#load-if-defined DIFFICULTY-EASY`** (`cDifficultyEasy = 3`), NEVER `DIFFICULTY-STANDARD`.
5. `StartingAge` in `AoE2ScenarioParser 0.9.1` is **`DARK_AGE=2`, `FEUDAL_AGE=3`, `CASTLE_AGE=4`, `IMPERIAL_AGE=5`, `POST_IMPERIAL_AGE=6`** (plus **`-1`** accepted as unassigned). Values `0`, `1`, and `196608` are invalid.
6. Official water-to-land contacts have **`0` elevation step** (`12,693 / 12,693` measured across 10 official scenarios).
7. Embedded `.per` scripts in `DE 1.59` use `PlayerDataTwo.ai_names[slot - 1]` and `PlayerDataTwo.ai_files[slot - 1].ai_per_file_text`. Never set `Files.ai_files_present = 1` without valid `AI2Struct` entries.
8. `xs_manager.add_script(...)` emits exactly one trigger (`name="XS SCRIPT"`, `enabled=False`, `looping=0`, `0` conditions, `1` effect `SCRIPT_CALL(55)`). `new_effect.ai_script_goal(ai_script_goal=ID)` broadcasts signals to `.per` rules listening for `(event-detected trigger ID)`.
9. Opening mixed scenario versions (`1.53`, `1.54`, `1.55`, `1.58`, `1.59`) in one Python process corrupts `AoE2ScenarioParser 0.9.1` state. **One disposable subprocess per `(file, operation)` is mandatory.**

## 3. Architectural Decision Records (ADRs 01–11)
- **ADR-01 (Dual-Track):** Greenfield uses a **Typed IR Compiler** (single binary emission in E4); Repair uses a **Transactional Patcher / Subprocess Strangler** gated by `RT-01`.
- **ADR-02 (HARD vs SOFT/Diagnostic Gates & Playtest Acceptance):** Structural/logic/spatial invariants verified on the reopened binary + sidecar `.npz` (`L3-H*`, `L4-*`, `G5-*`, `RT-01`, `ruins_whitelist`, `blocker_policy`) are **HARD** with **zero waivers**; biome ranges (`diagnostic_ranges` in `profiles/*.yaml`) are **SOFT telemetry** (waivable via `waivers.yaml` when tracked); runtime checks in `playtest_report.yaml` govern human acceptance separately from static eligibility. Results use tripartite status: `VIOLAÇÃO DEMONSTRADA`, `SUSPEITA`, `COBERTURA INDISPONÍVEL` (missing coverage on any mandatory gate blocks release).
- **ADR-03 (Mission Design):** E2 produces a 1-page **Mission Card** + **Beat Graph** + 6-level difficulty pacing timeline (`EASIEST..EXTREME`), replacing rigid `1:1 objective ↔ trigger` parity.
- **ADR-04 (Four-Scale Tactical Skeleton & Unified Occupancy):** E3+Settlement runs `Skeleton (Euclidean/chamfer + scale_policy) -> Elevation/Terrain -> SettlementPlanner (OccupancyGrid + FOOTPRINT_TABLE) -> Gaia Ecology`, persisting `terrain_id`, `elevation`, `layer`, `gaia_*`, `occupancy_kind`, and `footprint_owner` in `.npz` across all official square sizes `[120, 144, 168, 200, 220, 240, 480]`.
- **ADR-05 (Contractual Repair Mask):** E3 in repair mode only edits non-colliding `layer`/decor outside the mask (`AREA_*`, `TASK_OBJECT`/`PATROL`, footprints+margin, referenced units, manual clusters) and verifies 8-connected BFS reachability diff with corner rule.
- **ADR-06 (Identity Preservation):** In surgical patches, never physically delete triggers (neutralize with `[DEPRECATED]`, `enabled=0`, empty effects); never renumber existing `unit_reference_id`.
- **ADR-07 (Trigger × `.per` × XS Boundary):** Triggers = player-visible beats/UI/outcomes/diplomacy; `.per` = autonomous AI economy/raids (`#load-if-defined DIFFICULTY-EASY/MODERATE/HARD/...`, `immobile_tribe.per` for passive tribes) via `(event-detected trigger X)` ↔ `AI_SCRIPT_GOAL`; XS = counters/formulas/telemetry under a static whitelist (banning opaque traps like `cheattodie()`).
- **ADR-08 (Isolation & Patch Canary):** Every AoE2 DE update triggers a Patch Canary comparing `AoE2ScenarioParser` enums (`StartingAge`, `DifficultyLevel`, `TerrainId`, `WATER_TERRAIN_IDS`, `WallIds`, `GateIds`, `RuinIds`) and `FOOTPRINT_TABLE` against a versioned snapshot.
- **ADR-09 (Debug vs Release):** `debug` builds carry `xsChatData` telemetry and beat-jump triggers for 20–40 min human playtests; `release` builds must pass `L4-12` (zero debug artifacts).
- **ADR-10 (Two-Level Portable Skills, Single Web Export & Clean Repo):** Canonical skills (all **8** `aoe2-*`) live in `.agents/skills/` (Level 1 CLI+Web, Level 2 CLI-only); deterministic Web export targets **`exports/web/claude_ai/`** exclusively via `src/aoe2_factory/exports.py` (`dist/claude_ai_skills/` is revoked); zero third-party binaries in Git; no auto-sync into `~/.agents/skills/`.
- **ADR-11 (Manual Preservation, Staging & Atomic Promotion):** Preserve `Original -> Work -> Candidate` separation. Compiler emits to a staging candidate file, reopens in an isolated subprocess, runs `audit_scope="greenfield_strict"` + `RT-01` (`None` blocks release), promotes atomically via `os.replace` preserving any prior release on failure, and writes `build_manifest.json` with `input_hash`, `artifact_hash`, and `seed_bundle`.

## 4. Forbidden Anti-Patterns
- Never use `random.seed()` per tile or 1:1 deterministic `elevation -> terrain_id` mapping.
- Never place `1776 BLOCKER` / `2423` / `2424` spam outside a declared, legible visual barrier (`<= 1` tile from `CLIFF_*`/rock/declared `barriers`); never build invisible walls or rely on cuttable trees alone to seal a permanent route.
- Never mix bug-fixing with version migration (`1.53/1.54 -> 1.59`) in the same repair operation.
- Never commit secrets, `.env` files, `staging/` artifacts, or third-party `.aoe2scenario`/`.aoe2campaign`/`.gpv` files.
