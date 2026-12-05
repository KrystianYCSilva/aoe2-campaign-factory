---
name: aoe2-scenario-audit-triage
description: Diagnóstico de cenários existentes, classificação HARD vs SOFT/Playtest e planejamento de reparo ou triagem de playtest no AoE2 DE (Etapas 1/2/5 leitura). Usar para analisar scenario_audit.yaml e playtest_report.yaml; NÃO usar para editar binários.
level: 1
stage: E1-E2-E5
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-scenario-audit-triage`

## Quando usar / Quando NÃO usar
- **Usar:** Para interpretar `scenario_audit.yaml` (Modo Reparo) ou `playtest_report.yaml` (Etapa 5 — QA/Playtest), distinguir defeito `HARD` de telemetria `SOFT` ou falha funcional em jogo e redigir `repair_patch_spec.yaml` ou ajustes de E2/E3.
- **NÃO usar:** Para executar o parser Python ou gravar arquivos `.aoe2scenario` (usar `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** `scenario_audit.yaml` (com matriz de capacidade, `RT-01` e grafo de referências) ou `playtest_report.yaml` (`build_hash`, `input_hash`, `seed_bundle`, `scores`, `functional_checks`).
- **Saída:** `repair_patch_spec.yaml` (validado por `schemas/repair_patch_spec.schema.json`) ou plano de ajuste em `campaign_manifest.yaml` / `map_spec.yaml`.

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Estratégia objetiva de reparo:** **Cirúrgico** (`<= ~15%` triggers defeituosos + `RT-01` ok), **Strangler por subsistema** (defeitos lógicos massivos mantendo terreno/unidades byte-a-byte) ou **Reconstrução limpa** (`RT-01` falho ou `> ~40%` corrompidos). Nunca misturar correção de bugs com migração de versão (`1.53/1.54 -> 1.59`).
- **Separação de critérios (sem aprovação pela média):**
  - **Elegibilidade Estática (`HARD`):** `RT-01`, `StartingAge` (`2..6`, `-1`), `layer` (`-1 | TerrainId`), `0` degrau água–terra, `BLOCKER` apenas em barreira visual (`<= 1` tile de cliff/rocha/barreira), BFS 8-conexo com regra de canto, `L4-01..L4-12`, `L4-SIGNAL`, `L4-DIPLOMACY`.
  - **Telemetria (`SOFT`):** `diagnostic_ranges` (`elev_0_pct`, `layer_coverage_pct`, densidade). Nunca reprovar um mapa jogável apenas por meta percentual fixa.
  - **Aceite em Playtest:** qualquer falha `HARD` em `functional_checks` (vitória/derrota, caravanas, IA, ordem alternativa, corte de árvore, `save/load`) bloqueia aceite mesmo com `scores` altos.
- **Preservação (`ADR-11`):** manter rastreabilidade `Original -> Trabalho -> Candidato` e separar *dívida preexistente* de *regressão introduzida*.

## Anti-Padrões Proibidos
- Propor remoção física de triggers em patch cirúrgico (quebra índices `ACTIVATE_TRIGGER`).
- Avaliar `BLOCKER` por contagem cega em vez de verificar distância a barreira visual legível e selamento real.
- Alterar `terrain_id` água/terra ou elevação dentro da máscara contratual sem autorização explícita.

## Checklist de Saída
- [ ] `base_hash`, identificador do alvo, valor anterior esperado e resultado desejado declarados por operação.
- [ ] Estratégia (`surgical | strangler | rebuild`) justificada pelos dados do audit.
- [ ] Defeitos separados em `HARD` (estrutural/lógico), `SOFT` (diagnóstico) e `Playtest` (`functional_checks`).
