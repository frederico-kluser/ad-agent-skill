# Amostragem independente da cobertura do manual de origem (T55)

- **Data da amostragem:** 2026-12-03.
- **Fonte da amostra:** `data/coverage.json` (`expected_lines`, `lines`).
- **Manual de origem:** cópia arquivada fora do git em `C:\Users\kluse\Agent-Skills\.research\ad-agent-skill\ads-search.md.bak`; as unidades estão em `manual_units.json`, na mesma pasta.
- **Semente:** `random.Random(42)`; 11 ids sorteados de 106 `expected_lines`. A chave `EXT` não está em `expected_lines` e ficou fora, como pedido.
- **Escopo do julgamento:** a amostra avalia se a linha do manual está **assimilada** por item(ns) da base, com o veredito coerente. Não é uma nova verificação factual: nenhuma fonte externa foi consultada e nenhum fato novo foi criado.

## Método

```python
import json
import random

cov = json.load(open("data/coverage.json", encoding="utf-8"))
amostra = random.Random(42).sample(cov["expected_lines"], 11)
# ['L155', 'L025', 'L009', 'L180', 'L062', 'L057', 'L051', 'L034', 'L024', 'L167', 'L129']
```

Para cada id sorteado:

1. Leitura do texto da unidade em `manual_units.json` (`kind`, `line`, `text`) e de duas linhas de contexto antes/depois no manual arquivado.
2. Leitura dos itens de `coverage.json` → `lines[<id>].items` na base (`data/kb.json`): `claim`, `value`, `caveat`, `sources`, `manual_verdict`, `confidence`.
3. Julgamento da **cobertura da linha**:
   - **sim** — a afirmação da linha está representada por ao menos um item, e os vereditos são coerentes (itens `parcial`/`nao-verificavel` declaram o que falta).
   - **parcial** — a linha tem item, mas falta um subponto da unidade e o item não declara essa falta como parcial; ou o veredito contradiz o que a linha afirma.
   - **não** — nenhum item contém a afirmação da linha, ou um item marca `confirmada` uma afirmação que a linha não sustenta.

Uma linha-parágrafo tem várias afirmações atômicas; o julgamento é da linha, não da repetição literal do parágrafo inteiro por cada item.

## Resultado

| # | Linha | Tipo | Unidade (resumo) | Itens | Julgamento |
|---|---|---|---|---|---|
| 1 | L155 | parágrafo | Dobra de 3 linhas + enquadramento 4:5 do ativo | 1 | **sim** |
| 2 | L025 | parágrafo | Decaimento no HN e no Reddit; fórmula, 10/100/1.000, 90% em New | 13 | **sim** |
| 3 | L009 | parágrafo | Feeds por transformers e decaimento agressivo em HN/Reddit | 6 | **sim** |
| 4 | L180 | item de lista | Expurgo lexical e *burstiness* (chavões, verbos diretos, frases) | 1 | **parcial** |
| 5 | L062 | item de lista | Custo duplo em UTF-16 do negrito Unicode | 1 | **sim** |
| 6 | L057 | parágrafo | Extensão no LinkedIn, mediana no X, threads e *broetry* | 15 | **sim** |
| 7 | L051 | parágrafo | Benchmarks à prova de crítica: seis elementos e Gregg | 20 | **sim** |
| 8 | L034 | parágrafo | Desenho do estudo da Flypost (criador contra si mesmo) | 2 | **sim** |
| 9 | L024 | parágrafo | 360Brew, dwell, saves, comentários e perfis × páginas | 32 | **sim** |
| 10 | L167 | linha de tabela | Limites de mídia e alt text do Bluesky | 21 | **sim** |
| 11 | L129 | parágrafo | Mídia como retenção e erro das imagens fotorrealistas | 5 | **sim** |

**Totais:** 10 `sim`, 1 `parcial`, 0 `não`; 117 vínculos linha→item (117 itens únicos). Distribuição dos vereditos dos itens amostrados: `parcial` 42, `nao-verificavel` 29, `confirmada` 27, `corrigida` 11, `refutada` 4, `contexto` 2, `extensao` 2.

**Falsas coberturas restantes:** 0. O único `parcial` (L180) é declarado como parcial no próprio item e não afirma cobrir o subponto ausente.

## Correção aplicada

A amostra provou **uma** associação falsa, corrigida em `data/kb.json` e `data/coverage.json`:

- **`hn.promotion.rule`** dizia cobrir `L025` e `L016`, mas nenhuma das duas linhas contém a regra que o item afirma ("não usar o HN principalmente para promoção; não pedir upvotes/comentários/submissões"). `L016` é a linha de tabela do Show HN (título de 80 caracteres, comentário do autor, decaimento, link, hashtags) e `L025` trata de decaimento no HN/Reddit. O item é uma extensão das diretrizes oficiais do HN, com veredito `extensao`; seguindo a convenção do projeto (466 dos 469 itens `extensao` usavam apenas `EXT`), `manual_lines` passou de `["L025", "L016"]` para `["EXT"]`.
- Ajuste de consistência em `coverage.json`: o item saiu de `L016` (18 → 17 itens) e de `L025` (14 → 13 itens) e entrou em `EXT` (482 → 483 itens); `verdicts` das três entradas foi recalculado. Nenhuma linha ficou sem item e as contagens de cobertura continuam fechando (`tests/test_data_integrity.py`).

