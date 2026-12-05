# Revisão adversarial — Rodada 2 (v0.3, `ciro_01_anshan` v0.2)

Não executei comandos nem li o disco. Tudo abaixo vem do diff e dos anexos. As medições informadas (45 passed, `release_ok=true` etc.) foram aceitas como dado, mas mostro que parte delas não prova o que aparenta.

## Resumo

Os seis defeitos do piloto v0.1 listados em `MEMORY.md` foram tratados no código. O conjunto ainda não está pronto, por cinco motivos:

- **Fords sem validação:** o verificador trata vau (SHALLOWS) como água intransponível. Por isso a conectividade "verde" pode estar contornando o rio pelas pontas, e os vaus nunca são testados.
- **Métricas tautológicas:** algumas métricas do gerador são literais ou sempre zero, e os testes as afirmam como evidência.
- **Trilha ADR-11 quebrada:** `build_manifest.json` é sobrescrito mesmo quando a promoção falha.
- **ID de efeito errado:** `CHANGE_DIPLOMACY` está reconhecido pelo ID 9, que é `DEACTIVATE_TRIGGER`.
- **Paridade de manifesto apenas textual:** o `.per` declara `AI-POP-CAP` sem usá-lo e não tem regras de produção.

---

## (1) Achados ALTA da Rodada 1

Não recebi a lista literal dos 8 achados ALTA da R1. Confrontei com os 6 defeitos abertos registrados em `MEMORY.md` ("Open v0.1 Pilot Defects") e com o §0.3/Pilar 4 de `docs/07`.

| # | Defeito R1 | Status | Resíduo |
|---|---|---|---|
| 1 | Estrada no corredor inteiro, Manhattan, budget `0.125·h·w`, fallback Anshan | Resolvido em `terrain/` (`road_center_mask`, chamfer 3-4, `gaia_optional_budget`, `ValueError` sem `map_spec`) | Fallback silencioso migrou para o compilador (achado A6) |
| 2 | `CLIFF_*` isolados | Resolvido estruturalmente (polilinhas) | Footprint 1×1 de cliff não verificado (achado M3) |
| 3 | Sobreposição e ruína grega | `OccupancyGrid` e `ruins_whitelist` implementados | `overlap_count` do gerador é literal (achado A3) |
| 4 | `.per` / sinais / diplomacia P2→P3 | Resolvido no nível de texto | IA sem produção; `AI-POP-CAP` morto (achado A4) |
| 5 | Emitter grava antes dos gates; RT-01 mascarado | Resolvido (staging, `rt01_pass=None` bloqueia) | Manifesto sobrescrito em falha (achado A2) |
| 6 | `VALID_STARTING_AGES`, XS por nome, L3 em memória | Resolvido (`greenfield_strict`) | ID de efeito errado (achado A5); shallows como água (achado A1) |

---

## Achados

### A1 — ALTA — Vaus tratados como água intransponível; conectividade pode passar contornando o rio
**Onde:** `schemas/enum_snapshot_0.9.1.json` (`WATER_TERRAIN_IDS` inclui `4`, `54`, `59`, `93`, `94`, `111`, `115`); `static_gates.py` em `_evaluate_l3_gates` / L3-H3 (`base_no_trees = ~water_mask`); `biome.py` em `generate_base_map` (`actual_water_mask` passado a `_check_pads_bfs_connected_real`); `parser_isolation/worker.py` em `op_canary` (heurística `"WATER" in name or "SHALLOW" in name`).

