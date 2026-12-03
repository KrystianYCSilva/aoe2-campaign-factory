# 05 — Arquitetura de Skills Portáteis (Multi-CLI & Web Apps)

> **Conclusão Executiva:**  
> As 7 skills antigas em `C:\Users\kryst\Documents\aoe2-skills\` falham por estarem presas a `.claude-plugin/plugin.json`, conterem erros graves contra a engine (`tile.layer` `0–3`, elevação `0–7`, mito anti-cliff, `generate_mesopotamia.py` quebrado) e misturarem design conceitual com execução Python. A arquitetura **v0.2** substitui esse pacote por **8 skills em dois níveis (Portabilidade Honesta)**: **5 skills de Design & Auditoria (Nível 1)** 100% portáteis entre CLIs e Web Apps, e **3 skills de Compilação, Reparo & QA (Nível 2)** exclusivas de CLIs com runtime Python/Parser — todas com **fonte canônica única no repositório GitHub** (`.agents/skills/`), desacopladas de `.claude-plugin` e alimentadas por tabelas de enums geradas automaticamente do `AoE2ScenarioParser`.

---

## 1. Mapeamento de Substituição das 7 Skills Legadas (`aoe2-skills/`)

| Skill Legada (`Documents\aoe2-skills\`) | Destino na Arquitetura v0.2 | O que se Aproveita (Sanitizado) | O que é Eliminado / Corrigido |
| :--- | :--- | :--- | :--- |
| `aoe2-historical-research` | **`aoe2-historical-dossier`** (Nível 1) | Separação fato histórico vs. licença de jogabilidade. | Passa a emitir `research_dossier.md` com frontmatter estruturado e civs validadas contra catálogo do patch. |
| `aoe2-campaign-architect` | **`aoe2-campaign-mission-design`** (Nível 1) | Templates de arco narrativo e `battle_templates.md`. | Ganha **Mission Card**, **Beat Graph**, linha do tempo de ritmo e contrato `campaign_manifest.yaml` (sem `1:1` rígido). |
| `aoe2-geo-descriptor` + `aoe2-map-generator` + `aoe2-game-encyclopedia` | **`aoe2-map-biome-art`** (Nível 1) + **`aoe2-scenario-compiler`** (Nível 2) | Paletas de terreno sanitizadas de `terrain_palettes.md`, arquitetura por civ e guias regionais como inspiração. | Elimina duplicação `292L vs 431L`; corrige `tile.layer` (`-1 \| TerrainId`), elevação `0–16`, `CLIFF_*` como unidades P0, IDs `OtherInfo` reais e remove `generate_mesopotamia.py`. |
| `aoe2-trigger-system` + `aoe2-ai-personality` | **`aoe2-logic-ai-design`** (Nível 1) + **`aoe2-scenario-compiler`** (Nível 2) | Padrões de UX (revelar mapa, notificações) e arquétipos de IA (raide/economia/estática). | Substitui prosa vaga por fronteira objetiva **Trigger × `.per` × XS**, enum `DifficultyLevel` (`4..0,-1`), ponte `event-detected`/`set-signal` e anti-bugs `L4-01..L4-12`. |
| *(Ausente na v0.1/legado)* | **`aoe2-scenario-audit-triage`** (Nível 1) + **`aoe2-scenario-repair-patcher`** (Nível 2) + **`aoe2-qa-gatekeeper`** (Nível 2) | — | Cobre o fluxo completo de reparo (`scenario_audit.yaml`, `repair_patch_spec.yaml`, Round-Trip Gate, máscara espacial, `[DEPRECATED]`) e QA automatizado + Cartão de Playtest. |

---

## 2. Arquitetura em Dois Níveis (Portabilidade Honesta)

A revisão dialética (R2) demonstrou que fingir paridade total entre CLIs e Web Apps gera frustração: ambientes web (`ChatGPT`, `Claude.ai`, `Gemini Gems`) não executam `AoE2ScenarioParser` nem validam matrizes `.npz` grandes de forma confiável. Por isso, a biblioteca é dividida em dois níveis:

### Nível 1 — Skills de Design, Pesquisa & Triagem (100% Portáteis: CLI + Web Apps)
Operam exclusivamente sobre texto, Markdown, YAML/JSON e tabelas estáticas de referência:
1. **`aoe2-historical-dossier`** *(Etapa 1 — Greenfield)*: pesquisa fontes, separa fato vs. licença, mapeia facções para civs válidas do patch e define âncoras de bioma.
2. **`aoe2-campaign-mission-design`** *(Etapa 2 — Greenfield)*: cria o **Mission Card** (1 pág/cenário), o **Beat Graph**, a linha do tempo de ritmo por `DifficultyLevel` e o `campaign_manifest.yaml` (+ `waivers.yaml`).
3. **`aoe2-map-biome-art`** *(Etapa 3 — Design)*: traduz o Mission Card em especificação de **Esqueleto Tático** (pads, corredores `5–12` tiles, gargalos, vaus), paletas de `TerrainId`, espécies `GroveMixer` e diretrizes de `CLIFF_*` sem acoplamento `1:1`.
4. **`aoe2-logic-ai-design`** *(Etapas 2/4 — Design)*: projeta a divisão **Trigger × `.per` × XS** por beat, especifica blocos `#load-if-defined DIFFICULTY-*`, ponte `(event-detected)`/`(set-signal)` e políticas anti-softlock (`L4-11`).
5. **`aoe2-scenario-audit-triage`** *(Etapas 1/2/5 — Leitura)*: lê `scenario_audit.yaml` e `playtest_report.yaml` (mesmo na web!) para diagnosticar bugs (`KoD`, `Sogdiana`), classificar estratégia (*Cirúrgico / Strangler / Reconstrução*) e redigir `repair_patch_spec.yaml` ou ajustes de ritmo.

