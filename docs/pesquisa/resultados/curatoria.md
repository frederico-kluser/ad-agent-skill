# Curadoria da rodada 5 — resultados L1–L9 para a base de conhecimento

Data: **03/12/2026**. Branch de trabalho: `feat/research-round5` (worktree `t61`). Escopo: converter as afirmações
centrais de `docs/pesquisa/resultados/L1.json`…`L9.json` em itens de `data/kb.json`, criar as fontes em
`data/sources.json`, atualizar o `caveat` de itens existentes quando o resultado acrescentou nuance/escopo, e
recalcular `data/coverage.json`.

Regras aplicadas: `title` ≤ 80, `claim` ≤ 320, `caveat` ≤ 260 com trecho literal ≤ 200 + data de acesso + escopo;
`verified_on` = `2026-12-03`; `manual_lines` = `["EXT"]`, `manual_verdict` = `extensao` (salvo diagnóstico
`nao-verificavel`); `q` = `pai` da lacuna; `verification_level` = `integral` somente quando **todas** as fontes do
item foram lidas por inteiro. Os JSON foram gravados com `indent=1`, `ensure_ascii=False`, sem BOM e sem newline
final; o round-trip `json.dumps(json.loads(texto), indent=1, ensure_ascii=False) == texto` foi validado nos três
arquivos.

## 1. Resumo por lacuna

| Lacuna | `pai` | Itens criados | Itens com `caveat` atualizado | Estado final |
|---|---|---:|---:|---|
| L1 — regra do HN sobre IA, título e promoção | Q5.1 | 0 | 4 | fechada (já coberta; caveats desobsoletizados) |
| L2 — matriz “texto de IA” por canal | Q34.2 | 4 | 1 | parcial (Threads e r/brdev sem regra viva) |
| L3 — regras/tamanho/atividade do ecossistema BR | Q29 | 7 | 3 | parcial (texto vivo do r/brdev segue 403) |
| L4 — distribuição de impressões/engajamento/cliques | Q30 | 8 | 0 | parcial (não existe distribuição por faixa) |
| L5 — taxa-base dos “posts de alto desempenho” | Q10 | 2 | 0 | fechada (a resposta é “não há taxa-base publicada”) |
| L6 — penalização de link externo | Q16 | 3 | 0 | contestada (correlação ≠ causa; estudos divergem) |
| L7 — números de fornecedores valem para PT-BR/dev? | brief | 2 | 1 | fechada (ausência de recorte documentada) |
| L8 — reenquadrar lançamento como pergunta técnica | Q29.3 | 3 | 0 | fechada (regra por objetivo; sem ban documentado) |
| L9 — fontes oficiais bloqueadas | brief | 3 | 8 | parcial (Cards do X e PDF da ANPD seguem ilegíveis) |
| **Total** | | **32** | **17** | |

IDs novos (32), na ordem em que entraram em `coverage.json → lines.EXT.items`:

```text
L2  ch.product-hunt.llm-comments-ban
    ch.tabnews.no-ai-text-rule
    ch.bluesky.no-ai-text-rule
    ch.threads.ai-text-unverified
L3  ch.r-brdev.rules-archive-q29c
    ch.r-brdev.size-archive-q29c
    ch.r-brdev.activity-archive-q29c
    ch.tabnews.activity-api-q29c
    ch.tabnews.pitch-share-api-q29c
    ch.newsletter-filipe-deschamps.audience-q29c
    ch.tdc.call4papers-guests-q29c
L4  meas.x.metrics-public-private-q30
    meas.linkedin.org-share-stats-q30
    meas.threads.insights-owner-only-q30
    meas.bluesky.viewcount-q30
    meas.reddit.post-insights-q30
    exp.metricool.2026-means-q30
    exp.metricool.follower-band-q30
    exp.x.mean-vs-median-q30
L5  exp.blueprints.survivorship-denrell-q10
    exp.gaps.no-baseline-nonviral-x-q10
L6  x.links.code-no-url-filter-q16
    li.links.no-official-link-penalty-q16
    th.links.mosseri-no-downrank-q16
L7  exp.benchmarks.no-br-ptbr-dev-cut-q30
    exp.flypost.follower-band-q30
L8  ch.r-brdev.launch-ban-2026-q29c
    ch.r-brdev.personal-vs-product-criteria-q29c
    ch.tabnews.pitch-disfarcado-q29c
L9  cmp.reddit.no-global-ai-rule-q34b
    meas.x.cards-specs-unverified
    cmp.anpd.guia-pdf-ilegivel
```

