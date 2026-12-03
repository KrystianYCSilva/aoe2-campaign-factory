# MEMORY.md — `aoe2-campaign-factory`

## Current State
- **Phase:** Initial repository scaffold created (`v0.2` specification complete).
- **Status:** Planning, multi-LLM dialectical review (`gpt-6.2-sol` + `claude-opus-5-5`), and scaffold structure verified. No production Python modules implemented yet (ready for Phase 1).

## Done (recent)
- Completed R1 local/binary mining across 37 target scenarios (`32` prior attempts + `KoD 1–5`), official Steam baselines, `13` subscribed mods, and `Documents\aoe2-skills\` (`docs/01_MINERACAO_E_DIAGNOSTICO.md`).
- Completed R2 dialectical review with Codex (`gpt-6.2-sol`) and Claude (`claude-opus-5-5`), reconciled into ADRs 01–10 (`docs/02_DEBATE_DIALETICO_MULTI_LLM.md`).
- Finalized v0.2 pipeline (`docs/03`), balance/organic-chaos guidelines (`docs/04`), two-level portable skills (`docs/05`), and verification rubric (`docs/06`).
- Created repository scaffold at `C:\Users\kryst\IdeaProjects\aoe2-campaign-factory` with `local-context-standard` AI layer, JSON Schemas, YAML biome profiles, 8 canonical `SKILL.md` files, and `src/aoe2_factory/` package layout.

## In Progress
- None (awaiting user review of the initial scaffold on branch `feat/initial-scaffold`).

## Next
- **Phase 1 (Foundation & Qualification):**
  1. Initialize Spec Kit (`specify init`) if desired, moving `constitution.md` to `.specify/memory/constitution.md`.
  2. Implement `src/aoe2_factory/parser_isolation/` (disposable subprocess runner per version + `RT-01` Round-Trip Gate + Patch Canary).
  3. Implement `src/aoe2_factory/verifier/` (static trigger/XS/def-use/BFS checks `L4-01..L4-12` and `G5-01..G5-03`).
- **Phase 2 (Local Repair MVP):** Fix `Kings of Destruction 3` locally (inverted victory `idx 71`, softlock `idx 153`, speed `-3` `idx 150`, difficulty injection).
- **Phase 3 (Greenfield Vertical Slice):** Build one `200×200` Ciro II scenario end-to-end (`E1→E5`) with `debug`/`release` builds.

## Blockers / Open Questions
- In-game playtest and `1.59/5.0` write round-trip qualification have not been run yet (scheduled for Phase 1/2).

## Key Decisions
- See `constitution.md` (ADRs 01–10) and `.context/_meta/key-decisions.md`.