Não houve outra correção de dados: os demais `parcial`/`nao-verificavel` são coerentes com o que a linha diz e com o que foi lido; reescrevê-los seria mudar julgamento de evidência, não corrigir cobertura.

## Evidência por linha

### 1. L155 — transição para o esquema visual (parágrafo)

> O esquema seguinte condensa a geometria espacial ideal de um post técnico no ecrã do telemóvel — unindo a dobra textual de três linhas ao enquadramento seguro de um ativo visual 4:5.

Itens que dizem cobrir (1):

- `fmt.carousel.fold-3-lines` (parcial · opinião · baixa) — Dobra do texto: 3 primeiras linhas com menos de 140 caracteres (blog).

**Julgamento: sim.** O item contém as duas afirmações da linha (dobra de três linhas e enquadramento 4:5 como convenção) e o veredito `parcial` é honesto: o número de 140 caracteres não vem desta linha, vem de um blog de nível D, e o `caveat` diz isso. O item não promete mais do que a linha sustenta.

### 2. L025 — decaimento no HN e no Reddit (parágrafo)

> Nos dois principais agregadores de programadores, o mecanismo de decaimento condiciona diretamente a abertura e a resposta inicial do post. No **Hacker News**, a função histórica publicada por Paul Graham em 2010 divide os pontos líquidos ajustados (votos menos 1, elevados à potência 0,8) pela idade do post em horas somada a 2 e elevada à gravidade 1,8 — embora a FAQ oficial do HN saliente que o ranking real combina ainda filtros antiabuso, bandeiras de utilizadores, penalizações de controvérsia e ajustes de moderação52. Na prática, um post que não conquista interesse técnico imediato nas primeiras duas horas dificilmente ultrapassa a gravidade27. No **Reddit**, o ranking *Hot* aplica uma escala logarítmica de base 10 sobre os votos líquidos somada ao carimbo temporal em blocos de 12,5 horas (45.000 segundos): os **primeiros 10 upvotes têm o mesmo peso que os 100 seguintes**, que por sua vez valem o mesmo que os 1.000 seguintes11. Segundo guias especializados de distribuição no Reddit, cerca de 90% das publicações morrem na fila *New* por não reunirem 5 a 15 upvotes nos primeiros 15 a 30 minutos para subir a *Rising*, e publicar um comentário inicial técnico do próprio autor pode multiplicar por 2× a 3× o engajamento da primeira hora11.

Itens que dizem cobrir (13):

- `hn.ranking.other-factors` (confirmada · oficial · alta) — FAQ do HN: fatores de rank além de pontos e tempo.
- `hn.ranking.legacy-formula` (confirmada · código aberto · moderada) — Fórmula legada do HN (news.arc): (pontos−1)^0,8 ÷ (idade_h+2)^1,8.
- `hn.ranking.pg-2010-unverified` (nao-verificavel · código aberto · muito-baixa) — Autoria e data da função de 2010 não verificadas.
- `hn.ranking.manual-thresholds-unverified` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — "~100 pontos às 6 h" e "duas primeiras horas" sem fonte.
- `hn.ranking.formula-secondary-sources` (parcial · código aberto · baixa) — Fórmula e "potência do tempo" só em fontes secundárias.
- `hn.data.algolia-final-scores-only` (nao-verificavel · opinião · baixa) — Algolia guarda só a pontuação final.
- `rd.rank.hot-formula-log10-45000` (confirmada · código aberto · alta) — Hot do Reddit: log10(score líquido) + idade/45.000 s; 10× = 12,5 h.
- `rd.rank.hot-vigencia-2026-best-padrao` (parcial · oficial · moderada) — Hot aberto é modelo mental; em 2026 a comunidade é ordenada por "best" por padrão.
- `rd.rank.primeiros-10-votos-correcao` (parcial · código aberto · moderada) — Com log10, os 10 primeiros votos pesam como os 90 seguintes, não os 100.
- `rd.hot.numeros-mediafast-nao-verificados` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — "90% morrem em New", "5–15 upvotes em 15–30 min" e "4–8 h" não verificados.
- `rd.comentario-autor-x2-3-e-update-set2025-nao-verificados` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Comentário do autor ×2–3 e "atualização de set/2025" não verificados.
- `rank.l025-hn-formula-faq-unverified` (nao-verificavel · código aberto · muito-baixa) — Fórmula, FAQ, "duas horas" e comentário do autor não verificados.
- `rank.l025-reddit-hot-new-queue-unverified` (nao-verificavel · código aberto · muito-baixa) — Hot log10, pesos 10/100/1.000 e 90% em New não verificados.

