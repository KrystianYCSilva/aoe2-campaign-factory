# 04 — Equilíbrio entre Jogabilidade, Realismo Histórico-Geográfico e Caoticidade Orgânica

> **Conclusão Executiva:**  
> O ponto ótimo observado nas campanhas oficiais do AoE2 DE (`A1_Tariq1`, `3_Saladin_1`, `K3_Kotyan_1`, `EE2_Jadwiga_1/3`, `F7_1_Bukhara`) e nos padrões-ouro comunitários (`Apranik_1/2`) rejeita tanto a **geometria artificial** da leva Gemini (`87` tiles retos de água, acoplamento `1:1` elevação↔terreno) quanto o **literalismo geográfico injogável** de `Sogdiana_Bactria_480_v21` (`37.370` Gaia, `5.696` `BLOCKER`s, `79,22%` de layer). A regra de ouro da v0.2 é construir **primeiro o esqueleto tático jogável**, depois modular o **caos orgânico por um campo de distância** — distinguindo **caos visual grátis** (`layer`, texturas, flora sem colisão) de **caos colidível orçamentado** (árvores, rochas, falésias).

---

## 1. Os Dois Extremos que Quebram Campanhas (Evidência R1)

| Extremo | Sintoma Medido em R1 | Impacto no Jogador |
| :--- | :--- | :--- |
| **1. Artificialismo Geométrico** (Leva Gemini + `generate_mesopotamia.py`) | • Segmentos ortogonais de até `87` tiles de água e `97` de elevação idêntica;<br>• Acoplamento `1:1` (`DIRT_1 == elev 3 == 15.575` tiles em `01_Paropamiso`);<br>• `random.seed()` por tile gerando confete;<br>• Rampas lineares (`if x > 160`). | Quebra a imersão visual, denuncia geração mecânica imediata e produz bordas retas irreais. |
| **2. Realismo Literal Injogável** (`Sogdiana_v21` + `Anshan Piloto 01`) | • `38.188` objetos (`37.370` Gaia) e `5.696` `1776 BLOCKER`s invisíveis;<br>• `513/784` contatos água–terra com degrau de elevação (`Piloto 01`);<br>• Saturação de `layer` (`79,22%`);<br>• Árvores/acampamentos bloqueando passos de montanha e muros na água. | Pathfinding de formações trava, fazendas não encaixam, navios/tropas encalham em degraus e o FPS despenca. |
| **Ponto Ótimo (Oficiais + `Piloto 02 revisado`)** | • **`144×144` a `240×240`**;<br>• **`0/N` degraus água–terra** (`12.693/12.693` nos 10 oficiais);<br>• **`15%–50%` de `layer`** (`24,7%–55,3%` oficiais; `42,8%` `Piloto 02`);<br>• **`0,10–0,24` Gaia/tile** (`0` `BLOCKER`s nos oficiais);<br>• **DEM como inspiração suavizada**, nunca critério rígido de aceite. | Leitura tática instantânea, bases confortáveis, corredores fluidos e aparência artesanal orgânica. |

---

## 2. Taxonomia do Caos: Caos Visual Grátis vs. Caos Colidível Orçamentado

| Tipo de Caos | Elementos no AoE2 DE | Afeta Pathing / Buildability? | Política da Esteira v0.2 |
| :--- | :--- | :--- | :--- |
| **Caos Visual Grátis** | `tile.layer` (usando `TerrainId` real, nunca `0–3`), micro-manchas de grama/terra/areia, flores, sub-bosque não bloqueante, decaimento orgânico de estradas e variação de sombra/paleta. | **Não.** | **Liberado e incentivado** inclusive próximo a bases e corredores (desde que preserve o contraste de leitura de estradas, vaus e rampas). |
| **Caos Colidível Orçamentado** | Árvores (`TREE_*`), falésias (`CLIFF_DEFAULT_*` como unidades P0), rochas (`ROCK_*`), água rasa/profunda, relevo com declive bloqueante. | **Sim** (bloqueia construção, fazendas e pathfinding de formações). | **Orçamentado por distância** ao esqueleto tático: **zero** dentro de corredores e pads de cidade; crescente nas bordas e zonas cênicas. |

---

## 3. Algoritmo de Construção em 5 Camadas ("Esqueleto Tático Primeiro → Caos Orgânico")

Seguindo a **ADR-04** (síntese da crítica do Claude com as métricas do Codex), a Etapa 3 executa estritamente nesta ordem:

```mermaid
flowchart LR
    C1["1. Esqueleto Tático<br/>(Bases, Corredores, Gargalos)"] --> C2["2. Macro-Relevo & Hidrografia<br/>(DEM Suavizado + 0/N Água-Terra)"]
    C2 --> C3["3. Campo de Distância<br/>(d=0 em Pads/Corredores -> Periferia)"]
    C3 --> C4["4. Pintura Orgânica Desacoplada<br/>(Domain-Warped Noise + Layer TerrainId)"]
    C4 --> C5["5. Ecologia & Falésias<br/>(GroveMixer 5-8 Espécies + CLIFF_*)"]
```

