# 03 — Especificação da Esteira de Automação em 5 Etapas (Arquitetura v0.2)

> **Resumo Executivo:**  
> A fábrica **v0.2** opera em **arquitetura de dois trilhos** sobre uma infraestrutura compartilhada: **Trilho A (Geração Greenfield)** compila contratos semânticos e matrizes `.npz` por meio de uma **Representação Intermediária (IR) tipada** em emissão binária única na Etapa 4; **Trilho B (Reparo e Rebalanceamento)** opera por **patches transacionais ou padrão *Strangler* por subsistema** sobre cenários existentes, condicionado a um **Gate de Round-Trip** prévio e à preservação de identidade (`unit_reference_id`, slots de triggers, bytes de `~*.per` e máscara espacial). Ambas convergem em um **Verificador Estático + QA Automatizado + Crivo Humano em 20–40 min**.

---

## 1. Visão Geral da Arquitetura v0.2

```mermaid
flowchart TD
    subgraph Infra["Infraestrutura Comum (Subprocesso Isolado + Verificador Estático + Canária de Patch)"]
        RT["Gate de Round-Trip & Matriz de Capacidades por Versão"]
        VS["Verificador Estático (BFS, Grafo Triggers/XS, Def-Use, Enums)"]
    end

    subgraph TrilhoA["Trilho A: Geração Greenfield (Compilador IR Tipada)"]
        E1A["E1: Levantamento Histórico-Geográfico -> research_dossier.md"]
        E2A["E2: Mission Card + Beat Graph + campaign_manifest.yaml"]
        E3A["E3: Mapa Base (Esqueleto Tático -> Caos) -> .npz + Preview .aoe2scenario"]
        E4A["E4: Compilador IR -> .aoe2scenario (1.59/5.0) + .per + XS + .aoe2campaign [Debug/Release]"]
        E1A --> E2A --> E3A --> E4A
    end

    subgraph TrilhoB["Trilho B: Reparo e Rebalanceamento (Transacional / Strangler)"]
        E1B["E1: Auditoria Isolada -> scenario_audit.yaml + Grafo Refs + Máscara"]
        E2B["E2: repair_patch_spec.yaml (Cirúrgico <=15% | Strangler | Reconstruir >40%)"]
        E3B["E3: Polimento Restrito (Layer/Decor fora da Máscara + Diff BFS)"]
        E4B["E4: Patcher Transacional (Preserva IDs/Slots/[DEPRECATED]) -> Staging + Reabertura"]
        E1B --> E2B --> E3B --> E4B
    end

    E4A --> E5["E5: Gates G5 + Fixtures Curtas (~2 min) + Crivo Humano (20-40 min) -> playtest_report.yaml"]
    E4B --> E5
    E5 -->|"Ajuste de ritmo/balanceamento"| E2A
    E5 -->|"Ajuste de patch"| E2B
```

### Princípios Transversais de Determinismo e Reprodutibilidade
- **Manifesto de Build:** Toda saída registra hash SHA-256 dos insumos, versão do schema, versão do `AoE2ScenarioParser`, snapshot de enums do patch do AoE2 DE, perfil de regras e **semente pseudoaleatória separada por componente** (`seed_relief`, `seed_hydro`, `seed_biome`, `seed_groves`) — permitindo alterar vegetação sem deslocar relevo.
- **Staging e Rollback:** O pacote inteiro é montado em diretório `staging/` mantendo entradas imutáveis. A promoção substitui a versão inteira junto com seu manifesto; rollback republica o pacote e o manifesto anteriores.
- **Comparação Semântica Canônica:** Arrays `.npz` são carregados com `allow_pickle=False` e comparados por `shape`, `dtype` e conteúdo canônico (independente de timestamps ZIP).

---

## 2. Especificação Detalhada das 5 Etapas (E1 → E5)

### Etapa 1 — Levantamento Histórico-Geográfico (Greenfield) & Auditoria Estrutural (Reparo)