**Julgamento: sim.** Cada afirmação da linha tem item: a fórmula do HN (com a ressalva de autoria/data e de que é código legado), os fatores extras da FAQ, a heurística das duas horas, a fórmula Hot do Reddit, a correção aritmética do 10/100/1.000, os 90% em New e o comentário do autor. A associação espúria de `hn.promotion.rule` foi removida (ver "Correção aplicada"); a linha continua com 13 itens.

### 3. L009 — transformers e decaimento (parágrafo)

> Os feeds sociais substituíram em larga medida o grafo de seguidores e as heurísticas manuais de palavras-chave por modelos *transformer* que avaliam o conteúdo do post, a mídia anexada e o comportamento real do leitor perante cada publicação isolada1. Em paralelo, os agregadores técnicos onde projetos open-source conquistam tração inicial (Hacker News e Reddit) operam com funções de decaimento temporal agressivo que tornam a clareza imediata e a velocidade inicial de interação decisivas10.

Itens que dizem cobrir (6):

- `rank.l009-transformers-decay-unverified` (nao-verificavel · opinião · muito-baixa) — L009: feeds com transformers e decaimento temporal — não verificado.
- `rank.l009-q29-1-feeds-decay-unverified` (nao-verificavel · opinião · muito-baixa) — L009: mesma tese, Q29.1 — não verificado.
- `rank.l009-transformers-unverified-q29b` (nao-verificavel · opinião · muito-baixa) — L009: transformers no lugar do grafo, Q29.2 — não verificado.
- `rank.l009-decay-analog-channels` (nao-verificavel · oficial · muito-baixa) — L009: "decaimento agressivo" não verificado; canais análogos não fecham a questão.
- `rank.l009-feeds-transformer-bluesky-pista-q29c` (nao-verificavel · opinião · muito-baixa) — L009: pista de blog sobre feeds no Bluesky, não verificado.
- `rank.l009-decay-clarity-velocity-unverified-q29c` (nao-verificavel · opinião · muito-baixa) — L009: decaimento e velocidade inicial não verificados.

**Julgamento: sim.** Os seis itens parafraseiam as duas afirmações da linha e todos concluem `nao-verificavel`, que é o veredito correto: a base registra a tese do manual sem tê-la confirmado. Há redundância (seis itens para duas afirmações), mas não falsa cobertura.

### 4. L180 — expurgo lexical e *burstiness* (item de lista)

> 4. **Expurgo Lexical e *Burstiness*:** removeu chavões (*robusto, cenário atual, vale ressaltar, jornada, game-changing, blazingly fast*), restaurou verbos diretos (*é, tem, faz*) e alternou frases curtas com frases explicativas mais longas?77

Itens que dizem cobrir (1):

- `chk.4.lexical-burstiness` (parcial · prática · moderada) — Checklist 4: expurgo lexical e burstiness.

**Julgamento: parcial.** O item cobre "remover chavões" e "alternar frases curtas e longas", mas não menciona "restaurar verbos diretos (é, tem, faz)", que é um dos três subpontos da linha. O veredito `parcial` é coerente e o item não afirma cobrir o subponto ausente; por isso não é falsa cobertura. Não alterei o dado: acrescentar o subponto seria completar conteúdo editorial, não corrigir uma afirmação falsa.

### 5. L062 — custo duplo em UTF-16 (item de lista)

> 3. **Custo duplo em UTF-16:** cada letra estilizada consome **2 unidades de código** na contagem interna do LinkedIn ("Hello" ocupa 10 unidades em vez de 5; emojis compostos chegam a 7+)81.

Itens que dizem cobrir (1):

- `fmt.unicode-bold-count-2-units-utf16` (parcial · estimativa-de-fornecedor · baixa) — Negrito Unicode custa 2 unidades UTF-16 por letra: inferência, não documentado.

**Julgamento: sim.** O item contém o núcleo da linha (2 unidades UTF-16 por letra, "Hello" = 10) e o `caveat` nomeia explicitamente o "7+" de emojis compostos como não lido na fonte. O veredito `parcial` é o correto para uma inferência técnica sem fonte oficial.

### 6. L057 — extensão no LinkedIn, X e threads (parágrafo)

> **Extensão e ritmo visual:** no LinkedIn, o levantamento da AuthoredUp (372.126 posts) associou posts de **1.301 a 2.500 caracteres** a **27% mais engajamento** do que posts curtos (<400 caracteres), com impressões medianas a subir de 575 (<400 caracteres) até 1.400 (2.501–3.000 caracteres)6. Contudo, o teste controlado no mesmo autor da Flypost (média amostral de ~1.000 caracteres) não encontrou um comprimento mágico universal4. A regra operacional é simples: só aumente a extensão enquanto estiver a acrescentar evidência, código ou contexto que eleve o *dwell time*, cortando depois cerca de 30% das palavras supérfluas na edição final29. No X, os posts virais de fundadores analisados pela Postel tiveram mediana de **248 caracteres** (outubro de 2026\) a **277 caracteres** (novembro de 2026\)57; se publicar uma *thread*, concentre a substância nos **primeiros 2 a 3 tweets** de forma autónoma, pois embora as *threads* não sofram a penalidade de diversidade de autor (0,5), uma queda acentuada de interação nos tweets seguintes penaliza a cadeia completa19. Fuja da *broetry* (uma frase dramática isolada por linha); agrupe o texto em parágrafos respiráveis de 2 a 3 linhas15.