1. **Camada 1 — Esqueleto Tático (Jogabilidade Garantida por Construção):**
   - Posiciona âncoras de bases/cidades em **pads planos** (`20×18` a `24×18` tiles para cidades principais) garantindo espaço livre edificável para **TC + ~8 fazendas** no entorno imediato.
   - Traça **corredores de manobra** com largura útil entre **`5` e `12` tiles** (permitindo formações de cavalaria/infantaria sem fila indiana) e define **gargalos e *high ground* intencionais** (vantagem de elevação apenas onde o *Mission Card* pede).
2. **Camada 2 — Macro-Relevo e Hidrografia:**
   - Usa DEM / Natural Earth apenas como **máscara de inspiração suavizada** (preservando a leitura de vale, passo, planalto e rio, pois `240` tiles comprimem dezenas de km reais).
   - Aplica a **lei rígida de margem (`0/N` contatos água–terra com desnível)**: água e sua margem imediata (`>= 2–3` tiles terra adentro) ficam na **mesma cota** antes de iniciar qualquer aclive.
   - Insere vaus (`SHALLOWS`) com largura útil verificada e ambas as cabeceiras niveladas.
3. **Camada 3 — Campo de Distância Tático:**
   - Calcula a distância `d(x,y)` de cada tile até os pads de base, corredores principais e vaus.
   - Regra determinística: para `d <= D_safe`, **caos colidível = 0** (proibidas árvores isoladas no meio da faixa, rochas soltas ou dentes de 1 tile). Para `d > D_safe`, a amplitude de ruído orgânico e densidade de cobertura crescem suavemente.
4. **Camada 4 — Pintura Orgânica Desacoplada (Anti-Grade e Anti-1:1):**
   - Substitui ruído pontual por **ruído multi-oitava contínuo com *domain warping*** (distorção espacial das coordenadas antes da amostragem), eliminando segmentos ortogonais retos e quebras em escada.
   - **Desacopla terreno de elevação:** a elevação entra apenas como *viés probabilístico* suave (nunca regra determinística `elev == 3 => DIRT_1`).
   - Aplica `tile.layer` com `TerrainId` real (`15%–50%` do mapa conforme perfil de bioma) e executa limpeza morfológica para eliminar dentes/penínsulas de `1` tile nas bordas de floresta e água.
5. **Camada 5 — Ecologia (`GroveMixer`) e Falésias (`CLIFF_*`):**
   - **Florestas:** `GroveMixer` mistura **`5–8+` espécies** por bioma (ex.: carvalhos, ciprestes, oliveiras, carvalhos de outono como em `Anshan Piloto 02 revisado`), ancorando **`>= 90%` das árvores sobre terreno florestal** (`F7_1_Bukhara` = `96%`) e mantendo margem de segurança de **`2,75–4,25` tiles** da água (salvo manguezais/oásis específicos).
   - **Falésias:** posicionadas como unidades Gaia (`PlayerId.GAIA`, família `OtherInfo`: `CLIFF_DEFAULT_1..9`, `CLIFF_DESERT_*`) orientadas pelo gradiente do relevo para **bordas legíveis**, sem formar labirintos nem depender de spam de `1776 BLOCKER`.

---

## 4. Perfis Calibrados por Bioma (Orçamentos SOFT + Invariantes HARD)

| Perfil de Bioma | Referência Empírica (R1) | `elev_0` / Faixa Útil | `layer %` (SOFT) | Densidade Gaia/Tile | Notas de Equilíbrio |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Planície / Estepe** | `K3_Kotyan_1` (`85,6%` elev 0, `24,7%` layer) | `65%–85%` em `0`; máx `0–5` | `15%–35%` | `0,12–0,24` | Alto `elev_0` é legítimo (não é bug); contraste via `layer` de capim/terra e bosques espalhados. |
| **Montanha / Passo** | `Anshan Piloto 02 rev.` (`1–12`, `42,8%` layer) + Zagros | `35%–60%` em base; maciços `6–12` | `25%–50%` | `0,10–0,20` | Passagens limpas (`7–11` tiles); `CLIFF_*` nas cristas externas; zero `BLOCKER` spam. |
| **Vale Fluvial / Oásis** | `3_Saladin_1` (`55,3%` layer) + `F7_1_Bukhara` (`28,2%`) | `60%–85%` em `0–2`; máx `0–6` | `25%–55%` | `0,10–0,22` | `0/N` degraus água–terra; vaus largos e legíveis; oásis com palmeiras fora da faixa de travessia. |
| **Cerco Urbano** | `EE2_Jadwiga_1/3` (`144–200`, `73%` elev 0) | `65%–85%` plano na cidade; acrópole `+2..+4` | `20%–45%` | `0,15–0,23` | Ruas urbanas `>= 4–6` tiles para aríetes/trebuchets; zero árvores coladas a portões/muralhas. |
| **Costeiro / Naval** | `A1_Tariq1` (`94,1%` elev 0, `9,8%` layer) | `75%–95%` em `0`; promontórios `1–4` | `10%–35%` | `0,08–0,18` | Praias rasas contínuas para desembarque (`>= 8` tiles); docas sem colisão com recifes/falésias. |

