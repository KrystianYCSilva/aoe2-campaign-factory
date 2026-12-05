# Project Overview (v0.3)

`aoe2-campaign-factory` is a 7-stage iterative / 5-module automation factory for *Age of Empires II: Definitive Edition* campaigns and scenarios:
1. **E1 — Historical & Geographic Survey** (Greenfield `research_dossier.md`) or **Structural Audit** (Repair `scenario_audit.yaml`).
2. **E2 — Campaign & Mission Design** (*Mission Card* + *Beat Graph* + `campaign_manifest.yaml` / `map_spec.yaml` or `repair_patch_spec.yaml`).
3. **E3 — Base Map, Hydrography & `SettlementPlanner`** (`terrain/` + `settlement/` producing `.npz` with `occupancy_kind`/`footprint_owner` + `map_manifest.yaml` across `[120, 144, 168, 200, 220, 240, 480]`).
4. **E4 — Typed IR & Isolated Binary Emission** (`compiler/` emitting staged `.aoe2scenario (1.59/5.0)` + embedded `.per` + XS + `.aoe2campaign` in `debug`/`release`, promoted atomically per `ADR-11`).
5. **E5 — Automated Verification & 20–40 min Human Playtest** (`greenfield_strict` static gates `L3/L4/G5`, `RT-01`, multi-size smoke fixtures, and `playtest_report.yaml` with `functional_checks` + `build_hash`).
