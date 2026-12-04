---
schema_version: "0.2"
campaign_id: ciro_ii
title: "Ciro II: O Rei dos Quatro Cantos do Mundo"
language: pt-BR
localization_ready: true
player_civ: ACHAEMENIDS-CIV
period: "559–530 a.C."
biome_anchors:
  - montanha_passo
  - vale_fluvial_oasis
  - planicie_estepe
  - cerco_urbano
---

# E1 — Dossiê Histórico-Geográfico: Ciro II, o Grande (559–530 a.C.)

## 1. Fatos Históricos Verificáveis vs. Licença Dramática

| Eixo | Fato Histórico Verificável (Heródoto, Crônica de Nabonido, Cilindro de Ciro, Xenofonte/Polieno) | Licença Dramática para Jogabilidade (AoE2 DE) |
| :--- | :--- | :--- |
| **Origem e Revolta (553–550 a.C.)** | Ciro II, rei de Anshan (Pérsis/Fars), liderou a revolta contra seu avô Astíages, rei da Média (Ecbatana). A deserção de nobres medos como Hárpago foi decisiva antes da tomada de Ecbatana e fundação de Pasárgada. | Condensar múltiplos confrontos entre Anshan e Ecbatana em duas passagens principais pelos Montes Zagros (corredor principal + rota oriental via vaus dos rios Kur/Polvar), permitindo escolha tática do jogador. |
| **Campanha da Lídia (547 a.C.)** | Creso da Lídia cruzou o rio Hális (Capadócia/Ptéria) e enfrentou Ciro na **Batalha de Timbra**, onde a cavalaria lídia foi desorganizada pelo odor dos camelos de carga persas, seguida do cerco e queda da cidadela de **Sárdis**. | Representar o vale do Hermo/Sárdis em mapa `200×200` com acrópole elevada (`+3`), campo aberto de Timbra e uso tático de unidades de camelo como contra-cavalaria lídia. |
| **Fronteira Oriental (c. 545–540 a.C.)** | Ciro submeteu Pártia, Hircânia, Ária, Margiana, Bactriana e Sogdiana, fundando **Cirópolis (Cyreskhata)** às margens do rio Jaxartes (Syr Dária) como bastião contra nômades Sakas. | Unificar o teatro Bactriana–Sogdiana–Jaxartes em um cenário `220×220` focado na consolidação de Bactra (Balkh), Maracanda e defesa da linha do Syr Dária (evitando a explosão de `480×480` vista em `Sogdiana_Bactria_480_v21`). |
| **Queda da Babilônia (539 a.C.)** | Vitória na **Batalha de Ópis** (rio Tigre), queda de Sippar e entrada em Babilônia pelo leito raso/desviado do Eufrates (segundo Heródoto/Xenofonte) sob reinado de Nabonido e regência de Belsazar; proclamação do **Cilindro de Ciro**. | Modelar o desvio do canal do Eufrates como um *beat* interativo de engenharia (troca controlada de terreno água → vau após captura/destruição de comportas). |
| **Campanha Masságeta (530 a.C.)** | Ciro cruzou o rio Araxes/Jaxartes contra a rainha **Tômiris** dos Masságetas; após emboscada inicial contra Espargapises, o exército persa sofreu derrota na estepe e Ciro morreu em combate. | Tratar o cenário final como missão de sobrevivência/avanço na estepe com clímax heroico fiel ao desfecho trágico ou retirada estratégica da guarda imortal. |

---

## 2. Mapeamento de Facções para Civilizações Válidas do AoE2 DE

> **Regra:** Ciro II joga com **`ACHAEMENIDS-CIV`** (DLC *Chronicles*), mantendo `lock_civ: true` em todos os cenários. Rivais e aliados usam civilizações compatíveis sem criar "IA fantasma".

