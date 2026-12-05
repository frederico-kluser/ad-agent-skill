# Escrita: do fato ao post validado

Protocolo para escrever (ou revisar) texto de divulgação em PT-BR ou EN **sem** soar a texto automático e **sem** inventar nada.

## 1. Protocolo

1. **Fatos primeiro.** Monte `ficha-de-fatos.md` (id F1, F2…, valor com unidade, condições e origem): o que foi feito, para quem, a dor vivida, o número medido (antes/depois), a decisão e o trade-off, a limitação que ainda existe, a licença e o link. Sem número real? `[PREENCHER: número real]`.
2. **Título e gancho.** `ad.py titles formulas --platform <rede>` mostra as regras do canal, as fórmulas e a evidência. Escreva de 5 a 10 candidatos **só com fatos da ficha** e rode `ad.py titles score candidatos.txt --platform <rede> --facts ficha-de-fatos.md`; fique com os 3 melhores (seção 2).
3. **Molde.** `ad.py blueprint <nome>` (`show-hn`, `post-mortem`, `workflow-in-public`, `benchmark`, `saveable`, `humor`, `case-cliente`). Cada molde traz estrutura, o que fazer/evitar, **exemplos reais verificados** e **ressalvas de evidência**.
4. **Rascunho.** Siga a política de IA do canal (coluna "IA no texto" do `where`): **tolerada** = duas versões (enxuta e detalhada); **não verificada** = rascunho marcado para o autor reescrever; **proibida** = só roteiro de perguntas e revisão. Escreva na 1ª pessoa, com verbos diretos.
5. **Lint.** `ad.py lint rascunho.txt --platform <rede> [--blueprint <nome>]`. Corrija o que o achado pede; rode de novo até `aprovado` (ou `ajustar` justificado).
6. **Validação independente.** Os validadores do time (`ad.py agents`) não escreveram o texto: `v-lint` roda as ferramentas, `v-fatos` confere cada afirmação na ficha, `v-cetico` lê como o público do canal e `v-regras` confere as regras oficiais. No máximo 3 rodadas; o que sobrar vai para o relatório de validação.
7. **Revisão humana.** O usuário confere números, nomes e limitações. Avise o que ele **precisa** verificar.

> O linter mede **forma** (limites, dobra, padrões catalogados, resíduos de chatbot, segredos). A veracidade e a voz são do autor. Não "humanize" por substituição de palavras: troque vagueza por detalhe verificável.

## 2. Títulos e ganchos: o que a evidência sustenta

A evidência mais forte sobre títulos vem de testes A/B randomizados de manchetes de notícia em inglês (Upworthy 2013–15, Chartbeat 2015–20, Washington Post 2021–22) e de experimentos sobre clickbait. Não há estudo verificado de títulos no HN, LinkedIn, X, YouTube, Product Hunt, assunto de e-mail nem em português: nessas redes valem antes as regras oficiais e os estudos observacionais da própria rede (`ad.py titles formulas --platform <rede>`).

| Faça | Evidência | Força |
|---|---|---|
| Escreva de 5 a 10 variantes e deixe validadores (ou um teste real) escolherem | Nem modelos com todos os traços do texto acertaram a manchete vencedora em mais de 54–61% dos pares (acaso = 50%); repetir o mesmo teste repetiu a vencedora em só 74% dos de 2 variantes | testes A/B, alta (`title.ab.weakly-predictable`) |
| Diga o que foi feito ou medido, sem clickbait | Clickbait não rendeu mais cliques que a manchete simples (56% vs 37–52% de intenção de "ler mais") e derrubou credibilidade e compartilhamento, mais ainda em conteúdo verdadeiro | experimentos e um estudo observacional, moderada a alta (`title.clickbait.no-click-gain`, `title.clickbait.credibility-penalty`) |
| Prefira "eu" a "nós" em manchete; em conta de empresa, a voz de uma pessoa ou o nome do produto | "Eu" aumentou a chance de vencer o teste (β=+0,24); "nós" reduziu (β=−0,15); "você" sem efeito confiável | um registered report, moderada (`title.ab.pronoun-i-beats-we`) |
| Use palavras comuns e deixe o limite da rede decidir o comprimento | Simplicidade ajudou pouco (r=0,02–0,06); comprimento sem direção consistente | testes A/B, moderada (`title.ab.plain-words-length-no-rule`) |
| No LinkedIn, abra na 1ª pessoa e com o número medido; não abra com pergunta nem com "você precisa…" | +19% (1ª pessoa), ≈+8% (número), −17% (pergunta) e −10% ("você/seu") em reações, contra os outros posts do mesmo criador | observacional (Flypost), moderada |
| No Reddit, use o vocabulário do subreddit e nunca reaproveite um título | O título pesa menos que conteúdo, comunidade e horário; vocabulário da comunidade em dose intermediária foi melhor; repetir a redação previu resultado pior | observacional, moderada (`rd.title.community-vocabulary`) |
| No HN, `Show HN: Nome – o que faz`, título original, sem número gratuito nem elogio | Diretrizes oficiais; títulos reais ancorados numa categoria conhecida | oficial, alta (`hn.title.*`, `hn.show.*`) |