| Aspecto | Trilho A — Greenfield | Trilho B — Reparo / Rebalanceamento |
| :--- | :--- | :--- |
| **Objetivo** | Traduzir história, geografia e facções em base verificada sem inventar mecânicas fora da engine. | Inventariar o binário existente sem escrita, mapear dívida técnica e qualificar capacidade do parser. |
| **Entradas** | Tema/campanha (ex.: *Ciro II*), fontes históricas/geográficas verificáveis, opcionalmente DEM/Natural Earth e catálogo de civs do patch. | `.aoe2scenario` / `.aoe2campaign`, `.per`/`.xs` associados, `info.json` e `.json`/`_layout.json`. |
| **Saídas** | **`research_dossier.md`**: narrativa legível com frontmatter estruturado contendo fatos verificáveis vs. licença dramática, cronologia, rivais/aliados mapeados a civs válidas do patch e âncoras de bioma (`bbox lat/lon` **opcional** para cenários dramatizados). | **`scenario_audit.yaml`**: hashes, versão cenário/trigger, inventário de `unit_reference_id`, grafo de triggers (`ACTIVATE`/`DEACTIVATE`, variáveis def/use, áreas `X1,Y1,X2,Y2`), `~*.per` com bytes preservados e encoding (`conhecido`/`inferido`/`desconhecido`), `layer %` e **máscara contratual**. |
| **Regras & Invariantes** | Nunca mapear facção para civilização inexistente no patch-alvo; separar claramente geografia real de abstração tática necessária. | **Execução em subprocesso isolado por arquivo/versão.** Registrar capacidade explícita por formato (`leitura`, `escrita`, `round-trip`). `1.35` e formatos sem escritor ficam marcados como *somente auditoria*. |
| **Critério de Transição** | Dossiê revisado com todas as facções vinculadas a civs válidas e biomas definidos. | **Gate de Round-Trip:** para qualquer arquivo que receberá patch, ler e regravar sem edições em subprocesso novo deve produzir diff semântico zero. Se falhar, bloqueia patch direto (exige *Strangler* com parser adequado ou reconstrução). |

---

### Etapa 2 — Planejamento de Campanha & Design de Missão

| Aspecto | Trilho A — Greenfield | Trilho B — Reparo / Rebalanceamento |
| :--- | :--- | :--- |
| **Objetivo** | Dividir o arco histórico em missões jogáveis, definir ritmo/diversão e contratar lógica/dificuldade antes de gerar terreno. | Decidir estratégia de intervenção e especificar patches determinísticos com pré-condições. |
| **Entradas** | `research_dossier.md` (e `playtest_report.yaml` em ciclos de iteração). | `scenario_audit.yaml` + relatório de violações `L3/L4/G5` + histórico de falhas reportadas. |
| **Saídas** | 1. **`campaign_manifest.yaml`** (contrato unificado substituindo `campaign_plan` + `scenario_spec` separados): ordem canônica dos capítulos, progressão de eras/tecnologias, lista de cenários (`144×144` a `240×240` padrão; `480×480` só com justificativa explícita), alocação de recursos/população, **matriz de dificuldade via enum `DifficultyLevel`** (`EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`), orçamento de objetos e **`waivers.yaml`** (justificativas de desvios SOFT).<br>2. **Mission Card (1 pág/cenário):** gancho narrativo, mecânica central, curva de tensão, **linha do tempo de ritmo por dificuldade** (tempo ao 1.º ataque, tamanho das ondas, janela econômica), condição de falha legível e recompensa narrativa.<br>3. **Beat Graph:** grafo de beats narrativos/táticos (suporta linear e *sandbox/roleplay*), com contrato rígido nos **desfechos** (vitória/derrota) e **dependências** críticas, substituindo a paridade artificial `1:1`. | **`repair_patch_spec.yaml`** declarando para cada operação: `base_hash`, identificador estável do alvo (`cenário + trigger_idx + assinatura` ou `unit_reference_id`), `valor_anterior_esperado`, `valor_desejado` e `efeitos_laterais_permitidos`.<br>**Matriz de decisão de reparo:**<br>• **Patch Cirúrgico:** defeitos localizados (`<= ~15%` dos triggers), round-trip OK, estética valiosa;<br>• **Strangler por Subsistema:** defeitos estruturais massivos (`KoD`: `91` loops, `0` dificuldade), mantendo terreno/unidades byte-a-byte e recompilando apenas a camada lógica;<br>• **Reconstrução Limpa:** round-trip falho ou `> ~40%` dos triggers corrompidos. |
| **Regras & Invariantes** | Proibido usar inteiros literais para dificuldade; todo beat obrigatório deve ter saída alcançável; todo objetivo/dependência crítica declara quem trata falha/destruição. | Proibido misturar reparo de bugs com migração de versão (`1.53/1.54 → 1.59`) na mesma operação; migração é job separado com diff semântico próprio. |
| **Critério de Transição** | `campaign_manifest.yaml` + Mission Cards + Beat Graphs validados por schema JSON/YAML, sem beats órfãos nem colisão de variáveis planejadas. | `repair_patch_spec.yaml` com todos os alvos resolvidos no `scenario_audit.yaml` e estratégia aprovada (Cirúrgico / Strangler / Reconstrução). |

