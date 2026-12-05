# Architectural Rules (v0.3)

1. **Process Isolation & Compact Transport:** Every `AoE2ScenarioParser` call runs in a disposable subprocess pinned to `(file, expected_version)`. Large maps (`480×480`) use `.npz` sidecar transfer instead of duplicating tile matrices in stdout JSON, with `timeout_sec >= 240`.
2. **Reopen-Before-Gate (`greenfield_strict`):** E4 gates (`L3-H*`, `L4-*`, `G5-*`) MUST run on the serialized binary reopened in a fresh subprocess + sidecar `.npz` + `map_spec` + `campaign_manifest`. Missing mandatory evidence yields `COBERTURA_INDISPONÍVEL`, blocking `release_eligible`.
3. **Staging & Atomic Promotion (`ADR-11`):** Never overwrite `output_path` prior to gates. Write to staging candidate, verify `greenfield_strict` + `RT-01` (`None` blocks `release`), and promote via `os.replace`, preserving any previous release on failure.
4. **Single Source of Truth:** `campaign_manifest.yaml` + `map_spec.yaml` govern players, `ai_pop_cap`, diplomacy matrices, `signals`, `ruins_whitelist`, and geometry; `src/aoe2_factory/exports.py` is the sole generator for `exports/web/claude_ai/`.
5. **No Third-Party Binaries or Direct Global Skill Edits:** Keep `staging/` and third-party binaries out of Git; never auto-sync `.agents/skills/` into `~/.agents/skills/`.