Itens que dizem cobrir (15):

- `li.length.authoredup-372k-study` (confirmada · estudo-observacional · moderada) — AuthoredUp: 372.126 posts de perfis pessoais (set/2025–fev/2026).
- `li.length.authoredup-bands-table` (confirmada · estudo-observacional · moderada) — Engajamento e impressões medianos por faixa de caracteres.
- `li.length.authoredup-27pct-best-band` (parcial · estudo-observacional · moderada) — O "+27%" é a mediana da melhor faixa (≈+0,5 p.p.), não a média.
- `li.length.flypost-intra-creator` (parcial · estudo-observacional · moderada) — Flypost, mesmo criador: ≈+13–14%, sem número mágico.
- `li.length.comfort-band-not-target` (parcial · inferência · moderada) — 1.300–2.500 caracteres é faixa confortável, não meta.
- `li.length.write-to-depth` (parcial · opinião · baixa) — "Escrever até a profundidade da ideia" é opinião da Flypost, sem elo com dwell.
- `hn.style.cut-30pct-anecdote` (parcial · opinião · baixa) — Cortar ~30% do rascunho: anedota de Lucas F. Costa sobre posts de HN.
- `li.style.broetry-paragraphs-unverified` (nao-verificavel · opinião · muito-baixa) — "Fugir da broetry; parágrafos de 2–3 linhas": sem fonte verificada.
- `x.postel.out2026-nao-verificavel` (nao-verificavel · estudo-observacional · muito-baixa) — Números de out/2026 da Postel no manual: não verificáveis.
- `x.postel.nov2026-mediana-277` (confirmada · estudo-observacional · moderada) — Postel: mediana de 277 caracteres (2–29 nov/2026).
- `x.rank.diversity-formula` (parcial · código aberto · moderada) — Diversidade de autor: 0,5 é o decay; 2º post ×0,625 (floor 0,25), não ×0,5.
- `x.rank.threads-isencao-nao-estabelecida` (parcial · código aberto · baixa) — Isenção de threads no decaimento de autor não está estabelecida.
- `x.rank.thread-derank-inferencia` (parcial · opinião · baixa) — Rebaixar a thread inteira por queda de engajamento: só inferência de Tizkova.
- `fmt.thread.primeiros-2-3-autonomos` (confirmada · opinião · baixa) — Threads: os 2–3 primeiros tweets devem ser autônomos e fortes.
- `x.rank.diversity-scorer-atenua` (contexto · código aberto · moderada) — Scorer de diversidade de autor atenua posts repetidos.

**Julgamento: sim.** Todos os números e recomendações da linha têm item: AuthoredUp (amostra, faixas, "+27%"), Flypost (sem número mágico), a regra de escrever até a profundidade e cortar 30%, a mediana da Postel (248 não verificável, 277 confirmada), os 2–3 tweets, o 0,5 de diversidade, a isenção de threads e a queda da thread, e a *broetry*/parágrafos. Os `parcial` são correções de enquadramento (ex.: "+27%" é a melhor faixa), não lacunas de cobertura.

### 7. L051 — benchmarks à prova de crítica (parágrafo)

> **4. Benchmarks e Comparações Técnicas à Prova de Críticas.** Posts de performance viralizam entre programadores — e destroem credibilidade na hora se ocultarem metodologia. Como resume Brendan Gregg, *"todos os benchmarks estão errados até prova em contrário"*72. Para o post resistir ao escrutínio do HN, X e LinkedIn, explicite seis elementos no texto ou no repositório ligado: carga de trabalho representativa e estrutura de amostragem (*sampling frame*), não microbenchmarks artificiais73; especificações exatas de hardware, versões, ambiente e *warmup* para eliminar efeitos de cache fria74; **percentis p99 e latência máxima** em vez de médias isoladas (evitando o erro de *coordinated omission* documentado por Gil Tene)75; múltiplos ensaios com variância e sementes congeladas73; script reproduzível aberto; e verificação prévia pelas seis perguntas de auditoria de Gregg (*"Porque não o dobro? Quebrou algum limite? Deu erros? Reproduz-se? Importa em produção? Aconteceu mesmo?"*)75.

Itens que dizem cobrir (20):