---

### Etapa 3 — Criação dos Mapas Base (Gaia, Relevo, Decoração — Sem Edificações/Unidades)

| Aspecto | Trilho A — Greenfield | Trilho B — Reparo / Rebalanceamento |
| :--- | :--- | :--- |
| **Objetivo** | Produzir terreno natural, jogável e legível seguindo **Esqueleto Tático Primeiro → Campo de Distância → Caos Orgânico** (detalhado no Documento 04). | Enriquecer estética (`layer`, transições, flora não-colidível) ou corrigir gargalos bloqueados sem quebrar lógica nem trabalho manual do autor. |
| **Entradas** | `campaign_manifest.yaml` (dimensões, perfil de bioma, pads de base/cidade, corredores e gargalos), opcionalmente DEM/Natural Earth como camada de inspiração/máscara. | Binário original + `scenario_audit.yaml` + `repair_patch_spec.yaml`. |
| **Saídas** | 1. **`.npz` canônico** (`allow_pickle=False`): `elevation` (`uint8 [0..16]`), `terrain_id` (`int16`), `layer` (`int16 [-1 \| TerrainId]`), `tactical_skeleton_mask`, `water_mask`, `ford_mask`, `distance_field` (`float32`), `gaia_plan` estruturado (incluindo `CLIFF_*` com `rotation` e `frame`).<br>2. **`map_manifest.yaml`** (hashes, seeds por componente, métricas L3).<br>3. **Preview `.aoe2scenario` (somente-base, unidirecional):** exportado para inspeção visual no Editor do AoE2 DE (sem round-trip de volta para E4). | **Máscara Contratual** (união de todos os `AREA_X1/Y1/X2/Y2`, destinos de `TASK_OBJECT`/`PATROL`, footprints de edifícios + margem, unidades referenciadas e clusters manuais de alta densidade) + patch de terreno aplicado **somente no complemento da máscara** (apenas `layer` e eye-candy sem colisão, salvo exceção explícita no `repair_patch_spec.yaml`). |
| **Regras & Invariantes** | `0/N` degraus água–terra; `0` árvores isoladas dentro de faixas de passagem (`5–12` tiles); pads de TC/cidade planos (`20×18..24×18`); `CLIFF_*` gerados como unidades Gaia P0; zero `1776 BLOCKER` como muleta de relevo. | Proibido alterar `terrain_id` entre água e terra, alterar elevação ou inserir objetos colidíveis dentro da máscara contratual sem autorização explícita no patch. |
| **Critério de Transição** | **Gates `L3-H1..H4` (HARD)** aprovados (domínios, conectividade BFS por classe/footprint com diagonais, 0 degraus água–terra, pads livres) + orçamento **SOFT** (`layer %`, `elev_0 %`, anti-grade) aprovado ou com `waivers.yaml`. | **Diff de BFS antes vs. depois** idêntico para todas as rotas e áreas referenciadas + zero regressão nos invariantes `L3`. |

---

### Etapa 4 — Aplicação do Plano (Edificações, Unidades, Triggers, Dificuldade, `.per`, XS & Empacotamento)

#### Fronteira Objetiva entre Trigger, `.per` e XS (ADR-07)

| Camada | Quando Usar (Responsabilidade Única) | Padrão Técnico e Validação Obrigatória |
| :--- | :--- | :--- |
| **Triggers** | Tudo o que o jogador **vê ou vive**: objetivos, beats narrativos, diálogos, cinemáticas, eventos de área, condições de vitória/derrota e sinalização para IAs. | Gerados via **templates tipados** (ondas, objetivos, dificuldade) a partir da IR do Beat Graph. Uso obrigatório do enum `DifficultyLevel`. |
| **Scripts AI (`.per` / `.per2`)** | Comportamento **autônomo** de jogadores IA: alocação econômica, upgrades, composição militar, postura e ataques coordenados por dificuldade. | Blocos `#load-if-defined DIFFICULTY-*` (em UTF-8 para novos arquivos; bytes preservados em legados não editados). Sincronização com triggers via `(event-detected trigger X)` e `(set-signal X)` ou `no_move.per`/`Freeze.per` para guarnições passivas. |
| **Scripts XS (`xs_manager`)** | Contadores complexos, fórmulas de escalonamento de dificuldade, telemetria `xsChatData` (build `debug`) e lógica repetitiva que causaria explosão de triggers. | **Toda função XS deve ser declarada no manifesto** (nome, chamadores, efeitos colaterais). Lint estático barra alterações de recursos/derrota fora de *whitelist* (bloqueando armadilhas opacas como `cheattodie()`). |

