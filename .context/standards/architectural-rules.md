# Architectural Rules

1. **Process Isolation:** Every `AoE2ScenarioParser` call runs in a disposable subprocess pinned to `(file, expected_version)`.
2. **Reopen-Before-Gate:** E4 gates (`L4-01..L4-12`) MUST run on the serialized binary reopened in a **new** subprocess, never on in-memory objects.
3. **Component-Split Seeds:** E3 pseudo-random seeds are isolated per component (`seed_relief`, `seed_hydro`, `seed_biome`, `seed_groves`).
4. **Staging & Rollback:** Build full campaigns in `staging/` with immutable inputs; promote atomically with a build manifest.
5. **No Third-Party Binaries:** Never commit `.aoe2scenario`, `.aoe2campaign`, `.gpv`, or `.per` files from official campaigns or community mods.