**Não use:** "lacuna de curiosidade dá +4,4%", "pergunta dá −3,3%", "número dá +2,1%" (rascunho de 2021 que os autores pediram para não citar: `title.refuted.banerjee-urminsky-draft`); "cada palavra positiva custa 1%" (não resistiu a outro dicionário nem à reanálise do mesmo arquivo); "título curto dá mais clique". Palavra negativa rende ≈+0,03 p.p. por palavra: cite o problema só quando ele for verdade.

**Como ler a pontuação:** `titles score` soma à base os sinais detectados, com peso = efeito medido na fonte × confiança; ela só ordena candidatos do mesmo pedido, nunca prevê cliques. Erro (isca de clique, promessa ao leitor, limite da rede, número fora da ficha) reprova; aviso pede ajuste. Sinal com confiança muito baixa (pergunta e "deveria" em manchete) só desempata.

## 3. Anatomia por rede

| Rede | O que escrever | Evite |
|---|---|---|
| **LinkedIn** | Gancho completo em ~140 caracteres (piso seguro; o corte do "ver mais" não é oficial); sem linha em branco no topo; 1ª pessoa; um número real; faixa de conforto 1.300–2.500 caracteres (não é meta); hashtags 0–2; se precisar de link, URL limpa no fim | Pergunta de abertura (−17%), "Comente PALAVRA" (−24%), bloco de 3+ hashtags (−8%/−6%), link no meio, negrito Unicode em palavra-chave, enquete (−58%, 47 criadores) |
| **X** | Até 280 (peso; URL = 23); 2–3 primeiros tweets de uma thread que se sustentam sozinhos; ≤2 hashtags (recomendação oficial) | Prometer "link na 1ª resposta é regra": é teste A/B no seu perfil |
| **Threads** | Até 500 (emoji conta por bytes UTF-8; deixe folga); ≤1 Topic Tag; até 5 links | Empilhar hashtags |
| **Bluesky** | Até 300 graphemes; alt text em toda imagem (fato principal primeiro); a hashtag/palavra exata do Custom Feed do nicho | Número "mágico" de hashtags (não verificado) |
| **Hacker News** | Título `Show HN: Nome – o que faz (detalhe técnico)` sem MAIÚSCULAS/`!`/elogio; 1º comentário do autor em prosa: o que é, a dor, uma decisão e o trade-off, limitações, licença, convite técnico | Texto gerado ou editado por IA (proibido), pedir votos, landing page/cadastro como destino |
| **Reddit** | Leia as regras do **subreddit**; título ≤300; declare afiliação quando for seu projeto; entregue valor técnico | Autopromoção sem ler as regras; r/brdev não aceita divulgar produto |
| **YouTube** | Título ≤100 que diz o que o vídeo mostra; descrição (≤5.000) com o resultado e o link do projeto no início, capítulos (00:00, 3 ou mais, 10 s cada) e o próximo vídeo; 1–3 hashtags; teste até 3 títulos no Teste A/B do Studio (decide por tempo de exibição). Molde `video-youtube`; detalhes em `references/youtube.md` | Título ou miniatura que prometem o que o vídeo não mostra (spam), mais de 60 hashtags (todas ignoradas), link na descrição de Short (não é clicável: use o vídeo relacionado), patrocínio sem marcar "promoção paga" |

## 4. Voz (PT-BR)

- **Primeira pessoa** e verbos concretos ("cortei", "medi", "descobri", "perdi duas semanas"). Escreva por quem constrói, não em voz institucional.
- **Detalhe de primeira mão**: erro real, p99, custo, versão, trecho de código, limitação. Posts com detalhes concretos e história pessoal tiveram mais reações (Flypost, observacional); modelos conseguem simular marcas de autenticidade, então valorize o que é **verificável**.
- **Ritmo**: misture frases curtas e explicações mais longas; não force. A variação do comprimento de frase é só uma pista.
- **Corte** ~30% das palavras supérfluas (regra de bolso). Fecho: o último fato concreto, ou **uma** pergunta técnica específica sobre um trade-off real. Evite "O que você acha?".
- **Fatos antes de adjetivos**: "p99 de 200 ms para 84 ms" vence "robusto e escalável".