- `exp.bench.viral-credibility-unverified` (nao-verificavel · opinião · muito-baixa) — Premissa "posts de performance viralizam" não verificada.
- `bp.bench.six-elements-editorial` (nao-verificavel · opinião · muito-baixa) — Os "seis elementos" são síntese editorial.
- `bp.bench.gregg-quote-presumption` (confirmada · opinião · moderada) — Citação de Gregg: "All benchmarks are wrong until proven otherwise".
- `bp.bench.representative-workload` (parcial · opinião · moderada) — Carga representativa: um cliente ab não é milhares de clientes.
- `bp.bench.sampling-frame-ai-term` (parcial · opinião · baixa) — "Sampling frame" é jargão de benchmark de IA, não de latência.
- `bp.bench.no-artificial-microbenchmarks` (parcial · inferência · baixa) — Microbenchmarks valem se rotulados como tais.
- `bp.bench.disclose-config-and-code` (confirmada · opinião · moderada) — Divulgar hardware, SO, versão, flags e o código do benchmark.
- `bp.bench.cold-hot-runs` (parcial · opinião · moderada) — Reportar execuções frias e quentes separadamente.
- `bp.bench.repeat-runs-consistency` (confirmada · opinião · moderada) — Repetir o benchmark e reportar a consistência (Gregg).
- `bp.bench.seeds-or-repeats` (parcial · opinião · baixa) — Sementes congeladas OU ensaios repetidos, não "e".
- `bp.bench.report-max-latency` (confirmada · opinião · moderada) — Gil Tene: "sempre meça o máximo" de latência.
- `bp.bench.report-p99-p999` (confirmada · opinião · moderada) — p99/p99.9 importam; descartar amostras ruins muda esses números.
- `bp.bench.coordinated-omission-def` (confirmada · opinião · moderada) — Coordinated omission (Gil Tene): o teste omite as amostras ruins.
- `bp.bench.gregg-checklist-seven` (corrigida · opinião · alta) — Checklist de Gregg (30/06/2018): sete perguntas, não seis.
- `bp.bench.gregg-was-it-tuned` (corrigida · opinião · alta) — "Was it tuned?": a pergunta que o manual omite.
- `bp.bench.gregg-why-not-double` (corrigida · opinião · moderada) — "Why not double?": qual é o limitador do benchmark?
- `bp.bench.gregg-did-it-break-limits` (extensao · opinião · moderada) — "Did it break limits?": teste de sanidade contra limites físicos.
- `bp.bench.gregg-did-it-error` (extensao · opinião · moderada) — "Did it error?": registre a % de operações com erro.
- `bp.bench.gregg-does-it-matter-translation` (nao-verificavel · opinião · muito-baixa) — "Does it matter?": tradução do manual não verificada.
- `bp.bench.cite-primary-sources` (parcial · opinião · moderada) — Fontes primárias a citar no bloco de benchmarks.

**Julgamento: sim.** Os seis elementos têm item (carga, *sampling frame*, microbenchmarks, configuração/código, frio/quente, ensaios/sementes, p99/máximo, *coordinated omission*, script), a citação de Gregg está confirmada e o checklist foi corrigido de seis para sete perguntas. Os dois itens `extensao` expandem perguntas que a linha já listava ("Quebrou algum limite?", "Deu erros?"); eles não são falsa cobertura porque o vínculo com a linha é real e o `caveat` diz que a pergunta já estava no manual.

### 8. L034 — desenho do estudo da Flypost (parágrafo)

> Para distinguir efeito real de popularidade da conta, o estudo controlado da Flypost (reexecutado em outubro de 2026 sobre mais de 116 mil posts de 2.400 criadores B2B) comparou cada criador **consigo próprio** — posts com determinada tática frente aos posts do mesmo autor sem essa tática (medindo reações, não impressões)4.

Itens que dizem cobrir (2):

- `exp.flypost-study-design` (confirmada · estudo-observacional · moderada) — Flypost: >116 mil posts de >2.400 criadores B2B, cada um comparado a si mesmo.
- `exp.flypost-not-controlled-experiment` (parcial · estudo-observacional · moderada) — Flypost não é experimento controlado: é comparação do criador consigo mesmo.

**Julgamento: sim.** O primeiro item confirma o desenho e o tamanho; o segundo corrige o rótulo "estudo controlado" (não há randomização) e registra o conflito de interesse. O veredito `parcial` do segundo é coerente: a linha diz "controlado", a base diz "observacional intra-criador".

### 9. L024 — LinkedIn, 360Brew e sinais (parágrafo)