## 2. Lacuna a lacuna

### L1 — HN: texto de IA, título sem destaque e uso “principalmente promocional” (Q5.1) — **fechada**

Nenhum item novo: as afirmações centrais já estavam em `hn.ai.generated-text`, `hn.ai-comments-banned`,
`hn.title.no-hype`, `hn.title.site-and-media`, `hn.promotion.rule`, `hn.show.definition`, `hn.show.off-topic` e
`hn.show-hn.rules-detail-q31b`. O L1 reconfirmou `newsguidelines.html` e `showhn.html` na íntegra (HTTP 200).

Caveats atualizados (também usados pelo L9):

- `hn.ai.generated-text` — passou a dizer que **não há regra de título específica para IA**, mas as regras gerais
  de título existem (sem caixa alta/exclamação, sem “saying how great an article is”).
- `hn.show-hn.prefixo-e-escopo` — removida a alegação de que `newsguidelines.html` “falhou ao ser lida”; a página
  foi lida na íntegra e não traz regra de `Ask HN`.
- `hn.l077-hashtags-flags-unverified-q31b` — o “não verificado” agora é **ausência de fonte** (a página foi lida e
  não menciona hashtags), não falha de leitura.
- `hn.l077-show-ask-prefix-partial-q31b` — idem; `Tell HN` e `Launch HN` seguem não verificados.

Pendente: data de entrada da regra de IA (a página não é datada); limite de 80 caracteres do título (só fontes D);
FAQ/formatdoc do HN não foram relidos nesta rodada.

### L2 — Matriz “texto gerado/editado por IA” por canal (Q34.2) — **parcial**

Itens criados (4):

| id | afirmação | tipo/confiança |
|---|---|---|
| `ch.product-hunt.llm-comments-ban` | Commenting Guidelines proíbem comentários de IA (“No LLMs or Chrome extensions please!”), inclusive o 1º do lançamento | oficial / moderada |
| `ch.tabnews.no-ai-text-rule` | Termos (11/09/2022) e FAQ não têm cláusula sobre texto de IA; “tolerada” é inferência | inferencia / moderada |
| `ch.bluesky.no-ai-text-rule` | Guidelines de 19/09/2025 não proíbem texto de IA nem exigem rótulo | inferencia / moderada |
| `ch.threads.ai-text-unverified` | Termos/Guia do Threads só renderizam no cliente (9 caracteres); regra de texto não lida | pratica / baixa, `nao-verificavel` |

Caveat atualizado (1): `ch.lobsters.invite-spam` — o post de moderação sobre `ai-tooling` confirma que IA/LLM sem
autoria humana significativa é spam; discutir IA e usá-la com autoria humana não é proibido.

Já cobertos: HN (`hn.ai.generated-text`, `hn.ai-comments-banned`), LinkedIn (`li.policy.ai-assist-ok-voice`),
mídia sintética (`cmp.linkedin.pcp-midia-sintetica`, `cmp.x.rules-midia-sintetica`), r/programming
(`rd.programming.ia-llm-fora-de-topico`), Lobsters (`ch.lobsters.invite-spam`), TabNews (`ch.tabnews`,
`ch.tabnews.faq-commercial-ban`), comparativo (`ch.compare.self-promo-tolerance`).

Estado: 8 dos 10 canais com fonte lida. **Threads** continua sem regra legível; **r/brdev** não tem regra viva
(403), mas o arquivo e os comunicados de moderação do L3/L8 cobrem o que a base precisava operacionalmente.
Pendente: regra de descrição/tagline do Product Hunt; texto de IA no Threads; regra viva do r/brdev.

### L3 — r/brdev, TabNews, newsletters e eventos BR (Q29) — **parcial**

Itens criados (7):