## 5. Antes e depois

**Antes (reprovado: acúmulo de sinais de IA):**

> No cenário atual de desenvolvimento, é fundamental notar que a jornada de um programador não é apenas sobre código, é sobre transformar ideias em soluções robustas e inovadoras. Vamos mergulhar nisso. Aqui vai a verdade: alavancar o potencial da IA é crucial. 🚀 **Produtividade:** ganhe tempo… O que você acha? Comente "QUERO"!  #IA #Tecnologia #Inovação #Programação #Carreira

**Depois (aprovado):**

> Cortei a latência p99 da nossa API de 200ms para 84ms. Não usei cache.
>
> O problema: toda requisição abria uma conexão nova com o Postgres. No pico, o pool estourava e o p99 ia a 1,4s. Perdi duas semanas culpando o ORM.
>
> A causa estava num índice composto faltando em orders(customer_id, created_at). O EXPLAIN mostrava seq scan em 3 milhões de linhas.
>
> Criei o índice (migration 0042), subi o pool de 10 para 40 e medi de novo por 48h. O p50 ficou igual. O p99 caiu 58%.
>
> Limitação que ainda existe: o índice custa 600MB de disco e atrasa o INSERT em ~7%. Não sei se vale em tabelas que só recebem escrita.

O "depois" não passa no linter por truque: tem número, erro real, decisão, limitação e nenhum padrão de enchimento.

## 6. Corrigir cada achado do lint

| Achado | O que fazer |
|---|---|
| `limit.text` / `limit.title` | Corte, ou divida em thread/1º comentário. Confira a contagem (LinkedIn UTF-16 + folga; X por peso; Threads emoji = bytes; Bluesky graphemes) |
| `fold.hook_cut` / `fold.blank_line` | Traga o número, a falha ou o veredito para os primeiros ~140 caracteres; junte o gancho à frase seguinte |
| `hook.question` | Abra com o fato; guarde a pergunta para um fecho técnico específico |
| `cta.engagement_bait` | Entregue o valor no post; não exija palavra-chave nos comentários |
| `hashtags.count` / `hashtags.block_end` | Nomes técnicos no texto; apague o bloco do rodapé; respeite a política da rede (`ad.py limits <rede>`) |
| `links.body` | Evidência conflitante: decida a estratégia (URL limpa no fim se o clique importa; sem link se o alcance importa) e meça no seu perfil |
| `unicode.bold` | Hierarquia com quebras de linha; nada de negrito Unicode em palavra-chave |
| `ai.*` (paralelismo negativo, fecho dramático, aforismo, arranque encenado, espantalho) | Afirme direto o que a coisa é; termine no último fato; cada padrão é sinal **fraco** isolado, mas o acúmulo (`ai.accumulation`) reprova |
| `lex.blacklist` / `lex.cluster` | Troque adjetivo por medição, "serve como" por "é", conectivo por vírgula; reescreva à mão o parágrafo em cacho. É **indício**, não prova: o léxico de LLM muda por geração |
| `ai.chatbot_artifact`, `links.utm_chatbot`, `format.chatbot_residue` | Resíduo objetivo de colagem: apague (`Claro!`, `oaicite`, `utm_source=chatgpt.com`, `**negrito**`) |
| `proof.first_hand` | Acrescente um detalhe que só quem executou teria (erro, p99, custo, diff, limitação) |
| `secrets.leak` / `privacy.pii` | Remova, e **revogue** a credencial se ela já saiu da máquina; confirme que dados pessoais são públicos e consentidos (LGPD) |
| `alt.*` | Fato principal primeiro; sem "imagem de"; transcreva código/texto da captura; respeite o limite da rede |
| `youtube.chapters` | Comece a lista em 00:00, mantenha 3 ou mais marcações em ordem crescente e junte trechos com menos de 10 s; ou apague as marcações |

## 7. Hacker News: texto do autor

As diretrizes oficiais pedem: "Please don't put generated text in HN posts. Write your text yourself" e, nos comentários, "Don't post generated text or AI-edited text". Então:

- Entregue **roteiro de perguntas** (o que é, qual dor, qual decisão/trade-off, quais limitações, licença, como rodar) e **revise** o texto que o autor escrever; não escreva o título nem o 1º comentário por ele. Para o título, mostre `ad.py titles formulas --platform hn` e pontue os candidatos que ele escrever (`ad.py titles score`).
- `ad.py lint --kind title --platform hn` e `--blueprint show-hn` checam a forma.
- Show HN precisa de algo que se possa experimentar, de preferência sem cadastro; atualização pequena não conta; não peça votos nem a amigos.