#### Fluxo e Invariantes da Etapa 4
- **Entradas:** `campaign_manifest.yaml` + `.npz` + `map_manifest.yaml` (Greenfield) ou binário original + `repair_patch_spec.yaml` (Reparo).
- **Saídas:**
  - **Build `debug`:** inclui telemetria `xsChatData` (timestamps de objetivos/ondas) e triggers auxiliares de salto de beat para crivo humano rápido;
  - **Build `release`:** cenário limpo (`1.59 / 5.0` no Greenfield), pacote `.aoe2campaign` + `<campanha>.json` + `<campanha>_layout.json` + strings UTF-8 com `lock_civ: true` em cenários históricos.
- **Invariantes no Modo Reparo:**
  1. **`unit_reference_id`:** nunca limpar/recriar a coleção; IDs existentes são imutáveis; novas unidades recebem IDs acima do máximo atual.
  2. **Triggers:** em patch cirúrgico, **nunca deletar fisicamente** triggers obsoletos — neutralizá-los (`enabled=0`, prefixo `[DEPRECATED]`, esvaziar efeitos) e anexar novos triggers ao final, preservando todos os índices de `ACTIVATE_TRIGGER`/`DEACTIVATE_TRIGGER`. Deleção/compactação física só é permitida em passada dedicada com remapeamento integral e revalidação do grafo.
  3. **Reabertura Obrigatória:** Após salvar em `staging/`, **reabrir o binário em um novo subprocesso** e gerar diff semântico contra o plano/entrada antes de rodar os gates `L4`.
- **Critério de Transição:** Aprovação integral nos **Gates HARD `L4-01..L4-11`** sobre o binário reaberto.

---

### Etapa 5 — Testes Automatizados & Crivo Humano (20–40 min)

- **Parte Automatizada (Máquina):**
  1. **Verificador Estático (`G5-01..G5-05`):** alcançabilidade de `DECLARE_VICTORY` por dificuldade, grafo de ativações a partir de raízes (incluindo entradas XS/co-op), def-use de variáveis, paridade de ordem/hashes entre manifesto e `.aoe2campaign`, lint UTF-8/`<COLOR>`, auditoria anti-stall econômico e zero-debug no build `release`.
  2. **Fixtures Sintéticas Curtas (~2 min cada):** variantes mínimas de regressão geradas em `staging/` (estilo `Anshan QA 1–4`, `QA win/loss`) com condições forçadas para validar rotas críticas no jogo sem jogar 60 minutos do zero.
- **Parte Humana — Crivo em 20–40 min (O que só o humano julga):**
  - **Regra de Ouro:** *Se a máquina pode checar, o humano não checa.* O humano avalia **diversão, clareza de objetivos, ritmo, justiça percebida e imersão**.
  - **Cartão de Playtest Gerado do Diff:** lista 3–5 hipóteses focadas no que mudou (ex.: *"A onda 2 do P3 no Hard ficou injusta antes da Era dos Castelos?"*).
  - **Roteiro Estruturado:**
    1. **10–12 min às cegas** desde o início (onboarding, legibilidade visual do terreno e clareza do 1.º objetivo);
    2. **2–3 saltos de beat** usando o build `debug` para testar picos de dificuldade/clímax;
    3. **2 min de tour automático de câmera** pelos 6 pontos-chave do mapa (avaliação estética);
    4. **Formulário curto (1–5) + log `xsChatData`** copiado → convertido em `playtest_report.yaml` ligado aos IDs de beat para alimentar ajustes na E2.

---

## 3. Catálogo Consolidado de Gates v0.2