| id | afirmação | tipo/confiança |
|---|---|---|
| `ch.r-brdev.rules-archive-q29c` | Arquivo de 24/01/2025: 8 regras, nenhuma anti-autopromoção; sidebar permite/encoraja conteúdo próprio com [OC] | pratica / baixa |
| `ch.r-brdev.size-archive-q29c` | 331.398 inscritos; 104.623 posts; 1.535.207 comentários até 23/11/2026 | pratica / baixa |
| `ch.r-brdev.activity-archive-q29c` | 24–78 posts/dia (média 50,7; mediana 53,5) em 19/11–02/12/2026 | estudo-observacional / moderada |
| `ch.tabnews.activity-api-q29c` | 100 posts em 52,3 h = 45,5/dia, de 80 autores | estudo-observacional / moderada |
| `ch.tabnews.pitch-share-api-q29c` | 38% com “Pitch”; mediana 1 TabCoin; 82% sem comentário | estudo-observacional / moderada |
| `ch.newsletter-filipe-deschamps.audience-q29c` | 102.596 leitores ativos (autodeclarado); sem regra de submissão/patrocínio | oficial / baixa |
| `ch.tdc.call4papers-guests-q29c` | Convidados e patrocinadores também submetem pelo Call4Papers | oficial / moderada |

Caveats atualizados (3): `ch.r-brdev` (o post de 09/09/2026 é SAC, não texto de regra; 8 regras arquivadas sem
anti-autopromoção), `ch.r-brdev.self-promo-rule-q29c` (a restrição datada é a TAG Projetos, 28/04/2025) e
`ch.tdc.call4papers-q29c` (convidados/patrocinadores também submetem).

Já cobertos: `ch.tabnews`, `ch.tabnews.faq-commercial-ban`, `ch.tabnews.own-project-and-pitch`,
`ch.tabnews.tabcoins`, `ch.tabnews.scale-community-dataset`, `ch.tdc.call4papers-q29c`,
`ch.data-hackers.audience-2023-q29c`, `ch.br.events-other-than-tdc-unverified-q29c`.

Pendente: texto vivo de `/r/brdev/about/rules` (403 em reddit.com, old.reddit e API); data do snapshot de
inscritos; tamanho/audiência do TabNews (não publicado); regras de Discord/Telegram/WhatsApp BR; outras
newsletters e eventos; recorte BR de LinkedIn/X/Threads/Bluesky para devs.

### L4 — Distribuição de impressões, engajamento e cliques (Q30) — **parcial**

Itens criados (8):

| id | afirmação | tipo/confiança |
|---|---|---|
| `meas.x.metrics-public-private-q30` | X: impressões públicas; cliques em link/cliques no perfil/engajamentos non-public, só o autor, 30 dias | oficial / alta |
| `meas.linkedin.org-share-stats-q30` | Organization Share Statistics só ao admin da Página (`rw_organization_admin`) | oficial / alta |
| `meas.threads.insights-owner-only-q30` | Insights do Threads só do próprio usuário; cliques não são por post | oficial / alta |
| `meas.bluesky.viewcount-q30` | `viewCount` aproximado, só do autor, omitido abaixo de 100 views | pratica / moderada |
| `meas.reddit.post-insights-q30` | Views/upvotes/shares só no Post Insights do autor | oficial / moderada |
| `exp.metricool.2026-means-q30` | Metricool: LinkedIn 813/14,16; X 2.711/42,71; Threads 1.536/24,81; Bluesky 16,38 | estudo-observacional / baixa |
| `exp.metricool.follower-band-q30` | <100 mil: Bluesky 10,32 vs X 7,67; 100 mil–1 mi: Threads 83.374 vs X 12.031 | estudo-observacional / baixa |
| `exp.x.mean-vs-median-q30` | Média 2.711 (Metricool) e mediana <100 (Buffer) são populações diferentes | inferencia / moderada |

Já cobertos: `x.exp.buffer-baseline`, `x.reach.tier-medians`, `x.reach.premium-10x`,
`exp.engagement.medians-linkedin-x-threads-2025`, `exp.buffer.platform-medians-2025`,
`med.buffer.platform-metrics`, `fmt.buffer.bluesky-interactions`, `exp.gaps.no-benchmark-without-method`.

