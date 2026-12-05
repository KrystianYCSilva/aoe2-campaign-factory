# Guia-mestre de campanhas históricas - Age of Empires II: DE

**Padrão de produção, versão 2.0 | 04/12/2026**

Preservar a identidade histórica e as relações geográficas essenciais; adaptar a escala e os detalhes secundários para que o cenário seja reconhecível, jogável e legível. Não corrigir mapas quando a tarefa for apenas aprender com eles. Nenhuma quantidade de objetos, blockers, floresta ou elevação substitui julgamento contextual e teste no jogo.

## 1. Passo a passo

| Etapa | Entrega |
|---|---|
| Pesquisa histórica | Fatos centrais, personagens, territórios, fontes e licenças identificadas |
| Design da missão | Objetivo, decisões, fases, economia, dificuldade e resultado |
| Planta geográfica e funcional | Marcos, rotas, barreiras, zonas de construção, combate e recursos |
| Protótipo | Hidrografia, relevo, plataformas, obstáculos e economia mínima testáveis |
| Mecânicas | Objetivos, IA, diplomacia, comércio e eventos funcionais |
| Composição final | Biomas, estradas, cidades e cenas coerentes |
| QA e publicação | Testes no jogo, salvamento, transição e dependências |

Iterar entre mapa e mecânicas. Preservar originais e intervenções manuais. Verificar versão do jogo, modo, DLCs e dados ativos.

## 2. Regras de composição

| Tema | Fazer | Evitar |
|---|---|---|
| Geografia | Preservar ordem dos marcos, margens, destinos de rios, vales e cristas. Comprimir distâncias secundárias. | Inverter cidades, distorcer rios, criar passagens arbitrárias. |
| Elevação 1-16 | Separar combate, construção e paisagem. Usar terraços, vales e platôs amplos, com encostas naturais. | DEM literal, degraus em toda a superfície, aplainamento total ou altura máxima obrigatória. |
| Construção | Reservar espaço para centros urbanos, produção, mercados, fazendas, fortificações e expansão da IA e do jogador. Testar footprint, acesso e saída. | Validar somente colocação forçada no editor ou contar tiles planos isolados. |
| Obstáculos | Combinar cliffs, rochas, montanhas, vegetação, água, muralhas e BLOCKER conforme permanência, bioma e leitura visual. | Proibir blockers por contagem, criar paredes invisíveis inesperadas ou depender de árvores cortáveis para fechar rota permanente. |
| Biomas | Distribuir matas e árvores isoladas por condições ambientais; reservar madeira colhível suficiente ou alternativa de abastecimento. | Deserto sem madeira por regra, floresta densa uniforme, confundir decoração com recurso. |
| Terreno | Pintar macroformas, transições e detalhes locais; variar segundo solo e atividade. | Ruído aleatório, manchas retangulares, repetibilidade evidente. |
| Estradas | Integrar acessos e caminhos ao relevo, às entradas e ao uso real. | Corredores geométricos superdimensionados que substituem a paisagem. |
| Assentamentos | Projetar entradas, ruas, pátios e edifícios antes dos adereços; agrupar objetos por atividade. | Espalhar casas, yurts e ruínas sem relação espacial; ocupar toda área livre. |

## 3. Regras de jogabilidade e missão

- Dar identidade a cada missão: fundação, resistência, migração, conquista, defesa, diplomacia, cerco ou comércio. Transformar geografia e economia em decisões.
- Planejar consumo, oferta, coleta, reposição e capacidade de recuperação em cada fase e dificuldade. Escassez intencional deve ser comunicada e jogável. Testar economia do jogador e da IA.
- Projetar colinas táticas e corredores de combate deliberadamente. A altura não garante bloqueio e a diferença de altura não multiplica o bônus genérico de colina.
- Especificar objetivos com pré-condição, dono, alvo, estado, sucesso, falha, mensagem e recompensa. Separar descoberta, ação e confirmação; verificar os alvos individualmente, em qualquer ordem.
- Para caravanas, confirmar destino antes de ordenar retorno; distinguir comércio real de comboio cênico. Testar dois ciclos, atraso, bloqueio, perda e save/load.
- Auditar `.per`, dependências e triggers em conjunto: sinais, dono das ordens, produção, ataque, diplomacia e economia. Revalidar após mudanças de terreno, recursos, mercados ou barreiras, ainda que os triggers sejam idênticos.

## 4. Checklist de aceitação

