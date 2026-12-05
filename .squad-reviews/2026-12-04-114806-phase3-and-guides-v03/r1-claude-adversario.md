# Revisão adversária: Fase 3 (Track A) e proposta dos Guias v0.3

**Escopo verificado:** só o diff e os anexos do prompt. Não rodei nada nem li o disco.

**Não verificado:**
- valores reais de enum/IDs no ASP 0.9.1 (2347, 2101, 2329, 1849–1856, 1566, `StartingAge`);
- código de `parser_isolation/` e o restante de `static_gates.py`;
- `profiles/montanha_passo.yaml` e `schemas/map_manifest.schema.json`;
- comportamento in-game de Change Ownership, Declare Victory, símbolos `DIFFICULTY-*` e alinhamento de footprint.

Os números de linha foram contados a partir dos hunks do diff.

---

## (a) Bugs reais no código da Fase 3

### ALTA

**A1. A estrada ocupa o corredor inteiro (causa direta do defeito 5)**
- **Onde:** `terrain/biome.py:170`.
- **Problema:** `road_core = skeleton.corridor_mask & (skeleton.dist_corridor == 0)`. `dist_corridor` vem de `distance_field_bfs(corridor_mask)` (`skeleton.py:199`), que vale 0 em **todo** tile do próprio mask. Logo `road_core == corridor_mask`. O corredor inteiro (~9+ tiles, `c_half=4.5` em `skeleton.py:147`, somado ao wobble e à união de 3 passes) vira `ROAD_GRAVEL`/`ROAD_BROKEN`. O `road_inner` da linha 172 é sobrescrito e fica inútil. A linha 192 ainda pinta `ROAD_GRAVEL` em `layer` sobre o corredor.
- **Sugestão:**
  - rasterizar a **linha central** da estrada como mask separado (`half_width` 0.5–1.0) no skeleton;
  - ou usar a distância interna até `~corridor_mask` (ex.: `>= c_half-1`);
  - trilhas secundárias só em `layer`, sob ruído.

**A2. Cliffs isolados por construção (defeito 1)**
- **Onde:** `terrain/biome.py:255-282`.
- **Problemas:**
  - `steep_mask` não mede declive, só `elevation >= 5` (planalto interno).
  - A exclusão 3×3 (`:271`) **proíbe adjacência** entre cliffs, o que garante descontinuidade.
  - A cada 3 peças, uma vira rocha decorativa (`:275`).
  - `rotation` e `frame` são aleatórios (`:280-281`), então não há encadeamento de peças.
- **Sugestão:** gerar cliffs como **polilinhas** sobre isolinhas de elevação ou barreiras declaradas no skeleton, com:
  - passo fixo;
  - orientação derivada da tangente;
  - frame consistente;
  - terminação ancorada em água, borda ou outra barreira.

**A3. Edifícios sobrepostos no próprio IR**
- **Onde:** `compiler/ciro_01_anshan.py:184` vs `:221`.
- **Problema:** a `zagros_pass_tower` (P2) fica em `(pads[5].cx-3.5, pads[5].cy-2.5)`. Uma casa de P5 fica em `(p5.cx-3.5, p5.cy-2.5)`. São **as mesmas coordenadas**, e é justamente o objetivo do beat 02. Nenhum gate detecta.
- **Sugestão:** criar um gate HARD de não-sobreposição de footprints, com uma grade de ocupação compartilhada entre Gaia e IR.

**A4. Recursos Gaia sobrepostos a edifícios no mapa de teste 144×144**
- **Onde:** `biome.py:285-296` combinado com `ciro_01_anshan.py:152`.
- **Problema (pela minha aritmética):** com `pw=14, ph=12`, o ouro de P1 cai em centros `(cx-4.5..-2.5, cy-3.5..-2.5)`. Isso fica dentro da Archery Range 3×3 em `(cx-4.5, cy-2.5)`. Os offsets do IR são absolutos (±4.5, ±6.5) e não escalam com o pad, enquanto os recursos escalam. O teste `test_ciro_01_anshan_compile_release_and_debug` passa mesmo assim.
- **Sugestão:** colocar o IR e os recursos na mesma grade de ocupação e falhar o build em caso de colisão.

