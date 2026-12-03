# 06 — Verificação Independente por Rubrica (Critérios de Aceitação AC1–AC5)

> **Veredito Final:** **APROVADO (PASS em todos os critérios AC1–AC5)**, com declaração explícita das fronteiras externas não testadas nesta execução somente-planejamento (crivo in-game futuro, `.aoe2campaign.gpv` criptografadas de DLC e duplicatas `-2` no painel web do `claude.ai`).

---

## 1. Auditoria Estrutural do Diretório de Entrega

Verificação executada diretamente via PowerShell sobre `C:\Users\kryst\teamwork_projects\aoe2_campaign_factory\`:

| Verificação | Resultado Observado | Status |
| :--- | :--- | :--- |
| **Arquivos de entrega principais** | `README.md` (`4.615 B`), `01_MINERACAO_E_DIAGNOSTICO.md` (`52.407 B`), `02_DEBATE_DIALETICO_MULTI_LLM.md` (`16.470 B`), `03_ESPECIFICACAO_ESTEIRA_5_ETAPAS.md` (`23.036 B`), `04_EQUILIBRIO_JOGABILIDADE_REALISMO_CAOS.md` (`12.062 B`), `05_ARQUITETURA_SKILLS_PORTAVEIS.md` (`9.994 B`) + este arquivo `06_VERIFICACAO_RUBRICA.md`. | **PASS** |
| **Ausência de código de produção e binários** | Varredura recursiva em `C:\Users\kryst\teamwork_projects\aoe2_campaign_factory\` por `.py`, `.ps1`, `.js`, `.ts`, `.sh`, `.aoe2scenario`, `.aoe2campaign`: **`Forbidden count: 0`**. | **PASS** |
| **Artefatos de evidência bruta** | `_survey_raw/` (`5` arquivos JSON/MD), `_r2_prompts/` (`2` prompts), `_r2_outputs/` (`3` arquivos de saída/meta). | **PASS** |

---

## 2. Rubrica Ponto a Ponto (AC1–AC5)

### AC1 — Escopo e Entregas no Diretório de Trabalho
- [x] **Todos os documentos salvos em `~/teamwork_projects/aoe2_campaign_factory`:** Confirmado (`README.md` e `01`–`06`).
- [x] **Zero código de produção implementado e zero `.aoe2scenario` novos gerados:** Confirmado (`Forbidden count: 0`).
- **Status AC1:** **PASS**.

### AC2 — Rastreabilidade da Mineração e do Diagnóstico (`R1`)
- [x] **6 diretórios locais minerados:** `.claude`, `.codex`, `.gemini`, `OneDrive\Documentos`, `Documents`, `Downloads` (mais `.agents`) documentados com caminhos e contagens exatas em `01_MINERACAO_E_DIAGNOSTICO.md` (Seção 1) e `_survey_raw/local_inventory_aoe2.json`.
- [x] **Avaliação crítica das 7 `aoe2-skills`:** Inspecionadas em `C:\Users\kryst\Documents\aoe2-skills\` (24 arquivos), comprovando erros fatuais (`tile.layer` `0–3` vs `-1 | TerrainId`, elevação `0–7` vs `0–16`, mito anti-cliff vs `CLIFF_DEFAULT_*` P0, IDs `OtherInfo` não verificados, bugs em `generate_mesopotamia.py`).
- [x] **32 tentativas anteriores (`Anshan*`, `Bactriana*`, `O Leao de Anshan*`, `Rascunho*`, `Sogdiana_Bactria*`):** `32/32` parseadas com `AoE2ScenarioParser 0.9.1` (`parser_status: "ok"`), com tabela cronológica e diagnóstico por ramo (Seção 4).
- [x] **Leva `gpt-6.2-sol Ultra + Gemini 4 Neon Hight`:** Auditada via `codex_session_01a22a26_digest.md`, `Downloads\*.zip` e `work\ciro\evidence\empire_persia.json` (acoplamento `1:1`, linhas retas de 87–97 tiles, Spearman DEM `-0,05..0,25`).
- [x] **Baselines oficiais, `mods\subscribed` e referências externas:** `A1_Tariq1`, `3_Saladin_1`, `K3_Kotyan_1`, `EE2_Jadwiga_1/3`, `Apranik_1/2`, `Cyrus` (via `0.3.5`), `Transoxania`, `[Co-op] PACK`, `Cartographers Maps`, `rge_campaign`, `ugc.aoe2.rocks`, `airef.github.io` (Seção 5).
- [x] **Diagnóstico `Kings of Destruction 1–5`:** `5/5` parseados em profundidade (`_survey_raw/kings_of_destruction_deep.json`), comprovando `0` triggers de dificuldade, `91` loops sem `TIMER`, `15` órfãs, vitória invertida (`KoD 2 idx 109/110`, `KoD 3 idx 71`), variável `"fa"` em `KoD 5 idx 168`, `cheattodie()`, `<3%` `layer` e troca EN/CN `2↔5` (Seção 6).
- **Status AC2:** **PASS**.

### AC3 — Rigor Dialético Multi-LLM (`R2`)
- [x] **Registro explícito das consultas em modo `plan`/`read-only`:** Executadas conforme `multi-llm-cli-delegation` com **Codex (`gpt-6.2-sol`, `-Mode read`)** e **Claude (`claude-opus-5-5`, `--permission-mode plan`)**, ambas com `exit=0`.
- [x] **Triagem crítica documentada:** `02_DEBATE_DIALETICO_MULTI_LLM.md` classifica ponto a ponto o que foi **Aceito** (convergência + contribuições únicas), **Ajustado** (preview E3 unidirecional), **Descartado** (`1:1`, gates estéticos HARD, simulação simbólica completa) e **Imprecisões/Alucinações filtradas** (correção da afirmação do Claude sobre `info.json` na ordem de `KoD 2/5`; verificação empírica do enum invertido `DifficultyLevel` `4, 3, 2, 1, 0, -1` em `ASP 0.9.1`).
- **Status AC3:** **PASS**.

### AC4 — Completude da Esteira, Equilíbrio e Portabilidade (`R3`, `R4`, `R5`)
- [x] **5 etapas completas (`E1→E5`) em modo dual:** `03_ESPECIFICACAO_ESTEIRA_5_ETAPAS.md` especifica entradas, saídas, regras, gates `HARD/SOFT` e critérios de transição para geração *Greenfield* e *Reparo/Rebalanceamento*, incluindo fronteira Trigger/`.per`/XS, Round-Trip Gate, isolamento de subprocesso e roadmap GitHub sem binários de terceiros.
- [x] **Diretrizes objetivas de equilíbrio e caoticidade orgânica:** `04_EQUILIBRIO_JOGABILIDADE_REALISMO_CAOS.md` define caos visual grátis vs. caos colidível orçamentado, algoritmo *Esqueleto Tático → Campo de Distância → Caos Orgânico*, perfis por bioma calibrados nos oficiais, métricas anti-grade/BFS e exemplo aplicado a *Ciro II*.
- [x] **Portabilidade das skills:** `05_ARQUITETURA_SKILLS_PORTAVEIS.md` define 8 skills em 2 níveis (Nível 1 Web+CLI × Nível 2 CLI-only), fonte canônica em `.agents/skills/` no repo GitHub (respeitando `BOUNDARY.md`), anexos gerados de enums e matriz para `Codex`, `Claude Code`, `agy`, `ChatGPT`, `Claude.ai` e `Gemini`.
- **Status AC4:** **PASS**.

### AC5 — Verificação de Aderência e Ausência de Afirmações Não Verificadas
- [x] **Consistência cruzada `01`–`05`:** Nenhuma contradição residual da v0.1 nos documentos finais (`tile.layer` unificado em `-1 | TerrainId`; elevação `0–16`; `DifficultyLevel` invertido `4..0,-1`; Beat Graph no lugar de `1:1`; estética como orçamento SOFT).
- [x] **Fronteiras não verificadas declaradas com transparência:**
  1. **Comportamento in-game e Round-Trip real:** Nenhum arquivo `.aoe2scenario` foi aberto ou jogado no AoE2 DE nesta execução (reservado à Etapa 5 / Fase 1 da implementação futura).
  2. **Campanhas oficiais `.aoe2campaign.gpv` criptografadas:** Não descompactadas; usadas apenas as campanhas oficiais abertas (`.aoe2campaign`) e os `.json`/`_layout.json` oficiais.
  3. **Links web do Gemini `6bdusagIN6Yd` e `oiXJGwNnbZF1`:** Não abertos em navegador nesta sessão (cobertos indiretamente via `gemini-historico.md` e ZIPs em `Downloads`).
  4. **Duplicatas `-2` no painel web do `claude.ai`:** Não inspecionadas no navegador web (cobertas apenas via auditoria local `2026-11-llm-interop-audit.md` e pacote em `Documents\aoe2-skills\`).
- **Status AC5:** **PASS**.
