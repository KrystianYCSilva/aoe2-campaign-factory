# Constitution — `aoe2-campaign-factory`

> Authoritative over model training knowledge. Moves to `.specify/memory/constitution.md` when Spec Kit (`specify init`) is initialized.

## 1. Locked Stack
- **Python `>=3.12`** (`pyproject.toml`, src-layout under `src/aoe2_factory/`)
- **`AoE2ScenarioParser==0.9.1`** as primary reader/writer (`DE:1.59 / trigger 5.0` target format)
- **`AoE2ScenarioParser==0.3.5`** strictly in a separate isolated venv for read-only audit of `1.54 / trigger 3.9` scenarios
- **`PyYAML>=6.0`**, **`numpy>=2.0`** (always `np.load(..., allow_pickle=False)`), **`jsonschema>=4.23`**, **`pytest>=8.0`**

## 2. Verified AoE2 DE Engine Truths (Superseding Legacy `aoe2-skills`)
1. `tile.layer` stores **`-1`** (no overlay) or a numeric **`TerrainId`** (`6, 9, 41, 70, 71, 78, 102...`), NOT `0–3`.
2. `tile.elevation` supports **`0–16`** (not `0–7`).
3. Cliffs are Gaia (`PlayerId.GAIA`) `OtherInfo` units (`CLIFF_DEFAULT_1=264`..`9`, etc.) placed via `unit_manager.add_unit` with `rotation` and `initial_animation_frame`.
4. `DifficultyLevel` in `AoE2ScenarioParser 0.9.1` is **inverted**: `EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`. Always emit/compare via enum names.
5. Official water-to-land contacts have **`0` elevation step** (`12,693 / 12,693` measured across 10 official scenarios).
6. Opening mixed scenario versions (`1.53`, `1.54`, `1.55`, `1.58`, `1.59`) in one Python process corrupts `AoE2ScenarioParser 0.9.1` state. **One disposable subprocess per `(file, operation)` is mandatory.**

## 3. Architectural Decision Records (ADRs 01–10)
- **ADR-01 (Dual-Track):** Greenfield uses a **Typed IR Compiler** (single binary emission in E4); Repair uses a **Transactional Patcher / Subprocess Strangler** gated by `RT-01`.
- **ADR-02 (HARD vs SOFT Gates):** Logic/integrity defects block (`HARD`); aesthetic metrics are `SOFT` biome budgets with `waivers.yaml`. Results use tripartite status: `VIOLAÇÃO DEMONSTRADA`, `SUSPEITA`, `COBERTURA INDISPONÍVEL` (missing coverage on a mandatory gate blocks release).
- **ADR-03 (Mission Design):** E2 produces a 1-page **Mission Card** + **Beat Graph** + difficulty pacing timeline, replacing rigid `1:1 objective ↔ trigger` parity.
- **ADR-04 (Tactical Skeleton First):** E3 builds *Tactical Skeleton → Distance Field → Free Visual Chaos / Budgeted Collidable Chaos*, writing canonical `.npz` + `map_manifest.yaml` and an optional one-way `.aoe2scenario` base preview.
- **ADR-05 (Contractual Repair Mask):** E3 in repair mode only edits non-colliding `layer`/decor outside the mask (`AREA_*`, `TASK_OBJECT`/`PATROL`, footprints+margin, referenced units, manual clusters) and verifies BFS reachability diff.
- **ADR-06 (Identity Preservation):** In surgical patches, never physically delete triggers (neutralize with `[DEPRECATED]`, `enabled=0`, empty effects); never renumber existing `unit_reference_id`.
- **ADR-07 (Trigger × `.per` × XS Boundary):** Triggers = player-visible beats/UI/outcomes; `.per` = autonomous AI economy/raids via `#load-if-defined DIFFICULTY-*` + `(event-detected)`/`(set-signal)`; XS = counters/formulas/telemetry under a static whitelist (banning opaque traps like `cheattodie()`).
- **ADR-08 (Isolation & Patch Canary):** Every AoE2 DE update triggers a Patch Canary comparing `AoE2ScenarioParser` enums against a versioned snapshot.
- **ADR-09 (Debug vs Release):** `debug` builds carry `xsChatData` telemetry and beat-jump triggers for 20–40 min human playtests; `release` builds must pass `L4-12` (zero debug artifacts).
- **ADR-10 (Two-Level Portable Skills & Clean Repo):** Canonical skills live in `.agents/skills/` (Level 1 CLI+Web, Level 2 CLI-only); zero third-party binaries in Git; no auto-sync into `~/.agents/skills/`.

## 4. Forbidden Anti-Patterns
- Never use `random.seed()` per tile or 1:1 deterministic `elevation -> terrain_id` mapping.
- Never use `1776 BLOCKER` spam to patch terrain leaks.
- Never mix bug-fixing with version migration (`1.53/1.54 -> 1.59`) in the same repair operation.
- Never commit secrets, `.env` files, or third-party `.aoe2scenario`/`.aoe2campaign`/`.gpv` files.