Estado: a distribuição pedida **não existe em fonte aberta**. Só o X permite, via API, `impression_count` de post
público; cliques orgânicos e impressões de terceiros nas demais redes não são públicos. O L4 não encontrou
percentis por faixa de seguidores. Pendente: tabelas completas da Metricool (PDF gated); impressões/cliques de
conta pequena por rede; `viewCount` do Bluesky (data de entrada no lexicon); Post Insights via API OAuth.

### L5 — Taxa-base dos padrões de “alto desempenho” (Q10) — **fechada**

Itens criados (2):

| id | afirmação | tipo/confiança |
|---|---|---|
| `exp.blueprints.survivorship-denrell-q10` | Denrell (2003): amostras de sobreviventes subamostram o fracasso; casos de sucesso não têm denominador | inferencia / alta |
| `exp.gaps.no-baseline-nonviral-x-q10` | Nenhuma fonte publica composição de não virais nem autores 0–1.000; transferência é hipótese | inferencia / baixa, `nao-verificavel` |

Já cobertos: `x.postel.viral-criterio`, `x.postel.janela-movel-coorte`, `hook.postel.nov2026-aberturas`,
`med.postel.nov2026-midia-69pct`, `fmt.x.postel-69-photo-video`, `x.postel.out2026-nao-verificavel`,
`exp.hn.show-hn-base-rate-median-2`, `exp.hn.show-hn-baseline-median-2pts`,
`hook.flypost-number-first-line-8pct`, `exp.flypost-study-design`.

Resposta: os 32%/42% do manual não são citáveis (edição de out/2026 não é mais legível); os 33%/69% de 2–29/nov/2026
são composição de virais, sem denominador. A taxa-base existe para o HN (mediana 2 pontos; p99 263 em 188.085
posts); para o X não há. Pendente: composição dos posts não virais dos mesmos criadores; coorte de autores que
começaram de 0 seguidores.

### L6 — Penalização de link externo em LinkedIn, X e Threads (Q16) — **contestada**

Itens criados (3):

| id | afirmação | tipo/confiança |
|---|---|---|
| `x.links.code-no-url-filter-q16` | README/`param.rs` não têm filtro que rebaixe URL; ações de link têm peso positivo | codigo-aberto / alta |
| `li.links.no-official-link-penalty-q16` | Nenhum documento oficial do LinkedIn até 24/10/2026 diz que link é rebaixado | inferencia / moderada |
| `th.links.mosseri-no-downrank-q16` | Mosseri (2024–2025) nega downrank intencional; links “valem pouco” | opiniao / baixa |

Já cobertos: `x.links.bier-musk-2026`, `x.w26.positive-weights`, `x.weights.2026.defaults`,
`x.links.first-reply-rule`, `x.links.opentweet-2026`, `li.links.reach-loss-16-36pct-not-60`,
`li.links.comment-link-hidden-80pct-converts-5-2x`, `li.links.ordinal-company-page-vs-personal`,
`li.links.flypost-13pct-observational`, `li.links.first-comment-penalized-unproven`,
`li.links.goal-based-link-placement`, `th.links.penalty-2024-unverified`.

A contestação está registrada também nos itens equivalentes já existentes
`li.links.first-comment-penalized-unproven`, `li.links.claims-unverified`, `th.links.penalty-2024-unverified` e
`x.links.has-link-code-unverified` (todos `nao-verificavel` ou `parcial`), por isso **não** foi criado um novo item
só para declarar a lacuna.

Estado: **não prescrever** “link no comentário” nem “nunca ponha link”. No X, negar penalização explícita e não
tratar “link na 1ª resposta” como regra; no LinkedIn/Threads, declarar “sem comprovação” e escolher por objetivo
(alcance vs clique), medindo A/B no próprio perfil. Pendente: posts originais de Musk/Bier/Graham; changelog do
`xai-org/x-algorithm`; comentário original de Roth; nenhum estudo mediu alcance **e** cliques nos mesmos posts.

### L7 — Números de fornecedores valem para PT-BR e dev? (brief) — **fechada**

