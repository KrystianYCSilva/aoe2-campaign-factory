# Code Quality Standards (v0.3)

- Keep modules small, typed, and single-purpose (`parser_isolation`, `verifier`, `terrain`, `settlement`, `compiler`, `repair`, `qa`, `exports`).
- Never hardcode magic tile dimensions or enum tables; derive scale via `scale_policy` and enums from `schemas/enum_snapshot_0.9.1.json` + `FOOTPRINT_TABLE`.
- Validate Typed IR (`kind` whitelist, parameter schemas, unique tags/triggers, `scenario_id` regex `^[a-z0-9_]+$`, safe relative `ai_file`) both before spawning and inside `compiler/worker.py`.
- Use `np.load(..., allow_pickle=False)` for all `.npz` reads; use pure NumPy chamfer 3-4 / Euclidean distance transforms (no Manhattan distance for regional terrain).
- Wrap version-gated `AoE2ScenarioParser` attribute accesses in safe helpers; never swallow unexpected exceptions or silently fall back to scenario-specific skeletons.
