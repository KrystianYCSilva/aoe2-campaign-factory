# Revisão adversária: Plano Mestre v0.3 (`docs/07_guia_mestre_v03_migration_plan.md`)

**Escopo:** analisei só o conteúdo colado no prompt. Não rodei comandos nem li o disco.

**Não pude verificar:**
- `parser_isolation.py` e o formato do payload de auditoria (quais chaves e encodings ele expõe).
- Os `SKILL.md`, embora citados como anexos da r1.
- `.gitignore`.
- A existência real de `dist/` e `exports/`.
- As assinaturas do ASP 0.9.1 além dos três fatos medidos que você listou.
- Os símbolos `DIFFICULTY-*` do motor e os valores reais de footprint.

Onde dou linha com `~`, a contagem foi feita sobre o texto colado. Onde cito só a função, não confirmei a linha.

## A. Classificação HARD vs SOFT e coerência com a constitution e os testes

**A1. Alta: a política de BLOCKER fica morta ou quebra o teste**
- **Onde:** plano §1 Pilar 1 (política qualitativa) e Pilar 3 (`require_visual_barrier_for_blockers`), contra `profiles/montanha_passo.yaml:12`, `tests/test_scaffold_integrity.py:91`, `tests/test_phase3_track_a.py:26` e `biome.py` (`"blocker_count": 0` fixo em `generate_base_map`).
- **Problema:**
  - O plano libera BLOCKER sob condição, mas não remove `max_blocker_count_hard: 0`.
  - Se mantiver o limite, a nova política nunca se aplica. Se remover, o teste de scaffold quebra.
  - O valor `blocker_count` continua hardcoded, então nunca é medido.
  - O §4 da constitution ("Never use 1776 BLOCKER spam") não é emendado.
- **Sugestão:**
  - Substituir `max_blocker_count_hard` por `blocker_policy: visual_barrier_only`.
  - Atualizar `test_scaffold_integrity.py:91`.
  - Definir uma verificação HARD estrutural: todo BLOCKER deve estar a ≤1 tile de um footprint de cliff/rock ou de terreno rochoso declarado.
  - Emendar o §4 explicitamente, por exemplo: "spam = BLOCKER fora de barreira visual".

**A2. Alta: `VALID_STARTING_AGES` quebra a fixture "limpa"**
- **Onde:** plano §1 Pilar 1 (`{-1,2,3,4,5,6}`), contra `tests/test_phase1_foundation.py:21-22` (`starting_age` 0 e 1) e `static_gates.py:14`.
- **Problema:**
  - Com o novo conjunto, `test_static_gates_clean_payload_passes` passa a falhar no L4-09. O plano não lista a atualização da fixture.
  - O "-1 quando não atribuído" não consta dos fatos medidos: o enum medido tem só 5 membros.
  - Não está provado que o payload de auditoria traz o valor do enum ASP, e não o inteiro cru do binário. Não verificável aqui.
- **Sugestão:**
  - Derivar `VALID_STARTING_AGES` do `enum_snapshot_0.9.1.json` (ADR-08), sem literal no código.
  - Medir e registrar se -1 é de fato aceito.
  - Corrigir a fixture para `2`/`3`.
  - Adicionar um caso negativo com `0`.

**A3. Alta: os testes tratam faixas SOFT como asserção dura**
- **Onde:** plano §0.3 e Pilar 3 (`diagnostic_ranges`), contra `tests/test_phase3_track_a.py:27-28` e `montanha_passo.yaml:7,9`.
- **Problema:** o plano rebaixa as faixas para telemetria, mas o teste continua reprovando a build se `layer%` ou `elev_0%` saírem da faixa. Na prática o SOFT continua HARD.
- **Sugestão:** o teste deve só registrar ou emitir warning para `diagnostic_ranges`. As asserções duras ficam restritas às invariantes do §0.3.

**A4. Média: o teste da heurística `layer` 0..3 continua ativo**
- **Onde:** `tests/test_phase3_track_a.py:34-36`.
- **Problema:** o plano manda remover a heurística, mas não cita este teste. Ele contradiz a Engine Truth #1 da constitution e o próprio plano.
- **Sugestão:** trocar por uma checagem "`layer == -1` ou `layer ∈ TerrainId` do snapshot".

