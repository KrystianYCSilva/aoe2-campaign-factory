---
name: aoe2-campaign-mission-design
description: Design de campanha, Mission Card, Beat Graph, matriz de 6 dificuldades e orçamento para AoE2 DE (Etapa 2 Greenfield). Usar para estruturar missões e ritmo; NÃO usar para escrever triggers binários.
level: 1
stage: E2
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-campaign-mission-design`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 2 (Design da missão — Greenfield) para dividir a campanha em cenários, criar o *Mission Card* (1 pág/cenário), o *Beat Graph*, a matriz de dificuldade de 6 níveis e `campaign_manifest.yaml`.
- **NÃO usar:** Para planejar patches cirúrgicos de cenários quebrados (usar `aoe2-scenario-audit-triage`) nem para executar o compilador Python.

## Entradas e Saídas
- **Entrada:** `research_dossier.md` (e `playtest_report.yaml` nos ciclos iterativos de ajuste).
- **Saída:** `campaign_manifest.yaml` (validado por `schemas/campaign_manifest.schema.json`), *Mission Cards*, *Beat Graphs* com matriz diplomática por beat (+ `waivers.yaml` apenas para desvios SOFT em `diagnostic_ranges`).

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Tamanhos oficiais quadrados (`map_size`):** `[120, 144, 168, 200, 220, 240, 480]`. Uso de `480×480` exige `scale_480_justification` (`>= 10` caracteres) e teto `object_budget.max_total_objects <= 20000`.
- **`DifficultyLevel` invertido:** `EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`. Declarar sempre por nome do enum, cobrindo `STANDARD`, `MODERATE`, `HARD` + política explícita de herança para `EASIEST`, `HARDEST`, `EXTREME`.
- **Beat Graph & Diplomacia:** declarar em cada beat o responsável (`trigger`, `per` ou `xs`), produtor/consumidor de sinal e matriz diplomática (simetria bidirecional por padrão, salvo `asymmetric: true`).
- **Separação HARD vs SOFT/Diagnóstico vs Playtest:** integridade de beats, `protected_entities` (`L4-11`) e orçamento são **HARD**; metas estéticas são **SOFT** (`diagnostic_ranges`); critérios de jogabilidade (ordem alternativa, save/load, ritmo, economia) compõem `functional_checks` do **Playtest**.
- **Receitas Opcionais de Missão:** início nômade (sem TC inicial, foco em migração/fundação) e `Change Ownership` em `t=0` quando `architecture_set` não cobrir a estética desejada.

## Anti-Padrões Proibidos
- Omitir linha do tempo de ritmo por dificuldade ou deixar `runtime: per` em beat de resultado visível (ex.: deserção diplomática/vitória cabe a `trigger`).
- Deixar unidade/edifício-chave de objetivo sem beat de falha/derrota alcançável (`L4-11`).
- Aprovar missão pela média ignorando falha `HARD` funcional ou estrutural.

## Checklist de Saída
- [ ] *Mission Card* completo (identidade da missão, gancho, mecânica central, curva de tensão, falha legível).
- [ ] *Beat Graph* sem beats órfãos, com matriz diplomática e sinais explícitos.
- [ ] `campaign_manifest.yaml` como fonte única de jogadores, `ai_pop_cap`, dificuldades e `object_budget`.
