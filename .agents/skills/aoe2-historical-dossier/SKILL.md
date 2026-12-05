---
name: aoe2-historical-dossier
description: Levantamento histórico e geográfico verificável para campanhas do AoE2 DE (Etapa 1 Greenfield). Usar para pesquisar teatros, facções, âncoras culturais e cronologia; NÃO usar para gerar mapas, scripts ou editar binários.
level: 1
stage: E1
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-historical-dossier`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 1 (Pesquisa histórica — Greenfield) para levantar geografia regional, campanhas/batalhas, facções/aliados e traduzir o contexto histórico em âncoras de bioma, ruínas culturalmente coerentes e civilizações válidas do AoE2 DE.
- **NÃO usar:** Para auditar arquivos `.aoe2scenario` existentes (usar `aoe2-scenario-audit-triage`) nem para planejar triggers, footprints ou geometria de tiles.

## Entradas e Saídas
- **Entrada:** Tema/personagem histórico (ex.: *Ciro II*) e catálogo de civilizações suportadas pelo patch-alvo.
- **Saída:** `research_dossier.md` com frontmatter estruturado: fatos verificáveis, licença dramática explícita, cronologia, facções/aliados, âncoras geográficas para a **Escala 1** (rios, cordilheiras, passos, cidades), catálogo cultural de ruínas permitidas e `bbox lat/lon` opcional.

## Regras Verificadas da Engine AoE2 DE & v0.3
- Mapear cada facção apenas para civilizações existentes no patch-alvo; quando o conjunto visual divergir, planejar `architecture_set` (ou receita opcional `Change Ownership` em `t=0` na E4).
- Tratar geografia real (DEM/Natural Earth) como inspiração suavizada na **Escala 1**: preservar ordem relativa de marcos, margens e destinos de rios, comprimindo distâncias secundárias para caber nos tamanhos oficiais (`[120, 144, 168, 200, 220, 240, 480]`, foco em `144×144`–`240×240`; `480×480` só com justificativa de mecânica de distância).
- Consultar referências históricas/oficiais (`docs/08_guia_mestre_referencia_v2.md` §5) respeitando explicitamente o **Limite da evidência** de cada fonte.

## Anti-Padrões Proibidos
- Misturar fato histórico com invenção dramática sem rotular a licença narrativa.
- Citar missões externas sem evidência inspecionada como fonte de métricas ou regras mecânicas.
- Comprimir um império continental em um único `480×480` quando múltiplos cenários `168×168`–`240×240` contam melhor a história.
- Sugerir ruínas culturalmente anacrônicas (ex.: templo grego `1566` na Pérsia aquemênida sem `ruins_whitelist`).

## Checklist de Saída
- [ ] Fatos verificáveis separados de licença dramática e limites de evidência.
- [ ] Todas as facções mapeadas para civilizações válidas do AoE2 DE.
- [ ] Âncoras regionais (Escala 1) compatíveis com `profiles/*.yaml` e `ruins_whitelist` cultural sugerida.
