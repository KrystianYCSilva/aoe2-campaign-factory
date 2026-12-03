# MEMORY.md — `aoe2-campaign-factory`

## Current State
- **Phase:** Phase 1 Foundation + Ciro II (E1/E2) complete on branch `feat/phase1-foundation-and-ciro-e1e2`.
- **GitHub:** Public repository created at `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main` holds initial scaffold).
- **Spec Kit:** Initialized via `specify init` (`.specify/memory/constitution.md`).

## Done (recent)
- Pushed initial scaffold to `https://github.com/KrystianYCSilva/aoe2-campaign-factory` (`main`).
- Initialized Spec Kit (`specify init`) and Python 3.12 `.venv` (`uv`) with `AoE2ScenarioParser==0.9.1` and `pytest`.
- Implemented `src/aoe2_factory/parser_isolation/` (`worker.py`, `runner.py`): disposable subprocesses for `audit`, `RT-01` Round-Trip Gate, and Patch Canary (`schemas/enum_snapshot_0.9.1.json`).
- Implemented `src/aoe2_factory/verifier/` (`models.py`, `static_gates.py`): tripartite HARD gates `L4-01..L4-12`, `G5-01..G5-03`.
- Produced Ciro II E1/E2 in `campaigns/ciro_ii/` (`research_dossier.md`, `mission_cards.md`, `campaign_manifest.yaml` — `ACHAEMENIDS-CIV`, PT-BR first, validated against JSON Schema).
- Verified full `pytest` suite (`test_scaffold_integrity.py` + `test_phase1_foundation.py`).

## In Progress
- Awaiting user review/OK to push `feat/phase1-foundation-and-ciro-e1e2` and merge into `main`.

## Next
- **Phase 2 (Local Repair MVP):** Implement `src/aoe2_factory/repair/` and validate locally on `Kings of Destruction 3` (in `local_corpus/`).
- **Phase 3 (Ciro II E3/E4 Vertical Slice):** Implement `src/aoe2_factory/terrain/` (`.npz` Tactical Skeleton → Distance Field → Organic Chaos) and `src/aoe2_factory/compiler/` for `ciro_01_anshan` (`240×240`).

## Blockers / Open Questions
- In-game playtest of `ciro_01_anshan` and `1.59/5.0` editor round-trip check scheduled for Phase 3.

## Key Decisions
- See `.specify/memory/constitution.md` (ADRs 01–10) and `.context/_meta/key-decisions.md`.
