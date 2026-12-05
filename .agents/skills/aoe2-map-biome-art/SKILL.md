---
name: aoe2-map-biome-art
description: Design das Quatro Escalas, map_spec.yaml, biomas, estradas vs corredores, falésias e composição urbana para AoE2 DE (Etapa 3 design). Usar para especificar terreno, ecologia e assentamentos; NÃO usar para compilar binários.
level: 1
stage: E3
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-map-biome-art`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 3 (Planta geográfica e Composição visual — Design) para redigir `map_spec.yaml`, definir as **Quatro Escalas de Composição**, escolher perfil em `profiles/*.yaml`, especificar paletas de `TerrainId`, falésias contínuas, `ruins_whitelist`, barreiras visuais e layout urbano.
- **NÃO usar:** Para gerar `.npz` ou gravar `.aoe2scenario` (usar `aoe2-scenario-compiler`).

## Entradas e Saídas
- **Entrada:** `campaign_manifest.yaml` (Mission Card, `map_size`, jogadores) e `profiles/<bioma>.yaml`.
- **Saída:** `campaigns/<campanha>/scenarios/<id>/map_spec.yaml` (validado contra `schemas/map_spec.schema.json`), declarando `scale_policy`, `pads` (`0..1`, `fortified`), `corridors`, `roads`, `rivers`, `fords`, `barriers`, `settlements`, `resource_zones` (`starter`, `exploration`), `ruins_whitelist` e eventuais `waivers.yaml` para `diagnostic_ranges`.

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Quatro Escalas & `scale_policy`:** separar o que é **`relative`** (`0..1`: posição de pads, waypoints, comprimentos fBm), **`absolute`** (footprints, estrada imperial `1–2` tiles, portão `4` tiles, *shore lock* `2–3` tiles, buffer árvore–água `2.75..4.25`, folga urbana `>= 2` tiles) e **`clamped(min, max)`** (`corridor` `7–11` tiles, pads, faixa plana do vale `3–8` tiles). Funciona em `144×144`, `240×240` e `480×480` sem distorcer estradas ou corredores.
- **`corridor` vs. `road`:** `corridor` (`7–11` tiles) é a faixa navegável tática de manobra; `road` (`1–2` tiles no eixo central) é a estrada visível de `TerrainId`, complementada por trilhas secundárias em `tile.layer`. Nunca pintar o corredor inteiro como estrada.
- **Terreno & Elevação:** `tile.elevation` varia `0–16`; `tile.layer` é `-1` ou qualquer `TerrainId` válido (inclusive `0` e `3`, nunca heurística `0–3`); contatos água–terra têm **`0` degrau** (`L3-H2`).
- **Política qualitativa de `BLOCKER`:** `BLOCKER` (`1776`, `2423`, `2424`) é permitido **exclusivamente** a `<= 1` tile de `CLIFF_*`/rocha ou dentro de zona `barriers` declarada (`blocker_policy: visual_barrier_only`). Proibido criar parede invisível ou depender só de árvore cortável em rota permanente.
- **Falésias & Ruínas:** `CLIFF_*` em polilinhas contínuas tangenciais (`chainable`); ruínas permitidas apenas dentro da `ruins_whitelist` declarada no `map_spec.yaml` (**HARD sem waiver**).
- **Assentamentos & Microdecoração:** projetar muralhas externas/internas (`fortified: true`), portões alinhados às rotas, bairros/pátios (`colliding_static`) antes dos adereços (`non_colliding`) e dividir recursos em `starter` (fora de footprints) e `exploration` (vales/passos).

## Anti-Padrões Proibidos
- Acoplamento `1:1` `elevation -> terrain_id`, `random.seed()` por tile ou distância Manhattan criando diamantes/bordas retas artificiais.
- Pintar `corridor` inteiro como estrada ou posicionar `CLIFF_*` como peças isoladas `3×3`.
- Usar faixas de `diagnostic_ranges` (`elev_0_pct`, `layer_coverage_pct`) como metas rígidas copiadas de outros mapas.

## Checklist de Saída
- [ ] `map_spec.yaml` completo com coordenadas `0..1`, `scale_policy`, `corridors` separados de `roads`, `barriers` e `ruins_whitelist`.
- [ ] Assentamentos com muralhas/portões, folga `>= 2` tiles e espaços vazios intencionais para exércitos.
- [ ] `BLOCKER` restrito a reforço de barreira visual legível; recursos separados em `starter` e `exploration`.
