# AoE2 DE Campaign Factory (`aoe2-campaign-factory`)

Fábrica automatizada e auditável para **geração *greenfield*** e **reparo/rebalanceamento** de campanhas e cenários de *Age of Empires II: Definitive Edition*, equilibrando jogabilidade, realismo histórico-geográfico e caoticidade orgânica.

## Arquitetura v0.2 (Dois Trilhos)

1. **Trilho A — Geração *Greenfield* (Compilador IR Tipada):** `research_dossier.md` (E1) → *Mission Card* + *Beat Graph* + `campaign_manifest.yaml` (E2) → `.npz` com *Esqueleto Tático → Campo de Distância → Caos Orgânico* + preview base `.aoe2scenario` (E3) → emissão binária única `.aoe2scenario (1.59/5.0)` + `.per` + XS + `.aoe2campaign` em builds `debug`/`release` (E4) → QA automatizado + crivo humano de 20–40 min (E5).
2. **Trilho B — Reparo e Rebalanceamento (Transacional / *Strangler*):** Auditoria em subprocesso isolado + **Gate de Round-Trip `RT-01`** (E1) → `repair_patch_spec.yaml` (*Cirúrgico / Strangler / Reconstrução*) (E2) → polimento restrito fora da máscara contratual + diff BFS (E3) → patch preservando `unit_reference_id`, slots `[DEPRECATED]` e bytes de `~*.per` (E4) → verificação de regressão e crivo humano (E5).

## Estrutura do Repositório

| Caminho | Finalidade |
| :--- | :--- |
| [AGENTS.md](AGENTS.md) | Ponto de entrada T0 para CLIs/agentes (regras, stack travada e ordem de leitura). |
| [.specify/memory/constitution.md](.specify/memory/constitution.md) | Constituição técnica: ADRs 01–10, verdades verificadas da engine, gates HARD/SOFT e antipadrões. |
| [MEMORY.md](MEMORY.md) | Memória operacional entre sessões (estado atual e próximos marcos). |
| [.context/](.context/ai-assistant-guide.md) | Conhecimento de domínio carregado sob demanda (JIT). |
| [.agents/skills/](.agents/skills/) | Fonte canônica das **8 skills portáteis** (Nível 1 Web+CLI × Nível 2 CLI-only). |
| [docs/](docs/) | Especificação completa v0.2 (`01_MINERACAO_E_DIAGNOSTICO.md` a `06_VERIFICACAO_RUBRICA.md`). |
| [schemas/](schemas/) | JSON Schemas (`campaign_manifest`, `repair_patch_spec`, `map_manifest`, `playtest_report`). |
| [profiles/](profiles/) | Perfis de bioma calibrados nos baselines oficiais (`planicie_estepe`, `montanha_passo`, `vale_fluvial_oasis`, `cerco_urbano`, `costeiro_naval`). |
| [src/aoe2_factory/](src/aoe2_factory/) | Esqueleto do pacote Python (a ser implementado a partir da Fase 1). |
| [tests/](tests/) | Manifesto de corpus (sem binários de terceiros) e testes de integridade do esqueleto. |
| [exports/web/](exports/web/README.md) | Documentação dos pacotes exportados para ChatGPT, Claude.ai e Gemini Gems. |

## Política de Direitos Autorais
Este repositório **não** armazena binários de terceiros (`.aoe2scenario`, `.aoe2campaign`, `.aoe2campaign.gpv`, `.per` de mods/oficiais). Apenas código próprio, schemas, perfis, métricas derivadas, relatórios e fixtures sintéticas autorizadas são versionados.

## Verificação do Esqueleto Atual
```powershell
py tests/test_scaffold_integrity.py
```

## Roadmap de Implementação (Fatia Vertical)
- **Fase 1:** Subprocesso isolado por versão do parser + Gate `RT-01` + Canária de Patch + Verificador Estático (`L4-01..L4-12`, `G5-01..03`).
- **Fase 2:** MVP de Reparo Local em *Kings of Destruction 3* (usando corpus local autorizado).
- **Fase 3:** Fatia Vertical *Greenfield* `200×200` (Ciro II — Anshan/Zagros) com builds `debug`/`release`.
- **Fase 4:** Compilador IR completo + templates de triggers + ponte `.per` + empacotamento `.aoe2campaign`.
- **Fase 5:** Geradores de pacotes web (`exports/web/`) + perfil opcional `480×480`.
