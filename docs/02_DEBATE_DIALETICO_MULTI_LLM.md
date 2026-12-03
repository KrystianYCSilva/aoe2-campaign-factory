# 02 — Debate Dialético Multi-LLM e Triagem Crítica (Proposta v0.1 → Arquitetura v0.2)

> **Conclusão Executiva (Estrutura Piramidal):**  
> O confronto dialético entre a **Proposta Arquitetural v0.1** (Tese) e as revisões independentes de **Codex (`gpt-6.2-sol`)** e **Claude (`claude-opus-5-5`)** convergiu em um diagnóstico claro: a v0.1 acertou nos defeitos empíricos de R1, mas sofreu simultaneamente de **superengenharia nos gates estéticos/esquemas** e **subengenharia na semântica de missão, invariantes de reabertura binária e direitos autorais**. A síntese **v0.2** adota uma arquitetura em **dois trilhos** (Compilador com IR Tipada para *Greenfield* × Reparador Transacional / *Strangler* por subsistema para *Reparo*), rebaixa métricas estéticas para orçamentos **SOFT com waivers**, substitui o contrato rígido `1:1` por **Beat Graph + Mission Card**, institui o **Gate de Round-Trip** obrigatório e estabelece **portabilidade honesta em dois níveis** para as skills.

---

## 1. Registro Metodológico das Consultas (R2)

Seguindo a skill `C:\Users\kryst\.agents\skills\multi-llm-cli-delegation\SKILL.md` e a máquina local (`gpt-6.2-sol` e `claude-opus-5-5`), ambos os modelos foram acionados em modo estritamente **read-only / `plan`** sobre prompts autocontidos com todas as evidências de R1:

| Agente / Modelo | Modo & Comando Exato | Prompt de Entrada | Saída Gerada | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Codex (`gpt-6.2-sol`)** | `-Mode read` (`codex exec -s read-only --skip-git-repo-check --ephemeral`) via `pwsh -NoProfile -File C:\Users\kryst\.agents\scripts\llm-call.ps1 -Cli codex -Model gpt-6.2-sol -Repo "C:\Users\kryst\teamwork_projects\aoe2_campaign_factory" -Mode read -TimeoutSec 300` | `_r2_prompts/codex_plan_review.md` (`13.268 B`) | `_r2_outputs/codex_plan_review_out.md` (`21.967 B`, `101` linhas) | `exit=0` (132s) |
| **Claude (`claude-opus-5-5`)** | `--permission-mode plan` direto via `claude -p --permission-mode plan --output-format text --model claude-opus-5-5` (stdin UTF-8, `WorkingDirectory` em `aoe2_campaign_factory`) | `_r2_prompts/claude_plan_review.md` (`14.319 B`) | `_r2_outputs/claude_plan_review_out.md` (`16.316 B`, `132` linhas) | `exit=0` |

**Escopo e limitações declaradas pelos modelos:** Nenhum dos dois modelos executou comandos de escrita, alterou arquivos ou rodou cenários no jogo; ambos basearam suas críticas exclusivamente nas evidências de R1 fornecidas e na Proposta v0.1. Todas as hipóteses técnicas levantadas por eles foram confrontadas com os fatos verificados em R1 e, quando necessário, checadas empiricamente no `AoE2ScenarioParser 0.9.1` antes de serem aceitas.

---

## 2. Tese (v0.1) vs. Antítese A (Codex) vs. Antítese B (Claude)

