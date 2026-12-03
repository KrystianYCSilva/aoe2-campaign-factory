# 01 — Mineração Local, Auditoria Crítica e Diagnóstico da Esteira AoE2 DE

> **Conclusão Executiva (Estrutura Piramidal):**  
> A criação e manutenção de campanhas de *Age of Empires II: Definitive Edition* no ecossistema local já acumulam alto volume de experimentação (`~1.258` binários soltos em perfil/backups, `60` binários da leva Gemini, `32` tentativas em `Bactriana`/`Sogdiana`/`Rascunho`/`Anshan`/`O Leão de Anshan`, `274` cenários locais e `638`/`639` entradas em `mods\subscribed`), porém falham de forma recorrente pela **ausência de contrato estruturado entre camadas** e por **conhecimento factual incorreto sobre a engine embutido nas skills existentes**.  
> 1. **Gargalo de Conhecimento:** As 7 skills em `C:\Users\kryst\Documents\aoe2-skills\` (e sua cópia funcionalmente idêntica em quarentena) estão acopladas a `.claude-plugin/plugin.json` e contêm erros críticos contra a engine real do AoE2 DE (`tile.layer` documentado como `0–3` em vez de `-1`/overlay `TerrainId`; elevação `0–7` contradizendo `0–16`; mito de que falésias `CLIFF_DEFAULT_*` não são scriptáveis; gerador `generate_mesopotamia.py` quebrado).  
> 2. **Gargalo de Dados e Ferramentas:** `AoE2ScenarioParser 0.9.1` corrompe estado ou lança `UnsupportedAttributeError`/`UnknownScenarioStructureError` quando versões distintas (`1.35`, `1.53`, `1.54`, `1.55`, `1.58`, `1.59`) são abertas no mesmo processo Python; e os `60` mapas gerados anteriormente (`gpt-6.2-sol Ultra + Gemini 4 Neon Hight`) apresentam acoplamento artificial `1:1` entre elevação e terreno e baixa correlação DEM (Spearman `-0,05..0,25` em 16 mapas auditados).  
> 3. **Gargalo de Lógica e Reparo (`Sogdiana/Anshan` e `Kings of Destruction 1–5`):** Mesmo nos cenários mais avançados aparecem defeitos silenciosos que quebram jogabilidade ou entrega: bifurcação não-convergente em 3 ramos de `Anshan` (`starting_age: 196608` no Ramo B; `0` triggers, `RANDOM-CIV`, cota mínima `1` e `1.984` `BLOCKER`s no Ramo C), explosão para `37.370` Gaia (`5.696` `BLOCKER`s) / `38.188` objetos totais, `lock_civ: false` e muros na água em `Sogdiana_Bactria_480_v21`, e em `Kings of Destruction 1–5` (`v1.53`, `1.299` triggers) há `0` triggers de dificuldade, `91` loops sem `TIMER`, vitória invertida em `KoD 2` (`idx 109/110`) e `KoD 3` (`idx 71`), variável `"fa"` errada em `KoD 5` (`idx 168`), `15` órfãs de debug (`Kill Kushluk (TESTING REASONS)`), armadilha `cheattodie()`, `<3%` de `layer` e dessincronia de ordem EN/CN.  
> 4. **Direção Recomendada:** Construir uma esteira desacoplada de **5 etapas** com contratos explícitos (`research_dossier.yaml` → `campaign_plan.yaml` + `scenario_spec.yaml` → `.npz` + base `1.59/5.0` → triggers/IA/XS tipados → QA automatizado + crivo humano), operando em **modo dual (Greenfield e Reparo/Rebalanceamento com preservação de IDs)**, com isolamento estrito de subprocesso por versão do parser e skills portáteis em `~/.agents/skills/`.

---

## Nota Metodológica e Fontes Integradas

Este diagnóstico consolida integralmente todas as evidências verificadas nos levantamentos primários e relatórios de coleta R1:
- **Inventários e dumps binários (`_survey_raw/*`):** `local_inventory_aoe2.json`, `scenarios_audit_37.json` (todas as **32 tentativas anteriores** + `KoD 1–5` parseados com `AoE2ScenarioParser 0.9.1`), `mods_and_official_audit.json` (**13 mods selecionados**, estrutura Steam `_common/` e **3 cenários oficiais parseados em lote**: `A1_Tariq1`, `3_Saladin_1`, `K3_Kotyan_1`), `kings_of_destruction_deep.json` e `codex_session_01a22a26_digest.md`.
- **Auditoria quantitativa consolidada:** `C:\Users\kryst\.gemini\antigravity-cli\brain\89374535-9165-4fb2-a8e7-9942a73c7fea\scratch\scenarios_32_and_official_audit.md` (integralmente integrada às Seções 4, 5.1, 5.2 e 7).
- **Evidências pré-extraídas em `C:\Users\kryst\Documents\Codex\2026-11-29\aqui-temos-um-char-que-eu\work\ciro\evidence\`:** inspecionados diretamente `jadwiga_1.json`, `jadwiga_3.json`, `kotyan_1.json` e `empire_persia.json` (além de `cyrus_329984_01..06.json` e `cyrus_550650_01..06.json` recuperados via `AoE2ScenarioParser 0.3.5` e reportados nos digests primários).

Aplicam-se **duas ressalvas técnicas legítimas** de ferramenta/codificação observadas durante o levantamento:
1. **Erros de parse em lote do `AoE2ScenarioParser 0.9.1`:** No script em lote de `mods_and_official_audit.json`, `EE2_Jadwiga_1` (`1.58`), `EE2_Jadwiga_3` (`1.55`), `ImperioPersa` (`1.55`), `A1_Tariq2` e `3_Saladin_2` falharam com `UnsupportedAttributeError: The property 'execute_on_load' is supported since: 1.55. Current version: 1.53.` (contaminação de estado/versão após leitura de cenário `1.53` no mesmo processo ou bug de detecção de versão de trigger), enquanto `0_E3_Scenario` (`1.35`) e `Cyrus` C1–C6 (`1.54 / trigger 3.9`) falharam com `UnknownScenarioStructureError`. Os dados completos de `EE2_Jadwiga_1`, `EE2_Jadwiga_3`, `K3_Kotyan_1`, `ImperioPersa` e `Cyrus` foram recuperados via JSONs isolados em `work\ciro\evidence\`. Adicionalmente, a inspeção direta de `work\ciro\evidence\empire_persia.json` revelou que **`ImperioPersa` não é um cenário oficial de campanha**, mas sim um mapa gerado pela leva Gemini/GPT (`"Zona: Imperio Persa 488x488 px"`, `480×480`, `0` triggers, `RANDOM-CIV`).
2. **Codificação não-UTF-8 nos `.per` legados de `Kings of Destruction` (`~*.per`):** Os scripts `~*.per` originais lançam `UnicodeDecodeError` em leitura direta UTF-8, tendo sido auditado em texto íntegro `Immobile Units AI GOLDkod.per` (`195` linhas) e os metadados de `mods_and_official_audit.json` / `kod_deep_diagnosis.md`.

---

## 1. Mineração dos 6 Diretórios Locais e `.agents`

A varredura em `.claude`, `.codex`, `.gemini`, `OneDrive\Documentos`, `Documents`, `Downloads` e `.agents` revelou assimetria acentuada: praticamente todo o acervo utilizável de AoE2 DE concentra-se em `Documents` e `Downloads` (mais logs de sessão em `.codex`), enquanto `.claude`, `.gemini` e `OneDrive\Documentos` têm acervo nulo ou residual.

| Diretório | Inventário Observado | Material AoE2 DE Útil | O que NÃO continha AoE2 DE / Observações |
| :--- | :--- | :--- | :--- |
| `C:\Users\kryst\.claude` | `CLAUDE.md` (linha 10 cita AoE2), `history.jsonl` (`401` linhas), `.claude.json` (linhas `2374–2407`), `2026-11-llm-interop-audit.md` | Apenas referências indiretas: 7 plugins `@inline` registrados em `.claude.json` com `usageCount: 0` e `"lastUsedAt": 1795969423288`; auditoria de interop (`linhas 32–34`) registra duplicatas `-2` no export web do `claude.ai`. | `history.jsonl`: **0 sessões AoE2**; campo `projects` em `.claude.json`: **0 caminhos AoE2**. |
| `C:\Users\kryst\.codex` | `AGENTS.md`, `config.toml` (`model = "gpt-6.2-sol"`, `model_reasoning_effort = "medium"`), `default.rules`, `history.jsonl` (`783` linhas), pasta de sessões | **30 arquivos `.jsonl` de rollout** de sessões Codex de `2026-11-29` e `2026-11-30` (listados em `local_inventory_aoe2.json:6451-6571`), incluindo `01a22a26-5f60-7862-9ffd-2109387371fe.jsonl` (`81,2 MB`), que originou o estudo de Ciro/Anshan. | `history.jsonl` (`783` linhas): **0 hits AoE2** no índice de histórico simples; regras/config globais não possuem material AoE2 dedicado. |
| `C:\Users\kryst\.gemini` | `GEMINI.md`, `settings.json` (`auto-gemini-3`), `mcp_config.json` (`{}`) | Nenhum acervo de campanhas nos arquivos de configuração; registro indireto em `515551_Kings of Destruction EN/info.json` (*"Translated into English using Antigravity IDE"*). | `GEMINI.md` marca `Gemini CLI` como INACTIVE e guarda memória apenas de `mathsets-kt` (KMP). Configurações sem conteúdo AoE2. |
| `C:\Users\kryst\OneDrive\Documentos` | Subdiretório `My Games\Age of Empires IV\...` | **0 arquivos de AoE2 DE.** | Contém apenas 4 arquivos de **Age of Empires IV** (`temp_campaign.rec` e `campaign*.rlt`). |
| `C:\Users\kryst\Documents` | `aoe2-skills\` (24 arquivos), `agents-quarentena-2026-12-03\`, `Claude\2026-11-24\` (5 arquivos), `Codex\2026-11-29\aqui-temos-um-char-que-eu\`, `Codex\2026-11-29\p\`, `Codex\2026-11-24\qu\...\04-historia-e-jogos.md` | **Núcleo técnico completo do projeto**: 7 skills antigas, exports históricos do `claude.ai` (75 conversas / 9 AoE2) e Gemini Takeout (764 registros), `estudo-ciro-01.md`, `Atlas` (64 pranchas) e pilotos de `O Leão de Anshan`, `Pacote_Completo_AoE2DE_Skills_Guia_Conversa.zip`, mod de casas Idade das Trevas e estudos Kushan/Maurya/Ciro/Mesoamérica. | Subpasta `Codex\2026-11-24\qu\...\04-historia-e-jogos.md` traz notas gerais de história/jogos, sem binários nem scripts de mapa. |
| `C:\Users\kryst\Downloads` | Arquivos compactados e cenários soltos | `Lote1_Mapas_01_12_480.zip`, `Lote2_Mapas_13_22_480.zip`, `Lote3_Mapas_23_36_480.zip`, `Anshan_Mapa_Base_240.zip`, `Anshan_Mapa_Base_240_v2.zip`, `Anshan_Cidades_240_v3.zip`, `Persis_Ciro_Mapa_Base_240.zip`, ZIPs da Ásia Central `480`, além dos exports originais (`takeout-20261125T013705Z-*` e export `claude.ai`) citados em `gemini-historico.md` e `claude-ai-historico.md`. | Demais arquivos de download pessoais não relacionados a AoE2 foram ignorados no inventário filtrado. |
| `C:\Users\kryst\.agents` | `INDEX.md` (73 skills, 15 agents, 20 prompts, 7 scripts), `MACHINE.md`, `BOUNDARY.md`, `scripts\llm-call.ps1` | Infraestrutura de governança e orquestração multi-CLI (`llm-call.ps1`, padrão `~/.agents/skills/<nome>/SKILL.md`) reutilizável para R5. | **0 skills de AoE2** catalogadas em `INDEX.md`. |

---

## 2. Avaliação Crítica das 7 Skills Existentes (`aoe2-skills` e Quarentena)

O pacote em `C:\Users\kryst\Documents\aoe2-skills\` é composto por **24 arquivos**, estruturado sob `.claude-plugin/plugin.json`. A auditoria de hashes SHA-256 em `local_inventory_aoe2.json` confirma que a cópia em `C:\Users\kryst\Documents\agents-quarentena-2026-12-03\skills\synced\17db9562-...` é **funcionalmente idêntica** (diferença de apenas 1 linha de frontmatter YAML, motivo pelo qual `"synced_match"` aparece como `null` no comparador estrito de SHA).

### 2.1. Diagnóstico Individual das 7 Skills

| Skill | Arquivos / Escala | Acertos Conceituais (Aproveitáveis) | Defeitos Fatuais, Sobreposições e Lacunas |
| :--- | :--- | :--- | :--- |
| `aoe2-campaign-architect` | `SKILL.md` + `battle_templates.md` | Boa estruturação de arcos narrativos multi-cenário, ritmo de objetivos primários/secundários e templates de batalha (`battle_templates.md`). | Ausência total de esquema formal (`campaign_plan.yaml` / `scenario_spec.yaml`), zero regras de paridade objetivo↔trigger e zero orçamento de objetos/dificuldade. |
| `aoe2-historical-research` | `SKILL.md` | Excelente disciplina metodológica separando **fato histórico verificável** de **licença narrativa de jogabilidade** e cronologia/facções. | Não emite artefato estruturado (`research_dossier.yaml`) com bounding box geográfico, âncoras de bioma nem checagem de civilizações válidas por DLC/patch. |
| `aoe2-map-generator` | `SKILL.md`, `api_reference.md`, `terrain_palettes.md` (`431L`), `scripts/generate_mesopotamia.py` (`377L`) | Visão correta de separação por estágios (relevo, hidrografia, bioma, objetos) e ricas paletas em `terrain_palettes.md` (aproveitável após sanitização). | **Concentra os piores erros contra a engine**: `tile.layer` errado (`0–3`), elevação máxima `0–7`, mito anti-cliff, IDs não verificados, script `generate_mesopotamia.py` quebrado e sobreposição pesada com `geo-descriptor`. |
| `aoe2-geo-descriptor` | `SKILL.md` + `region_painting_guides.md` (`292L`) | Reconhece corretamente elevação `0–16` (`SKILL.md:171-182`) e apresenta guias descritivos regionais úteis como inspiração textual. | Reproduz o mito de que falésias não são scriptáveis (`SKILL.md:167,263,306`); `region_painting_guides.md` (`292L`) sobrepõe-se diretamente a `terrain_palettes.md` (`431L`). |
| `aoe2-game-encyclopedia` | `SKILL.md` (`65L`) + `civ_architecture_mapping.md` (`203L`) | Referência básica de conjuntos arquitetônicos por civilização/cultura. | Escopo raso e desatualizado diante de DLCs recentes; **0 consulta dinâmica aos enums do `AoE2ScenarioParser`**. |
| `aoe2-trigger-system` | `SKILL.md` (`232L`) + 2 referências (`89L`, `101L`) | Cobre padrões clássicos de UX de campanha (revelar mapa, notificações, loops conceituais). | **100% prosa**: nenhum binding real para `TriggerManager`, `Condition`/`Effect` do `AoE2ScenarioParser 0.9.1`, zero regras anti-desync, anti-loop-sem-timer ou limpeza de órfãs. |
| `aoe2-ai-personality` | `SKILL.md` (`157L`) | Distingue papéis de IA (economia, raide, defesa passiva). | 100% prosa; ignora `.per` reais (`#load-if-defined DIFFICULTY-*`), armadilha da "IA fantasma" (`ai_script_goal`/texto residual em `PlayerDataTwo` com `Files=0`) e interação `Freeze`/`Immobilize` com triggers. |

### 2.2. Erros Fatuais Comprovados contra a Engine do AoE2 DE

1. **`tile.layer` (`api_reference.md:95`, `map-generator/SKILL.md:89`):** Documentam que `tile.layer` aceita valores `0–3` (interpretado como índice de camada). **Falso:** nos `.aoe2scenario` reais (`Sogdiana`, `Anshan`, oficiais), `tile.layer` armazena **`-1`** quando não há camada sobreposta ou o **`TerrainId` numérico** da textura sobreposta (`6`, `9`, `41`, `70`, `71`, `78`, `102`, etc.).
2. **Teto de elevação (`api_reference.md:94,410` vs `geo-descriptor/SKILL.md:171-182`):** `api_reference.md` limita a elevação a `0–7`, contradizendo a própria irmã `geo-descriptor`. **Verificado em binários reais:** a engine DE suporta **`0–16`** (`Bactriana_Central_Yuezhi_Relevo_Natural_480_v6` atinge `0–16`; `Sogdiana_Bactria_480_v21` atinge `0–15`; `Anshan` atinge `0–12`).
3. **Falésias não scriptáveis (`geo-descriptor/SKILL.md:167,263,306`, `map-generator/SKILL.md:245`):** Afirmam ser impossível posicionar *cliffs* via script. **Falso:** falésias são unidades Gaia (`PlayerId.GAIA` / P0) da família `OtherInfo` (`CLIFF_DEFAULT_1=264` .. `9`, `CLIFF_DESERT_4`, etc.) inseridas normalmente via `unit_manager.add_unit` com `rotation` e `initial_animation_frame` (verificado tanto em `3_Saladin_2`, com `78` peças de cliff, quanto em `Piloto 02 revisado`).
4. **IDs de *eye-candy* hardcoded sem verificação (`api_reference.md:245-252`):** Cita IDs `1376`, `863`, `1560`, `1563`, `600` sem validação contra o parser, em desacordo com os enums `OtherInfo` reais (`ROCK_2=1323`, `ROCK_LIMESTONE=2009`, `ROCK_3=2515`, `CLIFF_DEFAULT_1=264`, `TREE_OAK=349`, `TREE_OAK_GREEN=2567`).
5. **Defeitos estruturais em `scripts/generate_mesopotamia.py` (`377` linhas):**
   - `value_noise` ignora o parâmetro `scale` e chama `random.seed(...)` **por tile**, produzindo ruído de confete sem continuidade espacial;
   - Relevo usa rampa linear `if x > 160` artificial;
   - Passo 7 ignora `SHALLOWS` (vaus navegáveis/atravessáveis);
   - `scatter_objects` espalha objetos ignorando água, declives e edifícios;
   - Passo 11 pinta pontos desconexos em vez de estradas contínuas.
6. **Acoplamento e ausência de contrato de máquina:** Todas as 7 skills foram empacotadas para `.claude-plugin/plugin.json`, sem contrato `scenario_spec.yaml` / `.npz` nem estratégia de portabilidade para Codex, `agy`, Gemini Web ou ChatGPT.

---

## 3. Análise dos Trabalhos Anteriores

### 3.1. Leva Gemini + GPT (`gpt-6.2-sol Ultra + Gemini 4 Neon Hight` — 60 Binários)
Auditada em `Codex\2026-11-29\p\outputs\atlas\auditoria\cenarios-gemini.json` e `comparacao-geografica.json` (lotes em `Downloads\Lote1..Lote3` e `work\ciro\evidence\empire_persia.json`):
- **Header estático contaminado:** Os binários carregam assinatura de template antigo (`"Zona: Mesopotamia 488x488 px"` / `"Zona: Imperio Persa 488x488 px"` / `"La enciclopedia de la historia"`), demonstrando geração a partir de boilerplate não higienizado (`RANDOM-CIV`, `lock_civ: false`, `0` triggers).
- **Acoplamento `1:1` elevação↔terreno:** Em `01_Paropamiso`, `DIRT_1` coincide exatamente com elevação `3` (`15.575` tiles) e `DIRT_2` com elevação `4` (`12.207` tiles), denunciando pintura mecânica por degrau hipsométrico.
- **Artefatos de grade ortogonal:** Segmentos perfeitamente retilíneos de até `87` tiles consecutivos de água em `25_Sul_China_Norte_Vietna_480` e `97` tiles consecutivos de mesma elevação em `46_Fergana_Vale_Ili_Norte_Sogdiana_480`.
- **Baixa aderência ao relevo real:** Correlação de Spearman contra DEM real fica entre **`-0,05` e `0,25` em 16 mapas**; mesmo nos melhores exemplos registrados em `comparacao-geografica.json`, a progressão é irregular (`01`: `0,333`; `02`: `0,516`; `03`: `0,748`), com árvores e acampamentos obstruindo passos de montanha.

### 3.2. Histórico `Claude\2026-11-24` (`claude-ai-historico.md`, `gemini-historico.md`, `handoff-para-codex.md`)
- Consolidou `75` conversas exportadas do `claude.ai` (`9` dedicadas a AoE2) e `764` registros do Gemini Takeout.
- **Contribuição valiosa:** Já havia formulado a ideia de pipeline guiado por **`scenario_spec.yaml`** e levantado estudos históricos ricos (Kushan, Maurya, Ciro, Mesoamérica), além do `Pacote_Completo_AoE2DE_Skills_Guia_Conversa.zip`.
- **Limitação:** Permaneceu no plano conversacional/YAML conceitual, sem validação binária nem fechamento contra `AoE2ScenarioParser 0.9.1`.

### 3.3. Sessão Codex `aqui-temos-um-char-que-eu` (`2026-11-29`, `estudo-ciro-01.md` e `diagnostico.md`)
- Realizou o inventário macro mais rigoroso até então: **`274` cenários no perfil local** (`235` correspondências oficiais), **`42` campanhas oficiais (`235` capítulos)** + `17` `.gpv`, **`638` entradas de mods** (`6.748` `.ai`, `7.681` `.per`, `21` `.xs`), **`1.258` binários soltos** (`54` pares duplicados) no build Steam **`26272505`**.
- **Descoberta crítica — Armadilhas do `AoE2ScenarioParser 0.9.1`:**
  1. `0.9.1` **rejeita cenários `1.54 / trigger 3.9`** (como `Cyrus` C1–C6), enquanto `AoE2ScenarioParser 0.3.5` os lê normalmente (permitindo a extração em `work\ciro\evidence\`).
  2. Abrir cenários de **versões diferentes no mesmo processo Python** (`1.58` seguido de `1.59`, ou `1.53` seguido de `1.55`/`1.58`) contamina estado global do parser, corrompendo `Units` ou disparando `UnsupportedAttributeError: The property 'execute_on_load' is supported since: 1.55. Current version: 1.53.` (observado em `EE2_Jadwiga_1`, `EE2_Jadwiga_3`, `ImperioPersa`, `A1_Tariq2`, `3_Saladin_2`).
  3. **Regra arquitetural derivada:** Todo leitor/escritor da esteira deve rodar em **subprocesso isolado por arquivo/versão**, padronizando a saída em `1.59 / trigger 5.0`.

### 3.4. Sessão Codex `p` (`Atlas` + `O Leão de Anshan` Piloto 01 → Piloto 02 revisado + QA)
Consultada em `codex_session_01a22a26_digest.md` e `Leao-de-Anshan-{estudo-terreno,testes,Piloto-02-validacao}.md`:
- **Atlas de 64 pranchas** + estudo empírico de **10 cenários oficiais** provou duas leis fundamentais: `12.693 / 12.693` contatos água-terra oficiais têm **degrau `0` de elevação**, e o preenchimento natural exige `layer` rico sem acoplamento `1:1`.
- **Evolução Piloto 01 → Piloto 02 revisado:**
  - `Piloto 01` (`55.370 B`, elev `1–12`, `36,35%` layer, `3.579` P0, `1.984` `BLOCKER`s, apenas `2` espécies de árvores / `1.299` árvores) falhava com **`513 / 784` contatos água-terra com degrau de elevação**.
  - `Piloto 02` (`93.176 B`, `42,83%` layer, `6.137` P0, `2.387` árvores em `8` espécies via `GroveMixer`, `1.036` tiles de chão florestal, `0` triggers) **zerou o defeito (`0 / 784` degraus água-terra)**.
  - `Piloto 02 revisado` (`93.383 B`, `6.134` P0, `1.984` `BLOCKER`s) corrigiu orientação de falésias ocidentais e atingiu mistura orgânica de copas (`68,3%` carvalhos).
  - Produziu ainda script de validação topológica (BFS de corredores, vaus e platôs planos) e fixtures automatizadas de QA (`Anshan QA 1..4`, `P02 A/B/C`, `QA win/loss`).

---

## 4. Evolução e Diagnóstico Completo das 32 Tentativas Anteriores

Todas as **32 tentativas anteriores** listadas em `C:\Users\kryst\Games\Age of Empires 2 DE\76561198180150994\resources\_common\scenario\` (cobrindo os cinco grupos `Bactriana*`, `Sogdiana_Bactria*`, `Rascunho*`, `Anshan*` e `O Leao de Anshan*`) foram parseadas com `parser_status: "ok"` via `AoE2ScenarioParser 0.9.1` em `_survey_raw/scenarios_audit_37.json`.

### 4.1. Visão Geral por Série

| Série / Grupos de Arquivo | Qtd | Período (`mtime_iso`) | Versões DE | Dimensões | Faixa de Tamanho | Faixa de Triggers | Scripts `.xs`/`.per` |
| :--- |---:| :--- | :--- | :--- | :--- |---:|---:|
| **`Bactriana*`** | 4 | `2026-07-26` a `2026-11-23` | `1.58` (3), `1.59` (1) | `480×480` (3), `240×240` (1) | `7,3 KB – 146,7 KB` | `0` | `0` |
| **`Sogdiana_Bactria*`** | 4 | `2026-11-23` a `2026-11-24` | `1.59` (4) | `480×480` (4) | `20,1 KB – 476,1 KB` | `0 – 36` | `0` |
| **`Rascunho*`** | 1 | `2026-11-29T18:03:45Z` | `1.59` (1) | `240×240` (1) | `1,2 KB` | `0` | `0` |
| **`Anshan*` / `O Leao de Anshan*`** | 23 | `2026-11-29` a `2026-11-30` | `1.59` (23) | `240×240` (23) | `25,2 KB – 149,2 KB` | `0 – 32` | `0` |
| **Total** | **32** | `2026-07-26` a `2026-11-30` | `1.58`–`1.59` | `240×240` (25), `480×480` (7) | `1,2 KB – 476,1 KB` | `0 – 36` | `0` |

### 4.2. Tabela Mestre Cronológica das 32 Tentativas

*(Legenda: **Ativos** = jogadores ativos 1..8; **P1..P8 Obj** = total de objetos de jogadores 1..8; **Trig (Diff/Loop0/Orph)** = triggers totais, de dificuldade, looping sem timer e órfãs desativadas; **Msgs** = presença de `instructions`/`hints`/`history`.)*

| # | Arquivo | Timestamp UTC | Bytes | Ver | Mapa | Elev (min–max) | Layer % | Gaia (P0) | `BLOCKER` (1776) | Ativos | P1..P8 Obj | Trig (Diff/Loop0/Orph) | Msgs |
|---:|---|---|---:|---|---|---|---:|---:|---:|---:|---:|---|---|
| 1 | `Bactriana_Hidrografia_480` | 2026-07-26 01:39 | 7.285 | 1.58 | 480×480 | 0–0 (1) | 0,00% | 0 | 0 | 2 | 0 | 0 (0/0/0) | Não |
| 2 | `Bactriana_Mapa_Base_480` | 2026-07-26 02:31 | 20.234 | 1.58 | 480×480 | 0–5 (6) | 0,00% | 139 | 0 | 2 | 0 | 0 (0/0/0) | Não |
| 3 | `Bactriana_Central_Yuezhi_Relevo_Natural_480_v6` | 2026-07-26 18:28 | 146.674 | 1.58 | 480×480 | 0–16 (17) | 1,04% | 7.775 | 0 | 2 | 0 | 0 (0/0/0) | Não |
| 4 | `Bactriana - Balkh` | 2026-11-23 00:06 | 40.362 | 1.59 | 240×240 | 0–0 (1) | 11,48% | 2.152 | 0 | 3 | 113 | 0 (0/0/0) | Não |
| 5 | `Sogdiana_Bactria_480` | 2026-11-23 12:04 | 20.076 | 1.59 | 480×480 | 0–6 (7) | 0,00% | 0 | 0 | 2 | 0 | 0 (0/0/0) | Não |
| 6 | `Sogdiana_Bactria_480_v18_Triggers_Validadas` | 2026-11-24 15:49 | 451.827 | 1.59 | 480×480 | 0–15 (16) | 78,64% | 31.371 | s/d* | 8 | 834 | 12 (0/0/0) | Sim |
| 7 | `Sogdiana_Bactria_480_v19` | 2026-11-24 20:42 | 453.007 | 1.59 | 480×480 | 0–15 (16) | 78,59% | 33.216 | 1.779 | 8 | 847 | 36 (0/0/0) | Sim |
| 8 | `Sogdiana_Bactria_480_v21` | 2026-11-24 21:12 | 476.080 | 1.59 | 480×480 | 0–15 (16) | 79,22% | 37.370 | 5.696 | 8 | 818 | 36 (0/0/0) | Sim |
| 9 | `O Leao de Anshan - v1` | 2026-11-29 18:02 | 25.230 | 1.59 | 240×240 | 0–6 (7) | 0,00% | 1.120 | 0 | 5 | 150 | 11 (0/0/0) | Sim |
| 10 | `Anshan QA win` | 2026-11-29 18:02 | 25.508 | 1.59 | 240×240 | 0–6 (7) | 0,00% | 1.120 | 0 | 5 | 150 | 17 (0/0/0) | Sim |
| 11 | `Anshan QA loss` | 2026-11-29 18:02 | 25.278 | 1.59 | 240×240 | 0–6 (7) | 0,00% | 1.120 | 0 | 5 | 150 | 12 (0/0/0) | Sim |
| 12 | `Rascunho preservado antes de Anshan 2026-11-29` | 2026-11-29 18:03 | 1.233 | 1.59 | 240×240 | 0–0 (1) | 0,00% | 0 | 0 | 2 | 0 | 0 (0/0/0) | Não |
| 13 | `Anshan_Mapa_Base_240` | 2026-11-29 20:29 | 141.835 | 1.59 | 240×240 | 0–12 (13) | 54,32% | 7.648 | 943 | 2 | 0 | 0 (0/0/0) | Não |
| 14 | `Anshan_Mapa_Base_240_v2` | 2026-11-29 20:40 | 122.856 | 1.59 | 240×240 | 0–12 (13) | 64,93% | 7.821 | 697 | 2 | 0 | 0 (0/0/0) | Não |
| 15 | `Anshan_Cidades_240_v3` | 2026-11-29 22:12 | 143.735 | 1.59 | 240×240 | 0–12 (13) | 64,93% | 7.793 | 697 | 5 | 553 | 0 (0/0/0) | Sim |
| 16 | `O Leao de Anshan - Mapa 1 - cidades e Zagros` | 2026-11-29 22:24 | 149.157 | 1.59 | 240×240 | 0–12 (13) | 65,90% | 8.939 | 1.603 | 5 | 557 | 0 (0/0/0) | Sim |
| 17 | `Anshan QA - travessia dos Zagros` | 2026-11-29 22:27 | 146.108 | 1.59 | 240×240 | 0–12 (13) | 65,90% | 8.939 | 1.603 | 2 | 6 | 3 (0/0/0) | Sim |
| 18 | `O Leao de Anshan - Piloto 01` | 2026-11-30 11:57 | 55.370 | 1.59 | 240×240 | 1–12 (12) | 36,35% | 3.579 | 1.984 | 2 | 6 | 0 (0/0/0) | Não |
| 19 | `Anshan QA 1 - passagens e vaus` | 2026-11-30 12:13 | 57.792 | 1.59 | 240×240 | 1–12 (12) | 36,35% | 3.583 | 1.984 | 2 | 43 | 32 (0/0/0) | Não |
| 20 | `Anshan QA 2 - principal isolada` | 2026-11-30 12:14 | 55.981 | 1.59 | 240×240 | 1–12 (12) | 36,33% | 3.579 | 1.984 | 2 | 5 | 4 (0/0/0) | Não |
| 21 | `Anshan QA 3 - alternativa isolada` | 2026-11-30 12:14 | 55.993 | 1.59 | 240×240 | 1–12 (12) | 36,27% | 3.579 | 1.984 | 2 | 5 | 4 (0/0/0) | Não |
| 22 | `Anshan QA 4 - ambas fechadas` | 2026-11-30 12:14 | 56.684 | 1.59 | 240×240 | 1–12 (12) | 36,25% | 3.579 | 1.984 | 2 | 10 | 22 (0/0/0) | Não |
| 23 | `O Leao de Anshan - Piloto 02` | 2026-11-30 18:45 | 93.176 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.137 | 1.984 | 2 | 6 | 0 (0/0/0) | Não |
| 24 | `Anshan P02 QA 1 - passagens e vaus` | 2026-11-30 18:45 | 95.624 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.141 | 1.984 | 2 | 43 | 32 (0/0/0) | Não |
| 25 | `Anshan P02 QA 2 - principal isolada` | 2026-11-30 18:45 | 93.748 | 1.59 | 240×240 | 1–12 (12) | 42,81% | 6.137 | 1.984 | 2 | 5 | 4 (0/0/0) | Não |
| 26 | `Anshan P02 QA 3 - alternativa isolada` | 2026-11-30 18:45 | 93.764 | 1.59 | 240×240 | 1–12 (12) | 42,75% | 6.137 | 1.984 | 2 | 5 | 4 (0/0/0) | Não |
| 27 | `Anshan P02 QA 4 - ambas fechadas` | 2026-11-30 18:46 | 94.488 | 1.59 | 240×240 | 1–12 (12) | 42,73% | 6.137 | 1.984 | 2 | 10 | 22 (0/0/0) | Não |
| 28 | `O Leao de Anshan - Piloto 02 revisado` | 2026-11-30 19:17 | 93.383 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.134 | 1.984 | 2 | 6 | 0 (0/0/0) | Não |
| 29 | `Anshan P02 A - Kur` | 2026-11-30 19:18 | 94.114 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.134 | 1.984 | 2 | 5 | 7 (0/0/0) | Não |
| 30 | `Anshan - copia do editor antes da revisao 1617` | 2026-11-30 19:18 | 104.357 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.137 | 1.984 | 2 | 6 | 0 (0/0/0) | Não |
| 31 | `Anshan P02 B - cidades` | 2026-11-30 19:18 | 94.090 | 1.59 | 240×240 | 1–12 (12) | 42,83% | 6.134 | 1.984 | 2 | 24 | 4 (0/0/0) | Não |
| 32 | `Anshan P02 C - ambos fechados` | 2026-11-30 19:18 | 94.499 | 1.59 | 240×240 | 1–12 (12) | 42,73% | 6.134 | 1.984 | 2 | 10 | 10 (0/0/0) | Não |

*\*Nota: Em `Sogdiana_Bactria_480_v18_Triggers_Validadas`, `1776 BLOCKER` não aparece no `top15_unit_const` de P0 (o 15.º item tem contagem `570`), indicando `BLOCKER < 570` antes do salto para `1.779` em `v19` e `5.696` em `v21`.*

### 4.3. Diagnóstico Estrutural por Série e Ramos

#### 1) Série `Bactriana` (Julho/2026 → Novembro/2026)
- **Progressão incremental (`Hidrografia_480` → `Mapa_Base_480` → `Relevo_Natural_480_v6`):**
  - `Hidrografia_480`: grade `480×480` pura com apenas 2 terrenos (`DIRT_1` `215.080` e `WATER_SHALLOW` `15.320`), elevação `0`, `0` Gaia.
  - `Mapa_Base_480`: introduziu relevo suave (`0–5`) e `139` montanhas (`310, 311, 744, 745, 1041–1044`) sem vegetação nem `layer` (`0%`).
  - `Relevo_Natural_480_v6`: expandiu o relevo para **17 níveis (`0–16`)**, `14` terrenos incluindo neve (`SNOW` `201`), rios (`WATER_BROWN` `4.512`, `WATER_GREEN` `4.222`, `SHALLOWS` `70`, `WATER_2D_BRIDGE` `10`) e `7.775` objetos Gaia variados, porém com **`layer_coverage_pct = 1,04%`** (transições secas entre biomas) e custo de `480×480` (`230.400` tiles).
- **Descontinuidade em `Bactriana - Balkh` (`2026-11-23`):** Reduziu para `240×240` e versão `1.59`, mas regrediu a **elevação 100% plana (`0`: `57.600` tiles)**; empregou `PASTURE*` (`117/118/120/121`) e `WATER_YELLOW_SHALLOW` (`114`), posicionou `91` objetos de P2 (`MACEDONIANS-CIV`, incl. falangitas `2384`, arqueiros bactrianos `2324`, postos fortificados `2415` e pontes `1207–1215`) e `22` de P3 (`PURU-CIV`), deixando **P1 com `0` unidades e `0` triggers**.

#### 2) Série `Sogdiana_Bactria` (`480 → v18 → v19 → v21`)
- **O que evoluiu bem:** Saiu de canvas nu (`Sogdiana_Bactria_480`, `0%` layer, `0` Gaia, `0` unidades) para cenário narrativamente completo em `v18–v21`: `8` jogadores ativos com diplomacia explícita (clãs Yuezhi em `TATARS-CIV`, Reino Greco-Bactriano em `MACEDONIANS-CIV`, Bactrianos Locais neutros em `PURU-CIV`, Bandidos e Sakas em `CUMANS-CIV`, Maracanda em `ACHAEMENIDS-CIV`), economia nômade sem TC/Fazendas (Yurts `712–718`, Lanceiros das Estepes `1370`), caravanas comerciais e textos PT-BR completos em `instructions`/`hints`/`history`.
- **O que quebrou ou ficou artificial/incompleto:**
  - **Desync objetivo↔trigger (`v18`):** O texto pede `4` acampamentos Saka, mas o trigger exige derrota total de P6; a captura de Balkh pula `3` tratados diplomáticos.
  - **Muros na água (`v19` → `v21`):** `11` muros P5 posicionados sobre água em `v19` (`5` remanescentes em `v21`).
  - **Inflação extrema de objetos (`v21`):** **`37.370` objetos Gaia** (`38.188` totais somando `818` de jogadores, `+4.125` objetos líquidos vs. `v19`), sobre mapa `480×480` (`4×` a área de `240×240`), impondo alto custo de pathfinding e risco severo de lag/crash.
  - **Dependência massiva de `1776 BLOCKER`:** Saltou de `<570` (`v18`) para `1.779` (`v19`) e **`5.696` `BLOCKER`s invisíveis em `v21`** como contorno pós-hoc para vazamentos de relevo.
  - **Saturação de camadas (`78,64%` → `79,22%`):** Quase 4 em cada 5 tiles possuem `layer != -1`, perdendo contraste de costura orgânica.
  - **Subdimensionamento lógico, `lock_civ: false` e IA fantasma:** Apenas `36` triggers (vs. `141–307` em `Apranik` ou `170–337` em `KoD`), **`0` triggers de dificuldade**, **`lock_civ: false` em todos os 8 jogadores**, **zero scripts `.per`/`.xs`**, mistura restritiva de DLC Chronicles (`MACEDONIANS-CIV`, `PURU-CIV`, `ACHAEMENIDS-CIV`) com AoE2 base (`TATARS-CIV`/`CUMANS-CIV`) e **IA fantasma** (texto residual de IA em `PlayerDataTwo` com `Files=0`).

#### 3) `Rascunho preservado antes de Anshan 2026-11-29`
- Snapshot limpo de `1.233 B`, `240×240`, versão `1.59`, elevação plana (`0–0`), `0%` layer, terreno base `16` (grama/padrão), `0` objetos e `0` triggers.

#### 4) Série `Anshan` / `O Leão de Anshan` (23 arquivos) — A Bifurcação em 3 Ramos Não-Convergentes
1. **Ramo A — Protótipo Jogável Inicial (`O Leao de Anshan - v1`, `Anshan QA win`, `Anshan QA loss`, `2026-11-29 18:02`):**
   - Já possuía `5` jogadores `ACHAEMENIDS-CIV` ativos (`pop 90`, `lock_civ: true`), **`150` objetos de jogadores**, textos em PT-BR e **`11–17` triggers** (`11` em `v1`, `17` em `QA win`, `12` em `QA loss`, cobrindo QA explícito de vitória e derrota). Porém o mapa base tinha `25,2–25,5 KB`, **`0%` de layering**, apenas `8` terrenos, elevação `0–6` e `1.120` Gaia.
2. **Ramo B — Pipeline Automatizado Geográfico (`Anshan_Mapa_Base_240` → `v2` → `Anshan_Cidades_240_v3` → `O Leao de Anshan - Mapa 1 - cidades e Zagros` → `Anshan QA - travessia dos Zagros`, `20:29–22:27`):**
   - Suavizou planícies (`v2` dobrou tiles em cota `0–1` de `17.428` para `35.641`), inseriu cidades e acampamentos (**`553` objetos de jogadores** em `Cidades_v3` e **`557` objetos** em `Mapa 1`, incl. herói `2308 ARTAPHERNES` como Hárpago, pontes `1309–1314`, yurts e muralhas) e trouxe textos PT-BR.
   - **Defeitos críticos:** (a) **`0` triggers** em `Cidades_v3` e `Mapa 1` (apenas `3` triggers em `QA - travessia`); (b) **bug crítico `starting_age: 196608` (`3 << 16`) no Jogador 1** em `Cidades_v3`, `Mapa 1` e `QA - travessia` (enquanto `P2` tem `0` e `P3–P5` têm `3`), corrompendo a era inicial por bitmask/enum inválido; (c) `layer` saturado (`64,93%–65,90%`); (d) dependência crescente de `1776 BLOCKER` (`697 → 1.603`); (e) relevo de margem não nivelado.
3. **Ramo C — Reconstrução Orientada a QA de Terreno (`Piloto 01 → QA 1–4 → Piloto 02 → P02 QA 1–4 → Piloto 02 revisado → P02 A/B/C` + `Anshan - copia do editor antes da revisao 1617`, `2026-11-30`):**
   - **Avanços exemplares:**
     - `Piloto 01` validou geometricamente e in-game (via `QA 1–4` com batedor e aríete) **passagem principal (`11` tiles livres)**, **passagem oriental (`7` tiles)**, vaus do Kur e Polvar, bloqueio total dos Zagros com ambas fechadas, e **reservas planas de cidade (`396–432` tiles livres por reserva)**.
     - `Piloto 02` zerou degraus água–terra de **`513/784` para `0/784`**, criou faixa plana de margem (`1.760` tiles), elevou espécies arbóreas/margem de `2` para `8` e Gaia de `3.579` para `6.137` (sub-bosque `1353`, capim `1033/1359/301`, flores `336/337/1366`, ruínas, recursos, fauna, `8` montanhas e `3` cadeias de falésias), ajustando `layer` para **`42,83%`**.
     - `Piloto 02 revisado` (`93.383 B`, `6.134` P0) corrigiu falésias invertidas (peças baixas de crista → face para descida) e diversificou copas via `GroveMixer` (`TREE_CYPRESS` `163→385`, `TREE_OLIVE` `0→263`, `TREE_OAK_AUTUMN` `0→137`, `TREE_OAK` `1.181→935`, `TREE_OAK_GREEN` `918→553`).
   - **Dívidas técnicas do Ramo C:**
     - **Desacoplamento total do gameplay:** `Piloto 02 revisado` possui **`0` triggers**, **`2` jogadores genéricos `RANDOM-CIV`**, **`6` unidades placeholder** e **mensagens vazias** (as cidades do Ramo B e os triggers do Ramo A nunca convergiram sobre ele).
     - **Persistência de `1.984` `1776 BLOCKER`s** e **cota mínima `1` (`0` tiles na cota `0`)**, inclusive na água (`WATER_GREEN`/`SHALLOWS` na cota `1` em vez de `0`).
     - **Crash do jogo durante o teste de `Piloto 02`**, deixando `P02 A/B/C` (`Kur`, `cidades`, `ambos fechados`) com apenas `4–10` triggers de QA e `Anshan - copia do editor antes da revisao 1617` (`104.357 B`) como snapshot de segurança.

**Lição transversal das 32 tentativas:** Mapas `480×480` tendem a induzir explosão de objetos Gaia (`31k–38k`), sobrecarga de pathfinding e erros silenciosos (muros na água, `BLOCKER` spam, IA fantasma), enquanto `144×144` a `240×240` permitem controle fino com `4k–10k` objetos totais — além da necessidade absoluta de convergir terreno, cidades e triggers sobre um único fluxo contratado.

---

## 5. Baselines Oficiais, `mods\subscribed` e Referências Externas

### 5.1. Métricas Comparativas — Cenários Oficiais, Steam `_common/` e Evidências

O acervo oficial Steam analisado (`42` `.aoe2campaign` somando `235` capítulos, `17` `.aoe2campaign.gpv`, scripts `.per`/`.ai` oficiais como `AoF scenario difficulty.per`, `AoF scenario upgrades.per`, `Promisory`, `Static.per`, biblioteca XS `Constants.xs`, `Effects.xs`, `x256tech.xs` e gerador `image-to-rms-standalone.rms`) estabelece os parâmetros reais de qualidade em contraste direto com os mods de campanha e as tentativas locais:

| Cenário / Fonte | Ver | Mapa (Tiles) | Elev (min–max) | Layer % | Gaia P0 (Gaia/Tile) | `BLOCKER` (1776) | Ativos | Obj. Jogadores | Triggers (Diff / Loop0 / Orph) | XS / Vars | Destaques de Engenharia |
| :--- |---:| :--- | :--- |---:|---:|---:|---:|---:| :--- | :--- | :--- |
| **`A1_Tariq1` (Oficial)** | `1.54` | `144×144` (`20.736`) | `0–3` (`94,1%` em `0`) | `9,82%` | `2.250` (`0,109/tile`) | `0` | `6` | `733` | `41` (`2` / `0` / `1`) | `0` XS | Limpo: zero loops sem timer, usa triggers de dificuldade (`pop 120` / Castle Age cap). |
| **`3_Saladin_1` (Oficial)** | `1.36` | `144×144` (`20.736`) | `0–6` (`92%` em `1–2`) | `55,34%` | `2.096` (`0,101/tile`) | `0` | `4` | `823` | `28` (`0` / `1` / `0`) | `0` XS | Alta riqueza de `layer` clássico mesmo em formato compacto. |
| **`K3_Kotyan_1` (Oficial)** | `1.54` | `220×220` (`48.400`) | `0–5` (`85,6%` em `0`) | `24,70%` | `11.389` (`0,235/tile`) | `0` | `6` | `852` | `99` (`3` / `2` / `1`) | `0` XS | Escala intermediária (`220×220`), balanço explícito por dificuldade. |
| **`EE2_Jadwiga_1` (`evidence/jadwiga_1.json`)** | `1.58 / 4.9` | `144×144` (`20.736`) | `0–6` (`73,1%` em `0`) | — | `4.709` (`0,227/tile`) | `0` | `7` | `735` (`5.444` total) | `113` | `0` XS / `2` vars | Alta densidade narrativa/lógica (`113` triggers, `DukesDefeated`/`CastlesDestroyed`) em `144×144`. |
| **`EE2_Jadwiga_3` (`evidence/jadwiga_3.json`)** | `1.55 / 4.5` | `200×200` (`40.000`) | `0–6` (`66,1%` em `1`) | — | `8.475` (`0,212/tile`) | `0` | `6` | `1.201` (`9.676` total) | `190` | `0` XS / `21` vars | Pico de lógica estruturada (`190` triggers, `21` variáveis de estado de cidades/heróis). |
| **`F7_1_Bukhara` *(estudo 10 oficiais)*** | Oficial | — | — | `28,16%` | `6.012 / 6.259` árvores em floresta | `0` | — | — | — | — | `177` pares distintos base+layer; `96%` das árvores ancoradas em terreno florestal. |
| **`3_Saladin_2` *(estudo 10 oficiais)*** | Oficial | — | — | — | `4.109` Gaia (`78` cliffs) | `0` | — | — | — | — | Demonstra uso extensivo de `CLIFF_*` scriptados/posicionados como Gaia. |
| **`Apranik_1` (Mod Ouro)** | `1.51` | `168×168` (`28.224`) | `0–4` (`83,3%` em `0`) | `34,42%` | `5.052` (`0,179/tile`) | `0` | `6` | `842` | `141` (`10` / `4` / `0`) | `0` XS | Referência comunitária de dificuldade (`10` triggers) + `layer` equilibrado. |
| **`Apranik_2` (Mod Ouro)** | `1.51` | `240×240` (`57.600`) | `0–6` | `50,71%` | `10.049` (`0,174/tile`) | `0` | `8` | `1.587` | `307` (`5` / `2` / `0`) | `0` XS | `210` clipes de voz e mecânica de 3 espadas em `240×240`. |
| **`Anshan Piloto 02 rev.` (Ramo C)** | `1.59` | `240×240` (`57.600`) | `1–12` | `42,83%` | `6.134` (`0,106/tile`) | **`1.984`** | `2` | `6` | `0` (`0` / `0` / `0`) | `0` XS | `0/784` degraus água–terra e `8` espécies (`GroveMixer`), porém sem gameplay. |
| **`Sogdiana_Bactria_v21` (Tentativa)** | `1.59` | `480×480` (`230.400`) | `0–15` | **`79,22%`** | **`37.370`** (`0,162/tile`) | **`5.696`** | `8` | `818` | `36` (`0` / `0` / `0`) | `0` XS | Saturação de `layer` e Gaia + `5.696` `BLOCKER`s + `lock_civ: false` + `5` muros na água. |
| **`ImperioPersa` (`evidence/empire_persia.json`)** | `1.55 / 4.5` | `480×480` (`230.400`) | `0–6` (`87,6%` em `0`) | — | `21.487` (`0,093/tile`) | — | `8` | `40` (`21.527` total) | `0` | `0` XS | **Não é oficial:** mapa Gemini/GPT (`"Zona: Imperio Persa 488x488 px"`, `RANDOM-CIV`). |

**Padrões estruturais verificados nos oficiais (`_common/` e `mods_and_official_audit.json`):**
1. **Dimensões e relevo contidos:** Os oficiais operam em **`144×144` a `220×220`** (jamais `480×480`); elevação concentrada entre **`0–6`** (`85,6%–94,1%` na cota `0` em `K3_Kotyan_1` e `A1_Tariq1`), e **`12.693 / 12.693` contatos ortogonais água–terra (100%) na mesma cota** nos 10 cenários oficiais medidos (`Bukhara`, `Tamerlão 2`, `Babur 1/2/4`, `El Cid 2`, `Jadwiga 2`, `Joana d'Arc 2`, `Lago Poyang`, `Devapala 3`).
2. **Densidade Gaia e `BLOCKER`s:** `0,101` a `0,235` Gaia/tile e **zero `1776 BLOCKER`**.
3. **Empacotamento oficial (`_common/campaign/`):** `42` `.aoe2campaign` (`235` capítulos) + `17` `.aoe2campaign.gpv` (`3kcam1..3`, `ccam1`, `nocam1..3`, `pacam1`, `prcam1`, `sacam1..3`), combinando `<nome>.json` (sequências de `SlideShow` com `Duration`, `TextFadeDuration`, `ImageRect`, `TextRect`, `Sound`) e `<nome>_layout.json` (botões, materiais e `NextIndicator*`).

*Arquivos de `work\ciro\evidence\` diretamente verificados nesta consolidação:* `jadwiga_1.json`, `jadwiga_3.json`, `kotyan_1.json` e `empire_persia.json` (além dos dados consolidados de `cyrus_329984_01..06.json` e `cyrus_550650_01..06.json` via digest primário).

### 5.2. Padrões Minerados em `mods\subscribed` (`639` mods, `12` habilitados — 13 Mods Auditados)

Os **13 mods selecionados** em `C:\Users\kryst\Games\Age of Empires 2 DE\76561198180150994\mods\subscribed` formam um catálogo completo de soluções práticas para **empacotamento, IA `.per`, dificuldade, narração/UI e geração procedural**:

- **`21919_Apranik - Last Warrior of the Ancient World` (`342` arquivos — padrão-ouro comunitário):** `Apranik_1` (`168×168`, `34,42%` layer, `5.052` Gaia, `141` triggers, **`10` triggers de dificuldade**) e `Apranik_2` (`240×240`, `50,71%` layer, `10.049` Gaia, `307` triggers, `5` triggers de dificuldade, `210` clipes de voz e mecânica de 3 espadas). Inclui **`19` arquivos `.per`** especializados por missão/jogador (`apranik_1..5_pX.per`), **`no_move.per`** (gerado com `AIBuilder` para guarnições estáticas reativas apenas dentro de `sn-defense-distance 20`) e `Immobile Raiders Kiteless.per`.
- **`46472_Legend Of Tomyris` (`60` arquivos — padrão-ouro de IA `.per` de campanha):** Contém `5` IAs `.per`, `18` faixas musicais e dublagem `.wem`. **`Persians P4.per` (`510` linhas)** importa `scenario market`, `scenario upgrades DE`, `scenario difficulty DE`, `scenario resign FE`; usa **`(event-detected trigger X)`** para disparar economia/ataques sincronizados com triggers, **`(set-stance 1 enemy)`** retardado até evento, **`(difficulty == hard)`** para escalar cap de unidades/trebuchets e "cheat" econômico controlado por timer (`cc-add-resource` abaixo de teto).
- **`237129_Conquest of Transoxania English Version` (`34` arquivos — ponte IA↔Triggers):** **`Freeze.per` (`54` linhas)** zera coleta/exploração para tropas de cena e implementa **detecção de tributo** (`(players-tribute-memory 1 gold greater-or-equal 1000)` + `(event-detected trigger 5)` → **`(set-signal 5)`**), resolvendo diretamente o padrão quebrado em `Sogdiana_Bactria`. Inclui ainda `Immobile Units.per` e `ai Sogdian/tokharoi/Turgesh.per`.
- **`168980_[Co-op] PACK Official AOE2 Campaigns` (`100` arquivos — biblioteca modular DE):** Fornece **`scenario difficulty DE.per2`** (ajusta **`sn-consecutive-idle-unit-limit`** `60→1` e **`ability-to-dodge-missiles`** `100→1` conforme dificuldade), além de `scenario market.per2`, `scenario upgrades DE.per2`, `scenario resign FE.per2`, `Fe Immobile AI.per2` e `NoneAi.per` (`54 B`).
- **`329984_Cyrus the Great` & `550650_Cyrus the GreatEN` (`114 / 115` arquivos):** Versão `1.54 / trigger 3.9` (ilegível em `0.9.1` direto, recuperado via `0.3.5` em `work\ciro\evidence\`): `C1` (`220×220`, `15.702` objetos, `518` triggers), `C2` (`220×220`, `10.281` objetos, `354` triggers), `C4` (`480×480`, `36.097` objetos, `204` triggers). Empacotamento completo com `Cyrus.aoe2campaign` (`2,37–2,56 MB`), `Cyrus.json` (slides com áudio `CYRUS1B..6D.wem`), `Cyrus_layout.json`, sprites `.smx` customizados (`algirdas`, `sunda`) e strings `en`/`zh`.
- **`515551_Kings of Destruction EN` & `20530_Kings of DestructionCN` (`151 / 151` arquivos):** `22` `.per` por facção (`~hulagu_*`, `~jamukha_*`, `~khabul_*`, `~tamerlane_*`, `~tokhtamysh_*`) + `Immobile Units AI GOLDkod.per` (`195` linhas, usando `#load-if-defined ARCHIPELAGO-MAP` etc. como flags de micro-comportamento, mas sem blocos `DIFFICULTY-*`). Caso de alerta detalhado na Seção 6.
- **`820_AI - No Unit Movement` (`6` arquivos):** `No unit movement.per` (`1.395 B`) e `No unit movement - no resource gathering.per` (`1.330 B`) — referência mínima para travar aldeões/exércitos contra o "cérebro" da IA padrão sobrescrever triggers.
- **`1912_AI Pack` (`301` arquivos) & `4015_Barbarian 2.18` (`104` arquivos):** IAs competitivas modulares (`Strategies/`, `Micro.per`, `SLING.per`, `HardestCheats.per`); `1912_AI Pack` serve como referência de DUC/economia aberta (pesada para campanhas sem poda — `1,94 MB` só em `Barbarian.per`), enquanto `4015_Barbarian 2.18` é caso negativo de compatibilidade por IDs/civs pós-DE.
- **`206556_The Cartographers Maps` (`44` arquivos, `TWest`) & `829_Zetnus HyperRandom` (`36` arquivos):** Scripts `.rms` procedurais (`Four Seasons`, `HyperRandomScoutList.txt`) como inspiração algorítmica de mascaramento de terreno e distribuição orgânica de recursos para a Etapa 3.

### 5.3. Referências Externas Oficiais e da Comunidade Verificadas

Todas as referências abaixo constam com URLs verificadas em `official_community_refs.md` e `estudo-ciro-01.md`:
- **Especificação binária `.aoe2scenario` e `rge_campaign`:** `https://github.com/withmorten/rge_campaign/blob/master/main.c` e documentação estrutural em `https://ksneijders.github.io/AoE2ScenarioParser/`.
- **`AoE2ScenarioParser` (repositório e docs):** `https://github.com/KSneijders/AoE2ScenarioParser` e `https://ksneijders.github.io/AoE2ScenarioParser/`.
- **Portal UGC oficial/comunitário (XS, Triggers, AI, Mapas):** `https://ugc.aoe2.rocks/`.
- **Referência de `.per` / AI scripting:** `https://airef.github.io/` e `https://www.forgottenempires.net/`.
- **Guias de design de campanha (Filthydelphia, Ornlu, comunidade oficial):** `https://forums.ageofempires.com/` e `https://ageofempires.fandom.com/`.
- **Scripts de geração procedural (TWest):** `https://github.com/twestura/The-Cartographers-Maps`.

---

## 6. Diagnóstico Cirúrgico de `Kings of Destruction 1–5`

A auditoria combinada dos arquivos `515551_Kings of Destruction EN` / `20530_Kings of DestructionCN` (`mods_and_official_audit.json`, `kod_deep_diagnosis.md`, `kings_of_destruction_deep.json` e `scenarios_audit_37.json`) expõe um caso didático de campanha ambiciosa (`1.299` triggers totais em `5` cenários `200×200`, `40.000` tiles, `8` jogadores ativos) comprometida por **7 famílias de defeitos bloqueantes**, que embasam os gates `L4/G5` e o fluxo de **reparo/rebalanceamento** da esteira:

| Missão | Ver | Elev (`% em 0`) | Layer % | Gaia P0 (`Gaia/Tile`) | Obj. Jogadores | Triggers | Diff Trig | Loop0 | Orph | XS |
| :--- |---:| :--- |---:|---:|---:|---:|---:|---:|---:|---:|
| `KoD 1` | `1.53` | `0–6` (`82,0%`) | `0,97%` | `5.995` (`0,150`) | `1.444` | `170` | `0` | `13` | `1` | `0` |
| `KoD 2` | `1.53` | `0–6` (`75,0%`) | `1,93%` | `7.893` (`0,197`) | `1.916` | `337` | `0` | `26` | `5` | `0` |
| `KoD 3` | `1.53` | `0–5` (`63,0%`) | `2,04%` | `6.531` (`0,163`) | `1.916` | `246` | `0` | `20` | `3` | `0` |
| `KoD 4` | `1.53` | `0–6` (`67,0%`) | `2,97%` | `8.951` (`0,224`) | `1.591` | `287` | `0` | `23` | `2` | `0` |
| `KoD 5` | `1.53` | `0–6` (`78,5%`) | `1,36%` | `8.512` (`0,213`) | `1.534` | `259` | `0` | `9` | `4` | `0` |

1. **Parâmetros globais estáticos e terreno plano pobre:** Todos os 5 cenários usam `version 1.53`, `200×200`, `xs_script_len: 0` (XS somente inline em triggers), recursos iniciais `res: [0, 0, 0, 0]`, `AI pop = 200` fixo, `elev_0` dominante (**`63,0%–82,0%`** do mapa plano) e cobertura de `tile.layer` minúscula (**`0,97%–2,97%`**), muito abaixo dos `15%–50%` dos baselines oficiais (`Apranik 34,4%–50,7%`, `F7_1_Bukhara 28,2%`, `K3_Kotyan_1 24,7%`).
2. **Escalonamento de dificuldade completamente ausente (`difficulty_triggers_count == 0`):** Nenhum dos 5 cenários altera comportamento, orçamento ou temporização via `DIFFICULTY_LEVEL`. O script `Immobile Units AI GOLDkod.per` (`195` linhas) possui **zero blocos `#load-if-defined DIFFICULTY-*`**; além disso, os demais `~*.per` legados não são UTF-8 válido.
3. **Vitória invertida (defeito bloqueante crítico):**
   - `KoD 2` (`idx 109 "DEFEAT 1"` e `idx 110 "DEFEAT 2"`) e `KoD 3` (`idx 71 "DEFEAT"`): executam **`DECLARE_VICTORY` sobre `source_player: 1`** em condições que deveriam declarar derrota do jogador.
4. **Corrupção de variável e softlock de progressão:**
   - `KoD 5 idx 168 "T/2"`: escreve na variável **`"fa"`** (colidindo com o contador de Warehouse `<fa>/8`) enquanto deixa órfão o contador de Hindu Temple `<temple>/5` (passo 2), bloqueando o progresso esperado.
   - `KoD 3 idx 153 "Architect 1"`: condição `AND` rígida gerando softlock de construção; `KoD 3 idx 150` aplica `CHANGE_OBJECT_SPEED` com valor negativo **`-3`**.
5. **Higiene de triggers colapsada (`91` loops sem `TIMER` e `15` órfãs de debug):**
   - `91` triggers (`13 + 26 + 20 + 23 + 9`) com `looping = 1` não possuem condição `TIMER`, disparando por frame/tick sem cadência (`L4-01`);
   - `15` triggers (`1 + 5 + 3 + 2 + 4`) com `enabled = 0` jamais ativadas (`L4-04`), incluindo restos explícitos de teste como `KoD 2 idx 256 "Kill Kushluk (TESTING REASONS)"` e `KoD 5 idx 0 "Trigger 0"`;
   - Spawners infinitos de minas Gaia (`KoD 1 idx 151–153`, `KoD 2 idx 247–248`) que desbalanceiam economia de longo prazo.
6. **Armadilha XS inline `cheattodie()`:** Presente em `KoD 1 idx 154`, `KoD 3 idx 227`, `KoD 4 idx 233` e `KoD 5 idx 255`, punindo o jogador caso qualquer recurso exceda `100.000` (comida/madeira/ouro), sem aviso claro e suscetível a falsos positivos em partidas longas com spawners infinitos.
7. **Divergência de pacote EN/CN e lint de texto (`G5`):** O arquivo `515551\info.json` (versão EN traduzida via Antigravity IDE) **inverte a ordem dos cenários 2 e 5** em comparação ao `Kings of Destruction.json` e à ordem original em chinês; há também tags `<COLOR>` desbalanceadas/malformadas e artefatos de tradução literal (*"Although... But..."*, *"Türkiye"* em contexto medieval).

---

## 7. Síntese dos Requisitos Derivados e Benchmarks Alvo para a Proposta v0.1

Da evidência consolidada emergem 6 imperativos arquiteturais diretos e seus parâmetros quantitativos alvo para os debates de R2 e especificação em R3–R5:

1. **Isolamento estrito de parser por processo e versão:** Ler `1.53/1.54/1.55/1.58/1.59` em subprocessos separados; padronizar escrita em `1.59 / trigger 5.0`, sem corrupção de `starting_age` (impedir regressões como `196608`), com `lock_civ: true` em cenários históricos e preenchimento sistemático de `instructions`/`hints`/`history` + pacote `.aoe2campaign` (`.json` + `_layout.json`).
2. **Contratos explícitos em YAML + `.npz`:** Separar Semântica (`research_dossier.yaml`, `campaign_plan.yaml`, `scenario_spec.yaml`) de Geometria Matricial (`.npz` com `elevation 0–16`, `terrain_id`, `layer=TerrainId`, máscaras de água/vaus/platôs) e Lógica Tipada.
3. **Modo Dual (Greenfield + Reparo/Rebalanceamento):** Capacidade de ingerir cenários existentes (`KoD 1–5`, `Sogdiana_Bactria_480`) preservando `unit_id`/terreno válido ou aplicando máscara cirúrgica de polimento sem destruir trabalho manual prévio.
4. **Gates Automatizados Não-Negociáveis (`L3`, `L4-01..L4-10`, `G5-01..G5-05`):**
   - **Margens e relevo:** **`0/N` contatos água–terra com desnível** (margem e água na mesma cota, subindo ≥`2–3` tiles terra adentro), reservas planas explícitas (≥`20×18` tiles por cidade principal) e largura validada de passagens (≥`7–11` tiles conforme função tática).
   - **Layering e objetos:** `layer_coverage_pct` entre **`15% e 50%`** (evitando tanto `<3%` de `KoD`/`Anshan v1` quanto `>65%–79%` de `Anshan Ramo B`/`Sogdiana_Bactria_v21`); densidade Gaia entre **`0,10 e 0,24` objetos/tile**; proibição de muro na água e eliminação de spam de `1776 BLOCKER` (`1.984–5.696` substituídos por relevo/floresta/falésias).
   - **Lógica e IA:** Zero `looping_without_timer_count > 0`, obrigatoriedade de `difficulty_triggers_count > 0` (ou `scenario difficulty DE.per2`), zero vitória invertida, zero IA fantasma, zero divergência objetivo↔trigger, separação entre IA passiva (`no_move.per`/`Freeze.per`/`NoneAi.per`) e ativa (`(event-detected trigger X)` / `(players-tribute-memory ...)` → `(set-signal X)`), e checagem de `<COLOR>`/ordem de campanha.
5. **Regras de Escala e Caos Controlado (R4):** Sweet spot **`144×144` a `240×240`** (`480×480` apenas sob justificativa geográfica extrema e orçamento `<= 15k–20k` objetos), elevação útil em `0–6` (até `10–12` em maciços periféricos), jitter sub-tile sem grade ortogonal, `GroveMixer` (`5–8+` espécies sobre terreno florestal) e `CLIFF_DEFAULT_*` coerentes com o gradiente do DEM.
6. **Skills Portáteis (R5):** Fonte única canônica em `~/.agents/skills/` alimentada por enums reais do `AoE2ScenarioParser`, com exportadores/adaptadores leves para Codex, Claude Code, `agy` e apps web (ChatGPT/Claude.ai/Gemini).
