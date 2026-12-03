# Project Overview

`aoe2-campaign-factory` is a 5-stage automation factory for *Age of Empires II: Definitive Edition* campaigns and scenarios:
1. **E1 — Historical & Geographic Survey** (Greenfield `research_dossier.md`) or **Structural Audit** (Repair `scenario_audit.yaml`).
2. **E2 — Campaign & Mission Design** (*Mission Card* + *Beat Graph* + `campaign_manifest.yaml` or `repair_patch_spec.yaml`).
3. **E3 — Base Map Generation / Polishing** (Gaia, relief, hydrography via `.npz` using *Tactical Skeleton → Distance Field → Organic Chaos*, plus optional one-way `.aoe2scenario` preview).
4. **E4 — Plan Application** (Units, buildings, typed triggers, `.per` AI, XS scripts, `.aoe2campaign` packaging in `debug` and `release` builds).
5. **E5 — Automated Verification & 20–40 min Human Playtest** (Static gates `G5-01..G5-05`, ~2 min synthetic smoke fixtures, and diff-driven Playtest Card).
