# Code Quality Standards

- Keep modules small, typed, and single-purpose (`parser_isolation`, `verifier`, `terrain`, `compiler`, `repair`, `qa`).
- Never duplicate enum tables or terrain rules in prose/code; derive them from `AoE2ScenarioParser` snapshots.
- Use `np.load(..., allow_pickle=False)` for all `.npz` reads.
- Wrap version-gated `AoE2ScenarioParser` attribute accesses in safe helpers; never swallow unexpected exceptions silently.
- Preserve existing docstrings and comments unrelated to a change.