Itens criados (2):

| id | afirmação | tipo/confiança |
|---|---|---|
| `exp.benchmarks.no-br-ptbr-dev-cut-q30` | Nenhum dos seis fornecedores tem recorte Brasil/PT-BR/dev; só Flypost, Postel e Sprout declaram escopo anglófono | inferencia / moderada |
| `exp.flypost.follower-band-q30` | Flypost: 26 reações (5–10 mil), 139 (100–500 mil); piso de 1.000 seguidores | estudo-observacional / moderada |

Caveat atualizado (1): `exp.flypost-study-design` — “English-speaking B2B creators”, piso de 1.000 seguidores.

Já cobertos: `fmt.buffer.sample-52m`, `med.buffer.denominator-ambiguous`,
`paid.linkedin.cpm-benchmarks-q31c`, `paid.linkedin.metadata-method-conflict-q31c`,
`ai.brand24.228mil-48pct-negativo-q19a`, `ai.brand24...`, `ai.sprout.unfollow-ai-slop`,
`ai.sprout.unlabeled-ai-top-gripe`.

Resposta: **não** — nenhum dos seis publica recorte Brasil/PT-BR/dev; a faixa 0–999 seguidores continua “sem base
verificada” porque o piso da Flypost é 1.000. Pendente: benchmark de ferramentas brasileiras (MLabs, Etus,
Postgrain…); PDF de metodologia do Sprout Q1 2026 (404); frame amostral da Brand24.

### L8 — Reenquadrar lançamento como “pergunta/revisão técnica” (Q29.3) — **fechada**

Itens criados (3):

| id | afirmação | tipo/confiança |
|---|---|---|
| `ch.r-brdev.launch-ban-2026-q29c` | 24/03/2026: “Pare de usar o sub como lançamento de produto”; “quer usuário? idem” | oficial / moderada |
| `ch.r-brdev.personal-vs-product-criteria-q29c` | 09/09/2026: projeto pessoal pode, produto não; anunciar o produto não é o local | oficial / moderada |
| `ch.tabnews.pitch-disfarcado-q29c` | Pitch é definido pelo objetivo, não pelo formato; disfarçar de pergunta contorna a regra | inferencia / moderada |

Caveats atualizados: `ch.r-brdev` e `ch.r-brdev.self-promo-rule-q29c` (ver L3).

Já cobertos: `ch.r-brdev.framing-technical-inference-q29c` (a inferência antiga agora tem fonte), `ch.tabnews`,
`ch.tabnews.own-project-and-pitch`, `ch.r-brdev.tag-projetos...` (via `ch.r-brdev`).

Estado: reenquadrar é legítimo quando a substância muda (pergunta técnica genuína, projeto aberto a contribuição);
é evasão quando a intenção continua sendo captar usuários. Sanção documentada: remoção sem aviso no r/brdev;
banimento por esse motivo específico não aparece nas fontes lidas. Pendente: texto numerado da regra 9; exceção
escrita para “projeto pessoal”; caso de moderação do TabNews sobre pitch sem rótulo.

### L9 — Fontes oficiais bloqueadas: outra rota? (brief) — **parcial**

Itens criados (3):

| id | afirmação | tipo/confiança |
|---|---|---|
| `cmp.reddit.no-global-ai-rule-q34b` | Reddit tem 8 regras de plataforma; nenhuma proíbe texto de IA | oficial / alta |
| `meas.x.cards-specs-unverified` | Cards do X: developer.x.com só shell, docs.x.com 404, “Cards” fora do llms.txt | pratica / baixa, `nao-verificavel` |
| `cmp.anpd.guia-pdf-ilegivel` | PDF do guia da ANPD devolve só a ficha (6,99 MB); texto não extraído | oficial / baixa, `nao-verificavel` |

Caveats atualizados (8):