**A5. O `.per` é código morto e o sinal nunca é emitido**
- **Onde:** `compiler/worker.py:41-75` e `ciro_01_anshan.py:249-258`.
- **Problemas:**
  - Nenhum ponto define o arquivo de IA de P2. `generate_medes_per_script` só é chamado no teste.
  - O trigger 02 não tem efeito `AI Script Goal`, então `(event-detected trigger SIGNAL-ZAGROS-BREACHED)` (`ai_per.py:83`) nunca dispara.
  - O beat `b01_harpago_defection` declara `runtime: per` no manifesto, mas está implementado por trigger.
  - Sem script, todos os P2–P6 usam a IA padrão. Isso contribui para o comportamento "em fileira" e "sem papel" das cidades.
- **Sugestão:**
  - emitir o `.per` para `staging/` e associá-lo ao player;
  - criar um gate HARD de pareamento: todo `event-detected trigger N` precisa de um `AI Script Goal N` para aquele player;
  - definir `ai_file` explícito, ou None/Immobile para cidades passivas.

**A6. A diplomacia fica assimétrica após a deserção de Hárpago**
- **Onde:** `ciro_01_anshan.py:264-266`.
- **Problema:** o trigger define 3→1, 1→3 e 3→2 ENEMY, mas não **2→3**. P2 continua tratando P3 como ALLY, não ataca o desertor e pode compartilhar visão.
- **Sugestão:** adicionar `change_diplomacy 2→3 ENEMY` e um gate HARD de simetria de diplomacia após cada beat (salvo assimetria declarada).

**A7. Um HARD gate foi afrouxado para o release passar**
- **Onde:** `verifier/static_gates.py:14`.
- **Problema:** `VALID_STARTING_AGES` passou de `{-1..4}` para `{-1..6}` sem ADR. Isso contradiz `aoe2-scenario-compiler/SKILL.md` ("`0..4 / -1`"). Com as duas codificações aceitas, o valor 2 pode significar "Dark" ou "Castle", e o gate perde a capacidade de detectar codificação errada.
- **Sugestão:** fixar **uma** codificação, verificada contra o snapshot de enum, e atualizar a skill e a constituição juntas.

### MÉDIA

**M1. O `DIFFICULTY-STANDARD` provavelmente não existe (suspeita)**
- **Onde:** `ai_per.py:33`.
- **Problema:** em AI scripting, "Standard" corresponde a `easy`, e o símbolo costuma ser `DIFFICULTY-EASY`. Se for isso, no Standard nenhum ataque é armado e `GOAL-RAIDS-ACTIVE` fica em 0 para sempre.
- **Sugestão:** validar contra a referência do AI Scripters.

**M2. O RT-01 pulado é reportado como aprovado**
- **Onde:** `emitter.py:77`.
- **Problema:** `{"rt01_pass": True, "skipped": True}` é um falso positivo.
- **Sugestão:** usar `rt01_pass: None`, ou seja, `COBERTURA INDISPONÍVEL`.

**M3. Tag protegida ausente é ignorada em silêncio**
- **Onde:** `emitter.py:68`.
- **Problema:** com `if t in tagged_ids`, se uma tag sumir, o L4-11 recebe um set vazio e passa.
- **Sugestão:** falhar HARD.

**M4. As métricas L3 são calculadas em memória, antes do IR, e o release as ignora**
- **Onde:** `biome.py:334-340`.
- **Problemas:**
  - As métricas rodam antes de qualquer edifício existir, violando o anti-padrão da `aoe2-qa-gatekeeper` ("gates sobre objetos em memória").
  - `release_eligible` vem só de `verify_scenario_audit` (L4/G5). Não há L3-H1..H4 no release, o que pela ADR-02 é cobertura indisponível em gate obrigatório.
  - `elev_0_pct=32.17%` viola a faixa SOFT sem `waivers.yaml` e o release sai `eligible: true`.

