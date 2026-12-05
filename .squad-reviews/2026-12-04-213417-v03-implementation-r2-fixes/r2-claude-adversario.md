# Revisão adversarial — Rodada 2 (fechamento)

Não rodei comandos nem li o disco. Tudo abaixo vem do diff e dos arquivos anexados ao prompt. Os anexos não trazem numeração de linha, então cito `arquivo` + função ou seção. As medições informadas (49 passed; 240×240 promovido; L3-H3 PASS em 144/240/480) foram aceitas como dado.

## Verificação das correções 1–9

| # | Status | Evidência | Resíduo |
|---|---|---|---|
| 1 | **CONFIRMADO** | Em `enum_snapshot_0.9.1.json`, `SHALLOW_WALKABLE_IDS` tem 8 IDs e `WATER_IMPASSABLE_IDS` tem 14; a união dá os 22 de `WATER_TERRAIN_IDS`. Em `static_gates.py::_evaluate_l3_gates`, L3-H2 usa `water_ids` (a união), enquanto L3-H_OVERLAP e L3-H3 usam `impassable_water_ids`. `biome.py::generate_base_map` passa `impassable_water_mask` ao BFS. `worker.py::op_canary` deriva os três conjuntos. Prova indireta de que o vau é andável: L3-H3 agora restringe a BFS à faixa do corredor, e `west_pass_north` cruza o rio no waypoint `[0.226,0.393]`, que é a posição de `kur_west_ford`. Mesmo assim, deu PASS. | Não existe teste positivo explícito do tipo "vau SHALLOWS=4 dentro da faixa → PASS". O caso negativo existe (`test_r2_fixes…`, coluna `terr=1`). |
| 2 | **CONFIRMADO** | `static_gates.py::_build_diplomacy_snapshots` e o bloco L4-DIPLOMACY usam `type == 1`. O snapshot traz `CHANGE_DIPLOMACY: 1`. A fixture em `test_verifier_v03.py` foi corrigida para `"type": 1`. | O ID continua literal no código, em vez de ser lido do snapshot (baixa). |
| 3 | **CONFIRMADO, com ressalva** | Em `emitter.py::compile_scenario`, há retorno antecipado quando o build é release e `audit_scope != "greenfield_strict"`. O manifesto candidato `build_manifest.<mode>.<hash[:12]>.json` é sempre gravado via tmp + `os.replace`. `build_manifest.json` só é gravado se `promoted and build_mode == "release"`. O staging recebe `uuid` no nome e há `try/finally` com limpeza do candidato. | Quando o chamador passa `manifest_output_path`, o manifesto é gravado **mesmo sem promoção**, o que contorna a regra declarada (média). |
| 4 | **PARCIAL** | `static_gates.py::_pad_geom` importa `resolve_pad_box` e `resolve_scale_policy` de `skeleton.py`. | Ver achado A1: o verificador chama `resolve_scale_policy(map_spec, width)` **sem `profile`**, e só os pads foram unificados. |
| 5 | **CONFIRMADO, com ressalvas** | **RT-01:** `worker.py::_build_audit_dict` inclui `rotation` e `initial_animation_frame` em `units_detail`, e esse conteúdo entra em `units_detail_hash`, que está em `compare_keys`. **Tag protegida:** `emitter.py` falha com `missing_protected`. **Sidecar:** `_load_reopened_npz` valida o shape contra `audit.map_size`, rejeita shape vazio e confere que os três arrays têm o mesmo shape. **L3-H3:** usa `band_mask` por corredor e acrescenta `human_cannot_reach_fortified_exterior`. **L4-11:** exige trigger alcançável com efeito terminal, inclusive via `ACTIVATE_TRIGGER`. | O conjunto de efeitos aceitos como terminais em L4-11 é frouxo (A2). A faixa de L3-H3 não acompanha o wobble real (A3). |
| 6 | **CONFIRMADO no gerador; o gate continua textual** | `ai_per.py::generate_medes_per_script` tem regras `(population < AI-POP-CAP)` com `train villager/knight/cavalry-archer/spearman`. O ataque agora é estrangulado por `enable-timer 1 90` e pelo goal 2. | L4-MANIFEST_PARITY continua só procurando `defconst AI-POP-CAP N`. Não verifica uso e não confere `wave_size_scale` (média). Não existe regra de construção, então `can-train knight` depende de haver estábulo no plano de assentamento, o que não consegui verificar. |
| 7 | **CONFIRMADO, com ressalva** | `docs/09` usa `~/.agents\...` e não tem mais caminhos `C:\Users\...`. | Os totais continuam inconsistentes. A §1 diz +1.662 → 17.733; a §2 diz 1.746 → 17.817. Somando a tabela da §2 (210+225+217+216+218+222+220+218) dá 1.746, então a §1 está desatualizada (baixa). |
| 8 | **CONFIRMADO, com regressões latentes** | `skeleton.py::_anchor_barrier_endpoints` estende cada ponta até no máximo `ceil(0.06·w)`, parando em `corridor_mask | pad_mask | pure_river_mask` ou na borda. Se não encontra âncora, mantém a ponta original. Depois, `b_mask` subtrai corredor, pad, vau e rio. O teste `test_barrier_endpoints_anchor_to_corridor_pad_river_or_edge` cobre 144, 240 e 480. | Ver A3–A6. |
| 9 | **CONFIRMADO** | `runner.py::_invoke_worker` e o `subprocess.run` de `emitter.py::compile_scenario` passam `env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}` junto com `encoding="utf-8"`. A Canary também passa por `_invoke_worker`. | — |