*Desvios desses orçamentos SOFT (ex.: `55,3%` de layer em um vale exuberante ou `88%` de `elev_0` num deserto) são aceitos mediante registro explícito em `waivers.yaml`.*

---

## 5. Política de Escala (`144×144–240×240` vs. `480×480`) e Métricas Anti-Grade

### Política de Escala
- **Padrão Ouro (`144×144` a `240×240`):** Cobre ~90% das missões (*Tariq*, *Saladin*, *Kotyan*, *Jadwiga*, *Apranik*). Garante densidade dramática, leitura tática e orçamento confortável de `4.000–12.000` objetos totais.
- **Exceção `480×480` (`230.400` tiles = `5,76×` a área de `200×200`):** Autorizada **somente** quando a **distância é a própria mecânica central** (ex.: migração nômade multi-região, teatro naval amplo ou império multi-frente). Mesmo assim, exige:
  1. Teto de orçamento inicial **`<= 15.000–20.000` objetos totais** (nunca `38.188` como em `Sogdiana_v21`);
  2. Baixa densidade nas bordas cênicas e número limitado de IAs ativas;
  3. Teste de desempenho em máquina modesta na E5.

### Métricas Quantitativas Anti-Grade e de Navegação (Verificador L3)
1. **Anti-Grade (Segmentos Retilíneos):** Medir o comprimento máximo e o percentil 95 (`P95`) de segmentos ortogonais consecutivos com mesmo `terrain_id` (especialmente água) ou mesma `elevation` em zonas naturais. Valores como `87` tiles de água reta ou `97` de elevação reta disparam alerta/reprovação.
2. **Desacoplamento Terreno–Elevação:** Medir informação mútua / concentração condicional `P(terrain_id | elevation)` por bioma; qualquer bioma natural onde `> 85%` de um terreno decorativo coincida com uma única cota é sinalizado como pintura artificial `1:1`.
3. **Navegação Realista (BFS + Diagonais + Footprints):** A busca em largura (`BFS`) em E3/E4 verifica conectividade considerando bloqueio de quinas diagonais, footprints `2×2`/`3×3` para unidades de cerco e `0` árvores isoladas dentro das faixas do esqueleto tático.

---

## 6. Exemplo Prático: Campanha de Ciro II (Equilíbrio na Prática)

Em vez de tentar comprimir todo o Império Aquemênida em um único mapa `480×480` injogável, o **Trilho A** traduz a história de Ciro II dividindo os teatros em cenários focados (`168×168` a `240×240`):

1. **Cenário 1 — *O Leão de Anshan* (`240×240`, Perfil Montanha/Passo):**
   - *Realismo:* Planície de Anshan/Fars a sul-sudeste, cordilheira dos Zagros cortada por duas passagens (principal larga e secundária estreita) e vales dos rios Kur e Polvar rumo a Ecbatana (Média).
   - *Jogabilidade:* Esqueleto tático fixa dois pads urbanos (`22×18` tiles) com espaço para fazendas, duas passagens limpas de `7` e `11` tiles, vaus `SHALLOWS` na cota `0`/`1` sem degraus (`0/N`), e cadeias `CLIFF_*` nas cristas externas em vez de `1.984` `BLOCKER`s invisíveis.
2. **Cenário 2 — *A Queda de Sárdis / Lídia* (`200×200`, Perfil Vale Fluvial + Cerco):**
   - *Realismo:* Planície de Timbra (batalha campal) separada por relevo suave da cidadela elevada de Sárdis (acrópole `+3` de elevação).
   - *Jogabilidade:* Campo aberto limpo (`7–12` tiles de manobra sem árvores soltas) para a mecânica central de *camelos vs. cavalaria lídia*, seguido de acrópole com rotas de flanco legíveis.
3. **Cenário 3 — *Babilônia / Rio Eufrates* (`220×220`, Perfil Cerco Urbano + Fluvial):**
   - *Realismo:* Canal do Eufrates cruzando muralhas maciças e jardins periféricos.
   - *Jogabilidade:* Leito do rio na mesma cota das margens (`0/N` degraus), desvio de água implementado como *beat* no **Beat Graph** (trocando terreno de água profunda por vau/leito seco em área restrita sem quebrar BFS), e ruas internas largas para cerco.
