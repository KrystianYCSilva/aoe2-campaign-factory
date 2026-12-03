---
name: aoe2-scenario-compiler
description: Compilador CLI-only de mapas base (.npz) e IR tipada para .aoe2scenario (1.59/5.0) e .aoe2campaign em builds debug/release (Etapas 3/4 Greenfield). Usar apenas em CLIs com Python/Parser; NÃO usar em apps web.
level: 2
stage: E3-E4
portable_targets: [codex, claude-code, agy]
---

# `aoe2-scenario-compiler`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs (`Codex`, `Claude Code`, `agy`) na Etapa 3 (geração de `.npz` + preview base `.aoe2scenario`) e Etapa 4 (emissão única da IR tipada + `.per` + XS + `.aoe2campaign` em builds `debug` e `release`).
- **NÃO usar:** Em ambientes web sem runtime Python, nem para fazer patches em cenários existentes de terceiros (usar `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** `campaign_manifest.yaml`, `profiles/<bioma>.yaml`, `map_manifest.yaml` / `.npz` (`allow_pickle=False`).
- **Saída:** `.npz` + `map_manifest.yaml` + preview base `.aoe2scenario` (E3); builds `debug` e `release` em `staging/` com manifesto de hashes/seeds (E4).

## Regras Verificadas da Engine AoE2 DE
- Executar toda leitura/gravação do `AoE2ScenarioParser 0.9.1` em **subprocesso descartável isolado** por `(arquivo, versão)`.
- Reabrir o binário emitido em um **novo subprocesso** antes de liberar para `aoe2-qa-gatekeeper`.
- Manter sementes pseudoaleatórias separadas por componente (`seed_relief`, `seed_hydro`, `seed_biome`, `seed_groves`).
- Garantir `lock_civ: true` e `starting_age` válido (`0..4` / `-1`, nunca `196608`).

## Anti-Padrões Proibidos
- Abrir cenários de versões distintas no mesmo processo Python.
- Emitir build `release` contendo triggers de salto de beat ou telemetria `xsChatData` de debug (`L4-12`).

## Checklist de Saída
- [ ] `.npz` salvo com `allow_pickle=False` e `map_manifest.yaml` válido.
- [ ] Emissão em `staging/` reaberta em subprocesso limpo sem erros.
- [ ] Builds `debug` e `release` claramente separados.