**A5. Alta: waiver em invariante HARD contradiz o ADR-02**
- **Onde:** plano §0.3 ("whitelist cultural de ruínas com waiver") contra a constitution §3 ADR-02.
- **Problema:** o ADR-02 restringe waivers a métricas SOFT. Um HARD com waiver deixa de ser HARD.
- **Sugestão:** escolher uma das saídas:
  - (a) a whitelist é HARD e a exceção entra na própria whitelist versionada no `map_spec`, ou
  - (b) a regra é SOFT com waiver.

  Registrar a decisão em ADR.

**A6. Média: "simetria diplomática pós-beat" como HARD universal gera falso positivo**
- **Onde:** plano §0.3.
- **Problema:** a assimetria pode ser intencional, por exemplo uma tribo que tolera unilateralmente. Hoje o próprio `ciro_01_anshan.py` tem só o defeito pontual do trigger 03 (r1, achado #5).
- **Sugestão:** tornar HARD a conformidade com a matriz diplomática declarada por beat no manifest. A simetria vira default declarável, não axioma.

**A7. Alta: semântica topológica da BFS está ambígua (8-conexo vs anel 8-fechado)**
- **Onde:** plano §0.3, Pilar 4.2 ("anel 8-fechado") e Pilar 4.4 ("BFS 8-conexo").
- **Problema:**
  - Um andador 8-conexo atravessa qualquer anel que seja apenas 8-fechado, pela diagonal.
  - O verificador vai reportar vazamento em muralhas diagonais legítimas ou, se "consertado" ad hoc, deixar passar vazamentos reais entre árvores ou cliffs.
  - A navegabilidade também ignora classe e tamanho de unidade, que o guia v2 §4 exige testar.
- **Sugestão:**
  - Especificar a regra de canto: o passo diagonal só é permitido se os dois vizinhos ortogonais estiverem livres.
  - Declarar que o resultado tile-level é HARD só para selamento e conectividade básica.
  - Classe e tamanho de unidade (aríete, elefante) ficam como Playtest.
  - Incluir fixtures sintéticas: anel diagonal de muralha deve selar; diagonal de duas árvores, definir o resultado esperado.

**A8. Alta: "zero sobreposição Gaia+IR" é incompatível com a Escala 4 e com cliffs contínuos**
- **Onde:** plano §0.3, Pilar 4.1 (polilinhas `CLIFF_*`) e Pilar 4.2.
- **Problema:**
  - A microdecoração (flores, bandeiras) é não colidível e pode legitimamente sobrepor.
  - Segmentos de falésia encadeados se tocam ou se sobrepõem por construção.
  - Unidades móveis não têm footprint de edifício.
  - Uma regra literal impede justamente o que o plano pede.
- **Sugestão:**
  - Classificar os objetos em `colliding_static`, `chainable` (cliffs, muralhas) e `non_colliding`.
  - A invariante HARD vale só para `colliding_static × colliding_static`.
  - `chainable` usa regras próprias de adjacência.

**A9. Média: governança e Spec Kit**
- **Onde:** constitution §3 ("ADRs 01–10"), seção *Five T0 Directives* do AGENTS.md (diretiva 3) e *Key Directories* (docs `01..06`, "architecture v0.2"), CLAUDE.md global ("Spec Kit é o fluxo canônico").
- **Problema:**
  - O plano cria o ADR-11, mas não lista a atualização do AGENTS.md (contagem de ADRs, docs 07/08, v0.3).
  - Não diz se o plano entra via `/speckit.specify`. Como está, o doc 07 é um plano paralelo ao Spec Kit.
- **Sugestão:** acrescentar ao Pilar 1:
  - Atualizar AGENTS.md e `REQUIRED_DOCS`.
  - Fazer este documento alimentar `/speckit.specify`, de onde saem spec, plan e tasks.

**A10. Média: a "Biblioteca de 12 Referências" não bate com o guia v2**
- **Onde:** plano §1 Pilar 1, contra `docs/08` §5.
- **Problema:**
  - Ismail, Babur, Tamerlão, Gêngis Khan, Bucara, Mapas1 e KoD/The Siege não têm linha nem "Limite da evidência" no guia v2.
  - Báctria, Termez e Ai-Khanoum estão no guia e somem da lista.
  - O guia já diz que Tamar "não localizado no ZIP".
- **Sugestão:** a lista canônica é a tabela do guia. Cada referência nova entra com evidência e limite, ou fica marcada "sem evidência inspecionada".

## B. Escalabilidade (144, 240, 480)

**B1. Alta: o orçamento de objetos não escala e quebra o L4-10 em 480**
- **Onde:** `biome.py` (`_place_gaia_ecology`: `target_total = int(round(0.125 * h * w))`), `campaign_manifest.schema.json:~90` (`maximum: 20000`), `campaign_manifest.yaml` (`max_total_objects: 11000`).
- **Problema:**
  - Em 480×480 a meta de Gaia é 28.800, acima do máximo do schema e de qualquer orçamento permitido. O L4-10 falha com certeza.
  - A densidade é fixa no código e o profile `density_per_tile_soft` é ignorado.
- **Sugestão:**
  - O orçamento passa a ser derivado: `min(max_total_objects - ir_units - reserva, densidade_profile × área_não_reservada)`.
  - O schema permite orçamento proporcional à área, ou exige `scale_480_justification` com teto próprio.

**B2. Alta: falta separar o que é absoluto do que é proporcional**
- **Onde:** `skeleton.py` (`c_half = max(3.5, 4.5*min(sx,sy))`, mínimos de `pw`/`ph`), `biome.py` (`mountain_factor … /26.0`, `dist_valley <= 4`, `base_scale=46/34/16/24`, `shore_lock dist_river <= 3`), `montanha_passo.yaml:15` (`corridor_width_tiles: [7, 11]`).
- **Problema:**
  - Em 480 o `c_half` dá cerca de 18 tiles de corredor, violando o 7–11 que o próprio plano fixa (Pilar 4.1).
  - Ao mesmo tempo, o ruído e a faixa de montanha em tiles absolutos mudam a fisionomia do mapa e o `elev_0%`.
  - O plano diz só "escalar faixa plana proporcionalmente". Isso não basta e pode estar errado: largura de corredor, footprints, portões, *shore lock* e feather são escala de unidade (absolutos). Posições, comprimentos de onda das macroformas e distâncias entre marcos são escala de mapa (proporcionais).
- **Sugestão:**
  - Criar a tabela `scale_policy` em `map_spec.schema.json`, com cada parâmetro marcado `absolute | relative | clamped(min, max)`.
  - Proibir literais de tile no código.

**B3. Alta: testes só em 144 e o plano só pede 240**
- **Onde:** `tests/test_phase3_track_a.py:17,~46` (só 144) e plano §1 Pilar 5.
- **Problema:** o requisito é qualquer tamanho válido. Nada testa 480, nem desempenho e timeout (`emitter.compile_scenario timeout_sec=180`), nem o L4-10 em 480.
- **Sugestão:**
  - Parametrizar `@pytest.mark.parametrize("size", [144, 240, 480])` para as invariantes HARD.
  - Marcar 480 como `slow`, mas obrigatório antes do release.

**B4. Média: o que é "tamanho válido" diverge entre os schemas**
- **Onde:** `campaign_manifest.schema.json:29-33` (enum fechado; `scale_480_justification` opcional e sem `if/then`) e `map_manifest.schema.json` (`width` inteiro livre 120–480).
- **Problema:** os dois contratos discordam, e a justificativa para 480 nunca é exigida.
- **Sugestão:**
  - Um enum único compartilhado via `$ref`.
  - Adicionar `if map_size==480 then required scale_480_justification`.
  - Confirmar se o editor DE aceita tamanhos fora do enum antes de fechar a decisão.

**B5. Média: o skeleton continua específico de cenário**
- **Onde:** `skeleton.py` (`build_anshan_skeleton`, coordenadas `_pt(...)` sobre base 240) e `biome.py` (`generate_base_map` usa `build_anshan_skeleton` como default).
- **Problema:** o plano cria o `map_spec`, mas não declara a remoção desse default nem que as coordenadas do `map_spec` devem ser normalizadas (0..1) ou relativas a uma `reference_size`.
- **Sugestão:**
  - Coordenadas normalizadas no `map_spec`.
  - O builder genérico falha se não houver `map_spec` (sem fallback silencioso para Anshan).

## C. Contratos técnicos

**C1. Alta: a `FOOTPRINT_TABLE` não tem fonte nem regra de alinhamento**
- **Onde:** plano §0.4 e Pilar 4.2, contra `ciro_01_anshan.py` (todos os edifícios em `cx + 0.5`).
- **Problema:**
  - "Explícita e verificada" não diz verificada contra quê.
  - Não há regra par/ímpar: um footprint par (TC 4×4, casa 2×2) centra em inteiro; um ímpar (quartel 3×3) centra em `.5`. Hoje o TC 4×4 está em `.5`.
  - O cliff ocupa mais de 1 tile, mas `biome.py` marca só 1 em `occupied`.
- **Sugestão:**
  - Tabela versionada junto do `enum_snapshot`, com origem documentada e coberta pelo Patch Canary (ADR-08).
  - Regra `center = origin + size/2`.
  - Teste de propriedade: todo edifício, após o arredondamento do motor no binário reaberto, deve ter footprint idêntico ao planejado.

**C2. Alta: a ordem do pipeline da grade única não está definida**
- **Onde:** `biome.py` (`generate_base_map`: Gaia é gravada no `.npz` antes do IR) e `ciro_01_anshan.py` (`build_ciro_01_ir` não recebe `occupied`).
- **Problema:** hoje a Gaia é posicionada sem conhecer o IR. Foi isso que causou o achado #3 da r1. O plano não diz quem roda primeiro nem como a grade atravessa o limite do processo.
- **Sugestão:**
  - Definir a ordem `Skeleton → SettlementPlanner → Gaia ecology`.
  - Persistir `occupancy` e `footprint_owner` no `.npz`.
  - O verifier re-deriva a grade a partir do binário.

**C3. Alta: portões e muralhas ignoram a semântica de dono**
- **Onde:** plano §0.3 ("anel murado + portão") e Pilar 4.2.
- **Problema:** um portão é passável para o dono e os aliados. O selamento depende do jogador, e a diplomacia muda por beat (deserção de Hárpago). Os IDs `GATE_*` e `CITY_GATE_*` dependem de orientação, e o plano não define como escolher a orientação pelo vetor do corredor.
- **Sugestão:**
  - BFS por classe de jogador: dono e aliado passam no portão, inimigo não.
  - Reavaliar após cada beat que muda a diplomacia.
  - Mapear `orientação → unit_const` na tabela.

**C4. Alta: símbolos de dificuldade do `.per` provavelmente errados**
- **Onde:** `ai_per.py:~33` (`#load-if-defined DIFFICULTY-STANDARD`) e plano Pilar 4.3 ("`DIFFICULTY-EASY` validado").
- **Problema:**
  - Até onde sei, o motor define `DIFFICULTY-EASY` para o nível exibido como "Standard". Neste ambiente não pude confirmar; precisa ser medido.
  - Se for isso, o bloco STANDARD nunca carrega. O plano sugere saber disso, mas não lista a correção do gerador.
  - O teste (`test_phase3_track_a.py`, final) só procura `DIFFICULTY-HARD`.
  - A `difficulty_matrix` exige só 3 níveis (`schema:~72`), enquanto o `.per` cobre 6. O que acontece em EASIEST, HARDEST e EXTREME nos triggers fica indefinido.
- **Sugestão:**
  - Tabela `DifficultyLevel → símbolo .per` medida e versionada.
  - Teste que gera o `.per` e confere cada símbolo contra a tabela.
  - Política explícita de cobertura dos 6 níveis, ou herança declarada.

**C5. Alta: "Immobile AI" e o L4-10 ghost AI vão colidir**
- **Onde:** plano Pilar 4.3 e Pilar 5, contra `static_gates.py` (L4-10: whitelist `{"promi","none","random","standard"}` e `embedded_ai_count == 0`).
- **Problema:** se "Immobile AI" for nome de script não embutido, o L4-10 reprova a build. A existência de uma "Immobile AI" nativa não está provada no contexto.
- **Sugestão:** gerar e embutir um `.per` imóvel próprio via `Files.ai_files`, ou provar e adicionar o nome à whitelist com evidência.

**C6. Média: o pareamento `AI_SCRIPT_GOAL ↔ event-detected` não define a fonte do número**
- **Onde:** `ai_per.py:~12` (`defconst SIGNAL-ZAGROS-BREACHED 1`) e plano §0.3.
- **Problema:** o número do sinal vive como literal no `.per` e vai viver como literal no trigger. O pareamento estático precisa extrair os dois lados do binário reaberto, incluindo o texto do `.per` embutido.
- **Sugestão:** o sinal é declarado uma única vez no IR (`signals: {name: id}`) e as duas emissões derivam dele. O verificador faz parse do `.per` embutido.

**C7. Média: o Typed IR estrito ainda permite despacho arbitrário**
- **Onde:** `ir.py` (`conditions` e `effects` como `list[dict[str, Any]]`) e `worker.py` (`_emit_triggers`: `getattr(trig.new_condition, kind)(**params)`).
- **Problemas e sugestões:**

  | Problema | Sugestão |
  |---|---|
  | `kind` e `params` vindos de YAML (`map_spec`) viram chamada dinâmica sem whitelist. | Enum fechado de `kind`, com schema de params por `kind`. |
  | `tagged_ids` sobrescreve tags duplicadas em silêncio. | Validar unicidade de tags. |
  | `"attribute"` é remapeado para `tribute_list` em qualquer efeito. | Validar referência a `activate_trigger_name` existente. |
  | — | Validar o IR com jsonschema antes do subprocesso. |

**C8. Média: injeção por `scenario_id` e caminhos**
- **Onde:** `ai_per.py:~8` (f-string interpola `scenario_id` no `.per`) e plano Pilar 3 (`ai_file` no manifest).
- **Problema:**
  - Uma quebra de linha no ID injeta regras no `.per`.
  - `ai_file` sem restrição permite path traversal na hora de embutir.
- **Sugestão:**
  - `scenario_id` com `pattern ^[a-z0-9_]+$` no schema.
  - `ai_file` como nome simples, resolvido sob um diretório fixo.

**C9. Alta: emitter, staging, `build_hash` e L3/L4 no binário estão subespecificados**
- **Onde:** `emitter.py` (`compile_scenario`: grava direto em `output_path`, retorna `"ok": True` independentemente do relatório, `{"rt01_pass": True, "skipped": True}`) e plano Pilar 4.3/4.4.
- **Problema:**
  - O plano não define o que entra no `build_hash` (`playtest_report.schema.json` exige sha256). Não está provado que `write_to_file` seja determinístico. Se não for, o hash do binário não é reprodutível, e o vínculo com `seed_bundle` fica fraco.
  - Recalcular o L3 no binário exige classificar água a partir de `terrain_id`. Hoje `_compute_water_land_steps_bad` usa a máscara do skeleton.
  - O extrator de auditoria precisa exportar terreno, elevação e objetos com posição. Não verificável aqui.
- **Sugestão:**
  - Registrar `input_hash` (sha256 de npz + IR + `map_spec` + versão do ASP) e `artifact_hash` (sha256 do binário) separados.
  - Promoção atômica (`os.replace` no mesmo volume) só se todos os HARD estiverem em PASS e o RT-01 for `True`. `None` bloqueia.
  - Tabela `TerrainId → {water, shallow, land}` no snapshot.

**C10. Média: a assinatura de `XS SCRIPT` é só estrutural**
- **Onde:** `static_gates.py:127` e a medição dos fatos (`name='XS SCRIPT'`, `enabled=False`, `looping=0`, 0 condições, 1 `SCRIPT_CALL`).
- **Problema:**
  - Um trigger forjado com a mesma estrutura carregando código arbitrário passa.
  - O L4-12 extrai `fn_name` cortando em `(`, o que não funciona para um corpo XS completo (`void debug_ping() {...}`).
  - O teste de debug passa, então provavelmente o audit não expõe o corpo em `script_call`. Não verificável.
- **Sugestão:**
  - Exigir exatamente um trigger com a assinatura medida e corpo igual a `ir.xs_script`, ou que passe por tokenização XS contra a whitelist.
  - Mais de um trigger desse tipo é violação.

**C11. Média: o manifest ainda não é fonte única**
- **Onde:** `ciro_01_anshan.py` (`players`: "Ciro II (Anshan)" vs "Ciro II (Pérsis)" no manifest, pop caps próprios) e `ai_per.py` (tempos 480/360/270 duplicados da `difficulty_matrix`).
- **Problema:** o plano cita só `ai_pop_cap` e `runtime`.
- **Sugestão:** teste de não-divergência: todo campo de player e de dificuldade no IR ou no `.per` deve vir do manifest. Divergência é HARD.

## D. Skills e distribuição

**D1. Alta: o plano fala em "todas as 7 skills", mas o repositório tem 8**
- **Onde:** plano Pilar 2, contra `tests/test_scaffold_integrity.py` (`REQUIRED_SKILLS` inclui `aoe2-scenario-repair-patcher`).
- **Problema:** a skill de reparo fica fora da correção de `StartingAge` e BLOCKER e mantém as contradições.
- **Sugestão:** listar as 8. Adicionar teste de que nenhum `SKILL.md` contém valores obsoletos (`StartingAge` 0/1, proibição absoluta de BLOCKER, `layer` 0..3).

**D2. Média: `dist/claude_ai_skills/` e `exports/web/claude_ai/` sem definição de qual é o canônico**
- **Onde:** plano Pilar 2. Só cita `dist/`; não verifiquei qual dos diretórios existe.
- **Problema:** dois destinos geram drift e edições manuais no artefato.
- **Sugestão:**
  - Um único diretório gerado e gitignored, ou commitado com hash de origem.
  - Script determinístico que lê `level: 1` do frontmatter.
  - Teste de que o pacote é igual ao output do gerador.
  - Validar `portable_targets` contra um enum (hoje o teste só exige lista não vazia), o que pega `Claude-ai`.

**D3. Média: a promoção para `~/.agents/skills/` não diz quem é o canônico depois**
- **Onde:** plano Pilar 2, ADR-10 e CLAUDE.md global (as skills em `~/.claude/skills` são junctions para `~/.agents`).
- **Problema:**
  - Após a promoção, as skills `aoe2-*` carregam em todos os projetos.
  - O plano não define se a cópia global referencia o commit do repo, nem como detectar drift.
- **Sugestão:**
  - Copiar a versão do repo com um campo de origem (repo e commit) no frontmatter, em branch do `~/.agents`, com entrada no `INDEX.md`.
  - Merge só com OK explícito.
  - Checar colisão de nomes no `INDEX.md` antes.

## E. Afirmações não sustentadas pelo contexto

**E1. Baixa: fatos do §0.4 apresentados como verificados sem evidência**
- **Onde:** plano §0.4.
- **Problema:** `new_effect.ai_script_goal(ai_script_goal=...)`, os IDs `GATE_*`/`CITY_GATE_*` e `PlayerDataTwo.ai_names`/`Files.ai_files` aparecem como verificados, mas não estão entre os fatos medidos que você passou.
- **Sugestão:** anexar a evidência (comando e saída) ou marcar "a verificar".

**E2. Baixa: inconsistência interna do MEMORY.md**
- **Onde:** MEMORY.md, seções *Blockers* ("scheduled for Phase 3") e *In Progress* ("proceed to Phase 4").
- **Problema:** o plano já pede a correção, mas não diz que o playtest é pré-condição formal de saída da fase.
- **Sugestão:** usar um gate de fase com um `playtest_report` válido.

## Resumo

A direção está correta: HARD restrito ao binário reaberto, grade única de footprints, emitter honesto. Mas o documento ainda não é executável sem contradição:
- A política de BLOCKER e a fixture de `StartingAge` colidem com testes vigentes (A1, A2, A3).
- O HARD com waiver contradiz o ADR-02 (A5).
- A semântica de BFS e anel é ambígua (A7), e a regra de zero sobreposição inviabiliza as Escalas 3 e 4 (A8).
- A escalabilidade falha de forma demonstrável em 480 (B1, B2, B3).
- Faltam a fonte e o alinhamento da `FOOTPRINT_TABLE` e a ordem do pipeline (C1, C2).
- Os contratos de `.per` e dificuldade e o de `build_hash` estão subespecificados (C4, C5, C9).
- O plano cobre 7 skills de 8 (D1).

Resolvidos A1, A2, A5, A7, A8, B1–B3, C1–C5, C9 e D1, o veredito passa a APROVAR COM AJUSTES.

VEREDITO: REPROVAR
