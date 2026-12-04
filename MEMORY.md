# MEMORY.md — `aoe2-campaign-factory`

## Current State
- **Phase:** Phase 3 Track A Terrain/Biome + Typed IR Compiler + `ciro_01_anshan` vertical slice complete on branch `feat/phase3-track-a-ciro-01` (branched from pushed `feat/phase1-foundation-and-ciro-e1e2`).
- **GitHub:** Public repository at `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main` + `feat/phase1-foundation-and-ciro-e1e2` pushed).
- **Spec Kit:** Initialized via `specify init` (`.specify/memory/constitution.md`).

## Done (recent)
- Pushed `feat/phase1-foundation-and-ciro-e1e2` to `origin` and branched `feat/phase3-track-a-ciro-01`.
- Implemented `src/aoe2_factory/terrain/` (`noise.py`, `skeleton.py`, `biome.py`, `preview.py`): Tactical Skeleton → BFS Distance Field → Domain-Warped fBM Chaos → `.npz` (`allow_pickle=False`) + `map_manifest.yaml` + relief-shaded minimap PNG.
- Implemented `src/aoe2_factory/compiler/` (`ir.py`, `ai_per.py`, `ciro_01_anshan.py`, `worker.py`, `emitter.py`): Typed IR → disposable subprocess emission (`DE:1.59 / 5.0`) + `.per` AI script + `debug`/`release` builds.
- Built `240×240` `ciro_01_anshan` vertical slice in local gitignored `staging/ciro_01_anshan/`:
  - `water_land_steps_bad: 0`, `bfs_connected: true`, `layer_coverage_pct: 42.93%`, `elev_0_pct: 32.17%`, `gaia_count: 6704`, `blocker_count: 0`, `release_total_units: 6797`.
  - `release` build: `release_eligible: true`, `release_failed_hard: []`, `RT-01` passed.
  - `debug` build: `debug_failed_hard: []` (with `[DEBUG]` jump trigger + `xsChatData`).
- Verified full `pytest -v` suite (`15 passed`).

## In Progress
- Awaiting user review/OK to push `feat/phase3-track-a-ciro-01` or proceed to Phase 4 (Scenarios 2–5 `ciro_02..ciro_05` + `.aoe2campaign` packager + `G5-02` verification).

## Next
- **Phase 4 (Full Ciro II Campaign + Packager):** Implement `ciro_02_sardis`, `ciro_03_oxo`, `ciro_04_babilonia`, `ciro_05_jaxartes` builders, remaining biome renderers (`vale_fluvial_oasis`, `planicie_estepe`, `cerco_urbano`), and `.aoe2campaign` (`G5-02`) bundler.

## Blockers / Open Questions
- In-game playtest of `ciro_01_anshan` and `1.59/5.0` editor round-trip check scheduled for Phase 3.

## Key Decisions
- See `.specify/memory/constitution.md` (ADRs 01–10) and `.context/_meta/key-decisions.md`.
