# MEMORY.md — `aoe2-campaign-factory`

## Current State
- **Phase:** Active **v0.3 architecture migration** on branch `feat/phase3-track-a-ciro-01` (branched from pushed `feat/phase1-foundation-and-ciro-e1e2`) before opening Phase 4 (`ciro_02..ciro_05`).
- **GitHub:** Public repository at `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main`, `feat/phase1-foundation-and-ciro-e1e2` and `feat/phase3-track-a-ciro-01` pushed; no merge to `main` without user OK).
- **Spec Kit:** Initialized via `specify init` (`.specify/memory/constitution.md`); `docs/07_guia_mestre_v03_migration_plan.md` feeds `/speckit.specify`.

## Done (recent)
- Completed Squad Round 1 (`codex tl` + `claude adversario` in `.squad-reviews/2026-12-04-125404-v03-migration-plan-r1/`), resolved all 42 findings in `r1-resumo.md`, and verified `AoE2ScenarioParser==0.9.1` facts empirically in `.venv`.
- Converged `docs/07_guia_mestre_v03_migration_plan.md` with `docs/08_guia_mestre_referencia_v2.md`.
- Baseline v0.1 pilot (`ciro_01_anshan`) ran in `staging/ciro_01_anshan/` (`15 passed` in legacy v0.2 suite), exposing concrete terrain, settlement, `.per`, diplomacy, and emitter defects that triggered the v0.3 refactor.

## v0.1 Pilot Defects (history — resolved by the v0.3 refactor)
1. `terrain/biome.py:170` & `skeleton.py:199`: road painted across entire `corridor_mask` (`9.84%` road terrain); Manhattan BFS instead of Euclidean/chamfer 3-4; `0.125 * h * w` Gaia budget overflows `20,000` cap at `480×480` (`28,800` objects); `generate_base_map` silently falls back to `build_anshan_skeleton`.
2. `terrain/biome.py:255-282`: isolated `CLIFF_*` pieces via `elevation >= 5` + 3×3 exclusion instead of continuous gradient polylines.
3. `compiler/ciro_01_anshan.py:184` vs `:221` + `biome.py:285-296`: building/Gaia overlap (`zagros_pass_tower` vs P5 `HOUSE`) and Greek `TEMPLE_RUIN` (`1566`) placed in Anshan; no `SettlementPlanner` or shared `OccupancyGrid`.
4. `compiler/ai_per.py:33,86` + `worker.py` + `ciro_01_anshan.py:249-258`: `DIFFICULTY-STANDARD` invalid in `.per` (must be `DIFFICULTY-EASY`), `.per` not embedded per slot via `PlayerDataTwo.ai_names`/`ai_files`, `AI_SCRIPT_GOAL` not emitted, and `b01_harpago_defection` lacked P2→P3 `ENEMY` diplomacy.
5. `compiler/emitter.py:44,68-87`: wrote directly to `output_path` prior to gates, masked skipped `RT-01` as `True`, and silently ignored missing `protected_tags`.
6. `verifier/static_gates.py:14,127` + `tests/test_phase1_foundation.py:21-22`: `VALID_STARTING_AGES` allowed `0, 1`, `L4-04` exempted `"XS SCRIPT"` by name only, and L3 ran in-memory pre-IR instead of `greenfield_strict` on the reopened binary + sidecar `.npz`.

## Done (2026-12-04, Squad Round 2 closure)
- M1–M4 v0.3 migration implemented; Squad Round 2 + fixes re-review closed: all findings confronted with code/execution and fixed (`.squad-reviews/2026-12-04-213417-v03-implementation-r2-fixes/r2-resumo.md`, 18 decisions, no HIGH rejected).
- Verifier rebuilds the generator's exact skeleton (`map_spec` + size + `biome_profile` + `seed_hydro`) → `l3_metrics.geometry_source = skeleton_exact`; declared-geometry approximation only without a seed bundle.
- New/strengthened gates: barrier endpoint anchoring + sealing on the extended ridge, `resource_unreachable_from_p1` (trees choppable), fortified exterior `any_target` + no-target violation, `L4-11` owner-aware terminal guards, `L4-MANIFEST_PARITY` map-size contract (`allowed_map_sizes`, 480 justification) and `.per` wave size / `AI-POP-CAP` use.
- Builds are byte-deterministic (candidate keeps the final file name inside a staging dir; the parser embeds the file name). `input_hash` is machine-independent.
- `exploration_outside_pads_pct` now = share of ALL resources beyond clamp(12×scale, 8, 20) tiles of any pad (was a tautological 100%); `ciro_01` measured 43.28% → 3 exploration zones added → 53.66%.
- `staging/ciro_01_anshan_v2/` = fresh 240×240 v0.2 build (release promoted, RT-01 pass). `staging/` is gitignored.

## Next
- Human AoE2 DE playtest of `ciro_01_anshan` v0.2 (`playtest_report.yaml`), incl. visual check of ridge tips ramp (A6) and resource spread.
- External minimap evaluation with `docs/10_prompt_avaliacao_externa_minimapa.md` (check map orientation vs. real geography: Ecbatana is NW of Anshan).
- Phase 4 (`ciro_02..ciro_05` + `.aoe2campaign`) only after the playtest.

## Blockers / Open Questions
- Human AoE2 DE playtest of `ciro_01_anshan` v0.2 and editor round-trip check remain mandatory exit criteria before Phase 4.
- Promotion of `aoe2-*` skills into `~/.agents/skills/` requires explicit user approval on a versioned branch (`docs/09_proposta_promocao_skills_global.md`).

## Key Decisions
- See `.specify/memory/constitution.md` (ADRs 01–11) and `.context/_meta/key-decisions.md`.