**Problema:**
- SHALLOWS (`4`) é terreno andável para unidades terrestres, e o vau do mapa é pintado com `T_SHALLOWS`. Tanto o BFS do gerador quanto o L3-H3 tratam o vau como parede.
- A geometria indica que West Pass North (Susiana em y≈0.56; Hárpago em y≈0.226) precisa atravessar o rio Kur.
- O rio começa em `[0.020, 0.070]` (≈4,8 tiles da borda em 240) e termina em `[0.950, 0.990]`, com `clamp_margin=0.0` e `r_half≈2.1`. Ele provavelmente não toca a borda.
- Logo, `bfs_connected=true` e L3-H3 PASS são compatíveis com uma rota que contorna a nascente do rio, não com uma rota que cruza o vau.
- Consequências: o vau nunca é validado, e o rio deixa de cortar o mapa, o que contradiz a Escala 1 de `docs/07`.
- Além disso, `mobile_on_water` reprovaria uma unidade posicionada sobre o vau. O planejador não sabe disso, pois `reserve_water(river_mask)` cobre só o rio puro.

**Sugestão:**
- Separar `WATER_IMPASSABLE_IDS` de `SHALLOW_WALKABLE_IDS` no snapshot. Usar o primeiro em BFS e em `mobile_on_water`; usar a união apenas no L3-H2.
- Fazer rios declarados atingirem a borda, ou checar isso como invariante.
- Adicionar teste negativo: remover os vaus deve reprovar L3-H3.

### A2 — ALTA — `build_manifest.json` sobrescrito em build falho ou debug (rastreabilidade ADR-11 quebrada)
**Onde:** `compiler/emitter.py`, em `compile_scenario`: `manifest_path = output_path.parent / "build_manifest.json"` e `write_text` incondicional.

**Problema:**
- Quando a promoção é recusada, o binário anterior fica preservado (o teste do sentinela confirma), mas o manifesto é reescrito.
- O manifesto novo traz `promoted=false` e um `artifact_hash` de um candidato que já foi apagado. Assim, ele deixa de descrever o artefato presente em `output_path`.
- Se release e debug saírem no mesmo diretório (`staging/ciro_01_anshan/`, pela medição informada), o último build sobrescreve a evidência do anterior. Não consigo verificar qual dos dois ficou gravado.
- A escrita também não é atômica.

**Sugestão:**
- Gravar o manifesto de candidato com o nome `build_manifest.<build_mode>.<artifact_hash[:12]>.json`.
- Atualizar `build_manifest.json` só após `os.replace` bem-sucedido, também via temporário + `os.replace`.

### A3 — ALTA — Métricas L3 do gerador são tautológicas e os testes as usam como prova
**Onde:** `biome.py` em `generate_base_map`; `test_phase3_track_a.py`; `test_scalability_multi_size.py` em `test_generate_base_map_all_seven_square_sizes`.

**Problema:**
- `l3_metrics["overlap_count"]` é o literal `0`.
- `invalid_elev_count` calcula `(elevation < 0) | (elevation > 16)` sobre um `uint8` já truncado por `np.clip(.., 0, max_elev≤16)`, então é sempre 0.
- Os testes nos 7 tamanhos afirmam essas métricas. Para 120, 168, 200 e 220 não existe reabertura nem gate real: a "cobertura multi-tamanho" de sobreposição é vazia.
- A medição informada `overlap_count=0 / invalid_elev_count=0` só é evidência se vier do `report.l3_metrics` do verificador. O pedido não diz de onde veio.

**Sugestão:**
- Remover os literais do gerador, ou recalculá-los de verdade a partir de `occupancy` e da lista de unidades.
- Nos testes de 7 tamanhos, rodar ao menos `verify_scenario_audit` em memória com `units_detail` sintético a partir do plano. Alternativa: declarar explicitamente que só 144, 240 e 480 têm gate real.

### A4 — ALTA — Paridade de manifesto é textual: `AI-POP-CAP` nunca é usado e a IA de P2 não produz unidades
**Onde:** `compiler/ai_per.py` em `generate_medes_per_script`; `static_gates.py` em L4-MANIFEST_PARITY (regex `defconst AI-POP-CAP`).