### Taxonomia Tripartida de Resultados
Todo gate emite obrigatoriamente `(regra_id, severidade, status, evidencia, localizacao, cobertura)`:
- `VIOLAÇÃO DEMONSTRADA`: prova determinística de erro → **bloqueia** se `HARD`.
- `SUSPEITA`: padrão arriscado sem prova absoluta (ex.: loop dependente de estado XS opaco) → exige revisão/teste direcionado.
- `COBERTURA INDISPONÍVEL`: o parser/analisador não conseguiu inspecionar a seção → **bloqueia publicação** em qualquer gate `HARD` obrigatório.

No **Modo Reparo**, o relatório separa explicitamente **dívida preexistente** (já presente no binário de entrada) de **regressão introduzida** (proibida em qualquer caso).

### Tabela de Gates HARD (Bloqueantes) e SOFT (Orçamento com Waivers)

| ID | Classe | Escopo | Critério Objetivo |
| :--- | :--- | :--- | :--- |
| **`RT-01`** | **HARD** | Reparo | Leitura + gravação sem alterações em subprocesso isolado produz diff semântico zero antes de qualquer patch. |
| **`L3-H1`** | **HARD** | E3 | Shapes, dtypes e domínios válidos no `.npz` (`allow_pickle=False`, `elevation 0..16`, `layer` em `-1 \| TerrainId`). |
| **`L3-H2`** | **HARD** | E3 | `0/N` contatos ortogonais água–terra com desnível no Greenfield; `0` novos degraus em áreas afetadas no Reparo. |
| **`L3-H3`** | **HARD** | E3 | Conectividade BFS (com diagonais e footprints reais) entre todas as bases, vaus e alvos de beat; `0` árvores isoladas em faixas de passagem. |
| **`L3-H4`** | **HARD** | E3 | Pads de TC/cidade livres e planos (`20×18..24×18`) + espaço para ~8 fazendas no entorno do TC. |
| **`L4-01`** | **HARD** | E4 | Zero efeitos recorrentes sem `TIMER` ou teto de estado demonstrável; sinaliza loops com término desconhecido. |
| **`L4-02`** | **HARD** | E4 | Cobertura e efeito observável por `DifficultyLevel` declarado (usando enum, nunca inteiro literal) ou `.per` com `DIFFICULTY-*`. |
| **`L4-03`** | **HARD** | E4 | Beneficiário e condição terminal (`DECLARE_VICTORY` / derrota) coerentes com o contrato terminal por modo/jogador (não apenas por nome do trigger). |
| **`L4-04`** | **HARD** | E4 | Zero triggers órfãs ou tags de teste (`TESTING`, `Trigger 0`), calculando alcançabilidade a partir de raízes + entradas declaradas de XS/co-op. |
| **`L4-05`** | **HARD** | E4 | Análise def-use de variáveis entre triggers, templates e interfaces XS (zero colisão de slot/nome, zero leitura sem escrita). |
| **`L4-06`** | **HARD** | E4 | Zero pré-condições impossíveis em passos obrigatórios (ex.: unidade/prédio indisponível na era/civ, `CHANGE_OBJECT_SPEED <= 0`). |
| **`L4-07`** | **HARD** | E4 | Cobertura do Beat Graph nos papéis obrigatórios (ativação, progresso, conclusão, falha) e consistência de parâmetros com texto no locale. |
| **`L4-08`** | **HARD** | E4 | Matriz `classe × terreno` no **footprint inteiro** (muros/edifícios terrestres fora de água, sem bloquear rotas críticas no BFS). |
| **`L4-09`** | **HARD** | E4 | Domínios de jogador por `(versão, campo)` válidos após reabertura (`starting_age` válido, `lock_civ: true` em históricos; `196608` = caso de regressão). |
| **`L4-10`** | **HARD** | E4 | Vínculo coerente de IA (`ai_script` vs. `Files`), preservação de bytes em `~*.per` não editados e teto de objetos dentro do orçamento declarado. |
| **`L4-11`** | **HARD** | E4 | **Anti-Softlock por Dependência:** toda unidade/edifício exigido por beat obrigatório tem trigger de falha/derrota ao ser destruído ou invulnerabilidade explícita. |
| **`L4-12`** | **HARD** | E4 | **Zero Debug no Release:** build `release` proíbe triggers de salto de beat, funções XS fora da whitelist e telemetria `xsChatData` de debug. |
| **`G5-01..05`** | **HARD** | E5 | Alcançabilidade de vitória/derrota (`G5-01`), paridade de ordem/hashes no `.aoe2campaign` (`G5-02`), encoding UTF-8 & tags `<COLOR>` (`G5-03`), economia sem spawner desregulado (`G5-04`) e registro de evidência de fumaça (`G5-05`). |
| **`L3-S1..S4`** | **SOFT** | E3 | Orçamentos por perfil de bioma (`layer %`, `elev_0 %`, segmentos retos máximos/P95, associação terreno–elevação, `GroveMixer`, Spearman DEM opcional); desvios exigem entrada justificada em `waivers.yaml`. |

