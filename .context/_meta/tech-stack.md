# Tech Stack (Locked)

| Component | Locked Choice | Notes |
| :--- | :--- | :--- |
| Runtime | Python `>=3.12` | `src/aoe2_factory/` package layout (`pyproject.toml`). |
| Primary Binary Parser | `AoE2ScenarioParser==0.9.1` | Targets `DE:1.59 / trigger 5.0` and qualified `1.53–1.58` reads. Always run in isolated disposable subprocesses. |
| Legacy Audit Reader | `AoE2ScenarioParser==0.3.5` | Separate venv ONLY for read-only inspection of `DE:1.54 / trigger 3.9` (e.g., *Cyrus the Great*). |
| Matrix Storage | `numpy>=2.0` (`.npz`) | Always load with `allow_pickle=False`. Canonical array comparison for semantic determinism. |
| Config / Schemas | `PyYAML>=6.0`, `jsonschema>=4.23` | Validates `campaign_manifest`, `repair_patch_spec`, `map_manifest`, `playtest_report`, and biome profiles. |
| Testing | `pytest>=8.0` | Synthetic fixtures only; no third-party `.aoe2scenario` binaries in Git. |