**Problema:**
- Cada bloco de dificuldade define `(defconst AI-POP-CAP N)` e nenhuma regra o consome. Na prática, o pop cap é `max(ai_pop_cap)=175` em todas as dificuldades, via `PlayerSpec.population_cap`.
- O gate L4-MANIFEST_PARITY passa ao encontrar a string, o que dá uma garantia falsa.
- O script não tem `train`, `build` nem regra econômica. Ele só define SNs e `attack-now`. As ondas por dificuldade ficam reduzidas ao tamanho de grupo aplicado sobre a guarnição inicial (12 unidades).
- A regra `(goal GOAL-RAIDS-ACTIVE 1) (military-population >= 10) => (attack-now)` não tem `disable-self` e dispara em todo ciclo.

**Sugestão:**
- Aplicar o cap de fato (por exemplo, SN ou trigger por `DifficultyLevel`) e incluir regras mínimas de treino.
- Fazer o gate verificar uso, não apenas declaração.
- Incluir `functional_check` HARD "IA P2 produz e ataca" no playtest.

### A5 — MÉDIA — `CHANGE_DIPLOMACY` reconhecido pelo ID errado
**Onde:** `static_gates.py` em `_build_diplomacy_snapshots` e L4-DIPLOMACY (`eff.get("type") == 9`); fixture em `tests/test_verifier_v03.py` (`"type": 9`).

**Problema:**
- No `EffectId` do AoE2 DE, `CHANGE_DIPLOMACY` é 1 e 9 é `DEACTIVATE_TRIGGER`. O verificador passa a tratar efeitos `DEACTIVATE_TRIGGER` como mudança diplomática, o que injeta snapshots espúrios e pode gerar falsos achados.
- A fixture de teste codifica o erro.
- Isso contradiz "nunca hardcode enum" (`code-quality.md`).
- `AI_SCRIPT_GOAL=10` e `SCRIPT_CALL=55` batem com o doc 07.

**Sugestão:** derivar os IDs de `EffectId` no snapshot (adicionar a `op_canary`) e usar apenas o nome, ou o ID vindo do snapshot. Corrigir a fixture.

### A6 — MÉDIA — Fallback silencioso de `map_spec` migrou para o compilador
**Onde:** `compiler/ciro_01_anshan.py` em `build_ciro_01_ir`: `map_spec = base_map_result.get("map_spec") or _load_default_map_spec()`.

**Problema:** se a base for gerada com `skeleton=` explícito e sem `map_spec` (caminho permitido por `generate_base_map`), o IR e o `greenfield_strict` passam a usar o `map_spec` de Anshan contra outra geometria. É o mesmo antipadrão proibido, em outra camada.

**Sugestão:** lançar `ValueError` quando `map_spec` estiver ausente.

### A7 — MÉDIA — Geometria recomputada no verificador diverge do esqueleto real
**Onde:** `static_gates.py` em `_pad_geom` e `_rasterize_polyline`, comparado a `skeleton.py` em `build_skeleton_from_spec` e `resolve_scale_policy`.

**Problema:**
- `_pad_geom` usa `width_tiles` sem aplicar `scale_ratio` nem os clamps, e não reposiciona o centro. O esqueleto faz as duas coisas.
- Exemplo com Hárpago (`width_tiles=18`): o esqueleto gera 28 tiles em 480 e 14 em 144; o verificador usa 18 nos dois casos.
- O corredor no verificador é uma polilinha reta com raio `width_tiles/2` não escalado. O corredor real tem wobble de até `4.5·scale_ratio` (≈9 tiles em 480).
- Na direção inversa, `resolve_scale_policy` ignora `clamped.pad_width/pad_height` do `map_spec` e usa `profile.navigation`. Em 240 os números coincidem por acaso.
- Efeito: entradas de pad, exclusão de corredor na checagem de barreira e boxes de anel diferem do mapa emitido. Isso pode gerar falso PASS ou falso FAIL fora de 240.

**Sugestão:** persistir no sidecar `.npz` as máscaras e boxes efetivos (`pad_boxes`, `corridor_mask`, `barrier_mask`) e verificar contra eles, ou extrair uma função única de geometria compartilhada.

