# Architecture Pattern (Dual-Track v0.2)

## Track A — Greenfield (Typed IR Compiler)
- **E1 (`research_dossier.md`):** Historical facts vs. dramatic license, valid patch civs, biome anchors.
- **E2 (`campaign_manifest.yaml` + Mission Cards + Beat Graphs):** Narrative/tactical beats, difficulty pacing, object budgets, `waivers.yaml`.
- **E3 (`.npz` + `map_manifest.yaml` + base `.aoe2scenario` preview):** *Tactical Skeleton → Distance Field → Chaos*, validated by `L3-H1..H4` and `L3-S1..S4`.
- **E4 (Single Binary Emission):** Compiles IR + `.npz` into `debug` and `release` `.aoe2scenario (1.59/5.0)` + `.per` + XS + `.aoe2campaign`, reopens in a fresh subprocess, and runs `L4-01..L4-12`.

## Track B — Repair & Rebalance (Transactional / Strangler)
- **E1 (`scenario_audit.yaml`):** Isolated read + reference graph + `RT-01` zero-diff round-trip qualification.
- **E2 (`repair_patch_spec.yaml`):** Chooses *Surgical* (`<= ~15%` defects), *Strangler* (recompile logic subsystem while keeping terrain/units byte-for-byte), or *Clean Rebuild* (`> ~40%` or failed round-trip). Never mixes bug-fix with version migration.
- **E3 (Masked Polish):** Edits only non-colliding `layer`/decor outside the contractual mask; passes BFS diff.
- **E4 (Staging Patch):** Neutralizes dead triggers (`[DEPRECATED]`), keeps `unit_reference_id` immutable, preserves untouched `~*.per` bytes, reopens in a fresh subprocess to verify diff + `L4`.

## Shared E5 — Verification & 20–40 min Human Playtest
- Static verifier (`G5-01..G5-05`), ~2 min synthetic QA fixtures, diff-derived Playtest Card (3–5 hypotheses), and `playtest_report.yaml` feedback loop to E2.
