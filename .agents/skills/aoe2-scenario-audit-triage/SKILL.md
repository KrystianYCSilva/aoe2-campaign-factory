---
name: aoe2-scenario-audit-triage
description: Diagnóstico de cenários existentes e planejamento de reparo/rebalanceamento ou triagem de playtest no AoE2 DE (Etapas 1/2/5 leitura). Usar para analisar scenario_audit.yaml e playtest_report.yaml; NÃO usar para editar binários.
level: 1
stage: E1-E2-E5
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-scenario-audit-triage`

## Quando usar / Quando NÃO usar
- **Usar:** Para interpretar `scenario_audit.yaml` (Modo Reparo) ou `playtest_report.yaml` (Etapa 5), classificar defeitos e gerar `repair_patch_spec.yaml` ou ajustes de ritmo.
- **NÃO usar:** Para executar o parser Python ou gravar arquivos `.aoe2scenario` (usar `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** `scenario_audit.yaml` (com matriz de capacidade e grafo de referências) ou `playtest_report.yaml`.
- **Saída:** `repair_patch_spec.yaml` (validado por `schemas/repair_patch_spec.schema.json`) ou plano de ajuste em `campaign_manifest.yaml`.

## Regras Verificadas da Engine AoE2 DE
- Escolher estratégia objetiva: **Cirúrgico** (`<= ~15%` triggers defeituosos + `RT-01` ok), **Strangler por subsistema** (defeitos estruturais massivos mantendo terreno/unidades byte-a-byte) ou **Reconstrução limpa** (`RT-01` falho ou `> ~40%` triggers corrompidos).
- Nunca misturar correção de bugs com migração de versão (`1.53/1.54 -> 1.59`) na mesma operação.
- Separar *dívida preexistente* de *regressão introduzida*.

## Anti-Padrões Proibidos
- Propor remoção física de triggers em patch cirúrgico (quebra índices `ACTIVATE_TRIGGER`).
- Alterar `terrain_id` água/terra ou elevação dentro da máscara contratual sem autorização explícita.

## Checklist de Saída
- [ ] `base_hash`, identificador do alvo, valor anterior esperado e resultado desejado declarados por operação.
- [ ] Estratégia (`surgical | strangler | rebuild`) justificada pelos dados do audit.
- [ ] Máscara contratual preservando `AREA_*`, `PATROL`/`TASK_OBJECT`, footprints e unidades nomeadas.
