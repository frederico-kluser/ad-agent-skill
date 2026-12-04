# Revisão de fidelidade às fontes — itens de conformidade (03/12/2026)

> **Isto não é parecer jurídico e não substitui advogado(a).** Esta revisão confere apenas se o **texto** dos
> itens de `ad.py compliance` corresponde ao **texto da fonte citada** — não se a interpretação jurídica é a
> melhor, nem se a norma se aplica ao seu caso. A revisão jurídica humana da T46 continua **pendente** (ver
> [`../parecer-conformidade.md`](../parecer-conformidade.md)).

## O que foi feito

- Universo: os **70 itens ativos** de `python scripts/ad.py compliance --json` (ids `cmp.*` e `li.compliance.*`).
  Ficaram de fora os 2 itens substituídos (`superseded_by`): `cmp.cdc.aplicabilidade-oss-b2b-nao-verificada` e
  `cmp.lgpd.cookies-utm-guia-anpd-nao-lido`.
- Fontes: leitura das páginas primárias em **03/12/2026**, agrupadas por fonte (cerca de 30 páginas/arquivos, com
  chamadas em lote quando a página era estática). PDFs (Guia CONAR 2026, 27 pp.; Guia de Cookies da ANPD, 40 pp.)
  foram baixados e extraídos em script descartável fora do repositório; o restante veio de `web_fetch`. O que o
  proxy não entregou foi tentado por leitura direta e registrado como não verificável quando falhou.
- Para cada item comparei: (a) o trecho literal do `caveat` existe na página? (b) o `claim` diz só o que a
  fonte diz (sem ampliar alcance, prazo ou obrigação)? (c) `type`/`confidence` são honestos? (d) o `status`
  (em vigor/projeto/carência) confere?
- Só apliquei em `data/kb.json` o que ficou comprovado (`title`, `claim`, `caveat`). Onde a fonte não pôde ser
  lida, **nada foi alterado**.

## Resultado

| Total | Fiéis | Ajustados | Não verificáveis agora |
|---|---|---|---|
| 70 | 58 | 8 | 4 |

Ajustados: `cmp.conar.terceiros-ostensiva`, `cmp.lgpd.art10-3-ripd-interesse-legitimo`, `cmp.imagem.cc-art20`,
`cmp.linkedin.slop-button-30-07-2026`, `cmp.aiact.codigo-pratica-voluntario`,
`cmp.aiact.escopo-sem-retroatividade-open-source`, `cmp.x.automacao-termos` e `cmp.anpd.banner-consentimento`.

Não verificáveis agora: `cmp.c2pa.socialnexis-claims-unconfirmed`, `cmp.socialnexis.qualitative-claims`,
`cmp.linkedin.cr-socialnexis-only-claims` (SocialNexis devolveu HTTP 429 nas tentativas) e
`cmp.aiact.omnibus-cronograma` (as páginas citadas hoje não trazem as datas do Omnibus).

## Tabela item a item

Legenda: **fiel** = texto confere; **ajuste** = algo foi corrigido; **n/v** = não verificável agora.

