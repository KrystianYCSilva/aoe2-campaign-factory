---
name: aoe2-logic-ai-design
description: Arquitetura da lógica de cenário (Triggers vs .per vs XS), dificuldade e prevenção de softlocks no AoE2 DE (Etapas 2/4 design). Usar para projetar automação de eventos e IA; NÃO usar para rodar o parser.
level: 1
stage: E4
portable_targets: [codex, claude-code, agy, chatgpt, Claude-ai, gemini-gem]
---

# `aoe2-logic-ai-design`

## Quando usar / Quando NÃO usar
- **Usar:** Nas Etapas 2 e 4 (Design) para decidir o que vai em Trigger, `.per` ou XS, desenhar templates de ondas/objetivos, definir ponte de sinais e evitar softlocks.
- **NÃO usar:** Para compilar binários ou aplicar patches diretos (usar `aoe2-scenario-compiler` ou `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** *Beat Graph* + *Mission Card* (`campaign_manifest.yaml`).
- **Saída:** Especificação lógica por beat (Triggers tipados, blocos `.per` com `#load-if-defined DIFFICULTY-*`, funções XS declaradas sob whitelist).

## Regras Verificadas da Engine AoE2 DE
- **Triggers:** tudo o que o jogador vê ou vive (objetivos, diálogos, eventos de área, vitória/derrota).
- **`.per`:** comportamento autônomo da IA (economia, composição, ataques) usando `#load-if-defined DIFFICULTY-*` e sincronizando via `(event-detected trigger X)` / `(set-signal X)`. Guarnições passivas usam `no_move.per` / `Freeze.per` / `NoneAi.per`.
- **XS:** contadores, fórmulas de dificuldade e telemetria `xsChatData` (build `debug`), com toda função declarada no manifesto.
- `DifficultyLevel` é invertido (`EASIEST=4..EXTREME=-1`): referenciar sempre pelo nome do enum.

## Anti-Padrões Proibidos
- Loops (`looping=1`) sem `TIMER` nem teto de estado (`L4-01`).
- IA fantasma (`ai_script` não-nulo com `Files=0` sem intenção explícita).
- Armadilhas XS opacas que alteram recursos ou matam jogadores fora de whitelist (ex.: `cheattodie()`).

## Checklist de Saída
- [ ] Cada estado lógico tem um único responsável declarado (Trigger, `.per` ou XS).
- [ ] Toda unidade/prédio crítico de beat tem falha/derrota ou invulnerabilidade (`L4-11`).
- [ ] Dificuldade escalada explicitamente via enum `DifficultyLevel` ou `#load-if-defined DIFFICULTY-*`.