- `x.limit.premium-long` — página viva 200; 25.000 no desktop e 4.000 em iOS/Android **na mesma página**.
- `ch.product-hunt.schedule-1201-pt` — Help Center e Wayback respondem 200; o 403 era da ferramenta.
- `ai.linkedin.cr-metadata-iptc-xmp-exif`, `img.l140-cr-badge-metadata-disclosure-q32a`,
  `cmp.linkedin.cr-icon-c2pa-d-level`, `cmp.linkedin.cr-socialnexis-only-claims` — a ajuda oficial do LinkedIn
  (integral, 03/12/2026) confirma ícone C2PA e auto-atestação; IPTC/XMP/EXIF e “sem punição” seguem só na SocialNexis.
- `rd.regras-plataforma-2-e-5` e `cmp.reddit.regra-2-participacao-autentica` — as 8 Reddit Rules foram lidas na
  íntegra; `support-reddithelp.com` abriu; `read` da fonte passou a `integral` (por isso o `verification_level`
  desses dois itens virou `integral`).

Já cobertos: HN (`hn.ai.generated-text` e correlatos), LinkedIn engineering (`li.feed.mecanismo-oficial-12mar2026-q01a`),
C2PA (`li.c2pa.ajuda-oficial-q01a`, `cmp.c2pa.linkedin-icon`), Reddiquette (`rd.regra-9-1-diretriz-de-comunidade`),
ANPD (`cmp.anpd.cookies-base-legal`, `cmp.anpd.banner-consentimento`).

Estado: 7 das 9 fontes críticas foram lidas; 1 é alcançável mas não extraível (PDF da ANPD) e 1 não foi localizada
(Cards do X). Pendente: varrer `docs.x.com/llms-full.txt`; baixar e extrair os dois PDFs da ANPD com `pdftotext`;
reler os artigos 4 e 8 do Help do Product Hunt; procurar o Help do LinkedIn sobre specs de imagem/alt text;
regras de subreddit (r/brdev, r/webdev) continuam sem rota viva.

## 3. Fontes novas (26)

`help-producthunt-com-en-articles-10030102-commenting-guidelines`, `bsky-social-about-support-community-guidelines`,
`threads-com-terms-of-use`, `meta-com-en-gb-help-artificial-intelligence-1783222608822690`,
`arctic-shift-photon-reddit-com-api-subreddits-rules-subreddits-brdev`,
`arctic-shift-photon-reddit-com-api-subreddits-search-subreddit-brdev`,
`arctic-shift-photon-reddit-com-api-posts-search-aggregate-created-utc-frequency-day-s`,
`tabnews-com-br-api-v1-contents-strategy-new-per-page-100`, `filipedeschamps-com-br-newsletter`,
`docs-x-com-x-api-fundamentals-metrics`,
`learn-microsoft-com-en-us-linkedin-marketing-community-management-organizations-share`,
`developers-facebook-com-docs-threads-insights`,
`pub-dev-documentation-bluesky-2-19-0-app-bsky-feed-defs-postview-postview-html`,
`redditinc-com-news-making-reddit-easier-new-tools-for-engaging-and-contributing`,
`metricool-com-social-media-study`,
`netinfluencer-com-social-media-saturation-reaches-tipping-point-as-content-volume-outp`,
`pubsonline-informs-org-doi-abs-10-1287-orsc-14-2-227-15164`, `eksis-io-blog-how-linkedin-ranks-posts`,
`engadget-com-social-media-threads-users-still-barely-click-links-170139103-html`,
`sproutsocial-substack-com-p-less-slop-more-intention-how-2026`,
`sproutsocial-com-insights-the-state-of-social-media`,
`reddit-com-r-brdev-comments-1s2n11r-modera-o-pare-de-usar-o-sub-como-lan-amento-de`,
`reddit-com-r-brdev-comments-1wb66i6-comment-p8ufhuu`,
`developer-x-com-en-docs-x-for-websites-cards-overview-abouts-cards`, `docs-x-com-llms-txt`,
`gov-br-anpd-pt-br-centrais-de-conteudo-materiais-educativos-e-publicacoes-processo-guia`.

Todas com `accessed = 2026-12-03`, `tier` A–D conforme a fonte, `type` e `venue` preenchidos. A fonte existente
`redditinc-com-policies-reddit-rules` teve `read` alterado de `trechos` para `integral` (leitura integral do L9).

## 4. Cobertura

