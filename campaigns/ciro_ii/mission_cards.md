# E2 — Mission Cards: Campanha de Ciro II (v0.2)

> Cada Mission Card define diversão, mecânica central, curva de tensão, linha do tempo de ritmo por `DifficultyLevel`, falha legível e fronteira **Trigger × `.per` × XS** antes de gerar qualquer mapa.

---

## Cenário 1 — `ciro_01_anshan`: *O Leão de Anshan* (`240×240`, `montanha_passo`)
- **Gancho:** Ciro reúne as tribos persas em Anshan para desafiar Astíages antes que os exércitos medos fechem os passos dos Zagros.
- **Mecânica Central:** **Controle de dois corredores nos Zagros** (passagem principal larga vs. trilha oriental com vaus do Kur) + **diplomacia ativa com Hárpago** (evento de deserção ao atingir marco militar ou enviar emissário).
- **Curva de Tensão:** Abertura defensiva em Anshan → disputa pelos vaus e deserção de Hárpago → contra-ataque medo coordenado → cerco final a Ecbatana.
- **Ritmo por Dificuldade:**
  - `STANDARD`: 1.º raide medo aos `480s`, ondas `0.75x`, pop IA `100`.
  - `MODERATE`: 1.º raide aos `360s`, ondas `1.0x`, pop IA `130`.
  - `HARD`: 1.º raide aos `270s`, ondas `1.35x`, pop IA `175`.
- **Condição de Falha Legível:** Queda do TC/cidadela de Anshan ou morte de Ciro II (`dependency_guard` `L4-11`).
- **Recompensa Narrativa:** Ecbatana cai e o Estandarte Aquemênida substitui a coroa meda.
- **Fronteira Lógica:** Triggers = deserção de Hárpago, captura dos passos, vitória/derrota; `.per` = economia e ondas medas via `#load-if-defined DIFFICULTY-*` + `(event-detected)`; XS = contador de vilas/passos controlados.
- **Elenco e Ruínas:** P1 Ciro (`ACHAEMENIDS-CIV`), P2 Astíages (`PERSIANS-CIV`), P3 Hárpago (`ACHAEMENIDS-CIV`), P4 Susiana/Elam (`SARACENS-CIV` / `architecture_set: ACHAEMENIDS`), P5 Tribos dos Zagros (`PERSIANS-CIV`), P6 Pasárgada (`ACHAEMENIDS-CIV`). Ruínas elamitas e altares de fogo antigos ao longo dos passos.

---

## Cenário 2 — `ciro_02_sardis`: *A Queda de Sárdis* (`200×200`, `vale_fluvial_oasis`)
- **Gancho:** Inverno na Anatólia; Creso acredita que Ciro recuou e dispersou parte dos aliados, mas o exército persa marcha até a planície de Timbra.
- **Mecânica Central:** **Batalha campal anti-cavalaria** (comboio de camelos desorganizando a cavalaria pesada lídia — bônus/evento tático) seguida de **cerco à acrópole elevada (`+3`)** sem destruir o comércio jônico se poupado.
- **Curva de Tensão:** Choque imediato em Timbra → consolidação de acampamento avançado → escalada pela encosta de Sárdis → queda da acrópole.
- **Ritmo por Dificuldade:** `STANDARD` (`420s`, `0.8x`, `110`) | `MODERATE` (`300s`, `1.0x`, `140`) | `HARD` (`210s`, `1.3x`, `180`).
- **Condição de Falha Legível:** Morte de Ciro II ou perda total do acampamento persa antes da tomada da base avançada.
- **Recompensa Narrativa:** Sárdis capitula; o ouro lídio financia a expansão imperial.
- **Elenco e Ruínas:** P1 Ciro (`ACHAEMENIDS-CIV`), P2 Creso/Lídia (`BYZANTINES-CIV`), P3 Cidades Jônicas (`ATHENIANS-CIV`), P4 Vilas Frígias (`ARMENIANS-CIV`), P5 Mercenários Egípcios (`SARACENS-CIV`), P6 Pastores da Capadócia (`GEORGIANS-CIV`). Ruínas hititas e túmulos reais lídios no vale do Hermo.

---

