---
name: aoe2-scenario-compiler
description: Compilador CLI-only multi-tamanho (terrain/, settlement/, IR, .per, staging e promoção atômica) para .aoe2scenario (1.59/5.0) e .aoe2campaign em debug/release (Etapas 3/4 Greenfield). Usar apenas em CLIs Python; NÃO usar em apps web.
level: 2
stage: E3-E4
portable_targets: [codex, claude-code, agy]
---

# `aoe2-scenario-compiler`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs (`Codex`, `Claude Code`, `agy`) nas Etapas 3/4 para gerar `.npz` (`terrain/` + `settlement/`), compilar Typed IR estrita + `.per` embutido + XS + `.aoe2campaign` em builds `debug` e `release` com staging e promoção atômica (`ADR-11`).
- **NÃO usar:** Em ambientes web sem runtime Python, nem para fazer patches em cenários de terceiros (usar `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** `campaign_manifest.yaml`, `map_spec.yaml`, `profiles/<bioma>.yaml`.
- **Saída:** `.npz` (`allow_pickle=False` com `terrain_id`, `elevation`, `layer`, `gaia_*`, `occupancy_kind`, `footprint_owner`) + `map_manifest.yaml` (E3); candidato em `staging/`, binário promovido atomicamente + `build_manifest.json` (`input_hash`, `artifact_hash`, `seed_bundle`, `release_eligible`, `rt01_pass`) (E4).

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Multi-tamanho & `scale_policy`:** suportar todos os tamanhos quadrados `[120, 144, 168, 200, 220, 240, 480]` (exigindo `scale_480_justification` para `480`), usando `chamfer 3-4 / EDT` euclidiano e **proibindo fallback silencioso** em `generate_base_map` se `map_spec`/`skeleton` faltar.
- **Ordem Canônica & `OccupancyGrid`:** `Skeleton -> Elevation/Terrain -> SettlementPlanner (FOOTPRINT_TABLE com âncora par -> int / ímpar -> .5; portões GATE_*/CITY_GATE_* por tangente; muralhas 8-fechadas) -> Gaia Ecology (CLIFF_* contínuos, starter/exploration, ruins_whitelist, orçamento residual <= max_total_objects)`.
- **Typed IR & `.per` embutido:** validar whitelist de `kind`, unicidade de tags/triggers e `scenario_id` (`^[a-z0-9_]+$`) antes e dentro do `worker.py`. Embutir `.per` por slot via `PlayerDataTwo.ai_names[slot-1]` + `ai_files[slot-1].ai_per_file_text` (incluindo `immobile_tribe.per` e `#load-if-defined DIFFICULTY-EASY` para `"Standard"`).
- **Jogadores & `StartingAge`:** garantir `lock_civ: true` e `StartingAge` válido do snapshot 0.9.1 (`2..6`: `DARK_AGE=2..POST_IMPERIAL_AGE=6`, ou `-1` não atribuído; **nunca `0`, `1` ou `196608`**).
- **Isolamento, Transporte Compacto & `ADR-11`:** rodar cada leitura/escrita em subprocesso descartável (`timeout_sec >= 240` e sidecar `.npz` para `480×480`). Emitir para arquivo candidato em staging, reabrir em subprocesso limpo, validar `greenfield_strict` + `RT-01` (`None` bloqueia `release`), e promover com `os.replace` preservando o release anterior em caso de falha.

## Anti-Padrões Proibidos
- Abrir versões distintas no mesmo processo Python ou gravar `output_path` antes dos gates.
- Usar `0.125 * h * w` cegamente para Gaia (estoura `20.000` em `480×480`) ou pintar `corridor` inteiro como estrada.
- Emitir build `release` com `[DEBUG]`/`[JUMP]` ou `xsChatData` (`L4-12`).

## Checklist de Saída
- [ ] `.npz` (`allow_pickle=False`) com `occupancy_kind`/`footprint_owner` e orçamento `<= max_total_objects`.
- [ ] Staging reaberto em subprocesso novo com `greenfield_strict` + `RT-01` aprovados antes do `os.replace`.
- [ ] `build_manifest.json` emitido com `input_hash`, `artifact_hash` e `seed_bundle`.
