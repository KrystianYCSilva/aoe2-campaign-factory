# AGENTS.md

Purpose: Dual-track Age of Empires II: DE campaign generation and transactional repair factory (`aoe2-campaign-factory`, architecture v0.2).

## T0 Read Order
1. `AGENTS.md` (this file)
2. `.specify/memory/constitution.md` (locked stack, engine truths, ADRs 01–10, HARD/SOFT gates)
3. `MEMORY.md` (current state and next milestone)
4. `.context/ai-assistant-guide.md` and `.context/**` (load JIT by task)

## Locked Stack
- **Language / Runtime:** Python `>=3.12` (`src/aoe2_factory/` layout via `pyproject.toml`)
- **Primary Scenario Parser:** `AoE2ScenarioParser==0.9.1` (for `DE:1.59/5.0` and qualified `1.53–1.58` reads)
- **Legacy Reader (Isolated Venv Only):** `AoE2ScenarioParser==0.3.5` for `DE:1.54 / trigger 3.9` audit-only reads
- **Data / Validation / Tests:** `PyYAML>=6.0`, `numpy>=2.0` (`allow_pickle=False`), `jsonschema>=4.23`, `pytest>=8.0`

## Five T0 Directives
1. **Isolate Parser Subprocesses:** Never open scenarios of different DE versions in the same Python process; run one disposable subprocess per `(file, operation)` and always reopen saved binaries in a fresh process before running gates.
2. **Enforce Verified Engine Truths:** `tile.layer` is `-1` or a numeric `TerrainId` (never `0–3`); `elevation` is `0–16`; cliffs are Gaia P0 `OtherInfo` units (`CLIFF_*`); `DifficultyLevel` is inverted (`EASIEST=4, STANDARD=3, MODERATE=2, HARD=1, HARDEST=0, EXTREME=-1`) — always use enum names, never raw integer literals.
3. **Separate Bugs (HARD) from Aesthetics (SOFT):** Logic/integrity gates (`RT-01`, `L3-H1..H4`, `L4-01..L4-12`, `G5-01..G5-05`) block release; biome aesthetics (`L3-S1..S4`) are SOFT budgets with explicit `waivers.yaml`.
4. **Protect Identity in Repair Mode:** Gate every repair target on `RT-01` (zero-diff round-trip) first; neutralize obsolete triggers (`[DEPRECATED]`, `enabled=0`, empty effects) instead of deleting; keep existing `unit_reference_id` immutable; restrict E3 edits to non-colliding `layer`/decor outside the contractual mask.
5. **Respect Copyright & Skill Boundaries:** Never commit third-party `.aoe2scenario`, `.aoe2campaign`, `.gpv`, or `.per` binaries to Git. Keep repo `.agents/skills/` thin and canonical; never auto-sync into `~/.agents/skills/`.

## Commands
```powershell
# Verify scaffold integrity (schemas, YAML biome profiles, skill frontmatter, zero binaries)
py tests/test_scaffold_integrity.py

# Run pytest once Phase 1 implementation begins
pytest
```

## Key Directories
- `docs/` — Complete v0.2 specification (`01`..`06`)
- `schemas/` — JSON Schemas (`campaign_manifest`, `repair_patch_spec`, `map_manifest`, `playtest_report`)
- `profiles/` — Calibrated biome YAML profiles
- `.agents/skills/` — Repo-specific portable skills (Level 1 CLI+Web, Level 2 CLI-only)
- `src/aoe2_factory/` — Python package modules (Phases 1–5)
- `tests/` — Integrity tests and synthetic fixtures (`fixtures_synthetic/`)
- Global library reference: `~/.agents/INDEX.md` and `~/.agents/BOUNDARY.md` (do not mirror here).