### LGPD (Planalto)

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.lgpd.art7-base-legal` | Planalto — LGPD | fiel | Caput "somente poderá ser realizado nas seguintes hipóteses" e incisos I–II literais. |
| `cmp.lgpd.art8-consentimento-forma-prova` | Planalto — LGPD | fiel | Art. 8º caput, §1º (cláusula destacada) e §2º (ônus do controlador) literais. |
| `cmp.lgpd.art8-4-finalidade-determinada` | Planalto — LGPD | fiel | §4º: finalidades determinadas e autorizações genéricas nulas, literal. |
| `cmp.lgpd.art8-5-revogacao` | Planalto — LGPD | fiel | §5º: revogação a qualquer momento, procedimento gratuito e facilitado, literal. |
| `cmp.lgpd.art18-direitos-titular` | Planalto — LGPD | fiel | Art. 18 I (confirmação), II (acesso), VI (eliminação) e §2º (oposição) conferem. |
| `cmp.lgpd.art10-3-ripd-interesse-legitimo` | Planalto — LGPD | ajuste | O `caveat` dizia "não lidos: art. 7º IX e o caput do art. 10", mas ambos foram lidos e sustentam o item; removi também a cauda truncada de verificação adversarial. `claim` mantido (art. 10, §3º e art. 7º, §7º literais). |
| `cmp.lgpd.art9-acesso-transparencia` | Planalto — LGPD | fiel | Trecho do caput literal; incisos I–VII conferem. |
| `cmp.lgpd.art11-dados-sensiveis` | Planalto — LGPD | fiel | Caput e art. 5º, II conferem; "consentimento específico e destacado" está no inciso I. |
| `cmp.lgpd.art7-ix-legitimo-interesse` | Planalto — LGPD | fiel | Inciso IX literal; art. 10, §§1º–3º conferem. |

### CDC, Constituição, Código Civil e direito autoral (Planalto)

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.cdc.art36-identificacao` | Planalto — CDC | fiel | Caput do art. 36 literal. |
| `cmp.cdc.art36-pu-sustentacao` | Planalto — CDC | fiel | Parágrafo único do art. 36 literal. |
| `cmp.cdc.art37-enganosa-abusiva` | Planalto — CDC | fiel | Caput, §1º e §3º conferem (o `claim` parafraseia o §1º sem mudar o alcance). |
| `cmp.cdc.art38-onus-da-prova` | Planalto — CDC | fiel | Art. 38 literal. |
| `cmp.cdc.art30-oferta-vincula` | Planalto — CDC | fiel | Art. 30 confere; o `claim` resume "produtos e serviços" e omite "oferecidos ou apresentados", sem mudar a obrigação. |
| `cmp.cdc.art29-b2b` | Planalto — CDC | fiel | Art. 2º e art. 29 literais; a ressalva de que a aplicação a B2B não é pacífica está no `caveat`. |
| `cmp.imagem.cf88-art5-x` | Planalto — CF/88 | fiel | Inciso X literal. |
| `cmp.imagem.cc-art20` | Planalto — Código Civil | ajuste | O `claim` dizia "salvo autorização" e omitia as duas exceções legais (administração da justiça e ordem pública). Acrescentei-as e troquei "autorização documentada" por "peça autorização"; o `caveat` agora diz que a recomendação é da skill. |
| `cmp.autoral.foto-autorizacao` | Planalto — Lei 9.610/98 | fiel | Art. 7º, VII, art. 29 (literal) e art. 44 (70 anos para fotográficas) conferem. |

### CONAR

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.conar.art28-identificacao` | CONAR — Código | fiel | Art. 28 literal; art. 10 (merchandising) e art. 9º conferem. |
| `cmp.conar.terceiros-ostensiva` | CONAR — Código | ajuste | O trecho "deverá ser ostensiva e distinguível do conteúdo editorial circundante" existe, mas está no **Anexo X (Apostas)**, item 2 — não é regra geral. O `claim` agora diz isso e cita o art. 28 para a publicidade em geral; o `caveat` idem. |
| `cmp.conar.guia-2026-vigencia` | CONAR — Guia 2026 (PDF) e notícia | fiel | PDF: aprovado em 11/05/2026, publicado em 12/05/2026, efeitos a partir de 1º/06/2026; a página de notícias é de 26/05/2026. |
| `cmp.conar.guia-como-identificar` | CONAR — Guia 2026 (PDF) | fiel | "menção explícita", "#publicidade", "#publi", "vocábulo compreensível" e as indicações "parceria paga"/"contém promoção paga"/"contém conteúdo promocional" estão no texto. |
| `cmp.conar.guia-video-live` | CONAR — Guia 2026 (PDF) | fiel | Trechos "no início do vídeo ou no momento em que ocorre o endosso publicitário" e "mantido ao longo da transmissão ou com repetição periódica" literais. |
| `cmp.conar.guia-definicao-contrapartida` | CONAR — Guia 2026 (PDF) | fiel | Definição cumulativa (a) promoção e (b) compromissos recíprocos com contrapartida/pagamento, literal. |
| `cmp.conar.guia-autopromocao-conexao-material` | CONAR — Guia 2026 (PDF) | fiel | Parágrafo único do item 1 (marca própria, embaixador, trabalho, estímulos, hashtags, suporte) confere. |
| `cmp.conar.guia-virtual-e-criancas-nao-lido` | CONAR — Guia 2026 (PDF) | fiel | Nota 2 define influenciador virtual e cita o art. 11 do Decreto 12.880/26; o decreto em si segue não lido, como o item declara. |
| `cmp.conar.publi-proprio-projeto` | CONAR — Guia 2026 (PDF) | fiel | Trecho "divulgação de primeira parte" e a sujeição às normas de publicidade estão literais. |

### AI Act (Comissão Europeia e FLI)

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.aiact.art50-aplicacao-carencia` | CE — FAQ art. 50 | fiel | "applies as from 2 August 2026"; carência só para sistemas no mercado antes de 02/08/2026 e só para o 50(2), até 02/12/2026. |
| `cmp.aiact.omnibus-cronograma` | CE — AI Act + FLI | n/v | As páginas citadas hoje confirmam o alto risco em 02/12/2027 e a proibição 9 do Omnibus, mas **não** trazem 19/11/2025, 07/05/2026, 27/07/2026 nem 02/08/2028. Nada alterado. |
| `cmp.aiact.art50-2-marcacao-provedores` | FLI — art. 50 + CE | fiel | Art. 50(2) literal (marcação legível por máquina; soluções eficazes, interoperáveis, robustas e confiáveis, "as far as this is technically feasible"). |
| `cmp.aiact.art50-4-deepfake-divulgacao` | FLI — art. 50 + CE FAQ | fiel | Divulgação de deepfake pelo deployer; "upon first exposure at the latest"; não basta a marca do provedor. |
| `cmp.aiact.deepfake-definicao-excecao-artistica` | FLI + CE FAQ | fiel | Definição do art. 3(60) e exceção "appropriate manner that does not hamper the display or enjoyment of the work" conferem. |
| `cmp.aiact.art50-4-texto-interesse-publico` | CE — FAQ + Guidelines | fiel | "with the purpose of informing the public on matters of public interest" e exceção de revisão humana/controle editorial literais. |
| `cmp.aiact.codigo-pratica-voluntario` | CE — AI Act + Guidelines + FLI | ajuste | O `claim` afirmava "com ícones" e o `caveat` dizia que a Comissão usa dois nomes — nada disso está nas páginas lidas. Removi as duas afirmações; o texto agora diz que o código é voluntário e que data final e desenho dos rótulos não foram verificados. |
| `cmp.aiact.escopo-sem-retroatividade-open-source` | CE — FAQ + FLI | ajuste | O `claim` confere (retroatividade na FAQ; open source não isento na FLI), mas o `caveat` estava truncado. Substituí pela versão limpa, mantendo a atribuição da parte de open source à FLI (nível C). |