### Nível 2 — Skills de Compilação, Reparo & QA (CLI-Only: `Codex`, `Claude Code`, `agy`)
Exigem terminal, Python e subprocessos isolados com `AoE2ScenarioParser`:
6. **`aoe2-scenario-compiler`** *(Etapas 3/4 — Greenfield)*: executa o gerador `.npz` (*Esqueleto Tático → Campo de Distância → Caos*), exporta preview base `.aoe2scenario`, e compila IR tipada → `.aoe2scenario (1.59/5.0)` + `.aoe2campaign` em builds `debug` e `release`.
7. **`aoe2-scenario-repair-patcher`** *(Etapas 1/3/4 — Reparo)*: executa extração isolada por versão (`0.3.5` / `0.9.1`), valida **Round-Trip Gate (`RT-01`)**, gera máscara contratual, aplica polimento restrito/patches preservando `unit_reference_id` e `[DEPRECATED]`, e reabre em subprocesso novo para diff.
8. **`aoe2-qa-gatekeeper`** *(Etapas 3/4/5 — QA)*: roda BFS + verificador estático (`L3-H1..H4`, `L4-01..L4-12`, `G5-01..G5-05`), gera fixtures sintéticas curtas (~2 min), emite o **Cartão de Playtest** derivado do diff e roda a **Canária de Patch**.

---

## 3. Governança da Fonte Canônica e Sincronização de Enums

### Regra de Fonte Única (Respeitando `BOUNDARY.md`)
- **Fonte canônica no repositório GitHub:** `aoe2-campaign-factory/.agents/skills/<nome>/SKILL.md` (sem `.claude-plugin/plugin.json`).
- **Uso em `~/.agents/skills/`:** Caso o usuário deseje disponibilizar as skills globalmente na máquina para outras sessões, isso ocorre **apenas via edição versionada em branch** (ou link/junction controlado pelo usuário), **nunca** por scripts de importação/sync escrevendo automaticamente dentro de `~/.agents/skills/`.

### Anexos Gerados no Build (Zero IDs Inventados)
Um script de build do repositório extrai diretamente da versão fixada do `AoE2ScenarioParser` os catálogos estáticos em `exports/web/references/`:
- `enums_terrains.csv` (`TerrainId`), `enums_gaia_other.csv` (`OtherInfo`: `CLIFF_*`, `ROCK_*`, `TREE_*`), `enums_units_buildings.csv`, `enums_triggers.csv` (`ConditionId`, `EffectId`, `DifficultyLevel`);
- `schemas_bundle.md` (esquemas resumidos de `campaign_manifest`, `repair_patch_spec`, `playtest_report`).

