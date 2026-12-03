# Key Decisions Summary

All 10 ADRs are authoritative in `constitution.md` and detailed in `docs/02_DEBATE_DIALETICO_MULTI_LLM.md`:
- **ADR-01:** Dual-Track (Typed IR Compiler for Greenfield; Transactional Patcher / Strangler for Repair).
- **ADR-02:** HARD gates (bugs/softlocks) vs SOFT biome budgets (`waivers.yaml`); tripartite gate output.
- **ADR-03:** Mission Card + Beat Graph + pacing timeline replace rigid `1:1 objective ↔ trigger` parity.
- **ADR-04:** E3 builds *Tactical Skeleton → Distance Field → Chaos*, separating free visual chaos from budgeted collidable chaos.
- **ADR-05:** Repair E3 only touches non-colliding `layer`/decor outside the contractual mask, verified by BFS diff.
- **ADR-06:** Surgical repair neutralizes triggers (`[DEPRECATED]`) instead of deleting; `unit_reference_id` stays immutable.
- **ADR-07:** Objective boundary between Triggers (visible beats), `.per` (autonomous AI + `DIFFICULTY-*`), and XS (counters/telemetry under whitelist).
- **ADR-08:** Disposable subprocess per `(file, operation)` + Patch Canary on every AoE2 DE update.
- **ADR-09:** `debug` (with `xsChatData` + beat jumps) vs `release` (`L4-12` zero-debug gate).
- **ADR-10:** Canonical skills in repo `.agents/skills/` (Level 1 CLI+Web, Level 2 CLI-only); zero third-party binaries in Git.