`data/coverage.json → lines.EXT.items` passou de 546 para **578** ids. `lines.*.verdicts` foi recalculado para
**todas as 114 linhas** a partir do `manual_verdict` de cada item; não há id órfão, item fora da cobertura nem
divergência entre `items` e `verdicts`.

Novo `EXT.verdicts`:

```json
{"extensao": 556, "nao-verificavel": 16, "contexto": 2, "parcial": 3, "confirmada": 1}
```

## 5. Verificação obrigatória

### 5.1 `python scripts/check_skill.py`

```text
PASS: pacote, frontmatter, links, JSON, Python, formato, fontes, cobertura e pins
Nota: verificação offline local; não substitui revisão semântica nem os testes (python -m unittest discover -s tests).
```

### 5.2 `python -m unittest tests.test_data_integrity`

```text
Ran 57 tests in 2.18s

OK
```

### 5.3 `python -m unittest discover -s tests`

```text
Ran 481 tests in 39.1s

FAILED (failures=3)
```

As 3 falhas são **exatamente** `tests/test_readme_counts.py`, porque o README ainda traz os números antigos:
`test_item_and_source_totals` (1.305 ≠ 1.337), `test_manual_verdicts` (178 ≠ 182) e
`test_sources_by_tier_and_reading_depth` (262 ≠ 278). O README **não foi editado** (fora do escopo desta tarefa).
Números novos para atualizar o README:

| Campo | README atual | Novo valor |
|---|---:|---:|
| itens verificados | 1.305 | **1.337** |
| fontes | 704 | **730** |
| fontes de nível A | 262 | **278** |
| fontes lidas por trechos | 630 | **641** |
| fontes lidas na íntegra | 74 | **89** |
| afirmações corrigidas | 46 | **46** (sem mudança) |
| afirmações refutadas | 9 | **9** (sem mudança) |
| parcialmente confirmadas | 337 | **337** (sem mudança) |
| não verificáveis | 178 | **182** |
| unidades substantivas do manual | 106 | **106** (sem mudança) |

Complemento (não cobrado pelo teste): `items_by_verification_level` = `trechos` 1.223 / `integral` 114;
`items_by_type` = oficial 392, opiniao 296, estimativa-de-fornecedor 221, estudo-observacional 218,
codigo-aberto 82, inferencia 47, estudo-controlado 42, pratica 39; `sources.by_tier` = A 278, B 112, C 101, D 239.

### 5.4 `python scripts/ad.py kb search` — um termo por lacuna

Saídas recortadas (primeira linha de cada item novo):

```text
$ python scripts/ad.py kb search "texto gerado HN"
[hn.ai.generated-text] HN proíbe texto gerado ou editado por IA em posts e comentários ...
    Ressalva: ... Não há regra de título específica para IA; as regras gerais de título existem ...

$ python scripts/ad.py kb search "No LLMs"
[ch.product-hunt.llm-comments-ban] Product Hunt: comentários gerados por IA são proibidos ('No LLMs') ...
$ python scripts/ad.py kb search "texto de IA Bluesky"
[ch.bluesky.no-ai-text-rule] Bluesky: Guidelines (19/09/2025) sem regra de texto de IA ...
[ch.threads.ai-text-unverified] Threads: regra de texto de IA não verificada ...

$ python scripts/ad.py kb search "331.398"
[ch.r-brdev.size-archive-q29c] r/brdev: 331.398 inscritos e 104.623 posts no arquivo ...
$ python scripts/ad.py kb search "r/brdev lançamento"
[ch.r-brdev.launch-ban-2026-q29c] r/brdev: moderação proíbe o sub como lançamento (24/03/2026) ...

$ python scripts/ad.py kb search "Metricool"
[exp.metricool.2026-means-q30] Metricool 2026: médias por post (LinkedIn 813; X 2.711; Threads 1.536) ...
[exp.metricool.follower-band-q30] Metricool: 10,32 interações (Bluesky) vs 7,67 (X) abaixo de 100 mil ...
[exp.x.mean-vs-median-q30] X: média (2.711) e mediana (<100) descrevem populações diferentes ...

$ python scripts/ad.py kb search "sobreviventes"
[exp.blueprints.survivorship-denrell-q10] Blueprints: amostra de sobreviventes subestima o fracasso ...

$ python scripts/ad.py kb search "rebaixe post com URL"
[x.links.code-no-url-filter-q16] X: código aberto não tem filtro que rebaixe post com URL ...
[li.links.no-official-link-penalty-q16] LinkedIn: nenhum documento oficial diz que links são rebaixados ...
[th.links.mosseri-no-downrank-q16] Threads: Mosseri nega rebaixamento intencional de links ...

$ python scripts/ad.py kb search "recorte Brasil"
[exp.benchmarks.no-br-ptbr-dev-cut-q30] Nenhum dos seis fornecedores tem recorte Brasil, PT-BR ou dev ...
[exp.flypost.follower-band-q30] Flypost: medianas por faixa — 26 reações (5-10 mil), 139 (100-500 mil) ...

$ python scripts/ad.py kb search "lançamento de produto"
[ch.r-brdev.launch-ban-2026-q29c] r/brdev: moderação proíbe o sub como lançamento (24/03/2026) ...

$ python scripts/ad.py kb search "Reddit Rules texto de IA"
[cmp.reddit.no-global-ai-rule-q34b] Reddit: 8 regras da plataforma, nenhuma proíbe texto de IA ...
$ python scripts/ad.py kb search "Cards specs"
[meas.x.cards-specs-unverified] X Cards: specs oficiais não legíveis ...
$ python scripts/ad.py kb search "guia de cookies ANPD"
[cmp.anpd.guia-pdf-ilegivel] ANPD: PDF do guia de cookies devolve só a ficha; texto não extraído ...
```

