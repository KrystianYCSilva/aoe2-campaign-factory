# AGENTS.md

Purpose: Dual-track Age of Empires II: DE campaign generation and transactional repair factory (`aoe2-campaign-factory`, architecture **v0.3**).

## T0 Read Order
1. `AGENTS.md` (this file)
2. `.specify/memory/constitution.md` (locked stack, engine truths, ADRs 01–11, HARD/SOFT/Playtest gates)
3. `MEMORY.md` (current state, open v0.1 defects, and next milestone)
4. `.context/ai-assistant-guide.md` and `.context/**` (load JIT by task)

## Locked Stack
- **Language / Runtime:** Python `>=3.12` (`src/aoe2_factory/` layout via `pyproject.toml`)
- **Primary Scenario Parser:** `AoE2ScenarioParser==0.9.1` (for `DE:1.59/5.0` and qualified `1.53–1.58` reads)
- **Legacy Reader (Isolated Venv Only):** `AoE2ScenarioParser==0.3.5` for `DE:1.54 / trigger 3.9` audit-only reads
- **Data / Validation / Tests:** `PyYAML>=6.0`, `numpy>=2.0` (`allow_pickle=False`), `jsonschema>=4.23`, `pytest>=8.0`

## Five T0 Directives
1. **Isolate Parser Subprocesses & Promote Atomically (`ADR-08`, `ADR-11`):** Never open scenarios of different DE versions in the same Python process; run one disposable subprocess per `(file, operation)`; emit to a staging candidate, reopen in a fresh process, and promote atomically (`os.replace`) only after passing `greenfield_strict` + `RT-01` (preserving prior release on failure).
2. **Enforce Verified Engine Truths:** `tile.layer` is `-1` or any valid `TerrainId` (including `0`, `3`); `elevation` is `0–16`; cliffs are Gaia P0 `CLIFF_*` polylines; `StartingAge` is `2..6` (`DARK_AGE..POST_IMPERIAL_AGE`) or `-1` (never `0`, `1`, `196608`); `DifficultyLevel` is inverted (`4..0,-1`) and UI `"Standard"` maps to `#load-if-defined DIFFICULTY-EASY` in `.per`.
3. **Separate HARD Integrity, SOFT Diagnostics & Playtest Acceptance (`ADR-02`):** Structural/logic/spatial invariants (`RT-01`, `L3-H1..H3`, `L3-H_LAYER`, `L3-H_OVERLAP`, `L3-H_BLOCKER`, `L3-H_RUINS`, `L4-01..L4-12`, `L4-SIGNAL`, `L4-DIPLOMACY`, `L4-MANIFEST_PARITY`, `G5-01..G5-05`) are HARD (no waivers; `COBERTURA INDISPONÍVEL` blocks release). Profile `diagnostic_ranges` are SOFT telemetry. `1776 BLOCKER` is allowed only `<= 1` tile from a legible visual barrier (`CLIFF_*`/rock/declared `barriers`). Runtime playtest (`playtest_report.yaml`) gates human acceptance separately.
4. **Enforce Four-Scale Composition & Identity Preservation (`ADR-04`, `ADR-05`, `ADR-06`):** Support all square sizes `[120, 144, 168, 200, 220, 240, 480]` via `map_spec.yaml` + `scale_policy` (`relative | absolute | clamped`) and shared `OccupancyGrid` (`terrain/` -> `settlement/` -> Gaia). In repair mode, gate on `RT-01` first, neutralize triggers (`[DEPRECATED]`), keep `unit_reference_id` immutable, and respect the contractual mask.
5. **Respect Copyright, Web Export & Skill Boundaries (`ADR-10`):** Never commit third-party binaries or `staging/`. Maintain all **8** canonical skills in `.agents/skills/`; generate `exports/web/claude_ai/` solely via `src/aoe2_factory/exports.py`; never auto-sync into `~/.agents/skills/` (propose via versioned branch + explicit user approval).

## Commands
```powershell
# Verify scaffold integrity (schemas, YAML biome profiles, 8 skills, zero binaries)
.venv\Scripts\python.exe tests/test_scaffold_integrity.py

# Run full pytest suite
.venv\Scripts\pytest.exe -v

# Regenerate deterministic Claude.ai Web package
.venv\Scripts\python.exe -m aoe2_factory.exports
```

## Key Directories
- `docs/` — Specifications `01`..`06`, converged v0.3 migration plan (`07`), reference master guide v2 (`08`), global skill proposal (`09`), and external minimap evaluation prompt (`10`)
- `schemas/` — JSON Schemas (`campaign_manifest`, `map_spec`, `map_manifest`, `repair_patch_spec`, `playtest_report`, `enum_snapshot_0.9.1.json`)
- `profiles/` — Biome YAML profiles (`diagnostic_ranges` + `blocker_policy: visual_barrier_only`)
- `.agents/skills/` — Canonical 8 repo skills (5 Level 1 CLI+Web, 3 Level 2 CLI-only)
- `exports/web/claude_ai/` — Deterministically generated Claude.ai Level 1 package
- `src/aoe2_factory/` — Modules: `parser_isolation`, `verifier`, `terrain`, `settlement`, `compiler`, `repair`, `qa`, `exports`
- `tests/` — Integrity, foundation, repair, Track A, and multi-size (`120..480`) scalability suites
- Global library reference: `~/.agents/INDEX.md` and `~/.agents/BOUNDARY.md` (do not mirror here).
