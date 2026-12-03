# Escrita: do fato ao post validado

Protocolo para escrever (ou revisar) texto de divulgação em PT-BR ou EN **sem** soar a texto automático e **sem** inventar nada.

## 1. Protocolo

1. **Fatos primeiro.** Peça: o que foi feito, para quem, a dor vivida, o número medido (antes/depois, com unidade e condições), a decisão e o trade-off, a limitação que ainda existe, a licença e o link. Sem número real? `[PREENCHER: número real]`.
2. **Molde.** `ad.py blueprint <nome>` (`show-hn`, `post-mortem`, `workflow-in-public`, `benchmark`, `saveable`, `humor`). Cada molde traz estrutura, o que fazer/evitar, **exemplos reais verificados** e **ressalvas de evidência**.
3. **Rascunho.** Duas versões por rede: enxuta (gancho + prova + convite) e detalhada. Escreva na 1ª pessoa, com verbos diretos.
4. **Lint.** `ad.py lint rascunho.txt --platform <rede> [--blueprint <nome>]`. Corrija o que o achado pede; rode de novo até `aprovado` (ou `ajustar` justificado).
5. **Revisão humana.** O usuário confere números, nomes e limitações. Avise o que ele **precisa** verificar.

> O linter mede **forma** (limites, dobra, padrões catalogados, resíduos de chatbot, segredos). A veracidade e a voz são do autor. Não "humanize" por substituição de palavras: troque vagueza por detalhe verificável.

## 2. Anatomia por rede

| Rede | O que escrever | Evite |
|---|---|---|
| **LinkedIn** | Gancho completo em ~140 caracteres (piso seguro; o corte do "ver mais" não é oficial); sem linha em branco no topo; 1ª pessoa; um número real; faixa de conforto 1.300–2.500 caracteres (não é meta); hashtags 0–2; se precisar de link, URL limpa no fim | Pergunta de abertura (−17%), "Comente PALAVRA" (−24%), bloco de 3+ hashtags (−8%/−6%), link no meio, negrito Unicode em palavra-chave, enquete (−58%, 47 criadores) |
| **X** | Até 280 (peso; URL = 23); 2–3 primeiros tweets de uma thread que se sustentam sozinhos; ≤2 hashtags (recomendação oficial) | Prometer "link na 1ª resposta é regra": é teste A/B no seu perfil |
| **Threads** | Até 500 (emoji conta por bytes UTF-8; deixe folga); ≤1 Topic Tag; até 5 links | Empilhar hashtags |
| **Bluesky** | Até 300 graphemes; alt text em toda imagem (fato principal primeiro); a hashtag/palavra exata do Custom Feed do nicho | Número "mágico" de hashtags (não verificado) |
| **Hacker News** | Título `Show HN: Nome – o que faz (detalhe técnico)` sem MAIÚSCULAS/`!`/elogio; 1º comentário do autor em prosa: o que é, a dor, uma decisão e o trade-off, limitações, licença, convite técnico | Texto gerado ou editado por IA (proibido), pedir votos, landing page/cadastro como destino |
| **Reddit** | Leia as regras do **subreddit**; título ≤300; declare afiliação quando for seu projeto; entregue valor técnico | Autopromoção sem ler as regras; r/brdev não aceita divulgar produto |

## 3. Voz (PT-BR)

- **Primeira pessoa** e verbos concretos ("cortei", "medi", "descobri", "perdi duas semanas"). Escreva por quem constrói, não em voz institucional.
- **Detalhe de primeira mão**: erro real, p99, custo, versão, trecho de código, limitação. Posts com detalhes concretos e história pessoal tiveram mais reações (Flypost, observacional); modelos conseguem simular marcas de autenticidade, então valorize o que é **verificável**.
- **Ritmo**: misture frases curtas e explicações mais longas; não force. A variação do comprimento de frase é só uma pista.
- **Corte** ~30% das palavras supérfluas (regra de bolso). Fecho: o último fato concreto, ou **uma** pergunta técnica específica sobre um trade-off real. Evite "O que você acha?".
- **Fatos antes de adjetivos**: "p99 de 200 ms para 84 ms" vence "robusto e escalável".

## 4. Antes e depois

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

## 5. Corrigir cada achado do lint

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

## 6. Hacker News: texto do autor

As diretrizes oficiais pedem: "Please don't put generated text in HN posts. Write your text yourself" e, nos comentários, "Don't post generated text or AI-edited text". Então:

- Entregue **roteiro de perguntas** (o que é, qual dor, qual decisão/trade-off, quais limitações, licença, como rodar) e **revise** o texto que o autor escrever; não escreva o título nem o 1º comentário por ele.
- `ad.py lint --kind title --platform hn` e `--blueprint show-hn` checam a forma.
- Show HN precisa de algo que se possa experimentar, de preferência sem cadastro; atualização pequena não conta; não peça votos nem a amigos.
