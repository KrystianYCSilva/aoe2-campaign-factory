# MEMORY.md — `aoe2-campaign-factory`

## Current State
- **Phase:** Phase 2 Transactional Repair + Ciro II Refinements complete on branch `feat/phase1-foundation-and-ciro-e1e2`.
- **GitHub:** Public repository created at `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main` holds initial scaffold).
- **Spec Kit:** Initialized via `specify init` (`.specify/memory/constitution.md`).

## Done (recent)
- Pushed initial scaffold to `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main`).
- Initialized Spec Kit (`specify init`) and Python 3.12 `.venv` (`uv`) with `AoE2ScenarioParser==0.9.1` and `pytest`.
- Implemented `src/aoe2_factory/parser_isolation/` (`worker.py`, `runner.py`): disposable subprocesses for `audit`, `RT-01` Round-Trip Gate, and Patch Canary (`schemas/enum_snapshot_0.9.1.json`).
- Implemented `src/aoe2_factory/verifier/` (`models.py`, `static_gates.py`): tripartite HARD gates `L4-01..L4-12`, `G5-01..G5-03` (including `L4-02` `quantity` fallback for ASP 0.9.1 `DIFFICULTY_LEVEL` and `L4-04` `[DEPRECATED]` tombstone exemption).
- Produced & refined Ciro II E1/E2 in `campaigns/ciro_ii/` (`research_dossier.md`, `mission_cards.md`, `campaign_manifest.yaml` — `ACHAEMENIDS-CIV`, `PURU-CIV`/`HINDUSTANIS-CIV` + ruins mix for Bactria/Maracanda, `SARACENS-CIV` with `architecture_set: ACHAEMENIDS` for Babylon, and secondary local towns/tribes/AI players across Scenarios 1–5; validated against extended `schemas/campaign_manifest.schema.json`).
- Implemented Phase 2 in `src/aoe2_factory/repair/` (`mask.py`, `worker.py`, `patcher.py`) with contractual spatial mask, BFS reachability diff, `RT-01` gate enforcement, `base_sha256` & `expected_before` checks, identity preservation (`unit_reference_id`), and preexisting-debt vs. regression diffing.
- Verified `Kings of Destruction 3` (`DE:1.53`, `trigger_version: 3.6`) in local gitignored `staging/kod3_test/`: `RT-01` passed (`diffs: []`), surgical patch applied (`identity_preserved: true`, `fixed_gates: [L4-02, L4-03, L4-04]`, `introduced_regressions: []`, preexisting debt `[L4-01, L4-06, L4-08, L4-09]` separated); binary artifacts remain strictly local in gitignored `staging/`.
- Verified full `pytest -v` suite (`13 passed`).

## In Progress
- Awaiting user review/OK to push `feat/phase1-foundation-and-ciro-e1e2` and merge into `main`, or proceed to Phase 3.

## Next
- **Phase 3 (Ciro II E3/E4 Vertical Slice):** Implement `src/aoe2_factory/terrain/` (`.npz` Tactical Skeleton → Distance Field → Organic Chaos) and `src/aoe2_factory/compiler/` for `ciro_01_anshan` (`240×240`).

## Blockers / Open Questions
- In-game playtest of `ciro_01_anshan` and `1.59/5.0` editor round-trip check scheduled for Phase 3.

## Key Decisions
- See `.specify/memory/constitution.md` (ADRs 01–10) and `.context/_meta/key-decisions.md`.