**M5. Métricas tautológicas ou fixas**
- `blocker_count: 0` está hardcoded (`biome.py:384`).
- `water_land_steps_bad` (`:64-72`) mede o mesmo mask que `shore_lock` (`:135-136`) acabou de zerar, então não consegue falhar. Também só olha 4-vizinhança.
- `passable[pad.cy, pad.cx] = True` (`:336-337`) força os centros dos pads, mascarando um bloqueio.

**M6. BFS com 4-conectividade e footprints de 1 tile**
- **Onde:** `biome.py:90`, `skeleton.py:41-66`.
- **Problemas:**
  - Na engine, unidades passam na diagonal entre dois bloqueios.
  - Para **provar selamento** (cliff ou muralha), é obrigatória a 8-conectividade com footprints reais. Cliffs e ruínas ocupam mais de 1 tile.
  - A métrica atual é otimista para conexão e inválida para selamento.

**M7. Geometria do vale (defeito 2)**
- Pads são retângulos alinhados aos eixos (`skeleton.py:145`).
- A distância Manhattan gera isolinhas em losango (`skeleton.py:41-66`).
- O mapa usa uma faixa plana fixa de 4 tiles (`biome.py:116`), uma rampa linear (`:111`) e um pad totalmente plano (`:132`).
- O wobble é uma senoide pura com envelope `sin(πt)` (`skeleton.py:93-94`), que zera em cada waypoint.
- **Sugestão:**
  - EDT euclidiana ou chamfer 3-4 (numpy puro);
  - pads com borda perturbada por ruído;
  - limiar da faixa plana modulado por fBm;
  - spline com ruído multi-frequência.

**M8. Fileiras retas (defeito 3)**
- **Onde:** `ciro_01_anshan.py:161-168, 186-189, 199-201, 212-213, 223-225, 235-236`.
- **Problema:** padrão `x = cx - k + i` com `y` constante. As 4 torres de Ecbatana formam um quadrado perfeito ±6.5 (`:177-180`).
- **Sugestão:** gerador de formação com jitter, rotação variável e posições ancoradas a postos (portão, praça, estábulo).

**M9. Recursos concentrados nas bases (defeito 7)**
- **Onde:** `biome.py:285-296`.
- **Problema:** todo pad, inclusive os inimigos, recebe ouro, pedra e forragem *dentro* do retângulo. Não há recurso fora das bases.

**M10. Ruína grega e landmarks cegos ao skeleton (defeito 6)**
- **Onde:** `biome.py:47`, `:299-306`.
- **Problemas:**
  - `RUIN_IDS = [2350, 1566]` coloca `TEMPLE_RUIN` na Média.
  - Os landmarks usam frações fixas do mapa e só checam rio e ocupação. Podem cair em corredores (bloqueando a passagem) ou em encostas.

**M11. Ecbatana sem muralhas (defeito 4)**
- **Onde:** `ciro_01_anshan.py:170-189`.
- **Problema:** não há wall nem gate no IR.

**M12. O "IR tipado" não é tipado**
- **Onde:** `ir.py` (`TriggerSpec.conditions/effects: list[dict[str, Any]]`) e `worker.py:144,159`.
- **Problema:** `getattr(trig.new_condition, kind)(**params)` aceita qualquer `kind` e qualquer parâmetro. Erros só aparecem no subprocesso.
- **Sugestão:** `kind` como Enum com schema de parâmetros validado antes do spawn.

**M13. Coordenadas de edifícios em .5 para footprints pares (suspeita)**
- **Onde:** `ciro_01_anshan.py:150,155-158,173,...`.
- **Problema:** TC e Castle (4×4) e casas (2×2) costumam ser centrados em coordenada inteira. Em .5 podem ficar meio tile fora da grade.

**M14. Os testes não cobrem o tamanho de produção**
- **Onde:** `tests/test_phase3_track_a.py:14-28`.
- **Problema:** o teste só roda em 144. Em 240, o próprio assert `35 <= elev_0_pct` falharia (32.17%).

### BAIXA