### A8 — MÉDIA — Alcançabilidade do objetivo de vitória do P1 não é verificada
**Onde:** `campaigns/.../map_spec.yaml`: `harpago_to_ecbatana.passable_for: [2]` e `zagros_to_ecbatana.passable_for: [2]`. Verificador: L3-H3 testa só `passable_for`.

**Problema:**
- Nenhum corredor afirma que P1 alcança o exterior das muralhas de Ecbatana, onde fica o castelo da condição de vitória.
- Os `passable_for` parecem calibrados para o gate passar, já que P1 contra portões de P2 reprovaria.
- A alcançabilidade do objetivo (aproximar-se do muro para o cerco) fica sem prova estática.

**Sugestão:** adicionar a checagem "jogador humano alcança o anel externo de cada pad-objetivo" com portões inimigos fechados (alvo = vizinhança externa do anel).

### M1 — MÉDIA — Verificador e gerador compartilham a mesma `FOOTPRINT_TABLE` (falha em modo comum)
**Onde:** `static_gates.py` importa `aoe2_factory.settlement`.

**Problema:** um erro de footprint aprova nos dois lados. A independência que justifica um "gatekeeper" não existe para colisão.

**Sugestão:** fixture de colisão independente, com footprints medidos no editor, para ao menos 10 consts críticos.

### M2 — MÉDIA — ADR-08 promete Canary de `FOOTPRINT_TABLE`, mas `op_canary` não a cobre
**Onde:** `constitution.md` ADR-08; `worker.py` em `op_canary`.

**Problema:** a Canary exporta enums, não footprints, e o teste de snapshot só confere presença de IDs. A afirmação "versionada/verificada" não procede.

**Sugestão:** rebaixar a afirmação no ADR, ou criar um mecanismo de verificação no editor e registrar a evidência.

### M3 — MÉDIA — `FOOTPRINT_TABLE` contém dimensões não verificadas
**Onde:** `settlement/footprints.py`.

**Problema:**
- `SIEGE_WORKSHOP` é 4×4 no AoE2 DE, não 3×3.
- Os 2×2 das ruínas, os 1×3/3×1 dos `BLOCKER`, o 1×1 de `CLIFF_*` (no jogo uma peça de falésia cobre mais de um tile, então uma peça por tile tende a sobrepor sprites e inflar a contagem) e vários IDs de decoração (`332–335`, `600–604`, `855`, `859`, `863`, `1499`, `1500`) não têm evidência.
- `ROCK_1=623` e `ROCK_2=1323` como colidíveis também carecem de evidência, e são eles que selam a crista dos Zagros.

**Sugestão:** marcar cada entrada com `verified: bool` e origem. Bloquear o uso de entradas não verificadas em selamento de barreira até haver evidência no editor.

### M4 — MÉDIA — Escalabilidade em 480 passa nos gates HARD com estética degradada e sem justificativa
**Onde:** `test_scalability_multi_size.py` (E2E com `max_total_objects=11000`); `campaign_manifest.schema.json` (if/then `scale_480_justification`).

**Problema:**
- Com teto 11000 em 230.400 tiles, `gaia_density ≤ 0,048`, muito abaixo do `diagnostic_ranges` de 0,10–0,20. Nenhuma faixa SOFT em 480 é reportada ou verificada.
- O build em 480 não passa pela exigência de `scale_480_justification`: o manifesto declara 240 e o caminho de código não consulta o schema.
- Medições SOFT só foram apresentadas para 240.

**Sugestão:**
- Reportar `diagnostic_ranges` por tamanho na Rodada 2.
- Exigir a justificativa (ou um modo `test_only`) antes de compilar com `width=480`.

### M5 — MÉDIA — `input_hash` não é reprodutível e tem dois significados
**Onde:** `emitter.py` em `_compute_input_hash` (inclui `ir_dict` com `map_spec_path`/`campaign_manifest_path` absolutos); `biome.py` (`input_hash` sem o conteúdo do profile YAML nem a versão do código).

