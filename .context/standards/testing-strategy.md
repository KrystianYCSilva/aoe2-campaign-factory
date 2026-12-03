# Testing Strategy

1. **Scaffold & Contract Tests:** Validate all JSON Schemas (`schemas/*.schema.json`), YAML biome profiles (`profiles/*.yaml`), and `SKILL.md` frontmatter (`tests/test_scaffold_integrity.py`).
2. **Parser Contract Suite (Phase 1+):** Minimal synthetic fixtures testing `RT-01` (zero-diff round-trip), `196608` `starting_age` regression, `unit_reference_id` immutability, and `DifficultyLevel` enum inversion.
3. **Static Verification (`L3`, `L4`, `G5`):** Tripartite results (`VIOLAÇÃO DEMONSTRADA`, `SUSPEITA`, `COBERTURA INDISPONÍVEL`). In repair mode, report pre-existing debt separately from introduced regressions.
4. **Human Playtest (E5):** 20–40 min structured playtest using `debug` build (`xsChatData` + beat jumps) and diff-generated Playtest Card, producing `playtest_report.yaml`.