**B1. Trigger de debug que não salta beat**
- **Onde:** `ciro_01_anshan.py:310-317`.
- **Problema:** é `timer 9999` com tributo. Não "salta" beat nenhum (ADR-09) e só passa no L4-12 por nome.

**B2. Isenção do L4-04 por nome**
- **Onde:** `static_gates.py:127`.
- **Problema:** `tname == "XS SCRIPT"` isenta qualquer trigger com esse nome, ativo ou com efeitos arbitrários.
- **Sugestão:** validar a assinatura real (um único efeito `SCRIPT_CALL` gerado pelo `xs_manager`).

**B3. Shape do `.npz` não conferido**
- **Onde:** `worker.py:22`.
- **Problema:** não confere `terrain_id.shape == (width, width)` antes de indexar.

**B4. Heurística errada sobre `layer`**
- **Onde:** `tests/test_phase3_track_a.py:36`.
- **Problema:** proíbe `layer` em 0..3, mas `TerrainId` 0 (GRASS_1) e 3 (DIRT_3) são overlays legítimos.

**B5. Tributo vindo do Gaia**
- **Onde:** `ciro_01_anshan.py:254`.
- **Sugestão:** preferir `modify_resource ADD` em P1.

**B6. Matriz de dificuldade incompleta**
- **Onde:** `ciro_01_anshan.py:288-305`.
- **Problemas:** EASIEST, HARDEST e EXTREME não são tratados, e `ai_pop_cap` da matriz não é aplicado.

**B7. Manifesto de build ausente**
- **Onde:** `emitter.py`.
- **Problema:** não há hash nem seeds. O `playtest_report.schema.json` exige `build_hash`, e hoje o relatório não consegue se vincular ao binário.

**B8. `MEMORY.md` superestima o estado**
- Declara "complete" e propõe "proceed to Phase 4" com 7 defeitos de playtest abertos.
- O blocker "playtest scheduled" está desatualizado.

**Segurança:** não achei segredos, injeção de shell (a chamada usa lista de argumentos) nem `allow_pickle`. YAML usa `safe_load`. Sem achados.

---

## (b) Guias v0.3: o que é HARD, SOFT ou descartado

Critério: HARD é uma invariante determinística, verificável estaticamente no binário reaberto e de custo baixo. O que depende de runtime ou de gosto vai para SOFT, waiver ou playtest.

| Regra proposta | Classificação | Motivo / ajuste |
|---|---|---|
| Geografia em 3 camadas | **Guia (não gate)** | Arquitetura útil (macro: skeleton/hidrologia; meso: relevo; micro: layer/decor). Não vira gate. |
| Faixas de elevação 1–16 | **HARD** `0 ≤ elev ≤ 16`; **SOFT** distribuição por faixa e declive máximo entre vizinhos | "1–16" contradiz o contato água–terra com 0 de degrau e o próprio `elev_0` SOFT. Corrigir para 0–16. |
| Cliffs contínuos e selamento até a água | **HARD só para barreiras declaradas no skeleton**: BFS 8-conexo com footprints reais, nenhuma passagem fora das declaradas. **SOFT**: continuidade estética (máx. N lacunas) | Como regra global, conflita com `bfs_connected` e com os vaus. O selamento só é contrato onde o Mission Card pede. |
| Ordem urbana com muralhas e portões | **HARD se `fortified: true` no manifesto** (Ecbatana): anel 8-fechado, ≥1 portão, caminho portão→objetivo. **HARD universal**: não-sobreposição de footprints (pega A3/A4). Layout e ruas em SOFT | Sem a flag, vira inchaço. Ecbatana tem base histórica para a flag. |
| Whitelist cultural de ruínas | **HARD com waiver** | Barato e determinístico: o manifesto lista os unit IDs permitidos por cenário e era. Mata o defeito 6. |
| Arquitetura mista em t=0 via Change Ownership | **Descartar como regra**; no máximo uma receita opcional com teste próprio | Custa slots doadores (máx. 8), arrisca a identidade de referência (ADR-06), confunde condições por dono e tem save/load não verificado. `architecture_set` já existe (`worker.py:57`). |
| Diplomacia tribal em 5 etapas | **Descartar como regra**; virar template opcional. **HARD**: simetria após cada beat (pega A6) | 5 etapas fixas engessam o Beat Graph, contra a ADR-03. |
| Sincronia Trigger/.per (Immobile AI + AI_SCRIPT_GOAL) | **HARD**: pareamento signal↔goal e todo player com `ai_file` explícito (sem "IA fantasma"). **SOFT/guia**: Immobile para guarnições | Pega A5. |
| Variáveis persistentes de campanha e múltiplos slides (G11) | **Adiar** com ADR própria | Não há estado nativo entre cenários. Via XS com arquivo conflita com a whitelist da ADR-07 e com a determinação. Slides são SOFT de conteúdo. |
| 10 testes obrigatórios (G12, save/load, corte de árvore) | **Dividir** | Save/load e comportamento in-game como HARD virariam `COBERTURA INDISPONÍVEL` permanente e bloqueariam todo release (ADR-02). Esses vão para o **Cartão de Playtest**. O "corte de árvore abrindo passagem" tem proxy estático: BFS 8-conexo com florestas de espessura < k removidas, HARD só em barreiras declaradas. |

