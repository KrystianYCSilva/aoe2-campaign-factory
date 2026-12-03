# Web Skill Exports (`exports/web/`)

Este diretório receberá os pacotes estáticos gerados no build do repositório para ambientes web (que não executam `AoE2ScenarioParser` nem `.npz`):
- `references/`: `enums_terrains.csv`, `enums_gaia_other.csv`, `enums_units_buildings.csv`, `enums_triggers.csv` e `schemas_bundle.md`, gerados diretamente da versão fixada do `AoE2ScenarioParser` e marcados com versão e hash da Canária de Patch.
- `chatgpt/`: instruções unificadas das 5 skills Nível 1 + arquivos de conhecimento para Custom GPT.
- `claude_ai/`: System Prompt + Knowledge files para Claude.ai Projects.
- `gemini_gem/`: instruções compactas + referências reduzidas para Gemini Gems.

Não edite manualmente arquivos gerados aqui; eles serão produzidos pelo script de build da Fase 5.