## 6. O que ficou pendente

1. **Threads** — nenhuma regra de texto de IA legível: Termos e Community Guidelines renderizam no cliente
   (9 caracteres); a página de rótulo da Meta não é regra de texto.
2. **r/brdev ao vivo** — `/about/rules` continua 403 (reddit.com, old.reddit, API); o que se sabe vem do arquivo de
   24/01/2025 e dos comunicados de 28/04/2025 e 24/03/2026. A data do snapshot de 331.398 inscritos não é explícita.
3. **TabNews** — não há contagem pública de usuários/audiência; mediu-se atividade, votos e comentários.
4. **Distribuição por faixa de seguidores** — inexistente para LinkedIn, X, Threads, Bluesky e Reddit; a Metricool
   publica só cortes parciais e o PDF é gated. Cliques orgânicos de conta pequena não são públicos.
5. **Metricool** — PDF completo não lido; números de médias vêm da cobertura da Netinfluencer.
6. **X Cards** — specs oficiais não localizadas (`developer.x.com` só shell; `docs.x.com` 404; fora do `llms.txt`).
7. **ANPD** — PDF devolve só a ficha (6,99 MB); é preciso baixar e extrair localmente e decidir qual arquivo é o
   vigente. UTM/analytics/pixel seguem sem fonte primária.
8. **Product Hunt** — regra sobre descrição/tagline do lançamento não lida; artigos 4 e 8 do Help Center não relidos.
9. **LinkedIn** — Help sobre specs de imagem/alt text não retentado; auto-atestação de IA é “in select countries”
   e a página não lista os países (Brasil não confirmado).
10. **X** — posts originais de Musk/Bier/Graham e o comentário de Roth não lidos; nenhum changelog mostra a remoção
    de penalização de link; nenhum estudo mediu alcance e cliques nos mesmos posts.
11. **HN** — taxa de primeira página do Show HN não medida; data de entrada da regra de IA desconhecida; limite de
    80 caracteres do título só tem fontes D.
12. **C2PA** — IPTC/XMP/EXIF e “sem penalização” continuam só na SocialNexis (nível D); a ajuda oficial confirma
    C2PA e auto-atestação, não o resto.

## 7. Git

Por instrução explícita do topo da tarefa (“Não use git, não faça push/PR”), **nenhum comando git foi executado**.
As alterações estão no worktree `C:\Users\kluse\Agent-Skills\.wt\t61\ad-agent-skill`, prontas para o commit
sugerido `feat(kb): curate research round five results` (≤ 72 caracteres), sem push.
