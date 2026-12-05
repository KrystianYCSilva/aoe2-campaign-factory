# Plano Mestre de Evolução v0.3 — `aoe2-campaign-factory`

> **Versão Convergida Pós-Rodada 1 do Squad** (`r1-codex-tl.md` + `r1-claude-adversario.md` em `.squad-reviews/2026-12-04-125404-v03-migration-plan-r1/r1-resumo.md`).
> Síntese dialética entre `docs/08_guia_mestre_referencia_v2.md`, playtest real de `ciro_01_anshan`, medições empíricas em `AoE2ScenarioParser==0.9.1` e os princípios das **Quatro Escalas de Composição**. No fluxo de entrega canônico (Spec Kit), este plano alimenta `/speckit.specify`, de onde derivam `spec`, `plan` e `tasks`.

---

## 0. Princípios Fundantes & Fatos Verificados da v0.3

### 0.1 As Quatro Escalas de Composição Simultâneas
1. **Escala 1 — Geografia Regional (`map_spec.yaml` + `terrain/skeleton.py`):** cordilheiras, rios, vaus, posição relativa das cidades, corredores navegáveis, eixos de estrada e barreiras permanentes.
2. **Escala 2 — Organização Territorial (`terrain/biome.py`):** terraços e platôs naturais, passagens, florestas com função ambiental/econômica, depósitos de recursos orientados à exploração (`starter` vs. `exploration`) e regiões edificáveis.
3. **Escala 3 — Composição Local (`settlement/` — *Settlement Planner*):** tecido urbano contínuo com muralhas externas e internas (`fortified: true` delimitando acrópoles, cidadelas, palácios, templos e bairros), portões orientados às rotas (`GATE_*` / `CITY_GATE_*`), pátios, quarteirões alinhados (padrão Joana d'Arc M5), acampamentos táticos (padrão Kotyan M3) e folga de circulação urbana (`>= 2` tiles).
4. **Escala 4 — Microdecoração Intencional (`settlement/` + `terrain/biome.py` pós-assentamento):** barris, cargas, bandeiras, entulho, arbustos e flores (`non_colliding`) associados às atividades locais, preservando **espaços vazios intencionais** para manobra de exércitos. Quantidade de objetos não é qualidade.

### 0.2 Regularidade Humana vs. Irregularidade Natural & 7 Etapas Iterativas
- **Regularidade humana:** aceita onde há planejamento (ruas, muralhas, plantações, quarteirões).
- **Irregularidade natural:** obrigatória onde predominam processos naturais (margens, encostas, matas, formações rochosas, contornos de pads via fBm e distância euclidiana).
- **7 Etapas Iterativas (`docs/08` §1):** `Pesquisa histórica -> Design da missão -> Planta geográfica e funcional -> Protótipo -> Mecânicas -> Composição final -> QA e publicação`, preservando originais e intervenções manuais (`ADR-11`).

### 0.3 Invariantes HARD vs. Telemetria Diagnóstica SOFT vs. Aceite em Playtest
É proibido aprovar pela média: qualquer falha `HARD` ou ausência de cobertura obrigatória (`COBERTURA INDISPONÍVEL`) bloqueia `release_eligible`, e qualquer falha `HARD` no `playtest_report.yaml` impede o aceite humano mesmo com escores estéticos altos.

- **Elegibilidade Estática (`HARD`, verificada exclusivamente sobre o binário `.aoe2scenario` reaberto + sidecar `.npz` em subprocesso isolado, modo `audit_scope="greenfield_strict"`):**
  - `L3-H1`: `0 <= elevation <= 16`.
  - `L3-H2`: `0` degrau de elevação em contatos água/raso–terra usando `WATER_TERRAIN_IDS` do `enum_snapshot_0.9.1.json`.
  - `L3-H_LAYER`: `layer == -1` ou `layer in VALID_TERRAIN_IDS` (`0` e `3` são IDs válidos de terreno).
  - `L3-H_OVERLAP`: zero interseção `colliding_static × colliding_static`, zero `chainable × colliding_static` e zero unidade móvel inicial sobre `colliding_static`/água/muralha. `non_colliding` pode coexistir sem bloqueio; `chainable` (`CLIFF_*`, muralhas) segue regra própria de encadeamento/junção.
  - `L3-H3`: **BFS 8-conexo com regra de canto** (passo diagonal `(x+dx, y+dy)` permitido apenas se `(x+dx, y)` e `(x, y+dy)` estiverem livres) com footprints reais:
    - Conectividade das rotas declaradas no `map_spec.yaml` por classe de dono/aliado nos portões e reavaliada por beat quando houver mudança diplomática;
    - Selamento de `barriers` declaradas (incluindo teste de remoção de floresta fina `< 3` tiles);
    - Quando `fortified: true`: anel murado 8-fechado (bloqueia inimigos com portões fechados; libera acesso corredor → objetivo com portões transitáveis para dono/aliado).
  - `L3-H_BLOCKER`: `blocker_policy: visual_barrier_only` — todo objeto `BLOCKER` (`1776`, `2423`, `2424`) contado no binário real deve estar a `<= 1` tile de `CLIFF_*`/rocha ou de zona `barriers` declarada (nunca parede invisível ou árvore isolada em rota permanente).
  - `L3-H_RUINS`: todas as ruínas Gaia pertencem à `ruins_whitelist` declarada no `map_spec.yaml` (**HARD sem waiver**, em conformidade estrita com o `ADR-02` que restringe waivers a métricas SOFT).
  - `L4-01..L4-12`, `G5-01..G5-05` e `RT-01`:
    - `L4-04`: exceção de `XS SCRIPT` restrita à assinatura exata medida (`name == "XS SCRIPT"`, `enabled == False`, `looping == 0`, `0` conditions, `1` effect `SCRIPT_CALL(55)`) e máximo de 1 trigger XS.
    - `L4-09`: `VALID_STARTING_AGES` derivado do snapshot (`{2, 3, 4, 5, 6}`, mais `-1` apenas se explicitamente permitido); nunca `0`, `1` ou `196608`.
    - `L4-10`: `total_units <= max_objects` + associação `.per` por slot ativo via `PlayerDataTwo.ai_names[slot-1]` e `PlayerDataTwo.ai_files[slot-1].ai_per_file_text` (aceitando `immobile_tribe.per` embutido).
    - `L4-11`: toda entidade em `protected_tags` tem trigger de guarda alcançável com condição de perda e efeito terminal não vazio.
    - `L4-SIGNAL`: `(defconst NAME ID)` + `(event-detected trigger X)` no `.per` embutido pareado ao `AI_SCRIPT_GOAL(ai_script_goal=ID)` alcançável.
    - `L4-DIPLOMACY`: conformidade com a matriz diplomática declarada por beat no manifesto (simetria bidirecional como padrão, salvo `asymmetric: true`).
    - `L4-MANIFEST_PARITY`: nomes de jogadores, `ai_pop_cap` e matriz de dificuldade no IR e no `.per` alinhados ao `campaign_manifest.yaml`.
    - `RT-01`: obrigatório em `release`; se pulado (`run_rt01=False`), retorna `rt01_pass=None` (`COBERTURA INDISPONÍVEL`) e **impede** promoção para `release`.
- **Telemetria Diagnóstica (`SOFT`, `diagnostic_ranges` em `profiles/*.yaml`):** `elev_0_pct`, `layer_coverage_pct`, `gaia_density_per_tile`, percentual de recursos de exploração fora dos pads, continuidade visual de falésias e jitter urbano. Registrada sem reprovar build quando em conformidade estrutural.
- **Aceite em Playtest (`playtest_report.yaml`, pós-distribuição do candidato):** `build_hash` (`artifact_hash`), `input_hash`, `seed_bundle`, `scores` e `functional_checks` estruturados (`check_id`, `status: PASS|FAIL|NOT_APPLICABLE`, `severity: HARD|SOFT`, `evidence`) cobrindo classes de unidades (aríete, elefante), corte de árvore, ordem alternativa, múltiplos slides, IA em jogo (`Immobile AI` e ondas) e `save/load`. Falha `HARD` impede o aceite humano da missão.

### 0.4 Fatos Verificados no `.venv` (`AoE2ScenarioParser==0.9.1`) e Referências
- `StartingAge`: `{'DARK_AGE': 2, 'FEUDAL_AGE': 3, 'CASTLE_AGE': 4, 'IMPERIAL_AGE': 5, 'POST_IMPERIAL_AGE': 6}`. `default.aoe2scenario` inicia com `2`; `p.starting_age = -1` é aceito pelo setter como não atribuído.
- `BuildingInfo`: não expõe `.tile_size` / `.size`; o *Settlement Planner* usa `FOOTPRINT_TABLE` versionada junto ao `schemas/enum_snapshot_0.9.1.json`.
- `xs_manager.add_script(...)`: cria 1 trigger `name="XS SCRIPT"`, `enabled=False`, `looping=0`, `0` conditions, `1` effect `SCRIPT_CALL(55)`.
- `new_effect.ai_script_goal`: assinatura `(ai_script_goal: int | None = None) -> Effect` (`effect_type=10`); o sinal é enviado via broadcast para scripts `.per` ouvindo `(event-detected trigger <id>)`.
- `.per` embutido em `DE 1.59`: `PlayerDataTwo.ai_names[slot - 1]` + `PlayerDataTwo.ai_files[slot - 1].ai_per_file_text` sobrevivem ao round-trip `write_to_file` -> `from_file`. Nunca setar `Files.ai_files_present = 1` sem `AI2Struct` válidos.
- Símbolos `#load-if-defined` de dificuldade em `.per`: `DIFFICULTY-EASIEST` (`4`), `DIFFICULTY-EASY` (`3` / `"Standard"` na UI, confirmado por `cDifficultyEasy = 3` em `ugc.aoe2.rocks`), `DIFFICULTY-MODERATE` (`2`), `DIFFICULTY-HARD` (`1`), `DIFFICULTY-HARDEST` (`0`), `DIFFICULTY-EXTREME` (`-1`).
- Portões e muralhas verificados (`BuildingInfo`):
  - `GATE_*`: `64` (`SW_NE`), `88` (`NW_SE`), `659` (`W_E`), `667` (`N_S`).
  - `CITY_GATE_*`: `1579` (`SW_NE`), `1583` (`NW_SE`), `1587` (`W_E`), `1591` (`N_S`).
  - Muralhas: `STONE_WALL=117`, `FORTIFIED_WALL=155`, `CITY_WALL=370`, `PALISADE_WALL=72`, `FORTIFIED_PALISADE_WALL=119`.
- Terrenos e Gaia verificados (`TerrainId`, `OtherInfo`): `GRASS_1=0`, `WATER_SHALLOW=1`, `BEACH=2`, `DIRT_3=3`, `SHALLOWS=4`, `WATER_MEDIUM=23`, `WATER_DEEP=22`, `WATER_AZURE=58`; `BLOCKER=1776`, `BLOCKER_1X3=2423`, `BLOCKER_3X1=2424`, `CLIFF_DEFAULT_1..9=264..272`, `MESOPOTAMIAN_RUINS=2350`, `TEMPLE_RUIN=1566`, `ROMAN_RUINS=856`, `INDIAN_RUINS=1784`, `MEDITERRANEAN_RUINS=2234`.
- `AoE2DEScenario.map_manager.map_size = 480` é aceito nativamente pelo parser.

---

## 1. Os 5 Pilares de Execução da Migração v0.3

### Pilar 1 — Governança, Contexto & Biblioteca de Referências
- **Alvos:** `.specify/memory/constitution.md`, `AGENTS.md`, `MEMORY.md`, `.context/**`.
- **Atualizações obrigatórias:**
  - Adotar as **7 etapas iterativas**, as **4 Escalas de Composição** e a distinção formal entre **elegibilidade estática** e **aceite em playtest**.
  - Emendar o `§4` da `constitution.md`: `1776 BLOCKER` spam = `BLOCKER` colocado fora de barreira visual declarada (`CLIFF_*`/rocha/barreira).
  - Atualizar `ADR-02` (waivers apenas em telemetria SOFT; `ruins_whitelist` é HARD sem waiver; `COBERTURA INDISPONÍVEL` bloqueia release), `ADR-10` (destino portátil único `exports/web/claude_ai/` e 8 skills canônicas) e `StartingAge` (`2..6` + `-1`).
  - Adicionar **`ADR-11` (Preservação de Edições, Staging e Promoção Atômica):** fluxo `Original -> Trabalho -> Candidato`; emissão em arquivo candidato de staging; auditoria isolada com `greenfield_strict` + `RT-01` obrigatório; promoção atômica (`os.replace`) preservando o release anterior em caso de falha; rastreabilidade por `input_hash`, `artifact_hash` e `seed_bundle`.
  - Corrigir `MEMORY.md` para refletir honestamente os defeitos abertos do piloto v0.1 e a migração para v0.3 antes de abrir a Fase 4.
- **Biblioteca de Referências (alinhada estritamente a `docs/08_guia_mestre_referencia_v2.md` §5):**
  > Referências são pontos de partida conceituais, nunca quotas de terreno ou objetos.

  | Referência | Aprendizado | Limite da evidência |
  |---|---|---|
  | Saladino 3, 4 e 6 (`MapasOficiais.zip`) | Mapas secos mantêm vegetação e recursos legíveis (`10,62%`, `7,65%`, `6,31%` de terreno-base classificado como floresta). | Não equivale a cobertura real de copas, contagem de árvores ou madeira coletável. Não copiar percentuais. |
  | Tamar / *The Mountain Royals* | Estudar vales, superfícies abertas, fortalezas e montanhas que enquadram o espaço jogável. | Arquivos de Tamar não localizados no ZIP; imagens promocionais da DLC são referência visual, não prova de missão. |
  | *Chronicles: Alexander the Great* | Encostas/rochas concentradas e espaços abertos adjacentes; *The City at the End of the World* combina fundação e distritos. | Screenshots e descrições de vídeos/guias, não inspeção dos arquivos ou playtest integral. |
  | `ciro_01_anshan_release` (`Mapas2.zip`) | Contraexemplo: `0` saltos de cota `>1`, mas `9,84%` de estrada no terreno-base e corredores artificiais que apagam o relevo. | Regularidade técnica não prova fidelidade. A porcentagem é diagnóstica. |
  | Anshan Piloto 02 e cópia do editor | Saltos de cota e bordas retangulares em regiões niveladas são alerta para o gerador. | Leitura estática anterior não substitui inspeção no editor. |
  | Báctria v19/v21 | Obstáculos novos alteram navegação sem alterar triggers; avaliar combinação de barreiras, não contagem de blockers. | A v21 possui `5.696` blockers; quantidade isolada não comprova defeito nem selamento efetivo. |
  | Joana 5, Termez, Kotyan 3, Ai-Khanoum | Quarteirões urbanos, margens naturais, acampamentos agrupados e vestígios coerentes. | Contagens e posições estáticas não garantem colisão nem sprites legíveis em jogo. |
  | Referências secundárias sem inspeção direta (Ismail, Babur, Tamerlão, Gêngis Khan, Bucara, `KoD`) | Inspiração temática apenas para campanhas da estepe/Irã/Ásia Central. | **Sem evidência inspecionada nesta revisão**; proibido citar números ou regras mecânicas dessas missões sem auditoria em arquivo. |

### Pilar 2 — As 8 Skills Canônicas, Pacote Web Único & Proposta Global
- **Skills do repositório (`.agents/skills/aoe2-*/SKILL.md` — todas as 8):**
  1. `aoe2-historical-dossier` (`level: 1`)
  2. `aoe2-campaign-mission-design` (`level: 1`)
  3. `aoe2-map-biome-art` (`level: 1`)
  4. `aoe2-logic-ai-design` (`level: 1`) — corrigir `Claude-ai` -> `claude-ai`, documentar `DIFFICULTY-EASY` e `immobile_tribe.per`.
  5. `aoe2-scenario-audit-triage` (`level: 1`)
  6. `aoe2-scenario-compiler` (`level: 2`) — corrigir `StartingAge` (`0..4` -> `2..6` / `-1`), documentar `scale_policy`, `SettlementPlanner`, staging/`ADR-11`.
  7. `aoe2-scenario-repair-patcher` (`level: 2`) — alinhar política qualitativa de `BLOCKER`, `StartingAge` `2..6`/`-1`, `layer` válido e preservação de identidade (`ADR-05`, `ADR-06`, `ADR-11`).
  8. `aoe2-qa-gatekeeper` (`level: 2`) — alinhar HARD vs SOFT/Diagnóstico vs Playtest, `greenfield_strict`, BFS 8-conexo com regra de canto e `RT-01` honesto.
  - Todas as 8 skills mantêm `<300` linhas, `portable_targets` dentro de enum validado em teste e zero contradições (`StartingAge 0/1`, `layer 0..3`, proibição cega de `BLOCKER`).
- **Pacote Portátil Web (`exports/web/claude_ai/` — destino único, revogando `dist/claude_ai_skills/`):**
  - Gerado deterministicamente por `src/aoe2_factory/exports.py` (usando apenas stdlib + `PyYAML` + `json`).
  - Contém `README_CLAUDE_AI.md` / `SYSTEM_PROMPT.md`, as **5 skills `level: 1`** limpas (sem CLI), `docs/08_guia_mestre_referencia_v2.md`, resumo de enums de `schemas/enum_snapshot_0.9.1.json` e `manifest.json` com hashes de origem verificados em teste.
- **Proposta Controlada para `~/.agents/skills/`:**
  - Documentada em `docs/09_proposta_promocao_skills_global.md` conforme `skill-library-maintenance` (frontmatter enxuto `name`+`description`, `origin_repo`/`origin_commit`, verificação de colisão e orçamento no `~/.agents/INDEX.md`, plano em branch versionada e aprovação explícita do usuário). Proibida qualquer edição direta em `~/.agents`.

### Pilar 3 — Schemas, Profiles & Contratos Multi-Tamanho
- **Domínio Único de Tamanhos Quadrados:** `[120, 144, 168, 200, 220, 240, 480]` compartilhado entre `campaign_manifest.schema.json` (com regra `if map_size == 480 then required scale_480_justification` de `minLength: 10`), `map_manifest.schema.json` (`width == height`), `map_spec.schema.json`, `.npz`, IR e binário reaberto.
- **`schemas/map_spec.schema.json` (`"0.3"`):** fonte de verdade espacial por cenário (`scenario_id: ^[a-z0-9_]+$`, `reference_size`, `scale_policy`, `pads` normalizados `0..1` com `fortified`, `corridors`, `roads`, `rivers`, `fords`, `barriers`, `settlements`, `resource_zones` [`starter` e `exploration`], `ruins_whitelist`).
- **`schemas/campaign_manifest.schema.json`:** `schema_version` aceita `["0.2", "0.3"]`, `ai_file` restrito a nome simples (sem path traversal), `fortified`, `object_budget.max_total_objects <= 20000`, matriz diplomática por beat (`asymmetric` opcional).
- **`schemas/playtest_report.schema.json`:** `schema_version` aceita `["0.2", "0.3"]`, `build_hash` (`artifact_hash`), `input_hash`, `seed_bundle` e `functional_checks` (`check_id`, `status: PASS|FAIL|NOT_APPLICABLE`, `severity: HARD|SOFT`, `evidence`).
- **`schemas/enum_snapshot_0.9.1.json` + `op_canary`:** versiona `StartingAge`, `TerrainId` completo, `WATER_TERRAIN_IDS`, `WallIds`, `GateIds`, `RuinIds` e `FOOTPRINT_TABLE`.
- **`profiles/*.yaml`:** substituem `elev_0_pct_soft`/`coverage_pct_soft`/`density_per_tile_soft` por bloco `diagnostic_ranges` e `max_blocker_count_hard: 0` por `blocker_policy: visual_barrier_only`.

### Pilar 4 — Arquitetura de Código (`terrain/`, `settlement/`, `compiler/`, `parser_isolation/`, `verifier/`)
1. **Política de Escala (`scale_policy`) e Orçamento de Objetos:**
   - **`relative` (`0.0..1.0`):** centros de pads, waypoints de rios/corredores/estradas/barreiras, zonas de exploração, comprimentos de onda fBm (`base_scale * (map_size / 240.0)`, piso `>= 6.0`).
   - **`absolute` (tiles fixos):** footprints de edifícios (`4×4`, `3×3`, `2×2`, `1×1`), largura da estrada imperial (`1–2` tiles), portão (`4` tiles), *shore lock* (`2–3` tiles sem degrau água–terra), buffer árvore–água (`2.75..4.25`), folga urbana mínima (`>= 2` tiles).
   - **`clamped(min, max)`:** largura do corredor (`clamp(round(base * map_size / 240.0), min_w, max_w)` dentro do perfil `[7, 11]`, impedindo corredor de ~18 tiles em `480`), dimensões dos pads e faixa plana do vale (`clamp(round(4 * map_size / 240.0), 3, 8)`).
   - **Orçamento Escalável:** antes de colocar árvores/decoração opcionais, reservar `reserved = ir_units_est + required_cliffs_and_resources + safety_margin` e limitar `gaia_optional_budget = max(0, min(max_total_objects - reserved, int(round(target_density * free_tiles))))`. Elimina estouro de `28.800` objetos em `480×480`.
2. **Ordem Canônica do Pipeline (`terrain/` + `settlement/`):**
   1. `build_skeleton_from_spec(map_spec, width, height, profile, seed_hydro)` — distância **chamfer 3-4 / EDT euclidiano em NumPy puro** (sem Manhattan), perturbação de pads via fBm, `corridor_mask` separado de `road_center_mask` (`1–2` tiles no eixo central). **Proibido fallback silencioso para `build_anshan_skeleton`.**
   2. `_build_elevation` & `_paint_terrain_and_layer` — faixa plana escalada + fBm, estrada fina (`1–2` tiles) no eixo + trilhas em `layer`, `shore_lock` zero-step água–terra.
   3. `SettlementPlanner.plan(...)` — cria `OccupancyGrid` compartilhada (`colliding_static`, `chainable`, `non_colliding`), coloca edifícios, muralhas (`fortified: true`) e portões alinhados às entradas dos corredores, seguido por guarnições/aldeões com jitter determinístico. Usa `FOOTPRINT_TABLE` com âncora por paridade de eixo (`size_e % 2 == 0 -> round(c)`, `size_e % 2 == 1 -> floor(c) + 0.5`).
   4. `_place_gaia_ecology(...)` — respeita `OccupancyGrid`: `CLIFF_*` em polilinhas contínuas ao longo do declive / `barriers` (sem exclusão 3×3), recursos `starter` (fora de footprints) e `exploration` (vales/passos), ruínas apenas de `ruins_whitelist`, e árvores/microdecoração dentro de `gaia_optional_budget`.
   5. Persiste no `.npz` (`allow_pickle=False`): `terrain_id`, `elevation`, `layer`, `gaia_*`, `occupancy_kind`, `footprint_owner` e metadados necessários.
3. **`compiler/` (`ir.py`, `ai_per.py`, `worker.py`, `emitter.py`):**
   - `ir.py`: `ConditionSpec` / `EffectSpec` com whitelist fechado de `kind`, `signals: {name: id}`, unicidade de tags/triggers e validação de referências antes do subprocesso e na entrada do `worker.py`.
   - `ai_per.py`: corrige `DIFFICULTY-STANDARD` -> `DIFFICULTY-EASY`, gera todos os 6 níveis (`EASIEST..EXTREME`) a partir da `difficulty_matrix` com herança declarada, gera `immobile_tribe.per` embutido e injeta via `PlayerDataTwo.ai_names`/`ai_files`.
   - `emitter.py` (`ADR-11`): grava em staging, reabre via `parser_isolation` (com sidecar `.npz` compacto para suportar `480×480` sem duplicar 230.400 tiles no stdout e timeout `>= 240s`), valida `greenfield_strict` + `RT-01`, promove atomicamente (`os.replace`) preservando o release anterior em falhas e emite `build_manifest.json` (`input_hash`, `artifact_hash`, `seed_bundle`, `release_eligible`, `rt01_pass`, `l3_metrics`).
4. **`verifier/` (`models.py`, `static_gates.py`):**
   - Suporta `audit_scope="legacy_static"` (compatível com Track B / `repair/patcher.py`) e `audit_scope="greenfield_strict"` (obrigatório em `compile_scenario` e promoção release, exigindo sidecar `.npz` + `map_spec` + `campaign_manifest`, com ausência = `COBERTURA_INDISPONIVEL`).

### Pilar 5 — Refactor `ciro_01_anshan` v0.2, Testes Multi-Tamanho & Rodada 2 do Squad
- **Elenco canônico de `ciro_01_anshan` (alinhado a `campaigns/ciro_ii/campaign_manifest.yaml`):**
  - Slot 1: `Ciro II (Pérsis)` (`ACHAEMENIDS-CIV`, `human`, `ally` P1)
  - Slot 2: `Astíages (Média)` (`PERSIANS-CIV`, `primary_enemy`, `enemy` P1, `.per` próprio com sinais e 6 dificuldades)
  - Slot 3: `Hárpago (Nobreza Meda)` (`ACHAEMENIDS-CIV`, `ally`, inicia `neutral` com P1, deserta via beat `b01_harpago_defection` com `runtime: trigger` + sinal para P2 e diplomacia simétrica)
  - Slot 4: `Tribos Elamitas de Susiana` (`SARACENS-CIV`, `architecture_set: ACHAEMENIDS`, `local_town`, `immobile_tribe.per` embutido)
  - Slot 5: `Clãs dos Montes Zagros` (`PERSIANS-CIV`, `neutral_tribe`, `immobile_tribe.per` embutido)
  - Slot 6: `Mercadores de Pasárgada` (`ACHAEMENIDS-CIV`, `local_town`, `immobile_tribe.per` embutido)
- **Correções em `campaigns/ciro_ii/scenarios/ciro_01_anshan/map_spec.yaml`:**
  - Cadeia dos Zagros NW–SE, rio Kur/Polvar contínuo com vaus declarados, Ecbatana com muralha externa + cidadela interna + bairros + portões alinhados, Anshan fortificada, estradas `1–2` tiles + trilhas em `layer`, `ruins_whitelist: [2350]` (zero ruínas gregas `1566`), recursos `starter` e `exploration`.
- **Validação & Escala:**
  - Testes leves parametrizados nos **7 tamanhos** `[120, 144, 168, 200, 220, 240, 480]` e compilação + reabertura + gates E2E em **`144×144`**, **`240×240`** e **`480×480`**.
  - Geração de `ciro_01_anshan` v0.2 (`240×240`) em `staging/ciro_01_anshan/`, `pytest -v` 100% verde e **Rodada 2 do Squad** (`codex` + `claude` via `squad-review.ps1`) antes de liberar o novo binário para playtest humano no AoE2 DE e antes de iniciar a Fase 4 (`ciro_02..ciro_05`).