**Problema:** o mesmo input gera hashes diferentes em outro checkout. Mudar o profile não muda o `input_hash` do mapa. Os dois campos têm o mesmo nome e semânticas diferentes.

**Sugestão:**
- Excluir os paths do hash.
- Incluir o hash do profile e a versão do pacote/commit.
- Renomear um dos campos (por exemplo, `map_input_hash` e `build_input_hash`).

### M6 — MÉDIA — Promoção não trata falha de `os.replace` nem exceção no meio da auditoria
**Onde:** `emitter.py`, entre `run_isolated_audit`/`run_roundtrip_gate` e `os.replace`.

**Problema:**
- Não há `try/finally`. Uma exceção do worker deixa `.staging_*.aoe2scenario` órfão e nenhum manifesto.
- No Windows, `os.replace` lança `PermissionError` se o editor ou o jogo estiver com o arquivo aberto, e isso não é tratado.

**Sugestão:** envolver o fluxo em `try/finally` com limpeza do candidato e registrar a falha de promoção no manifesto do candidato.

### M7 — MÉDIA — Fonte única de verdade violada em `ciro_01_anshan.py`
**Onde:** `build_ciro_01_ir` (`diplomacy_matrix`, `player_ages`, `player_pop_caps`, `player_resources` hardcoded).

**Problema:** `architectural-rules.md` §4 diz que o manifesto governa jogadores, `ai_pop_cap` e diplomacia. L4-DIPLOMACY só confronta `diplomacy_with_p1`; pares como P2↔P5 ALLY não têm fonte declarada.

**Sugestão:** mover a matriz e os atributos para o manifesto (o schema ainda não tem "matriz diplomática por beat", o que contradiz o Pilar 3 de `docs/07`).

### M8 — MÉDIA — Descumprimentos de `docs/07` no schema e nos profiles
**Problema:**
- `campaign_manifest.schema.json`: `ai_file` não tem `pattern` contra path traversal (a proteção existe só em `validate_ir`).
- Não há matriz diplomática por beat no schema.
- O destino de export usa `export_manifest.json`, e o plano diz `manifest.json`.
- Os profiles mantêm `elev_0_pct_soft`, `coverage_pct_soft` e `density_per_tile_soft` ao lado de `diagnostic_ranges`. O plano diz "substituem", e agora há duas fontes.
- `corridor_width_tiles` em `cerco_urbano [5,10]`, `vale_fluvial_oasis [5,12]`, `planicie_estepe [6,12]` e `costeiro_naval [8,12]` foge do `clamped 7–11` declarado como regra em `docs/07` e na skill `aoe2-map-biome-art`.

**Sugestão:** adicionar `"pattern": "^[A-Za-z0-9._-]+$"` ao `ai_file`, remover as chaves legadas dos profiles e alinhar as faixas de corredor (ou documentar a exceção por bioma).

### B1 — BAIXA — Corretude do L3-H_OVERLAP depende de suposições não declaradas
**Onde:** `static_gates.py` em L3-H_OVERLAP / L3-H3.

**Problema:**
- `units_detail` não traz `name`, então qualquer const estático ausente da tabela é tratado como unidade móvel e fica passável no BFS: um falso PASS silencioso.
- `NON_COLLIDING` sobre `COLLIDING_STATIC` (por exemplo, uma fazenda sobre um edifício) não é detectado.
- O L4-04 exige `looping is False`. Se o parser devolver `0` como int, a assinatura do XS reprova; o teste passou, mas a dependência é frágil.

**Sugestão:** tratar const desconhecido como `SUSPEITA` (não como passável), adicionar a regra non_colliding × static e normalizar `looping` com `bool()`.

### B2 — BAIXA — Checagem de selamento ignora amostras silenciosamente
**Onde:** `static_gates.py`, selamento de barreira (`_probe_side` → `continue`).

**Problema:** se não houver tile andável em um dos lados, a amostra é pulada sem registro. Não há métrica de quantas amostras de fato foram testadas.