| Facção Histórica | Papel | Civilização AoE2 DE | Cenários |
| :--- | :--- | :--- | :--- |
| **Ciro II (Pérsis / Anshan)** | Jogador (P1) | `ACHAEMENIDS-CIV` | 1, 2, 3, 4, 5 |
| **Império Medo (Astíages)** | Antagonista | `PERSIANS-CIV` (ou `ACHAEMENIDS-CIV` com cor/IA própria) | 1 |
| **Nobreza Meda Dissidente (Hárpago)** | Aliado condicional | `ACHAEMENIDS-CIV` | 1 |
| **Tribos Elamitas, Zagros e Pasárgada** | Vilas locais / Tribos (IA) | `SARACENS-CIV` (`architecture_set: ACHAEMENIDS`) / `PERSIANS-CIV` | 1 |
| **Reino da Lídia (Creso)** | Antagonista | `BYZANTINES-CIV` / `ATHENIANS-CIV` (falange + cavalaria pesada) | 2 |
| **Cidades Jônicas, Frígios & Mercenários** | Secundários / Vilas locais | `ATHENIANS-CIV` / `ARMENIANS-CIV` / `SARACENS-CIV` | 2 |
| **Sátrapas de Bactra & Maracanda** | Rivais / Vassalos (mix arquitetônico + ruínas) | `PURU-CIV` (Bactra) / `HINDUSTANIS-CIV` (Maracanda) | 3 |
| **Oásis de Margiana & Tribos Sogdianas** | Vilas locais / Tribos (IA) | `PERSIANS-CIV` / `TATARS-CIV` | 3 |
| **Tribos Saka / Masságetas (Tômiris & Espargapises)** | Antagonista nômade | `CUMANS-CIV` / `TATARS-CIV` | 3, 5 |
| **Império Neobabilônico (Nabonido / Belsazar)** | Antagonista | `SARACENS-CIV` com `architecture_set: ACHAEMENIDS` | 4 |
| **Templos/Bairros da Babilônia & Caldeus** | Locais / Tribos (IA) | `ACHAEMENIDS-CIV` / `SARACENS-CIV` | 4 |
| **Clãs da Estepe & Caravanas do Syr Dária** | Tribos / Locais (IA) | `MONGOLS-CIV` / `PERSIANS-CIV` | 5 |

> **Nota Estética e Arquitetônica:** O Império Neobabilônico usa `SARACENS-CIV` pelo perfil militar/tecnológico, mas sobrescreve o conjunto visual para **`architecture_set: ACHAEMENIDS`** para preservar a coerência histórica do Antigo Oriente Próximo. Em Bactria e Maracanda, combina-se **`PURU-CIV` / `HINDUSTANIS-CIV`** com **ruínas antigas e marcos arquitetônicos mistos**, além de players IA secundários (vilas locais, oásis, tribos e caravanas) para riqueza visual e tática.

---

## 3. Arco dos 5 Cenários (`144×144` a `240×240`)

1. **`ciro_01_anshan`** — *O Leão de Anshan* (`240×240`, `montanha_passo`): Revolta persa nos Zagros, travessia por duas passagens ou vaus do Kur, aliança com Hárpago e tomada de Ecbatana.
2. **`ciro_02_sardis`** — *A Queda de Sárdis* (`200×200`, `vale_fluvial_oasis`): Batalha campal de Timbra (camelos contra cavalaria lídia) e assalto à cidadela elevada de Sárdis.
3. **`ciro_03_oxo`** — *As Fronteiras do Oxo* (`220×220`, `planicie_estepe`): Consolidação da Bactriana e Sogdiana, fundação de Cirópolis e contenção de incursões Sakas.
4. **`ciro_04_babilonia`** — *As Águas da Babilônia* (`220×220`, `cerco_urbano`): Tomada de Ópis, desvio do canal do Eufrates e conquista dos portões de Babilônia.
5. **`ciro_05_jaxartes`** — *Além do Rio Jaxartes* (`200×200`, `planicie_estepe`): Travessia do Syr Dária, emboscada contra os Masságetas e última resistência contra Tômiris.
