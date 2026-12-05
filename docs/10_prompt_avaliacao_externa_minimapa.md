# 10 — Prompt de avaliação externa do minimapa (ciro_01_anshan v0.2)

Uso: cole o bloco abaixo no ChatGPT/Codex **junto com a imagem** `staging/ciro_01_anshan/ciro_01_anshan_preview.png` (gerada localmente; `staging/` não é versionado). O objetivo é saber, com evidência, se o mapa atinge o alvo: representação **simplificada mas fiel** da geografia, sem cara de mapa artificial/"quadrado", e jogável.

---

```text
Você é um revisor crítico com conhecimento de geografia histórica do Irã antigo e de design de cenários do Age of Empires II: Definitive Edition. Avalie o minimapa anexo. Não elogie por educação: aponte o que está errado, com evidência e fonte (atlas, Encyclopaedia Iranica, artigos acadêmicos, wiki/fóruns amplamente aceitos da comunidade AoE2). Separe FATO verificado de OPINIÃO. Quando não souber, diga "não sei".

## Recorte
- Cenário 1 da campanha "Ciro II": "O Leão de Anshan". Revolta persa contra Astíages da Média, ~553–550 a.C., até a tomada de Ecbatana.
- Mecânica central: disputa de duas passagens nos Montes Zagros + deserção condicional de Hárpago (nobre medo). Derrota: queda da cidadela de Anshan ou morte de Ciro.
- Mapa 240×240 tiles (também gerado em 144 e 480). A imagem é a grade QUADRADA de tiles (x→direita, y→baixo); o jogo exibe o minimapa girado 45° (losango). Considere essa rotação ao julgar a orientação.

## Legenda da imagem
- Azul escuro = rio (Kur/Pulvar, simplificado); azul claro = vaus (2 travessias).
- Faixa marrom-escura alongada no centro = crista dos Zagros (barreira de falésias + rocha; só se cruza pelas passagens).
- Linhas cinza-claras = estradas (2 tiles) e trilhas; manchas verde-escuras pontilhadas = florestas/árvores; tons ocre/verde = terreno e elevação.
- Assentamentos (cor do jogador):
  - Azul (P1) = Anshan, Ciro II, Aquemênidas, muralha de pedra (canto inferior esquerdo).
  - Vermelho (P2) = Ecbatana, Astíages, Média (civ Persas), muralhas concêntricas/City Wall, elevada (canto superior direito).
  - Amarelo (P3) = Hárpago, nobreza meda (aliado condicional).
  - Ciano (P4) = Susiana (oeste/centro-oeste).
  - Laranja (P5) = clãs dos Zagros (perto da passagem leste).
  - Verde (P6) = Pasárgada (sul/centro-sul).
- Coordenadas reais aproximadas, para conferência: Ecbatana/Hamadã ≈ 34,8°N 48,5°E; Anshan/Tall-i Malyan ≈ 30,0°N 52,4°E; Susa ≈ 32,2°N 48,3°E; Pasárgada ≈ 30,2°N 53,2°E.

## O que avaliar (dê nota de 0 a 5 em cada item, com justificativa)
1. Orientação e posições relativas: com a rotação de 45° do jogo, as posições de Anshan, Ecbatana, Susa, Pasárgada e do eixo dos Zagros (NO–SE) estão coerentes? Algo está espelhado ou invertido?
2. Hidrografia: faz sentido um rio cruzando o mapa nesse traçado? O Kur e o Pulvar correm onde em relação a Anshan e Pasárgada? A abstração é aceitável ou engana o jogador?
3. Relevo: a crista e as passagens transmitem os Zagros (dobras paralelas NO–SE, vales intermontanos)? O mapa parece artificial, geométrico ou "quadrado"? Onde, exatamente?
4. Escala e composição: dá para ler o mapa em escala regional (minimapa) e local (o que o jogador vê na tela)? Espaços vazios, densidade de florestas, largura de estradas.
5. Jogabilidade: recursos distribuídos fora das cidades (incentivo à exploração), duas rotas reais de ataque, risco de "um único gargalo" ou de rota óbvia demais.
6. Anacronismos e elementos culturais: o que NÃO deveria aparecer num mapa da Pérsis/Média do século VI a.C. (por exemplo ruínas gregas, arquitetura errada, flora implausível)?
7. Três mudanças de maior impacto, em ordem de prioridade, cada uma com o efeito esperado.

Formato da resposta: tabela item/nota/evidência/fonte, depois as 3 mudanças. Última linha: "VEREDITO: NO ALVO", "VEREDITO: PARCIALMENTE NO ALVO" ou "VEREDITO: FORA DO ALVO".
```

---

Registro: o parecer recebido deve ser salvo em `.squad-reviews/<data>-avaliacao-externa-minimapa/` e triado como os do squad: achado aceito só com evidência verificável.