Contradições a resolver antes do v0.3:
1. **Corredor e estrada:** o corredor de "5–12 tiles" (skill) e a estrada de "1–2 tiles" precisam ser definidos como coisas distintas. Corredor é a faixa navegável; estrada é o subconjunto pintado.
2. **`elev_0` SOFT 35–60 e "vales profundos":** a faixa precisa ser por perfil de bioma, não global.
3. **Recursos:** falta regra para o defeito 7. Proposta:
   - SOFT: ≥X% do ouro e da pedra a mais de R tiles de qualquer pad;
   - HARD: nenhum recurso sobre footprint ou dentro da área de construção.

---

## (c) Arquitetura do refactor `ciro_01_anshan` v0.2

1. **Hardcode por cenário não escala para a Fase 4.** `build_anshan_skeleton` e `ciro_01_anshan.py` são Python com números mágicos. Cinco cenários significam cinco builders divergentes. Mover pads, corredores, barreiras, assentamentos, estradas e formações para um `map_spec.yaml` com schema, consumido por um builder genérico.

2. **Falta a camada "assentamento".** Terreno e IR não compartilham grade de ocupação. O IR posiciona por offset fixo, sem footprint, sem escala e sem muralhas. É preciso um *Settlement Planner* com:
   - grade de footprint;
   - muralhas e portões;
   - formações com jitter;
   - uma única fonte de ocupação, consumida tanto pelo Gaia quanto pelo IR.

3. **A verificação ocorre na etapa errada.** As métricas L3 são pré-IR e em memória. Elas devem ser recalculadas a partir do **binário reaberto**: ler terreno e unidades do audit e rodar BFS 8-conexo com footprints. Também devem entrar no `release_eligible`.

4. **O manifesto deixou de ser fonte de verdade.** Há quatro divergências:
   - nomes de player divergem ("Pérsis" vs "Anshan");
   - `ai_pop_cap` é ignorado;
   - o beat `runtime: per` está implementado como trigger;
   - o builder lê só `mission_card` e `object_budget`.

   Falta um gate de cobertura Beat Graph↔IR.

5. **O `.per` está fora do pipeline:** não é emitido, empacotado nem associado a player.

6. **Faltam honestidade de status e rastreabilidade.**
   - RT-01 pulado aparece como "pass".
   - Métricas fixas no código.
   - Não há hash de build nem seeds amarrados ao `playtest_report`.

7. **O "Typed IR" é só nominal.** O ganho de ADR-01 se perde com `dict[str, Any]` mais `getattr` dinâmico.

8. **Processo:** o v0.2 é declarado "complete" com 7 defeitos de playtest abertos. Os defeitos 1, 2, 3, 5, 6 e 7 têm causa raiz direta no código citado acima. A Fase 4 não deve começar antes de A1–A7 e M4–M5.

VEREDITO: REPROVAR
