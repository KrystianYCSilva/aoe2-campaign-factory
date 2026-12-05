---
name: aoe2-logic-ai-design
description: Arquitetura da lógica de cenário (Triggers vs .per vs XS), ponte de sinais, 6 dificuldades e anti-softlock no AoE2 DE (Etapas 2/4 design). Usar para projetar automação e IA; NÃO usar para rodar o parser.
level: 1
stage: E4
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-logic-ai-design`

## Quando usar / Quando NÃO usar
- **Usar:** Nas Etapas 2 e 4 (Mecânicas — Design) para dividir responsabilidades entre **Trigger**, **`.per`** e **XS**, especificar sinais, definir matriz diplomática por beat e blindar contra softlocks.
- **NÃO usar:** Para compilar binários ou aplicar patches diretos (usar `aoe2-scenario-compiler` ou `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** *Beat Graph* + *Mission Card* (`campaign_manifest.yaml`) + `map_spec.yaml`.
- **Saída:** Especificação lógica por beat: triggers tipados (whitelist fechado de `kind`), dicionário único de sinais `signals: {NAME: ID}`, scripts `.per` por slot (`DIFFICULTY-EASY`..`DIFFICULTY-EXTREME` + `immobile_tribe.per`), matriz diplomática por beat e funções XS sob whitelist.

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Triggers:** tudo o que o jogador vê ou muda o estado da missão (objetivos, diálogos, descoberta/ação/confirmação individuais em qualquer ordem, vitória/derrota, mudanças diplomáticas).
- **`.per` (embutido em `PlayerDataTwo.ai_names`/`ai_files`):** comportamento autônomo da IA.
  - Símbolos `#load-if-defined` corretos: **`DIFFICULTY-EASIEST` (`4`)**, **`DIFFICULTY-EASY` (`3` / `"Standard"` na UI — NUNCA `DIFFICULTY-STANDARD`)**, **`DIFFICULTY-MODERATE` (`2`)**, **`DIFFICULTY-HARD` (`1`)**, **`DIFFICULTY-HARDEST` (`0`)**, **`DIFFICULTY-EXTREME` (`-1`)**.
  - Cobrir todos os 6 níveis (derivados da `difficulty_matrix` com herança explícita para níveis opcionais).
  - Tribos locais/cidades passivas devem embutir **`immobile_tribe.per`** próprio (evita fantasma no `L4-10`).
  - Ponte de sinais: declarar `signals: {SIGNAL_NAME: ID}` uma única vez no IR; trigger emite `AI_SCRIPT_GOAL(ai_script_goal=ID)` e `.per` ouve `(defconst SIGNAL_NAME ID)` + `(event-detected trigger SIGNAL_NAME)`.
- **Diplomacia por Beat (`L4-DIPLOMACY`):** emitir transições bidirecionais (ex.: `P3->P1 ALLY`, `P1->P3 ALLY`, `P3->P2 ENEMY`, `P2->P3 ENEMY`) salvo quando `asymmetric: true` estiver declarado no beat.
- **XS (`xs_manager.add_script`):** gera exatamente 1 trigger `name="XS SCRIPT"`, `enabled=False`, `looping=0`, `0` conditions, `1` effect `SCRIPT_CALL(55)`. Toda função chamada precisa constar na whitelist.
- **Receita Opcional:** `Change Ownership` em `t=0` como fallback quando `architecture_set` por jogador não bastar.

## Anti-Padrões Proibidos
- Usar `#load-if-defined DIFFICULTY-STANDARD` (bloco morto em Standard!) ou depender de `"Immobile AI"` externo sem script embutido.
- Loops (`looping=1`) sem `TIMER` (`L4-01`), alvos protegidos sem guarda terminal alcançável (`L4-11`), ou `cheattodie()` fora de whitelist.
- Divergir nomes de jogadores, `ai_pop_cap` ou tempos de dificuldade do `campaign_manifest.yaml` (`L4-MANIFEST_PARITY`).

## Checklist de Saída
- [ ] Fronteira Trigger × `.per` × XS declarada por beat com matriz diplomática explícita.
- [ ] Sinais `signals` únicos pareando `AI_SCRIPT_GOAL` e `(event-detected trigger ...)`.
- [ ] 6 ramos `#load-if-defined DIFFICULTY-*` (usando `DIFFICULTY-EASY`) + `immobile_tribe.per` para tribos passivas.