## Achados

### A1 — MÉDIA — A geometria compartilhada só vale para `montanha_passo`
**Onde:** `static_gates.py::_pad_geom` e `skeleton.py::resolve_scale_policy` / `resolve_pad_box`.

**Problema:**
- O gerador chama `build_skeleton_from_spec(spec, w, h, profile)`, mas o verificador chama `resolve_scale_policy(map_spec, width)` sem `profile`.
- Os valores `pad_min`, `pad_max` e `city_pad` caem nos defaults `[14,12]`, `[28,24]` e `[22,18]`. Esses defaults coincidem por acaso com `montanha_passo`.
- Nos outros perfis, gerador e verificador divergem:
  - `cerco_urbano`: `pad_min [16,12]`, `pad_max [30,26]`, `city_pad [24,18]`;
  - `costeiro_naval`, `planicie_estepe` e `vale_fluvial_oasis`: `city_pad [20,18]`.
- Isso afeta pads sem `width_tiles`, que é o caso de Anshan e Ecbatana.
- A partir da Fase 4 (`ciro_04_babilonia` em `cerco_urbano`), entrada de pad, caixa do anel fortificado e `pad_box_mask` vão divergir do mapa emitido.
- O teste de regressão também chama `build_skeleton_from_spec` sem `profile`.

**Sugestão:** carregar o perfil em `verify_scenario_audit` a partir de `map_spec.biome_profile`, ou persistir no sidecar `.npz` as caixas resolvidas dos pads. Acrescentar um teste com um bioma diferente de `montanha_passo`.

### A2 — MÉDIA — L4-11 aceita efeitos que não são falha terminal
**Onde:** `static_gates.py`, bloco L4-11, conjunto `terminal_effect_names`.

**Problema:**
- `KILL_OBJECT`, `REMOVE_OBJECT` e `CHANGE_OWNERSHIP` não encerram a missão.
- `DECLARE_VICTORY` é aceito para **qualquer** `source_player`, inclusive o P1. Uma guarda que declare vitória do P1 quando o herói morre passa em L4-11. L4-03 só pega esse caso se o nome do trigger contiver DEFEAT, DERROTA ou LOSS.

**Sugestão:** considerar terminal apenas `DECLARE_VICTORY` com `source_player` diferente do dono da entidade protegida, ou uma derrota explícita do P1. Acrescentar um teste negativo com `KILL_OBJECT` e outro com `DECLARE_VICTORY(source_player=1)`.

### A3 — MÉDIA — A extensão das pontas não é amostrada pela checagem de selamento, e a faixa do corredor não acompanha o wobble
**Onde:**
- `static_gates.py`, bloco "Barrier sealing": as amostras usam os waypoints **declarados**, com `k in 1..n-1` e `strip_half = ceil(half_w + 6)`, que dá 9;
- `static_gates.py`, `band_rad = width_tiles/2 + 4` sobre polilinha reta;
- `skeleton.py::build_skeleton_from_spec`, onde `wobble = wobble_amp·scale_ratio`, limitado a `0.08·w`.

**Problema:**
- A extensão chega a 15 tiles em 240 e a 29 em 480. Um vazamento no ponto de junção entre a ponta estendida e o corredor fica fora da bbox de ±9 em torno da última amostra. Ou seja, o tipo de defeito que motivou o item 8 voltaria a passar sem detecção.
- O teste de regressão só confere que a ponta encosta numa âncora (vizinhança 3×3). Não confere que não há passagem.
- Em 480, o wobble de `east_pass_climb` e `south_valley_road` vale cerca de 8–9 tiles. A faixa usada na BFS tem raio 8,5 sobre uma linha reta. Com outra semente ou outro spec, isso pode gerar FAIL falso em L3-H3.

**Sugestão:**
- Persistir no sidecar a `polyline_pts` estendida e o `corridor_mask` real, e verificar o selamento sobre eles.
- Amostrar também os segmentos estendidos.
- Acrescentar um teste negativo em que a ponta estendida deixa uma fresta de 1 tile antes do corredor.

### A4 — MÉDIA — L3-H_BLOCKER usa a polilinha declarada, não a estendida
**Onde:**
- `static_gates.py`, bloco L3-H_BLOCKER: `anchor_mask` é gerado com `_rasterize_polyline(bar.waypoints)`;
- `biome.py::_place_gaia_ecology`, nos ramos `forest_wall` e `rock` com `use_visual_blockers`.