| Eixo de Debate | Tese (Proposta v0.1) | Antítese A — Codex (`gpt-6.2-sol`) | Antítese B — Claude (`claude-opus-5-5`) |
| :--- | :--- | :--- | :--- |
| **Veredito Geral** | Esteira única YAML + `.npz` + `AoE2ScenarioParser 0.9.1` (`1.59/5.0`) + gates `L3/L4/G5` bloqueantes. | Aproveitável para geração, mas **não autoriza reparo publicável** sem round-trip qualificado e contratos de preservação. | Acerta no diagnóstico, mas **cobra gosto estético como bug** e ignora design de missão/ritmo e softlock por dependência. |
| **Schemas & Artefatos** | Múltiplos YAMLs (`research_dossier`, `campaign_plan`, `scenario_spec`, `repair_patch_spec`) + `.npz` + `.aoe2scenario` na E3. | Excesso de schemas YAML multiplica versões/migrações; `campaign_plan` + `scenario_spec` podem ser partes de um contrato único; conversão bidirecional total amplia perda no reparo. | YAMLs engessam *sandbox/roleplay* se ditarem roteiro linear; `research_dossier` com `bbox lat/lon` não deve ser obrigatório em cenários dramatizados. |
| **Contrato Objetivo ↔ Trigger** | Paridade `1:1` (`objective_count == mapped_trigger_contracts`). | Um objetivo pode depender de vários triggers e um trigger servir a vários objetivos; usar chave estável + papéis (ativação, progresso, conclusão, falha, apresentação). | `1:1` quebra *sandbox/roleplay* (estilo *Jadwiga*/*Kotyan*); substituir por **Beat Graph** + contrato rígido nos desfechos e dependências. |
| **Reparo vs. Migração (`1.53/1.54 → 1.59`)** | Extrair para YAML/patch e gravar em `1.59/5.0` via subprocesso isolado. | **Separar reparo de migração.** Não tratar gravação em `1.59/5.0` como parte normal do reparo; exigir diff semântico pós-reabertura e preservação de `unit_reference_id`, slots de triggers, `AREA_*` e bytes de `~*.per`. | **Gate de Round-Trip** obrigatório antes de mexer; abaixo de ~15% defeitos → patch cirúrgico; estruturais (`KoD`) → *Strangler* por subsistema; >40% ou round-trip falho → reconstruir limpo. |
| **Terreno, DEM & Caos** | DEM + Natural Earth + gates rígidos (`layer 15–50%`, `elev_0 <= 65%`, Spearman DEM). | Medir naturalidade por segmentos retos máximos, autocorrelação multiescala e associação por bioma; validar BFS com footprints e diagonais; `15k–20k` é orçamento inicial em `480×480`. | DEM é inspiração/máscara, nunca critério de aceite; rebaixar estética para orçamento **SOFT com `waivers.yaml`**; construir **Esqueleto Tático → Campo de Distância → Caos**. |
| **Gates `L4` e `G5`** | `L4-01..L4-10` binários + simulação simbólica completa em `G5`. | Gates precisam distinguir **Violação Demonstrada / Suspeita / Cobertura Indisponível**; `L4-03` por nome `"DEFEAT"` e `L4-04` sem entradas XS/co-op geram falsos positivos; `L4-08` precisa validar footprint inteiro. | Trocar simulação simbólica por **análise estática** (alcançabilidade, def-use, beats sem saída); adicionar **`L4-11` (anti-softlock por dependência)**; usar **Build Debug vs Release**. |
| **Portabilidade R5 & GitHub** | Fonte canônica em `~/.agents/skills/` alimentada por enums + export web. | Viável gerar tabelas/schemas no build, separando enum exposto de comportamento na engine; sincronização com `~/.agents/skills/` só via branch versionada. | **Inverter fonte canônica para o repo** (`.agents/skills/`); não fingir paridade CLI/Web (Web = Design em Nível 1; CLI = Build/Parser em Nível 2); **proibir binários de terceiros no repo público**. |

---

## 3. Triagem Crítica Ponto a Ponto (Aceito, Ajustado, Descartado e Alucinações)

### 3.1. Pontos ACEITOS (Convergência Codex + Claude)
1. **Separação entre Bugs (HARD) e Estética (SOFT + `waivers.yaml`):** Quebra de vitória, loops desregulados, softlocks e perda de IDs bloqueiam publicação; `layer %`, `elev_0 %` e aderência DEM tornam-se orçamentos por perfil de bioma com justificativa explícita em `waivers.yaml`.
2. **Substituição do `1:1 objective ↔ trigger` por Beat Graph:** Permite tanto missões lineares quanto *sandbox/roleplay* (*Kotyan*, *Jadwiga*), mantendo contratos rígidos nos desfechos (vitória/derrota) e nas dependências críticas.
3. **Gate de Round-Trip + Separação entre Reparo e Migração:** Nenhum cenário legado (`1.53`/`1.54`) é patchado sem antes provar round-trip sem alterações com diff semântico zero na versão suportada; migração para `1.59` é operação separada com auditoria própria.
4. **Invariantes de Identidade no Reparo:** Triggers obsoletos **não são deletados fisicamente** durante patches cirúrgicos (são neutralizados: `enabled=0`, prefixo `[DEPRECATED]`, efeitos esvaziados) para não deslocar índices de `ACTIVATE_TRIGGER`; `unit_reference_id` existentes permanecem imutáveis.
5. **Máscara Contratual na E3 (Modo Reparo):** Derivada do audit (`AREA_X1/Y1/X2/Y2`, destinos de `TASK_OBJECT`/`PATROL`, footprints + margem, unidades referenciadas e clusters manuais); E3 em modo reparo só atua em `layer` e decoração sem colisão fora da máscara, validada por diff de BFS.
6. **Análise Estática Realista no G5 + Fixtures Humanas Curtas:** Substitui a promessa irreal de "simulação simbólica completa da engine" por análise estática de alcançabilidade/def-use/economia + fixtures sintéticas curtas (~2 min) rodadas pelo humano.
7. **Portabilidade Honesta em Dois Níveis + Fonte Canônica no Repo:** Nível 1 (Design, CLI + Web) × Nível 2 (Compilação/Parser, CLI-only); fonte canônica dentro do repositório GitHub `.agents/skills/`, respeitando `BOUNDARY.md` (sem sync automático gravando em `~/.agents/skills/`).
8. **Determinismo e Manifesto de Build:** Hashes dos insumos, versões do schema/parser/jogo, semente pseudoaleatória separada por componente (relevo vs. vegetação) e comparação semântica canônica de `.npz` (`allow_pickle=False`).
9. **Arquitetura Dual-Track (Alt A Codex + Alt B/D Claude):** **Compilador com IR Tipada** para *Greenfield* e **Reparador Transacional / Strangler** para *Reparo*, compartilhando o **Verificador Estático** e a suíte de regressão.

### 3.2. Pontos ACEITOS (Contribuições Únicas)
- **Do Claude (`claude-opus-5-5`):**
  1. **Mission Card (1 página/cenário na E2)** + linha do tempo de ritmo por dificuldade (tempo ao 1.º ataque, tamanho de onda, janela econômica);
  2. **Gate HARD `L4-11` (Anti-Softlock por Dependência):** toda unidade/edifício exigido por objetivo deve ter trigger de falha/derrota ao morrer/ser destruído ou invulnerabilidade explícita;
  3. **Ordem de geração invertida na E3:** *Esqueleto Tático → Campo de Distância → Caos Orgânico* (separando caos visual grátis de caos colidível);
  4. **Build `debug` vs `release`:** `debug` injeta telemetria `xsChatData` e saltos de beat para crivo em 20–40 min; `release` exige gate HARD de zero resíduos de debug;
  5. **Governança de Direitos Autorais:** zero binários de terceiros (*KoD*, *Apranik*, *Cyrus*, Steam) no repositório GitHub público (apenas métricas, relatórios e fixtures sintéticas);
  6. **Canária de Patch:** cenário-sentinela reaberto/regravado a cada atualização do AoE2 DE comparando enums contra snapshot versionado;
  7. **Alerta de Enum `DifficultyLevel` invertido:** *Verificado empiricamente* na sequência no `AoE2ScenarioParser 0.9.1`: `EASIEST = 4`, `STANDARD = 3`, `MODERATE = 2`, `HARD = 1`, `HARDEST = 0`, `EXTREME = -1`. Gates e compilador **devem** usar nomes de enum, nunca inteiros literais.
- **Do Codex (`gpt-6.2-sol`):**
  1. **Taxonomia Tripartida de Gates:** distinguir `VIOLAÇÃO DEMONSTRADA`, `SUSPEITA` e `COBERTURA INDISPONÍVEL` (cobertura indisponível em gate obrigatório impede publicação);
  2. **Fusão Pragmática de Schemas:** consolidar `campaign_plan` e `scenario_spec` em um contrato unificado (`campaign_manifest.yaml`) para evitar proliferação de arquivos/migrações;
  3. **Preservação Byte-a-Byte de `~*.per` Legados:** não exigir UTF-8 em scripts legados não editados (só em arquivos novos); bloquear edição se decodificação for ambígua;
  4. **Refinamentos Cirúrgicos de `L4-01..L4-10`:**
     - `L4-01`: checar limites/frequência de efeitos recorrentes, não apenas ausência de `TIMER`;
     - `L4-03`: julgar beneficiário + condição terminal por contrato, não pelo nome `"DEFEAT"`;
     - `L4-04`: computar alcançabilidade a partir de raízes declaradas (incluindo entradas XS/co-op);
     - `L4-08`: validar matriz `classe × terreno` no **footprint inteiro**, não apenas na âncora;
     - `L4-09`: validar domínio por `(versão, campo)` e reabrir para comparar (`196608` como caso de regressão);
     - `L4-10`: separar vínculo IA/slot/arquivo de política de orçamento de objetos;
  5. **Separação entre Dívida Preexistente e Regressão Introduzida** no modo reparo;
  6. **Métricas Anti-Grade Quantitativas:** comprimento máximo/P95 de segmentos ortogonais alinhados, autocorrelação multiescala e associação terreno–elevação por bioma.

### 3.3. Pontos AJUSTADOS na Síntese
- **Exportação de Mapa Base na E3:** O Codex recomendou adiar a emissão do `.aoe2scenario` até E4 para reduzir superfície de perda; porém, a Etapa 3 definida pelo usuário exige gerar e inspecionar mapas base sem edificações/unidades. **Síntese v0.2:** o artefato canônico da E3 é o **`.npz` + `map_manifest.yaml`** (consumido pela E4 em emissão única), acompanhado de uma **exportação unidirecional de preview `.aoe2scenario` (base-only)** para abertura no Editor do AoE2 DE — sem round-trip de volta do preview para a E4.

### 3.4. Pontos DESCARTADOS da Proposta v0.1
- Contrato `1:1 objective ↔ trigger_contract`;
- Bloqueio HARD sobre `layer %`, `elev_0 %` e Spearman DEM;
- Simulação simbólica completa do motor em `G5`;
- Conversão bidirecional do cenário inteiro para YAML/`.npz` no reparo;
- Migração automática `1.53/1.54 → 1.59` embutida como padrão do reparo;
- Sincronização automática escrevendo diretamente em `~/.agents/skills/`.

### 3.5. Imprecisões e Alucinações Filtradas
| Fonte | Afirmação Auditada | Veredito da Triagem | Correção Baseada em Evidência (R1) |
| :--- | :--- | :--- | :--- |
| **Claude (`claude-opus-5-5`)** | *"KoD 2 e 5 trocados: isso é corrigido no empacotamento (`info.json`), usando o original CN como referência."* (linha 70) | **Imprecisão factual filtrada.** | `info.json` contém apenas metadados/descrição da modificação na oficina Steam. A ordem real jogável dos capítulos é definida pela tabela de capítulos do contêiner binário `.aoe2campaign` e pelos arquivos `Kings of Destruction.json` / `*_layout.json`. A correção exige manifesto canônico verificado contra o `.aoe2campaign` (`G5-02`). |
| **Claude (`claude-opus-5-5`)** | *"Pelo que lembro (confirmar no enum do parser), o `DIFFICULTY_LEVEL` do DE usa valores invertidos..."* (linha 27) | **Hipótese de memória confirmada empiricamente.** | Consultado diretamente em `AoE2ScenarioParser 0.9.1`: `DifficultyLevel.EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`. Regra promovida a invariante verificado. |
| **Codex & Claude** | Limitações declaradas de ambiente (`não executei código nem testei in-game`). | **Transparente (não é alucinação).** | Todos os contratos de escrita em `1.59/5.0` e comportamento in-game permanecem marcados para validação prática na Fase 1/2 da futura implementação. |

---

## 4. Decisões Arquiteturais Consolidadas (ADRs para a Especificação v0.2)

- **ADR-01 (Dual-Track):** Geração *Greenfield* usa **Compilador com IR Tipada** (emissão única na E4); *Reparo* usa **Reparador Transacional / Strangler** sobre o binário original após **Gate de Round-Trip**.
- **ADR-02 (Gates HARD vs. SOFT):** Bugs lógicos/estruturais bloqueiam (`HARD`); metas estéticas usam orçamentos `SOFT` por bioma com `waivers.yaml` e taxonomia tripartida (`VIOLAÇÃO` / `SUSPEITA` / `COBERTURA INDISPONÍVEL`).
- **ADR-03 (Design de Missão):** E2 exige **Mission Card** + **Beat Graph** + linha do tempo de ritmo por `DifficultyLevel` (sempre por enum, nunca literal).
- **ADR-04 (Esqueleto Tático Primeiro):** E3 constrói *Esqueleto Tático → Campo de Distância → Caos Visual Grátis / Caos Colidível Orçamentado*, com `.npz` canônico e preview `.aoe2scenario` unidirecional.
- **ADR-05 (Máscara Contratual no Reparo):** E3 em reparo é restrita a `layer`/decoração não-colidível fora da máscara derivada de `AREA_*`, `PATROL`/`TASK_OBJECT`, footprints e unidades referenciadas, com diff de BFS.
- **ADR-06 (Preservação de Identidade):** Triggers obsoletos são neutralizados (`[DEPRECATED]`, `enabled=0`, efeitos vazios) e `unit_reference_id` existentes nunca são renumerados em patch cirúrgico.
- **ADR-07 (Fronteira Trigger × `.per` × XS):** Triggers = UI/beats/eventos visíveis; `.per` = economia/raides/composição autônoma via `#load-if-defined DIFFICULTY-*` + ponte `event-detected`/`set-signal`; XS = contadores/fórmulas/spawns sob whitelist estática.
- **ADR-08 (Isolamento & Canária):** Subprocesso descartável por `(arquivo, versão)` + canária de patch com snapshot de enums a cada update do jogo.
- **ADR-09 (Debug vs. Release & Crivo 20–40 min):** Build `debug` inclui `xsChatData` e saltos de beat; build `release` bloqueia qualquer resíduo de debug; humano foca em diversão, ritmo e justiça via Cartão de Playtest derivado do diff.
- **ADR-10 (Skills em 2 Níveis & Repo Limpo):** Fonte canônica em `.agents/skills/` no repositório GitHub (Nível 1 portátil Web+CLI; Nível 2 CLI-only), anexos gerados de enums no build e **zero binários de terceiros** no Git.