> No LinkedIn, o modelo fundacional **360Brew** — descrito por análises técnicas do setor como um modelo de 150 mil milhões de parâmetros baseado em LLaMA 3, implementado em março de 2026 em substituição de cerca de 30 classificadores isolados — avalia em conjunto o texto do post, o perfil do autor e o histórico do leitor1. A retenção tornou-se crítica: segundo dados da SocialPilot (setembro de 2026), posts com **61 segundos ou mais** de *dwell time* médio atingem 15,6% de engajamento, contra apenas 1,2% nos posts percorridos em menos de 3 segundos16. Entre as ações mensuráveis, **Guardar (*Save*)** desponta como o sinal mais escasso e valioso: menos de 3% dos posts recebem sequer um guardado, mas análises da AuthoredUp e do relatório de Richard van der Blom (1,8 milhão de posts) associam 1 guardado a cerca de **4× a 5× o alcance de 1 like**, um aumento superior a 60% na probabilidade de aparecer em feeds sugeridos e **130% mais propensão** de o leitor seguir o autor6. Já os comentários pesam cerca de 2× um like nos dados da AuthoredUp — circulando estimativas mais altas (até 15× para comentários substantivos) em guias de fornecedores sem confirmação oficial do LinkedIn — e trocas reais nos comentários elevam o alcance até 2,4×1. Para empresas, existe uma regra prática incontornável: segundo dados da van der Blom e da Metricool, **perfis pessoais geram até 5× mais engajamento** do que páginas corporativas, cujos posts orgânicos alcançam apenas cerca de 1,6% a 2% dos seguidores1. O post sobre o seu produto deve ser escrito na primeira pessoa por quem o constrói, e não em voz institucional.

Itens que dizem cobrir (32):

- `li.rank.360brew-not-feed-fact` (refutada · oficial · moderada) — Não citar "360Brew" como o feed de mar/2026.
- `li.rank.jurka-360brew-discontinued` (refutada · oficial · alta) — Jurka (14/04/2026): o 360Brew não é usado no ranking; o teste foi encerrado.
- `li.rank.feed-2026-03-llm-gr` (parcial · oficial · moderada) — Feed oficial de mar/2026: retrieval por LLM + Generative Recommender.
- `li.rank.360brew-paper-150b` (confirmada · oficial · moderada) — Paper do 360Brew: 150B parâmetros, pesquisa pré-produção (jan/2025).
- `li.rank.360brew-base-mixtral` (corrigida · oficial · moderada) — 360Brew é construído sobre Mixtral 8x22, não LLaMA 3.
- `li.rank.360brew-30tasks-offline` (refutada · oficial · moderada) — 30+ tarefas em avaliação offline, não substituição de 30 classificadores.
- `li.rank.save-5x-like` (corrigida · estimativa-de-fornecedor · moderada) — Save ≈5× um like e 2× um comentário, não 4–5×.
- `li.rank.comment-2x-like` (parcial · estimativa-de-fornecedor · baixa) — Comentário ≈2× um like: estimativa atribuída à AuthoredUp.
- `li.rank.comment-weight-vendor-range` (confirmada · estimativa-de-fornecedor · baixa) — Peso do comentário vs like varia de 2× a 15× entre fornecedores.
- `li.rank.reply-threads-2-4x` (parcial · estimativa-de-fornecedor · baixa) — Respostas entre comentaristas: até 2,4× de alcance.
- `li.rank.save-follow-130` (parcial · estimativa-de-fornecedor · baixa) — "+130% de chance de seguir" após um save: origem divergente.
- `li.rank.saves-under-3pct` (confirmada · estimativa-de-fornecedor · baixa) — Menos de 3% dos posts recebem um save.
- `li.rank.suggested-feeds-60pct` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — ">60% de chance em feeds sugeridos": sem fonte, não usar.
- `li.rank.dwell-61s-15-6pct` (parcial · estudo-observacional · baixa) — 61+ s de dwell = 15,6% de engajamento vs 1,2%.
- `li.exp.vdb-2026-sample` (corrigida · estudo-observacional · moderada) — Algorithm Insights 2026: 1,3 mi de posts de 50.000 criadores.
- `li.ch.profile-vs-page-5x-refine-labs` (corrigida · estimativa-de-fornecedor · baixa) — Perfis pessoais ≈5× páginas: estudo Refine Labs com 7 perfis.
- `li.exp.company-page-2pct-of-feed` (corrigida · estimativa-de-fornecedor · baixa) — "≈2%" de páginas é parcela do feed, não % de seguidores.
- `li.360brew.implantado-mar2026-refutada-q01a` (refutada · oficial · moderada) — Refutada: 360Brew "implantado em mar/2026" no lugar de ~30 classificadores.
- `li.360brew.paper-150b-retirado-q01a` (confirmada · oficial · alta) — 360Brew: 150B parâmetros confirmados no paper retirado do arXiv.
- `li.360brew.base-llama3-nao-verificado-q01a` (nao-verificavel · oficial · muito-baixa) — 360Brew "baseado em LLaMA 3": não verificado.
- `li.360brew.origem-erro-fornecedores-q01a` (contexto · estimativa-de-fornecedor · baixa) — Origem do erro: fornecedores dizem "360Brew anunciado em 12/03/2026".
- `li.ranking.insumos-perfil-autor-q01a` (parcial · oficial · moderada) — Histórico do leitor sim; "perfil do autor" não aparece.
- `li.fornecedores.dwell-saves-pessoal-pagina-q01a` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Dwell 61 s, <3% com saves e perfil vs página não verificados.
- `li.fornecedores.save-comentario-multiplicadores-q01a` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Save ≈4–5× like e comentário ~2× (até 15×) não verificados; blog diz mito.
- `rank.linkedin-360brew.150b-confirmed` (confirmada · oficial · moderada) — 360Brew: os 150B de parâmetros conferem (arXiv 2501.16450).
- `rank.linkedin-360brew.paper-vs-deployment` (corrigida · oficial · moderada) — "Março de 2026" e "~30 classificadores" sem fonte; paper é de jan/2025.
- `rank.linkedin-360brew.signals-secondhand` (parcial · estimativa-de-fornecedor · baixa) — Post + autor + leitor como "um contexto único": só a zoomsphere (nível D) diz.
- `rank.linkedin.save-follow-comment-weights` (parcial · estimativa-de-fornecedor · baixa) — Pesos de save, follow e comentário: fonte secundária.
- `rank.linkedin.van-der-blom-1-8m-secondhand` (parcial · estudo-observacional · baixa) — Relatório de van der Blom (1,8 milhão de posts): tamanho citado de segunda mão.
- `exp.linkedin.personal-vs-page-2-5x` (parcial · estimativa-de-fornecedor · muito-baixa) — Perfil pessoal vs página = "várias vezes mais" (2–5×), não oficial.
- `exp.linkedin.page-organic-2pct-feed-share` (corrigida · estimativa-de-fornecedor · baixa) — ~2% é fatia do feed, não "1,6–2% dos seguidores".
- `rank.linkedin.l024-unverified-numbers` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Dwell, <3% de saves, 15×, 2,4× e "base LLaMA 3" não verificados.