### Plataformas: LinkedIn, X e Reddit

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.linkedin.pcp-midia-sintetica` | LinkedIn — PCP | fiel | Trecho sobre mídia sintética sem divulgação clara, literal. |
| `cmp.linkedin.pcp-spam-promocional` | LinkedIn — PCP | fiel | Trecho sobre spam promocional, literal. |
| `cmp.linkedin.pcp-engajamento-artificial` | LinkedIn — PCP | fiel | Trecho "Don't do things to artificially increase engagement…", literal. |
| `cmp.linkedin.pcp-sorteios` | LinkedIn — PCP | fiel | "You may not use LinkedIn to hold lotteries, contests, sweepstakes, or giveaways", literal. |
| `cmp.linkedin.promoted-rotulo` | LinkedIn — Ajuda (Ads) | fiel | Rótulo "ad", "promoted" ou "sponsored" e o texto do Sponsored Content ("upper left corner… under the company name") conferem. |
| `cmp.linkedin.automacao-comentario-dm` | LinkedIn — Contrato + Ajuda | fiel | Item 8.2 ("Use bots or other unauthorized automated methods…") e a Ajuda ("violation of LinkedIn's User Agreement") literais. |
| `cmp.x.rules-midia-sintetica` | X — Rules | fiel | Trecho sobre mídia sintética e rótulos, literal. |
| `cmp.x.rules-manipulacao-spam` | X — Rules | fiel | Trecho "artificially amplify or suppress information…", literal. |
| `cmp.x.automacao-termos` | X — ToS | ajuste | A citação do `caveat` era de versão antiga e não existe no ToS atual; troquei pelo trecho literal vigente ("you cannot scrape the Services without X's express written permission") e ajustei o `claim` para "por qualquer meio que não as interfaces publicadas" (o ToS não limita a meios automatizados). |
| `cmp.reddit.regra-2-participacao-autentica` | Reddit — Rules | fiel | Regra 2 literal; "8 regras" e ausência de regra global de IA conferem. |
| `cmp.reddit.no-global-ai-rule-q34b` | Reddit — Rules | fiel | Regras 2 e 5 conferem; nenhuma das 8 proíbe texto de IA. |
| `cmp.reddit.automacao-termos` | Reddit — Contrato | fiel | Trecho "interfere with, disable, disrupt, overburden…" literal; coleta conforme termos/robots.txt confere. |
| `li.compliance.pods-automacao-12mar2026-q01a` | LinkedIn — Pulse (Jurka) | fiel | "working to make engagement pods ineffective and curb comment automation, including the use of third party software or browser extensions, which are not allowed on LinkedIn", literal. |
| `li.compliance.pods-comment-automation` | Siela (C) + post LinkedIn (D) | fiel | Siela confirma pods e automação de comentários, inclusive software de terceiros; o post de Jurka foi lido e confirma o mesmo. O `caveat` mantém o rebaixamento por serem relatos secundários. |
| `cmp.linkedin.slop-button-30-07-2026` | TechCrunch + Pulse (03/08) + Pressroom | ajuste | O `claim` citava uma página da Originality.AI que não está nas fontes; troquei pela informação do Pressroom ("rolled it out in August"). O título passou de "lançou… não em agosto" para "anunciou… em 30/07/2026". TechCrunch (30/07) e o Pulse de 03/08/2026 confirmam o anúncio. |
| `cmp.linkedin.slop-classifiers-private-flag` | TechCrunch + Pressroom | fiel | Classificadores e sinal privado no painel do autor, literais. |
| `cmp.linkedin.slop-button-1m-clicks` | Post (25/08) + SMT + Pressroom | fiel | O post citado diz "more than one million users have clicked… since it launched a few weeks ago" e o Pressroom diz "> 1 million members have used"; o `caveat` já registra a variação de prazo. |
| `cmp.linkedin.slop-comments-20pct-in-testing` | Social Media Today (15/11/2026) + post (17/11/2026) | fiel | Citação "In testing we're already seeing a >20% reduction… they will be rolled out to everyone soon" literal; a data de 15/11/2026 está no metadado da página. |
| `cmp.linkedin.cr-icon-c2pa-d-level` | LinkedIn Pulse (D) | fiel | "CR icon stands for Content Credentials… provenance information based on the C2PA standard" e "Not necessarily", literais. |
| `cmp.linkedin.cr-socialnexis-only-claims` | SocialNexis (D) | n/v | HTTP 429 nas tentativas de 03/12/2026; não foi possível conferir os trechos IPTC/XMP/EXIF nem "a disclosure tool…". |
| `cmp.c2pa.linkedin-icon` | LinkedIn — Ajuda + SocialNexis | fiel | Página `?lang=en`: "Members can view the Content Credentials on all image and video content that has C2PA information attached" e "cryptographically signed using C2PA Content Credentials", literais; a versão sem `lang` veio em chinês, com o mesmo conteúdo. |
| `cmp.c2pa.socialnexis-claims-unconfirmed` | SocialNexis + Ajuda LinkedIn | n/v | A parte oficial confere (só C2PA, sem tratar de alcance); os 4 metadados e a frase "label on a window…" não puderam ser relidos (429). Nada alterado. |

### Proveniência, FTC e GDPR

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.provenance.generated-images` | OpenAI Help + Gemini docs + OpenRouter | fiel | OpenAI: "Images generated with ChatGPT or the OpenAI API include both signals", perda de metadado em conversão e resistência do SynthID a edições leves/recorte/screenshot conferem. A página do Gemini só renderiza via JS hoje; a parte do Google não foi relida. `caveat` limpo (a cauda adversarial truncada saiu). |
| `cmp.ftc.endorsement-guides-16cfr255` | eCFR — 16 CFR 255 | fiel | §255.5(a) "such connection must be disclosed clearly and conspicuously", literal; §255.0(f) define "clear and conspicuous"; §255.0(a) remete ao §5 do FTC Act. |
| `cmp.gdpr.art6-base-legal` | EUR-Lex — GDPR | fiel | Art. 6(1) "Processing shall be lawful only if…", literal; (f) e a exceção para autoridades públicas conferem. |
| `cmp.gdpr.art7-consentimento` | EUR-Lex — GDPR | fiel | Art. 7(1) literal; 7(3) revogação tão fácil quanto o consentimento; 7(4) conferem. |

