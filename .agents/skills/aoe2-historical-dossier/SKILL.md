---
name: aoe2-historical-dossier
description: Levantamento histórico e geográfico verificável para campanhas do AoE2 DE (Etapa 1 Greenfield). Usar para pesquisar teatros, facções e cronologia; NÃO usar para gerar mapas ou scripts.
level: 1
stage: E1
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-historical-dossier`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 1 (Greenfield) para levantar geografia, batalhas, rivais/aliados e traduzir o contexto histórico em âncoras de bioma e civilizações válidas do AoE2 DE.
- **NÃO usar:** Para auditar arquivos `.aoe2scenario` existentes (usar `aoe2-scenario-audit-triage`) nem para planejar triggers ou geometria de tiles.

## Entradas e Saídas
- **Entrada:** Tema/personagem histórico (ex.: *Ciro II*) e catálogo de civilizações suportadas pelo patch.
- **Saída:** `research_dossier.md` com frontmatter estruturado (fatos verificáveis, licença dramática explícita, cronologia, rivais/aliados, âncoras de bioma e `bbox lat/lon` opcional).

## Regras Verificadas da Engine AoE2 DE
- Mapear cada facção apenas para civilizações existentes no patch-alvo (evitar misturar DLC *Chronicles* e AoE2 base sem justificativa).
- Tratar geografia real (DEM/Natural Earth) como inspiração suavizada; nunca exigir escala 1:1 que inviabilize a jogabilidade em `144×144–240×240`.

## Anti-Padrões Proibidos
- Misturar fato histórico com invenção dramática sem rotular a licença narrativa.
- Tentar comprimir um império continental inteiro em um único mapa `480×480` quando múltiplos cenários `168×168–240×240` contam melhor a história.

## Checklist de Saída
- [ ] Fatos verificáveis separados de licença dramática.
- [ ] Todas as facções mapeadas para civilizações válidas do AoE2 DE.
- [ ] Âncoras de bioma compatíveis com `profiles/*.yaml`.