**Sugestão:** registrar `barrier_samples_tested`/`skipped` e reprovar se uma barreira tiver 0 amostras testadas.

### B3 — BAIXA — Whitelist de XS bloqueia XS legítimo
**Onde:** `static_gates.py` em `_validate_xs_script_body`.

**Problema:** o whitelist padrão é `{xsChatData}`. Qualquer XS real com builtins (`xsSetContextPlayer`, `xsEnableRule`…) reprova o L4-12.

**Sugestão:** tornar a whitelist uma lista explícita no manifesto.

### B4 — BAIXA — Testes contêm comentários de rascunho e código morto
**Onde:** `test_settlement_planner.py` ("->Wait: 12.0 2x2 covers 11..12!"); `test_verifier_v03.py` (`a_diag` construído e nunca verificado; comentários "Wait:"); `test_phase3_track_a.py` (`with np.load(...) as _: pass`).

**Problema:** indica testes gerados sem revisão.

**Sugestão:** limpar comentários e remover ou completar o caso `a_diag`.

### B5 — BAIXA — Privacidade e consistência em `docs/09_proposta_promocao_skills_global.md`
**Problema:**
- O documento traz paths locais com nome de usuário (`C:\Users\<usuario>\...`) e o slug do GitHub num repositório que `MEMORY.md` declara público.
- Os números são internamente inconsistentes: +1.662 / 17.733 caracteres numa seção e 1.746 / 17.817 em outra.

**Sugestão:** usar `~/.agents` em vez de paths absolutos e reconciliar os totais.

### B6 — BAIXA — Cabeçalho desatualizado na `constitution.md`
**Problema:** o cabeçalho ainda diz "Moves to `.specify/memory/constitution.md` when Spec Kit is initialized", mas o arquivo já está lá.

**Sugestão:** atualizar a frase.

---

## (2) Escalabilidade 144/240/480
- **E2E real:** 144, 240 e 480 têm compilação, reabertura e gates.
- **Sem gate real:** 120, 168, 200 e 220 só têm métricas do gerador, que em parte são tautológicas (A3).
- **480 aprovado só em HARD:** o tamanho passa nos gates HARD, mas a densidade fica fora do `diagnostic_ranges` e não há justificativa de 480 (M4).
- **Fora de 240:** a geometria do verificador diverge da gerada (A7).
- **Todos os tamanhos:** a conectividade não testa vaus (A1).

## (3) Promoção atômica ADR-11
O mecanismo central está correto: candidato no mesmo diretório, `os.replace`, recusa quando `rt01_pass is None` e o teste do sentinela. Faltam três coisas:
- Integridade do manifesto em falha e em debug (A2).
- Tratamento de exceções e de arquivo bloqueado (M6).
- `input_hash` reprodutível (M5).

## (4) `static_gates.py` e cumprimento de `docs/07`
- **Cobertura:** os gates exigidos existem e devolvem `COBERTURA_INDISPONIVEL` quando falta evidência, como o doc pede.
- **Defeitos de correção:** shallows tratados como água (A1), ID de efeito 9 (A5), paridade textual (A4) e geometria paralela (A7).
- **Independência:** footprints compartilhados com o gerador (M1/M3).
- **Pendências do plano:** veja M2, M7 e M8.

## O que não pude verificar
- A lista literal dos 8 achados ALTA da R1.
- De onde vieram `overlap_count`, `bfs_connected` e `invalid_*` na medição informada: do `report.l3_metrics` reaberto ou do `map_manifest` do gerador.
- Se o rio de fato toca as bordas no `.npz` gerado.
- Se `PlayerDataTwo.ai_files[].ai_per_file_text` é carregado pelo jogo e se `DIFFICULTY-EASY`/`EXTREME` são reconhecidos em runtime.
- Footprints reais no editor.
- Determinismo byte a byte do `.aoe2scenario`.
- A existência de `test_ciro_ii_manifest_matches_schema` (chamado em `__main__`, mas fora do diff).

VEREDITO: REPROVAR
