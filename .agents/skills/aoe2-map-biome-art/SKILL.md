---
name: aoe2-map-biome-art
description: Design de esqueleto tático, biomas, paletas de terreno e caos orgânico para mapas base do AoE2 DE (Etapa 3 design). Usar para especificar terreno e ecologia; NÃO usar para compilar binários .aoe2scenario.
level: 1
stage: E3
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-map-biome-art`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 3 (Design) para especificar o esqueleto tático, perfil de bioma (`profiles/*.yaml`), paletas de `TerrainId`, espécies `GroveMixer` e diretrizes de `CLIFF_*`.
- **NÃO usar:** Para gerar `.npz` ou gravar `.aoe2scenario` (usar `aoe2-scenario-compiler`).

## Entradas e Saídas
- **Entrada:** `campaign_manifest.yaml` (Mission Card + dimensões) e `profiles/<bioma>.yaml`.
- **Saída:** Especificação espacial do mapa base (pads `20×18..24×18`, corredores `5–12` tiles, vaus, paletas e orçamentos SOFT) + `waivers.yaml` quando aplicável.

## Regras Verificadas da Engine AoE2 DE
- `tile.layer` armazena `-1` (vazio) ou o `TerrainId` numérico da camada sobreposta (nunca `0–3`).
- `tile.elevation` varia de `0` a `16` (nunca limitado a `0–7`).
- Contatos água–terra devem ter **`0` degrau de elevação** (margem e água na mesma cota por `>= 2–3` tiles).
- Falésias são unidades Gaia P0 (`OtherInfo`: `CLIFF_DEFAULT_1..9`, etc.) com `rotation` e `initial_animation_frame`.
- Distinguir **caos visual grátis** (`layer`, micro-manchas, flores) de **caos colidível orçamentado** (árvores, rochas, falésias).

## Anti-Padrões Proibidos
- Acoplamento `1:1` determinístico `elevation -> terrain_id`.
- `random.seed()` por tile (efeito confete) ou segmentos ortogonais longos de água/elevação.
- Árvores isoladas dentro de faixas de passagem ou spam de `1776 BLOCKER`.

## Checklist de Saída
- [ ] Esqueleto tático definido antes do caos (TC com espaço p/ ~8 fazendas, corredores `5–12` tiles).
- [ ] Perfil de bioma selecionado em `profiles/*.yaml`.
- [ ] `GroveMixer` com 5–8+ espécies ancoradas em terreno florestal e margem `>= 2,75–4,25` tiles da água.