**Julgamento: sim.** Todas as afirmações da linha têm item: o paper de 150B, a base Mixtral (corrige LLaMA 3), as 30+ tarefas (refuta a substituição de 30 classificadores), o feed de mar/2026, o save de 5×, o comentário de 2× (e a faixa de 2×–15×), o 2,4×, o 130%, o <3% de saves, o >60% não verificado, o dwell de 61 s, a amostra de van der Blom, os 5× de perfil vs página, o ~2% do feed e os insumos do ranking. Há itens duplicados de rodadas de pesquisa (Q01a) e a linha é a mais densa da amostra, mas nenhuma afirmação ficou sem item.

### 10. L167 — limites de mídia do Bluesky (linha de tabela)

> | **Bluesky** | **Retrato 4:5:** 1080×1350 ou 1600×2000; **Quadrado:** 1080×1080–2000×2000; **16:9:** 1200×675–1600×900 (máx. 4000×4000 px)144 | Máx. **2 MB exatos (2.000.000 bytes decimais, não MiB)** desde Abr/2026137; até 4 imagens no formato padrão (app.bsky.embed.images; galerias de 5–10 suportadas em clientes recentes desde Jun/2026, enquanto APIs/schedulers podem limitar a 4\)44. | Foto única exibe sem corte até **1:2** vertical; manter ≤2.000.000 bytes evita rejeição via API ou recompressão destrutiva137. | 1 MP4 até **10 min** e **300 MB** (desde Ago/2026); suporta até 20 faixas .vtt145. | Até **2.000 caracteres** na app; **exigido culturalmente** e **indexado por *Custom Feeds***147. |

Itens que dizem cobrir (21):

- `bsky.img.max-2000000` (confirmada · oficial · alta) — Imagem de até 2.000.000 bytes (2 MB decimais) desde 22/04/2026.
- `bsky.img.max-dimension-4000` (confirmada · oficial · alta) — Imagem de até 4000×4000 px (cliente e CDN, não o schema).
- `bsky.img.max-4-embed-images` (confirmada · oficial · alta) — Embed padrão aceita no máximo 4 imagens.
- `bsky.img.gallery-embed` (parcial · oficial · moderada) — Galeria tem limite suave de 10 e teto 20.
- `bsky.img.size-api-reject-unconfirmed` (parcial · oficial · moderada) — Rejeição pela API acima de 2.000.000 bytes não confirmada.
- `bsky.img.advice-unverified` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Tamanhos recomendados, corte 1:2 e dicas de exportação não verificados.
- `bsky.video.limits` (parcial · oficial · alta) — Vídeo de até 300 MB (04/06/2026) e 10 min (25/08/2026).
- `bsky.video.vtt-20-unverified` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — "Até 20 faixas .vtt" não verificado.
- `bsky.alt.max-2000` (confirmada · código aberto · alta) — Alt text de até 2.000 caracteres no app.
- `bsky.alt.indexed-by-feeds` (parcial · estimativa-de-fornecedor · baixa) — Alt text só é indexado por feeds cujo construtor implementa.
- `med.bluesky.image` (confirmada · oficial · alta) — Imagem até 2.000.000 bytes e 4000×4000 px desde abr/2026.
- `med.bluesky.image.compat` (parcial · oficial · moderada) — Limite de 2 MB parece inválido a software antigo; preferir ≤1 MB.
- `med.bluesky.image.count` (parcial · oficial · moderada) — Até 4 imagens no embed padrão; galeria >4 anunciada em 02/06/2026.
- `med.bluesky.video` (confirmada · código aberto · alta) — Vídeo de até 10 min e 300 MB no cliente oficial.
- `alt.bluesky.limit` (confirmada · código aberto · alta) — Alt text de até 2.000 caracteres no cliente oficial.
- `med.bluesky.unverified` (nao-verificavel · estimativa-de-fornecedor · muito-baixa) — Pixels, sem corte 1:2, "Ago/2026" e faixas .vtt não verificados.
- `med.all.ideals.unverified` (nao-verificavel · opinião · muito-baixa) — Metas "ideais" e conselhos de mídia do manual: opinião sem fonte.
- `alt.bluesky.limite-historico` (confirmada · código aberto · moderada) — Limite de alt de 1.000 (ago/2024) para 2.000 (até jan/2025).
- `alt.bluesky.cultura` (corrigida · estudo-observacional · moderada) — Alt é incentivado, não "exigido culturalmente".
- `alt.bluesky.feeds.busca` (parcial · estimativa-de-fornecedor · moderada) — Busca no alt é recurso de ferramentas de feed, não da plataforma.
- `med.bluesky.galeria.observada` (parcial · estudo-observacional · baixa) — Já havia posts com 5–10 imagens em 26/out/2026.

