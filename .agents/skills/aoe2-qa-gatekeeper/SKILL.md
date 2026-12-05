---
name: aoe2-qa-gatekeeper
description: Verificador estático (greenfield_strict/legacy_static), gates HARD/SOFT (L3/L4/G5), Canária de Patch, paridade Web e Cartão de Playtest para AoE2 DE (Etapas 3/4/5 QA). Usar apenas em CLIs Python; NÃO usar para editar cenários.
level: 2
stage: E3-E4-E5
portable_targets: [codex, claude-code, agy]
---

# `aoe2-qa-gatekeeper`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs para rodar os gates `L3-H*`, `L4-*`, `G5-01..G5-05` e `RT-01` sobre binários reabertos (+ sidecar `.npz`), validar a **Canária de Patch** (`schemas/enum_snapshot_0.9.1.json` + `FOOTPRINT_TABLE`), checar escalabilidade (`144`, `240`, `480`) e emitir o Cartão de Playtest.
- **NÃO usar:** Para corrigir ou editar diretamente um cenário (devolver para `aoe2-scenario-compiler` ou `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** Binário reaberto em subprocesso isolado + sidecar `.npz` + `map_spec.yaml` + `campaign_manifest.yaml` (ou `repair_patch_spec.yaml`).
- **Saída:** `VerificationReport` com taxonomia tripartida (`VIOLAÇÃO DEMONSTRADA | SUSPEITA | COBERTURA INDISPONÍVEL`), telemetria SOFT (`diagnostic_ranges`), `build_manifest.json` e Cartão de Playtest (`playtest_report.schema.json`).

## Regras Verificadas da Engine AoE2 DE & v0.3
- **`greenfield_strict` obrigatório para release:** exige binário reaberto + sidecar `.npz` + `map_spec` + `campaign_manifest`. Ausência de qualquer evidência obrigatória retorna `COBERTURA INDISPONÍVEL`, bloqueando `release_eligible`. (`legacy_static` permanece apenas para Track B / unitários sintéticos).
- **Invariantes HARD L3:** `L3-H1` (`0<=elev<=16`), `L3-H2` (`0` degrau água/raso–terra via `WATER_TERRAIN_IDS`), `L3-H_LAYER` (`-1` ou `TerrainId` válido incluindo `0, 3`), `L3-H_OVERLAP` (`colliding_static × colliding_static == 0`, `chainable × colliding_static == 0`), `L3-H3` (**BFS 8-conexo com regra de canto**, footprints reais, portões por classe dono/aliado vs inimigo, remoção de floresta `<3` tiles em barreiras, selamento `fortified: true`), `L3-H_BLOCKER` (todo `1776/2423/2424` a `<=1` tile de cliff/rocha/barreira declarada), `L3-H_RUINS` (`ruins_whitelist` HARD sem waiver).
- **Invariantes HARD L4 & G5:** `L4-04` (`XS SCRIPT` assinatura exata: `enabled=False, looping=0, 0 conds, 1 SCRIPT_CALL`, máx. 1), `L4-09` (`StartingAge` `2..6` ou `-1`), `L4-10` (orçamento + `.per` embutido por slot `PlayerDataTwo.ai_names`/`ai_files`), `L4-11` (guarda alcançável com efeito terminal), `L4-SIGNAL` (`AI_SCRIPT_GOAL <-> event-detected`), `L4-DIPLOMACY` (matriz por beat), `L4-MANIFEST_PARITY`, `G5-02` e `RT-01` (`rt01_pass=None` se pulado bloqueia release).
- **Elegibilidade Estática vs. Aceite em Playtest:** `diagnostic_ranges` são telemetria SOFT; aceite humano depende de `playtest_report.yaml` sem falhas `HARD` em `functional_checks` (classes de unidades, `save/load`, IA, slides), vinculado a `build_hash`, `input_hash` e `seed_bundle`.

## Anti-Padrões Proibidos
- Rodar gates em memória sem reabrir o binário salvo em subprocesso novo ou mascarar `RT-01` pulado como `True`.
- Aprovar pela média ou tratar `diagnostic_ranges` estéticos como bloqueio HARD.

## Checklist de Saída
- [ ] Todos os gates `HARD` + `RT-01` em `PASS` sem `COBERTURA INDISPONÍVEL` antes da promoção `os.replace`.
- [ ] Paridade de `exports/web/claude_ai/` e cobertura dos tamanhos (`120..480`, E2E `144/240/480`) verificadas.
- [ ] Cartão de Playtest vinculado a `build_hash`, `input_hash` e `seed_bundle`.