Cada anexo gerado carrega cabeçalho explícito com **versão do `AoE2ScenarioParser`**, **hash do snapshot da Canária de Patch** e distinção clara entre *ID exposto pelo parser* e *comportamento validado na engine*.

---

## 4. Matriz de Adaptação por Plataforma (CLI & Web)

| Plataforma | Nível Suportado | Como Consome as Skills | Limites & Fluxo Híbrido |
| :--- | :--- | :--- | :--- |
| **Codex (`gpt-6.2-sol`)** | Nível 1 + Nível 2 | Lê `.agents/skills/<nome>/SKILL.md` direto do repo; executa scripts Python em subprocesso isolado. | Acesso completo a `.npz`, parser e gates `L3/L4/G5`. |
| **Claude Code (`claude-opus-5-5`)** | Nível 1 + Nível 2 | Lê `.agents/skills/<nome>/SKILL.md` (via `AGENTS.md` / `CLAUDE.md` do repo, sem depender de `.claude-plugin`). | Acesso completo; ideal para `aoe2-campaign-mission-design` e `aoe2-qa-gatekeeper`. |
| **Antigravity (`agy`)** | Nível 1 + Nível 2 | Lê `.agents/skills/<nome>/SKILL.md` nativamente seguindo o padrão `INDEX.md`. | Acesso completo a subagentes e ferramentas locais. |
| **ChatGPT (Custom GPT)** | **Nível 1 apenas** | Pacote gerado em `exports/web/chatgpt/`: instruções unificadas das 5 skills Nível 1 + `enums_*.csv` + `schemas_bundle.md` (Knowledge files). | Produz `research_dossier.md`, `campaign_manifest.yaml` ou `repair_patch_spec.yaml`, que o usuário valida na CLI com `validate`. |
| **Claude.ai (Projects)** | **Nível 1 apenas** | Pacote gerado em `exports/web/claude_ai/`: System Prompt enxuto + Knowledge files das 5 skills Nível 1 + referências de enums. | Substitui os 7 plugins `@inline` antigos (eliminando duplicatas `-2` e erros factuais). |
| **Gemini Web / Gems** | **Nível 1 apenas** | Pacote gerado em `exports/web/gemini_gem/`: instruções compactas + arquivos de referência reduzidos dentro do limite de anexos do Gem. | Focado em pesquisa histórica, Mission Card e especificação de biomas — **sem** gerar binários `.aoe2scenario` ad-hoc no chat web. |

---

## 5. Especificação do Formato Canônico `SKILL.md`

Todo arquivo `.agents/skills/<nome>/SKILL.md` segue um contrato enxuto (<300 linhas no corpo principal, detalhes pesados em `references/`):

```yaml
---
name: aoe2-map-biome-art
description: Design de esqueleto tático, biomas, paletas de terreno e caos orgânico para mapas base do AoE2 DE. Usar na Etapa 3 (design de mapa/bioma); NÃO usar para compilar binários .aoe2scenario (usar aoe2-scenario-compiler).
level: 1 # 1 = portátil (CLI + Web), 2 = CLI-only
stage: E3
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---
```

**Seções obrigatórias no corpo do `SKILL.md`:**
1. **Quando usar / Quando NÃO usar** (evitando sobreposição de escopo entre skills);
2. **Entradas e Saídas Contratadas** (nomes exatos dos arquivos/schemas);
3. **Regras Verificadas da Engine AoE2 DE** (ex.: `tile.layer = -1 | TerrainId`, `elevation 0..16`, `DifficultyLevel` invertido `4..0,-1`, `0/N` água–terra);
4. **Anti-Padrões Proibidos** (ex.: `random.seed()` por tile, acoplamento `1:1` elevação↔terreno, spam de `1776 BLOCKER`, `cheattodie()`);
5. **Checklist de Saída** (o que precisa estar verdadeiro antes de entregar para a próxima etapa ou para validação na CLI).