**Julgamento: sim.** As cinco células da linha têm itens: dimensões, 2.000.000 bytes, 4 imagens/embed e galeria, corte 1:2, vídeo de 10 min/300 MB, 20 faixas .vtt (não verificado), alt de 2.000 e indexação por Custom Feeds. Os itens `parcial` corrigem datas e generalizações (galeria desde junho, "desde Ago/2026", alt "exigido"), sem deixar célula sem cobertura.

### 11. L129 — mídia como decisão de retenção (parágrafo)

> Escolher a mídia de um post é uma decisão de retenção e de aderência à plataforma, não de decoração. O formato visual que domina o engajamento numa rede pode ficar atrás noutra — mas o erro mais caro em 2026 repete-se em todas: ilustrar posts técnicos ou de produto com imagens fotorrealistas genéricas geradas por IA.

Itens que dizem cobrir (5):

- `img.photoreal.generic-vendor-only` (parcial · estimativa-de-fornecedor · baixa) — Fotorrealismo genérico de IA em post técnico: só um fornecedor, só LinkedIn.
- `img.media-choice.unverified` (nao-verificavel · opinião · muito-baixa) — Dois princípios de mídia do manual sem fonte.
- `img.l129-media-choice-retention-linkedin-only-q32a` (parcial · estimativa-de-fornecedor · baixa) — Mídia como decisão de retenção: indício só no LinkedIn (nível D).
- `img.l129-format-dominance-across-networks-unverified-q32a` (nao-verificavel · opinião · muito-baixa) — Formato visual que domina numa rede e fica atrás noutra: não verificado.
- `img.l129-costliest-error-generic-ai-images-linkedin-only-q32a` (parcial · opinião · baixa) — "Erro mais caro em todas as redes": indício só no LinkedIn.

**Julgamento: sim.** As três afirmações da linha — mídia é decisão de retenção, o formato vencedor varia por rede, e o erro das imagens fotorrealistas genéricas — têm item. Os vereditos `parcial`/`nao-verificavel` são os corretos: a única fonte lida é de fornecedor e cobre só o LinkedIn; a linha generaliza para todas as redes.

## Limitações

- **Amostra de 11 de 106** (≈10,4%): o resultado não prova cobertura perfeita das outras 95 linhas; reduz o risco de falsa cobertura, não o elimina.
- **5 ids `GRAFICO1`–`GRAFICO5`** estão em `expected_lines`, mas não têm unidade correspondente em `manual_units.json` (as unidades são só linhas `L…`). O sorteio com semente 42 não os selecionou; se selecionasse, a leitura teria de ser feita na legenda do manual arquivado.
- **Julgamento semântico de um avaliador.** O critério é "a linha está assimilada e o veredito é coerente", não uma reverificação das fontes citadas. Nenhuma fonte externa foi aberta nesta tarefa.
- **Não corrigi vereditos defensáveis** que uma revisão mais dura poderia reclassificar (por exemplo, `extensao` nos dois itens de Gregg que expandem perguntas já listadas no manual; `parcial` vs `corrigida` em correções de enquadramento). O foco foi falsa cobertura comprovada.
- A cópia do manual e as unidades estão **fora do git**; o relatório registra o caminho usado para que a amostra seja reproduzível na máquina.

## Reprodução

```bash
python -c "import json,random; c=json.load(open('data/coverage.json',encoding='utf-8')); print(random.Random(42).sample(c['expected_lines'],11))"
python -m unittest tests.test_data_integrity
python scripts/check_skill.py
```