**Problema:**
- Nesses dois ramos, os `BLOCKER` são colocados ao longo de `_trace_4connected_chain(pts)`, ou seja, sobre a polilinha **estendida**.
- O trecho estendido pode ficar a mais de 1 tile da polilinha declarada e, no caso de `forest_wall`, não tem rocha nem falésia como âncora.
- Resultado: FAIL falso assim que uma barreira com `use_visual_blockers: true` for estendida.
- Hoje não se manifesta porque `zagros_central_ridge` usa `use_visual_blockers: false`.

**Sugestão:** usar no verificador a mesma geometria estendida (via sidecar). Também resolve A3.

### A5 — BAIXA — A barreira não exclui estrada nem trilha
**Onde:** `skeleton.py::build_skeleton_from_spec`, nas expressões de `b_mask` e da `stop_mask` de `_anchor_barrier_endpoints`.

**Problema:**
- `road_center_mask` e `trail_mask` não estão na subtração nem na `stop_mask`.
- Em Anshan não há risco, porque as estradas reutilizam a espinha do corredor (`raw_wps == spine["waypoints"]`) e ficam dentro de `corridor_mask`.
- Uma estrada declarada com waypoints próprios pode sair do corredor. A extensão então atravessaria essa estrada e poria falésia ou rocha sobre ela.

**Sugestão:** incluir `road_center_mask` na `stop_mask` e em `b_mask &= ~road_center_mask`.

### A6 — BAIXA — Pontas ancoradas ficam em elevação 0
**Onde:** `biome.py::_build_elevation`.

**Problema:** `forced_flat` inclui `dist_valley <= valley_flat`, e `elev[forced_flat] = 0` é aplicado depois do reforço da crista. Os últimos ~4 tiles de crista junto ao corredor ficam planos, mas recebem falésias e rochas. A selagem é feita pelos objetos, então a jogabilidade se mantém. É uma incoerência visual que só o playtest vai mostrar.

**Sugestão:** registrar como hipótese no Cartão de Playtest, ou aplicar uma rampa curta.

### A7 — BAIXA — A semântica de "todos os alvos" torna L3-H3 frágil
**Onde:** `static_gates.py::_bfs_corner_rule`, retorno `len(remaining) == 0`; checagem `human_cannot_reach_fortified_exterior`.

**Problema:** a checagem exige que o P1 alcance **todos** os tiles passáveis do anel externo. Basta um bolsão isolado (por exemplo, entre muro e árvore) para reprovar, mesmo com o exterior acessível. Pela intenção declarada, a pergunta deveria ser "alcança o exterior", ou seja, qualquer tile.

**Sugestão:** adicionar um modo `any_target` para essa checagem.

### A8 — BAIXA — Modo comum entre gerador e verificador
**Onde:** `static_gates.py`, que importa `terrain.skeleton` e `settlement`.

**Problema:** a mesma função de geometria (e a mesma `FOOTPRINT_TABLE`) roda nos dois lados. Um erro nela aprova nos dois. Isso corrige a divergência, mas aumenta a dependência entre gerador e gatekeeper.

**Sugestão:** manter pelo menos uma fixture de geometria com valores esperados fixos por tamanho (centro e caixa de cada pad em 144, 240 e 480).

## Pendências da R2 fora dos itens 1–9 (ainda abertas)

- **`map_size` e justificativa de 480:** o tamanho declarado no manifesto não é comparado com o binário reaberto, e o E2E em 480 usa um manifesto que declara 240 (achado alto do TL; M4).
- **`input_hash`:** inclui caminhos absolutos de `map_spec_path` e `campaign_manifest_path` e não é reprodutível (M5).
- **Métrica de exploração:** `exploration_outside_pads_pct` vale 100 quando nada é colocado. A medição de 100% em 240 não distingue "tudo fora dos pads" de "nenhum recurso".
- **Selamento e alcance de recursos:** L3-H3 não verifica a alcançabilidade dos recursos de exploração. Com a crista agora selada entre dois corredores, podem surgir bolsões; não consegui verificar isso.

## O que não pude verificar

- O `.npz` e o binário reais. Isso inclui se algum recurso ou ruína ficou num bolsão após a selagem, e o footprint real de `CLIFF_*` e `ROCK_*` (que podem invadir o corredor se ocuparem mais de 1×1).
- Os triggers de guarda de `ciro_01` (o diff está cortado nesse trecho), a existência de estábulo para `can-train knight` e o carregamento do `.per` em runtime.

## Conclusão

Os nove itens foram aplicados e as evidências do diff batem com o que foi declarado. A correção 8 resolve o vazamento demonstrado. Não encontrei regressão que reprove `ciro_01_anshan` em 144, 240 ou 480.

Ficam quatro ajustes médios, que precisam fechar antes da Fase 4:
- **A1:** perfil ausente no verificador;
- **A2:** L4-11 frouxo;
- **A3 e A4:** o verificador não vê a geometria estendida nem o corredor real.

VEREDITO: APROVAR COM AJUSTES
