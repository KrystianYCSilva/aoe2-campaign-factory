# Pacote Portátil Claude.ai Projects (`exports/web/claude_ai/`)

> Gerado deterministicamente por `python -m aoe2_factory.exports`. Não editar manualmente.
> Destino único de exportação Web (`ADR-10`); substitui pacotes ad-hoc legados.

## Como Configurar no Claude.ai
1. Crie um novo **Project** no `claude.ai`.
2. Cole o conteúdo de `SYSTEM_PROMPT.md` em **Project Instructions**.
3. Faça upload dos arquivos de conhecimento listados abaixo em **Project Knowledge**.
4. Ao concluir o design na Web (`research_dossier.md`, `campaign_manifest.yaml`, `map_spec.yaml`, `repair_patch_spec.yaml`), leve os arquivos YAML/MD para validação e compilação na CLI local.

## Inventário do Pacote
| Arquivo | Papel no Claude.ai Project |
|---|---|
| `SYSTEM_PROMPT.md` | Colar nas **Custom Instructions** do Projeto |
| `08_guia_mestre_referencia_v2.md` | Guia-mestre de produção e referências com limite da evidência |
| `enum_summary_0.9.1.md` | Resumo determinístico de enums (`AoE2ScenarioParser 0.9.1`) |
| `skill_aoe2-campaign-mission-design.md` | Knowledge file da skill Nível 1 `aoe2-campaign-mission-design` |
| `skill_aoe2-historical-dossier.md` | Knowledge file da skill Nível 1 `aoe2-historical-dossier` |
| `skill_aoe2-logic-ai-design.md` | Knowledge file da skill Nível 1 `aoe2-logic-ai-design` |
| `skill_aoe2-map-biome-art.md` | Knowledge file da skill Nível 1 `aoe2-map-biome-art` |
| `skill_aoe2-scenario-audit-triage.md` | Knowledge file da skill Nível 1 `aoe2-scenario-audit-triage` |