---

## 4. Isolamento do Parser, Canária de Patch e Repositório GitHub

### Isolamento de Processo e Canária de Patch
- **Subprocesso Descartável:** Cada operação (`audit`, `roundtrip`, `compile`, `patch`, `reopen_diff`) executa em processo Python próprio com entrada imutável, diretório temporário isolado, timeout e versão do `AoE2ScenarioParser` fixada pelo roteador:
  - `1.59 / 5.0` (e leitura/round-trip qualificado `1.53–1.58`): `AoE2ScenarioParser 0.9.1`;
  - `1.54 / trigger 3.9` (ex.: `Cyrus`): leitura isolada via `0.3.5` (somente auditoria até qualificação de escrita);
  - `1.35`: diagnóstico explícito de formato não suportado.
- **Canária de Patch:** A cada atualização do AoE2 DE no Steam, um job de canária reabre e regrava um cenário-sentinela limpo e compara todos os enums (`TerrainId`, `OtherInfo`, `BuildingInfo`, `UnitInfo`, `ConditionId`, `EffectId`, `DifficultyLevel`) contra o snapshot versionado do projeto antes de liberar novos builds.

### Estrutura Futura do Repositório GitHub (`aoe2-campaign-factory`)
```text
aoe2-campaign-factory/
├── .agents/skills/              # Fonte canônica das skills (Nível 1 Web+CLI e Nível 2 CLI)
├── schemas/                     # JSON Schemas (campaign_manifest, repair_patch_spec, map_manifest, playtest_report)
├── profiles/                    # Perfis de bioma e orçamentos SOFT (estepe, zagros, vale_fluvial, cerco, naval)
├── src/                         # (Futuro) Compilador IR, gerador .npz, patcher transacional, verificador estático, CLI
├── tests/
│   ├── fixtures_synthetic/      # Cenários sintéticos mínimos autorizados (round-trip, 196608, L4-01..L4-12)
│   └── corpus_manifest.json     # Hashes e expectativas semânticas (sem binários de terceiros!)
├── exports/web/                 # Pacotes gerados para ChatGPT, Claude.ai e Gemini Gems (prosa + CSV/MD enums)
└── docs/                        # Esta especificação (01..06) e ADRs
```
- **Política Estrita de Direitos Autorais:** Binários de terceiros (`Kings of Destruction`, `Apranik`, `Cyrus`, campanhas oficiais do Steam) **nunca** entram no repositório GitHub — ficam apenas em armazenamento local autorizado para auditoria e reparo pessoal, mantendo no Git apenas métricas derivadas, relatórios e fixtures sintéticas próprias.

### Roadmap Recomendado de Implementação (Fatia Vertical)
1. **Fase 1 (Fundação & Qualificação):** Subprocesso isolado + Gate de Round-Trip + Canária de Patch + Verificador Estático (`L4-01..L4-12` + `G5-01..G5-03`).
2. **Fase 2 (MVP de Reparo Local):** Corrigir `KoD 3` localmente (vitória invertida `idx 71`, softlock `idx 153`, velocidade `-3` `idx 150`, neutralização de órfãs e injeção de `DifficultyLevel` via *Strangler* / `.per`), validando a máscara e o diff pós-reabertura.
3. **Fase 3 (Fatia Vertical Greenfield `200×200`):** 1 cenário completo da campanha de **Ciro II (Anshan/Zagros)** de ponta a ponta (E1→E5) usando *Esqueleto Tático → Caos* e build `debug`/`release` com crivo humano de 30 min.
4. **Fase 4 (Compilador IR & Codegen):** Generalizar templates de triggers, ponte `.per` (`event-detected`/`set-signal`) e empacotamento `.aoe2campaign` completo para campanhas multi-cenário.
5. **Fase 5 (Portabilidade Web & `480×480` Opcional):** Automatizar geração de `exports/web/` no CI e habilitar perfil `480×480` sob orçamento rígido de objetos/IAs.