- [ ] História e geografia reconhecíveis; adaptações registradas.
- [ ] Edifícios necessários realmente podem ser construídos e usados no jogo; espaço suficiente para expansão.
- [ ] Posições elevadas e gargalos geram decisões táticas intencionais.
- [ ] Recursos funcionais acessíveis e suficientes conforme a missão; testar reposição.
- [ ] Rotas permitidas funcionam; proibidas permanecem fechadas conforme o contrato. Testar sentidos, classes de unidades, diagonais, contorno e remoção de obstáculos.
- [ ] Paisagens e assentamentos coerentes e legíveis na renderização do jogo.
- [ ] Vitória, derrota, ordem alternativa, objetivo antecipado, diplomacia, IA, dificuldade e save/load validados.
- [ ] Performance, dependências, embalagem e transição de missões testadas.

**Não aprovar pela média:** falha crítica impede aprovação. Distinguir mapa-base, protótipo, QA e missão final. Distinguir leitura estática, observação visual e playtest.

## 5. Referências de aprendizado

As referências são pontos de partida, não quotas de terreno, objetos ou recursos. Diferenciar observação dos arquivos, imagem, guia de partida e teste executado.

| Referência | Aprendizado | Limite da evidência |
|---|---|---|
| Saladino 3, 4 e 6 (MapasOficiais.zip) | Mapas secos podem manter áreas de vegetação e recursos. Na releitura das grades: 10,62%, 7,65% e 6,31% de terreno-base classificado como floresta. | Não equivale a cobertura real de copas, contagem de árvores nem madeira coletável. Não copiar percentuais. |
| Tamar / The Mountain Royals | Estudar vales, superfícies abertas, fortalezas e montanhas que enquadram o espaço jogável. | Arquivos de Tamar não localizados no ZIP; imagens promocionais da DLC são referência visual, não prova de uma missão específica. |
| Chronicles: Alexander the Great | Nas imagens consultadas aparecem encostas/rochas concentradas e espaços abertos adjacentes; The City at the End of the World combina fundação de Alexandria Eschate e distritos, com economia e pressão militar. | Screenshots e descrições de vídeos/guias, não inspeção dos arquivos ou playtest integral. |
| ciro_01_anshan_release (Mapas2.zip) | Contraexemplo: 0 saltos de cota >1, mas 9,84% de terreno-base de estrada e corredores artificiais, com perda da identidade do relevo segundo a avaliação do usuário. | Regularidade técnica não prova fidelidade. A porcentagem é diagnóstica, não proibição de estrada larga. |
| Anshan Piloto 02 e cópia do editor | Saltos de cota e bordas retangulares em regiões niveladas são alerta para o gerador. | A leitura estática anterior não substitui o editor. |
| Báctria v19/v21 | Obstáculos novos alteram navegação sem alterar triggers. Manter somente travessias aprovadas e avaliar combinações de barreiras, não uma quantidade-alvo de blockers. | A v21 tem 5.696 blockers; a quantidade não comprova defeito nem fechamento efetivo. |
| Joana 5, Termez, Kotyan 3, Ai-Khanoum | Quarteirões, margens, acampamentos agrupados e vestígios coerentes. | Contagens e posições não garantem colisão nem sprites legíveis. |

## Fontes técnicas e visuais
- Atualização 141935: https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-141935/
- Elevação 1-16, notas de editor: https://www.ageofempires.com/news/a-sneak-peek-at-new-content-coming-to-age-of-empires-ii-definitive-edition/
- Elevação, construções e bônus (referência comunitária): https://ageofempires.fandom.com/wiki/Elevation
- Guia UGC (verificar se a seção está atualizada; a elevação ainda pode aparecer como 1-7 em documentação antiga): https://ugc.aoe2.rocks/scenarios/
- Mountain Royals, imagem da DLC: https://forums.ageofempires.com/t/new-dlc-the-mountain-royals/240990
- Chronicles FAQ oficial: https://support.ageofempires.com/hc/en-us/articles/31839163606932-Chronicles-Expansions-FAQ
- Capturas de Alexandre: https://steamdb.info/app/3793540/screenshots/ ; https://ragequit.gr/en/reviews/item/age-of-empires-ii-de-chronicles-alexander-the-great-pc-review/
- Alexandre, The City at the End of the World (Ornlu, referência de vídeo localizada): https://www.youtube.com/watch?v=zuXQv6BZAjw
- Alexandre, guia de campanha e distritos: https://www.trueachievements.com/game/Age-of-Empires-II-Definitive-Edition/walkthrough/17
- Para arquivos fornecidos, consultar o inventário/atlas da auditoria e, se necessário, reabrir o ZIP exato; não deduzir conteúdo de nomes de arquivos.