## Cenário 3 — `ciro_03_oxo`: *As Fronteiras do Oxo* (`220×220`, `planicie_estepe`)
- **Gancho:** Com o oeste pacificado, as satrapias orientais hesitam enquanto cavaleiros Sakas atacam caravanas ao longo do Oxo e do Jaxartes.
- **Mecânica Central:** **Pacificação multi-frente + construção de Cirópolis** (proteger caravanas comerciais e erguer fortificações na linha do rio antes da grande incursão Saka).
- **Curva de Tensão:** Submissão/aliança de Bactra e Maracanda → escolha entre tributo ou conquista → construção de Cirópolis → defesa contra ondas nômades.
- **Ritmo por Dificuldade:** `STANDARD` (`540s`, `0.75x`, `100`) | `MODERATE` (`400s`, `1.0x`, `135`) | `HARD` (`300s`, `1.4x`, `180`).
- **Condição de Falha Legível:** Morte de Ciro II ou destruição de Cirópolis após sua fundação.
- **Recompensa Narrativa:** Fronteira oriental estabilizada para a marcha sobre a Babilônia.
- **Elenco e Ruínas:** P1 Ciro (`ACHAEMENIDS-CIV`), P2 Sátrapa de Bactra (`PURU-CIV`), P3 Sátrapa de Maracanda (`HINDUSTANIS-CIV`), P4 Nômades Sakas (`CUMANS-CIV`), P5 Oásis de Margiana (`PERSIANS-CIV`), P6 Tribos Sogdianas (`TATARS-CIV`). Mix arquitetônico indo-iraniano com ruínas antigas da BMAC e cidadelas em colinas.

---

## Cenário 4 — `ciro_04_babilonia`: *As Águas da Babilônia* (`220×220`, `cerco_urbano`)
- **Gancho:** As muralhas colossais da Babilônia desafiam qualquer cerco frontal; apenas o próprio rio Eufrates pode abrir as portas da cidade.
- **Mecânica Central:** **Engenharia de desvio fluvial** (capturar/destruir as comportas ao norte de Ópis para transformar o canal fundo do Eufrates em vau atravessável por dentro das muralhas).
- **Curva de Tensão:** Assalto a Ópis → escolta/tomada das comportas sob contra-ataque babilônico → abertura do leito seco → batalha urbana até o palácio de Belsazar.
- **Ritmo por Dificuldade:** `STANDARD` (`450s`, `0.8x`, `120`) | `MODERATE` (`330s`, `1.0x`, `150`) | `HARD` (`240s`, `1.35x`, `190`).
- **Condição de Falha Legível:** Morte de Ciro II ou perda da base de sítio em Ópis.
- **Recompensa Narrativa:** Proclamação do Cilindro de Ciro e libertação dos templos e povos cativos.
- **Elenco e Ruínas:** P1 Ciro (`ACHAEMENIDS-CIV`), P2 Nabonido/Belsazar (`SARACENS-CIV`, `architecture_set: ACHAEMENIDS`), P3 Guarnição de Ópis & Comportas (`SARACENS-CIV`, `architecture_set: ACHAEMENIDS`), P4 Bairros/Templos da Babilônia (`ACHAEMENIDS-CIV`), P5 Tribos Caldeias (`SARACENS-CIV`). Zigurates, jardins suspensos em ruínas antigas e canais murados.

---

## Cenário 5 — `ciro_05_jaxartes`: *Além do Rio Jaxartes* (`200×200`, `planicie_estepe`)
- **Gancho:** A rainha Tômiris recusa a submissão dos Masságetas; Ciro cruza o Jaxartes em uma campanha final de alto risco na estepe aberta.
- **Mecânica Central:** **Armadilha de suprimentos + combate móvel na estepe** (atrair a vanguarda de Espargapises com acampamento-isca e resistir ao contra-ataque implacável de Tômiris).
- **Curva de Tensão:** Travessia do Jaxartes → armadilha contra Espargapises → fúria de Tômiris (pressão crescente por ondas cronometradas) → confronto decisivo.
- **Ritmo por Dificuldade:** `STANDARD` (`480s`, `0.8x`, `120`) | `MODERATE` (`360s`, `1.0x`, `155`) | `HARD` (`260s`, `1.4x`, `200`).
- **Condição de Falha Legível:** Derrota total do exército persa ou morte de Ciro antes do clímax narrativo final.
- **Recompensa Narrativa:** Epílogo histórico sobre o legado de Ciro II e a consolidação do Império Aquemênida.
- **Elenco e Ruínas:** P1 Ciro (`ACHAEMENIDS-CIV`), P2 Tômiris (`CUMANS-CIV`), P3 Vanguarda de Espargapises (`TATARS-CIV`), P4 Guarnição de Cirópolis (`ACHAEMENIDS-CIV`), P5 Clãs da Estepe (`MONGOLS-CIV`), P6 Caravanas do Syr Dária (`PERSIANS-CIV`). Kurgans antigos, ruínas de entrepostos e vaus pedregosos.