### ANPD

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.anpd.cookies-base-legal` | ANPD — Guia de Cookies (PDF) | fiel | "a utilização de cookies somente poderá ser admitida se identificada a hipótese legal aplicável pelo controlador", literal; art. 7º/11 e as hipóteses consentimento/legítimo interesse conferem. |
| `cmp.anpd.banner-consentimento` | ANPD — Guia de Cookies (PDF) | ajuste | O trecho "não é recomendável a utilização de banners de cookies com opções de autorização pré-selecionadas ou a adoção de mecanismos de consentimento tácito" é literal. O `claim` dizia que a revogação deve ser "tão fácil quanto o aceite"; o guia fala em procedimento "de forma similar ao procedimento utilizado para obtê-lo", então o texto passou a "simples, gratuita e similar ao aceite". |
| `cmp.anpd.guia-pdf-ilegivel` | ANPD — ficha do PDF | fiel | A URL devolve a ficha HTML: "Processo - Guia orientativo Cookies…", 6.99 MB, criado em 28/11/2024 e modificado em 23/01/2025, como o item descreve. |

### PL 2338 e itens declaradamente não verificados

| Item | Fonte | Resultado | Evidência / o que mudou |
|---|---|---|---|
| `cmp.pl2338.status-camara-2026-12` | Câmara — ficha + notícia | fiel | Ficha: "Aguardando Parecer do(a) Relator(a) na Comissão Especial…", regime de prioridade; notícia de 10/06/2025: 34 titulares. Continua projeto, não lei. |
| `cmp.q34a.l088-ai-slop-nao-verificado` | sem fonte (declarado) | fiel | O item declara "não verificado no Q34.1" e aponta o Q34.2; os itens do Q34.2 é que trazem os fatos e as correções. |
| `cmp.q34a.l140-360brew-c2pa-nao-verificado` | sem fonte (declarado) | fiel | Idem: é registro de pendência, não afirmação de fato. |
| `cmp.reddit.subreddit-ai-bans-unverified` | sem fonte (declarado) | fiel | Declara não verificado e explica por quê (regras por subreddit). |
| `cmp.socialnexis.qualitative-claims` | SocialNexis (D) | n/v | HTTP 429; os trechos "typically reduce reach…" não puderam ser relidos. Nada alterado. |
| `cmp.socialnexis.numbers-unverified` | sem fonte (declarado) | fiel | O item já declara que os números não foram verificados; nenhuma fonte foi lida para sustentá-los. |

## O que mudou em `data/kb.json`

1. **`cmp.conar.terceiros-ostensiva`** — o trecho citado é do **Anexo X (Apostas)**, não da parte geral do
   Código. `claim` e `caveat` agora dizem isso e citam o art. 28 para a regra geral.
2. **`cmp.lgpd.art10-3-ripd-interesse-legitimo`** — o `caveat` dizia que art. 7º IX e art. 10 não tinham sido
   lidos; foram lidos e sustentam o item. Removida a cauda truncada de "verificação adversarial".
3. **`cmp.imagem.cc-art20`** — incluídas as exceções legais ("administração da justiça" e "ordem pública") e
   ajustada a recomendação final; `caveat` alinhado.
4. **`cmp.linkedin.slop-button-30-07-2026`** — removida a referência à Originality.AI (fora das fontes) e
   trocado "lançou/não em agosto" por "anunciou em 30/07/2026", com o Pressroom dizendo que a liberação foi em
   agosto.
5. **`cmp.aiact.codigo-pratica-voluntario`** — removidas as afirmações "com ícones" e "a Comissão usa dois
   nomes", que não estão nas páginas lidas; o item segue dizendo que a data final e o desenho dos rótulos não
   foram verificados.
6. **`cmp.aiact.escopo-sem-retroatividade-open-source`** — `caveat` reescrito sem a cauda truncada; a parte de
   open source continua atribuída à FLI (nível C).
7. **`cmp.x.automacao-termos`** — citação do `caveat` atualizada para o texto vigente do ToS e `claim` ajustado
   para "por qualquer meio" (o ToS não restringe a meios automatizados).
8. **`cmp.anpd.banner-consentimento`** — "tão fácil quanto o aceite" virou "simples, gratuita e similar ao
   aceite", acompanhando a formulação do Guia da ANPD ("de forma similar ao procedimento utilizado para obtê-lo").

Nenhum `type` ou `confidence` precisou mudar: os itens oficiais têm fonte de nível A; os itens de nível D/C já
estavam em `baixa`/`muito-baixa`; os itens sem fonte já estavam como `nao-verificavel` e com confiança baixa.

## Não verificáveis agora

- **SocialNexis (HTTP 429 em 03/12/2026)** — `cmp.c2pa.socialnexis-claims-unconfirmed`,
  `cmp.socialnexis.qualitative-claims`, `cmp.linkedin.cr-socialnexis-only-claims`. A parte oficial desses itens
  (Ajuda do LinkedIn) foi conferida; o que depende da SocialNexis ficou sem reler. Nada foi alterado.
- **`cmp.aiact.omnibus-cronograma`** — as páginas citadas (Comissão e FLI) não trazem a data de proposta
  (19/11/2025), do acordo político (07/05/2026), da entrada em vigor (27/07/2026) nem 02/08/2028. A página da
  Comissão confirma o alto risco em 02/12/2027 e a proibição 9 do Omnibus. Nada foi alterado; a data de
  02/08/2028 precisa de fonte própria (texto do Omnibus/EUR-Lex) antes de ser usada.

Ressalvas de leitura que não mudaram o texto: a página de ajuda do C2PA foi servida em chinês sem `?lang=en`
(o texto em inglês foi conferido com o parâmetro); a página do Gemini só entrega conteúdo via JavaScript; o
`web_fetch` devolveu 404 para o PDF do Guia CONAR, mas o arquivo responde 200 e foi lido por download direto.

## O que um advogado ainda precisa decidir

Isto não é, e não substitui, parecer jurídico. Os pontos abaixo são de **interpretação, enquadramento e risco**,
não de fidelidade textual:

1. **CDC e projeto open source gratuito / B2B** — o art. 29 equipara a consumidor quem está exposto às práticas,
   mas o enquadramento de um projeto gratuito e de relações B2B não é pacífico. A skill só alerta; falta decidir
   se o texto deve dizer algo mais assertivo.
2. **CONAR e autopromoção** — o Guia exige contrapartida para "conteúdo publicitário", mas o parágrafo único
   amplia a "conexão material" para marca própria, embaixador, trabalho e estímulos. Divulgar o próprio projeto
   é zona cinzenta: decidir se a skill deve recomendar rótulo por precaução.
3. **CONAR Anexo X (apostas)** — a frase de ostensividade citada é setorial; confirmar se o resumo geral deve
   citar apenas o art. 28 e o Guia de influenciadores.
4. **LGPD** — base legal para captar e-mail/lead, legítimo interesse e e-mail frio a devs com dados públicos
   (GitHub/LinkedIn), e o alcance do Guia de Cookies da ANPD (o guia não trata de UTM). Definir o que a skill
   pode afirmar sem prometer conformidade.
5. **Direito de imagem** — foto de terceiro (autorização, finalidade, contexto), Súmula 403/STJ e ADI 4815/STF
   não foram verificadas; definir o texto para imagem de menores e para foto de evento.
6. **Direito autoral** — limites do art. 46 da Lei 9.610/98, crédito e uso de foto de terceiro em post
   comercial; o item hoje só exige autorização prévia.
7. **AI Act art. 50** — se um dev brasileiro que publica para audiência brasileira é "deployer" alcançado;
   quando uma imagem de marketing vira "deepfake"; o que é "texto de interesse público"; e o efeito prático da
   carência do 50(2), já encerrada em 02/12/2026.
8. **Datas do AI Omnibus** — confirmar 02/08/2028 e o cronograma de alto risco em fonte legal (texto do Omnibus
   ou EUR-Lex) antes de manter números no item.
9. **Termos das plataformas** — se os trechos citados bastam para afirmar que automação de comentário/DM
   "viola" os termos, considerando enforcement, exceções e o contrato aplicável.
10. **FTC e GDPR** — alcance sobre quem publica fora dos EUA/UE e como evitar que o resumo vire promessa de
    conformidade.
11. **PL 2338/2023** — continua projeto; decidir se a skill deve acompanhar a tramitação e com que frequência.
12. **SocialNexis** — os números e a tese de "sem penalização" não foram verificados; decidir se os itens que
    dependem dela devem sair do texto ou continuar apenas como "não confirmado".

## Como reproduzir

```bash
python scripts/ad.py compliance --json        # 70 itens ativos
python scripts/ad.py compliance --area lgpd
python scripts/ad.py compliance --query privacidade
python scripts/ad.py kb show cmp.conar.terceiros-ostensiva
python scripts/check_skill.py
python -m unittest tests.test_data_integrity
```

**T46 continua blocked** até a revisão jurídica humana deste material.
