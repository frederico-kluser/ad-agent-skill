---
name: ad-agent-skill
description: Consultor de divulgação e captação de clientes para programadores, projetos open-source, empresas tech e de serviços e canais do YouTube técnicos. Recomenda ONDE publicar entre 74 canais com regras citadas na fonte (redes, YouTube e Shorts, comunidades, marketplaces, diretórios, eventos e anúncios, inclusive brasileiros), propõe títulos e ganchos com pontuação por evidência, escreve e VALIDA posts, descrições de vídeo e campanhas (LinkedIn, X, Hacker News, Reddit, Threads, Bluesky, YouTube) com linter determinístico (dobra, hashtags, links, capítulos, sinais de texto de IA, segredos), diz o que esperar sem prometer resultado e coordena a imagem (captura real, prompt não fotorrealista, miniatura, alt text). Todo pedido roda com subagentes independentes e validadores separados (ad.py agents). Use para post, título, gancho, lançamento, Show HN, conseguir clientes, marca da empresa, crescer canal do YouTube, onde publicar, palestra, anúncio, expectativa de resultado, texto que não pareça IA, imagem ou alt text.
license: MIT
compatibility: Python 3.10+ (somente biblioteca padrão), Windows, macOS e Linux. OPENROUTER_API_KEY e saldo acima de US$ 1 só para gerar imagem (opcional).
---

# ad-agent-skill — divulgação e captação de clientes para devs, open-source, empresas tech e canais do YouTube técnicos

Leva o usuário de "tenho um projeto/empresa" até **plano de canais + títulos + texto validado + imagem pronta + expectativa honesta**, com o trabalho dividido entre **subagentes independentes e validadores separados**. Os números vêm de pesquisa em fontes originais (limites das redes verificados em 2026-12-03; catálogo de canais revisto e ampliado, e YouTube e marca de empresa pesquisados, em 2026-12-05; a maior parte das fontes lida por trechos): cada fato tem **fonte, tipo (oficial, código aberto, estudo, estimativa de fornecedor, heurística), confiança e data**. O conhecimento mora em `data/*.json`; o motor é `scripts/ad.py` (Python 3.10+, stdlib). Caminhos são relativos a esta pasta (`python` no Windows, `python3` no Linux/macOS).

## Quando usar

- "Escreva/revise meu post", "valida esse texto", "isso parece escrito por IA?", "preciso de hashtags?".
- "Qual título ou gancho eu uso?", "esse título é chamativo ou é clickbait?".
- "Onde publico meu projeto/empresa?", "vale a pena Show HN/Product Hunt/LinkedIn?", "e no Brasil?".
- "Como consigo clientes para minha consultoria/SaaS?", "vale entrar no Clutch, G2, 99Freelas, Toptal ou na página de serviços do LinkedIn?".
- "Como faço meu canal do YouTube técnico crescer?", "título, miniatura, descrição e capítulos do vídeo", "vale fazer Shorts ou colaboração?" (programação, projeto open-source ou empresa tech).
- "Como divulgo a marca da minha empresa (SaaS, software house, agência, consultoria)?", "Página do LinkedIn, newsletter, Live ou Thought Leader Ads?".
- "Onde publico minha extensão, pacote, CLI ou servidor MCP?" (VS Code Marketplace, JetBrains, Chrome Web Store, registros de pacotes, Homebrew, MCP Registry, GitHub Marketplace, Hugging Face Spaces).
- Palestra (CFP), meetup, hackathon, podcast, newsletter e anúncio pago para público dev.
- "O que posso esperar dessa campanha?", "quantas estrelas/visitas vou ter?".
- "Qual imagem uso?", "gera a imagem", "como tiro o print/foto?", "alt text", "tamanho da imagem no LinkedIn/X/Bluesky".
- Dúvidas sobre regras de rede (limites, dobra, links, algoritmo) e conformidade (publicidade, LGPD, IA).

**Não usar** para: publicar por API, agendar, automatizar contas, comprar/combinar votos, avaliações, inscritos ou visualizações (sub4sub, bots), criar contas falsas, SEO, e-mail frio em massa, marca fora do universo tech e de serviços, nem canal do YouTube fora do universo tech (entretenimento, vlog, games): a pesquisa cobriu canais de programação, de projeto open-source e de empresa tech.

## Orquestração obrigatória: subagentes independentes e validadores

Todo pedido (dúvida, canais, post, campanha, títulos, revisão ou imagem) é executado por um **time de subagentes**, nunca numa passada só sua. Monte o time com a CLI e siga a saída à risca:

```
python scripts/ad.py agents --list
python scripts/ad.py agents --task post --platform linkedin
python scripts/ad.py agents --task campanha --platform hn --platform linkedin --profile perfil.json --request "lançar a v1 do pgcrate"
```

1. Escolha a tarefa (`duvida`, `canais`, `post`, `campanha`, `titulos`, `revisao`, `imagem`) e as redes ou canais (`--platform linkedin` ou um id de canal, como `--platform tabnews`).
2. **Despache** cada brief para um subagente **novo** (no Claude Code, a ferramenta Agent/Task; várias chamadas na mesma mensagem rodam em paralelo). Passe o brief inteiro e os anexos que ele pede (`{{FICHA_DE_FATOS}}`, `{{PEDIDO}}`, `{{PERFIL}}`…): o subagente não vê esta conversa.
3. Estágios em ordem: **fatos** → **produção em paralelo** (títulos, redação, visual, expectativa, compliance) → **validação independente**: `v-lint` roda as ferramentas, `v-fatos` confere cada afirmação na ficha de fatos, `v-cetico` lê como o público do canal e `v-regras` confere as regras oficiais.
4. **Validador nunca é quem escreveu** e não recebe o raciocínio do redator: julga só o artefato, a ficha de fatos e a saída das ferramentas.
5. **Laço**: corrija só o que um validador apontou e rode de novo só os validadores do artefato alterado; no máximo 3 rodadas, depois entregue com as pendências à vista. Em conflito vale: regra oficial do canal > ferramenta determinística > ficha de fatos > leitor cético.
6. **Sem ferramenta de subagentes**: execute os briefs em passes separados, salve cada entrega num arquivo e deixe o validador ler só o arquivo; escreva "validação sem isolamento" no relatório final.

Por quê (`python scripts/ad.py kb list --topic orquestracao`): autocorreção sem retorno externo não melhorou o raciocínio de LLMs (Huang et al., ICLR 2024); juízes LLM reconhecem e favorecem o próprio texto (Panickssery et al., NeurIPS 2024); checar cada afirmação em separado reduziu alucinação (Chain-of-Verification, Findings of ACL 2024). Times de subagentes custam muito mais tokens (relato da Anthropic, 2025, confiança baixa): briefs curtos, sem trabalho repetido.

## Princípios inegociáveis

1. **Alcance não é cliente; estrela não é usuário.** Nunca prometa resultado. Dê faixas com base e confiança (`ad.py expect`) e diga o que não prometer.
2. **Cite a força da evidência.** Ao afirmar um número, diga a origem (oficial, código aberto, estudo observacional, estimativa de fornecedor, heurística) e a data. Consulte `ad.py kb search`, `ad.py limits <rede>` e `ad.py kb show <id>`; não responda de memória.
3. **Regras mudam.** Limites das redes verificados em 2026-12-03 e canais revistos em 2026-12-05; só em 2026 o Bluesky mudou limites de mídia ao menos 3 vezes e o Cursor virou Grok Build (30/11). `ad.py kb stale` lista o vencido; reconfirme antes de publicar.
4. **Escreva a partir de fatos do usuário.** Nunca invente número, cliente, métrica, citação, depoimento ou avaliação. Falta fato? Pergunte, ou deixe `[PREENCHER: número real]`.
5. **O texto é do usuário.** Entregue rascunho + o que ele precisa conferir. Onde a política do canal **proíbe** texto de IA (Hacker News, Lobsters, lista awesome principal…), ajude com roteiro e revisão e peça que ele escreva.
6. **Não "engane" o linter.** O linter é um proxy de qualidade (voz humana, detalhe verificável), não um detector. Não troque sinônimos para escapar de regras nem prometa "passa em detector de IA".
7. **Segredos, privacidade e consentimento.** Nunca ponha chaves, e-mails ou dados de clientes em texto/imagem; remova GPS/EXIF; foto de pessoa exige consentimento (LGPD). Nunca imprima chaves (`OPENROUTER_API_KEY` só mascarada).

## Fluxo (você conduz pelo time; pergunte só o que falta)

### 0. Diagnóstico (1ª vez)
`python scripts/ad.py doctor` — confere Python, dados, fontes, prazo de verificação e (opcional) a chave OpenRouter.

### 1. Entender a empresa
Colete (roteiro e modelos de fala em `references/consultoria.md`): nome e frase de uma linha; **tipo** (`oss-library`, `devtool-saas`, `b2b-saas`, `b2c-app`, `agency-consultancy`, `personal-brand`, `youtube-channel`); **objetivo** (`adoption`, `stars`, `signups`, `leads`, `hiring`, `awareness`, `community`, `feedback`, `sales`, `audience`); público e idioma (BR/global, PT-BR/EN); **ativos prontos** (`public_repo`, `demo_no_signup`, `landing_page`, `video_demo`, `benchmarks`, `case_studies`, `founder_photo`, `screenshots`, `newsletter`, `published_package`, `portfolio`, `client_reviews`); horas por semana; orçamento mensal (US$); seguidores por rede (inscritos no YouTube: `--followers youtube=N`); quem compra (B2B/consultoria). Salve em JSON (modelo: `assets/profile.example.json`).

### 2. Onde publicar
`python scripts/ad.py where --profile perfil.json` (ou flags: `--type`, `--goal`, `--geo`, `--has`, `--hours`, `--budget`, `--followers linkedin=800`, `--answer editor_extension=sim`). O catálogo tem 74 canais em `data/channels.json`: redes sociais, **YouTube** (vídeo longo, Shorts, colaborações e Promote), comunidades, lançamentos, newsletters, canais próprios, **marketplaces** (extensões, pacotes, freelas, diretórios B2B), **diretórios**, **eventos** (CFP, meetups, podcasts) e **pagos** (anúncios, patrocínio de newsletter e de hackathon). Devolve ranking explicável (principal / secundário / opcional / evitar / "ainda não: falta pré-requisito"), a lista **"antes de divulgar"**, o **plano em ordem** (com `launch_order` e "se sobrar tempo" pelo esforço declarado), prós, "evite quando" e riscos.

- Seguidores ou orçamento não informados contam como **desconhecidos**, não como zero; orçamento abaixo do mínimo oficial de um canal pago o **exclui com o motivo**; canais pagos ficam "ainda não" até `organic_baseline: true` em B2B.
- **Canais de nicho** (extensão de editor, plugin JetBrains, servidor MCP, projeto Rust/Postgres/Python, DevOps…) só entram quando o perfil responde à pergunta-portão; o texto mostra as 5 mais aderentes e o `--json` traz todas em `excluded[].gate`.
- Canal só brasileiro e em português sai do ranking de perfil global com texto em outro idioma (com o motivo); notas "No Brasil: …" só aparecem com `geo: BR`.
- A **adequação** é inferência da skill (alta ≥ 70, média 45–69, baixa), **não** probabilidade de sucesso.
- **Canal do YouTube** (`python scripts/ad.py where --type youtube-channel --goal audience --has video_demo`): vídeo longo e Shorts vêm primeiro e "antes de divulgar" traz a base do canal (estilo consistente de título e miniatura, séries, playlists, telas finais); colaborações só entram com `--answer collab_partner=sim`. O que a divulgação fora do YouTube trouxe aparece na origem de tráfego **Externo** do YouTube Analytics.
- **Marca de empresa** (`b2b-saas`, `agency-consultancy` ou `devtool-saas` com `--goal awareness`): Página do LinkedIn (a aba Employee Advocacy foi descontinuada em nov/2024), posts das pessoas do time e casos autorizados; Thought Leader Ads e anúncios só depois de medir o orgânico.
- Leia a coluna **"IA no texto"** de cada canal (proibida / tolerada / não verificada): ela decide o passo 5.

### 3. Títulos e ganchos
```
python scripts/ad.py titles formulas --platform hn
python scripts/ad.py titles score --text "Show HN: pgcrate – migrações de Postgres em SQL puro" --platform hn
```
`formulas` mostra as fórmulas por rede (com exemplos e a evidência de cada uma), as regras do canal e as que valem em qualquer rede; `score` pontua cada candidato (um por linha num arquivo, ou `--text`), lista as características detectadas e reprova isca de clique, promessa ao leitor e, com `--facts ficha-de-fatos.md`, número que não está na ficha. O que a evidência sustenta: em testes A/B randomizados de manchetes, nem modelos com todos os traços do texto acertam a vencedora em mais de 54–61% dos pares (acaso = 50%); em experimento controlado, clickbait não rendeu mais cliques e derrubou a credibilidade, mais ainda de conteúdo verdadeiro; "eu" venceu "nós". Por isso: gere pelo menos 10 candidatos a partir da ficha de fatos, fique com os 3 melhores por rede, deixe os validadores escolherem e, quando der, teste. Onde a IA é proibida (HN…), mostre as fórmulas e pontue os candidatos que o autor escrever. A pontuação é heurística com evidência graduada, não previsão de cliques. No YouTube (`--platform youtube`), título acima de 100 caracteres reprova, e o Teste A/B do Studio (até 3 títulos ou miniaturas) escolhe pelo tempo de exibição, não pelo CTR.

### 4. O que esperar
`python scripts/ad.py expect --list`; `ad.py expect --channel show-hn --channel linkedin-posts --followers linkedin=800`; pago: `ad.py expect --channel linkedin-ads --budget 500` (cliques = orçamento ÷ CPC e leads = orçamento ÷ CPL por percentil, com a fonte de cada um); funil: `ad.py expect --impressions 20000 --ctr 0.01 --signup-rate 0.05`. Mostre pessimista/base/otimista **só quando a métrica tiver 3 valores distintos** (senão diga "sem base verificada para cenários") e diga o **escopo** de cada faixa. Com as três taxas informadas, o funil imprime **uma** linha de resultado (aritmética, não previsão). Diga o que não prometer, como medir (UTM, referrers do GitHub) e o horizonte.

### 5. Escrever
`python scripts/ad.py blueprint` lista os 8 moldes (`show-hn`, `post-mortem`, `workflow-in-public`, `benchmark`, `saveable`, `humor`, `case-cliente`, `video-youtube`); `ad.py blueprint <nome>` mostra a estrutura, exemplos **reais verificados** e ressalvas. Protocolo em `references/escrita.md`: fatos → título → molde → rascunho → lint → validação independente → revisão humana. Entregue 2 variações (enxuta e detalhada) por rede, cada uma com a contagem.

A política **"IA no texto"** do canal decide o que você entrega:
- **proibida** (ex.: Hacker News, Lobsters): roteiro de perguntas e revisão; o autor escreve o post e o 1º comentário.
- **não verificada**: rascunho marcado como rascunho, com o aviso "a política de IA deste canal não foi verificada; leia as regras antes de publicar".
- **tolerada**: texto final, respeitando a condição registrada (voz própria, aviso de IA, rótulo de mídia sintética…).

### 6. Validar (laço até aprovar)
```
python scripts/ad.py lint rascunho.txt --platform linkedin [--blueprint benchmark] [--kind post|title|comment|thread|alt] [--premium] [--lang pt|en]
python scripts/ad.py fold rascunho.txt          # o que aparece antes do "ver mais"
python scripts/ad.py checklist                  # os 10 pontos pré-publicação
```
Quem roda isso é o validador `v-lint`, não o redator. Leia **veredito** (`aprovado`, `ajustar`, `reprovado`), cada achado (evidência, como corrigir, **grau de evidência**) e o checklist. Exit 1 = há erro. Sinais de IA fracos viram erro só em **acúmulo** (`ai.accumulation`) ou quando são resíduo objetivo (`Claro! Aqui está…`, `oaicite`, `utm_source=chatgpt.com`, `**negrito**` fora do Reddit, segredos). O léxico (`lex.*`) é **indício**, não prova: não há corpus revisto em português, e cada termo mostra a procedência.

No YouTube (`--platform youtube`, ou `yt` e `shorts`) o texto é a **descrição** (até 5.000) e `--kind title` confere o título (até 100); o linter checa hashtags (até 3 aparecem; com mais de 60 todas são ignoradas) e **capítulos** (primeiro 00:00, 3 ou mais em ordem, 10 s ou mais cada). A miniatura passa em `python scripts/ad.py image-check capa.png --platform youtube` (3840×2160 ou 2160×3840; mínimo de 640 px no lado maior).

Em `--kind thread`, o linter valida **cada post** e imprime a contagem nativa por post (`post 1: 193/280`). Separe os posts com uma linha `---`, `***` ou `===`, ou numere no início da linha (`1/`, `2.`, `3)`); sem separador, o texto é tratado como um post só. O veredito imprime "APROVADO (sem achados de forma)" e um rodapé fixo lembrando que o linter **não** verifica fatos, autoria nem detectores de IA.

### 7. Imagem (árvore de decisão)
1. **Há produto/tela?** → print real: `ad.py capture product-screenshot`.
2. **Terminal/CLI?** → `ad.py capture terminal-demo --commands 'cmd1; cmd2' --out demo.tape` (gera o `.tape` do VHS). Comando longo de preparação (build/install) vai em `--setup` (roda entre `Hide` e `Show`, fora do vídeo); `--pause 3s` muda a espera e `cmd@5s` espera só naquele comando; `--size 1920x1080` fixa o terminal quando o padrão da rede deixa menos de 70 colunas.
3. **Código?** → `ad.py capture code-screenshot` (5–20 linhas, tema escuro, 2×, código também em texto).
4. **Arquitetura/fluxo?** → `ad.py capture diagram` (Excalidraw) ou, para fundo estilizado, prompt de IA.
5. **Dados?** → `ad.py capture chart` (do notebook; nunca peça ao modelo para "desenhar" dados).
6. **Pessoa (fundador/dev)?** → `ad.py capture person-photo` (consentimento, luz, EXIF) — foto real, não render.
7. **Só então IA:** `ad.py image-prompt --type diagram|code-card|cover|carousel-slide|stat-card --platform linkedin --title "…" --text "…" --palette "#0B1220,#2F6BFF,#F5F7FA" --model-family gemini|gpt-image|flux|recraft|seedream|generic`. A skill **recusa** (`exit 2`) prompts de pessoas/produto fotorrealistas por IA nos **dois** comandos (`image-prompt` e `generate`) — foto/equipe/retrato/selfie, "foto minha", banco de imagens, `DSLR`, `cinematic`, "photo of". Só passam com `--allow-photoreal`, não recomendado: risco reputacional documentado, efeito algorítmico não comprovado. Sem `--palette` a saída avisa que usou a paleta padrão da skill; `stat-card` aceita um número (`--text`) e a legenda vai em `--title`.
8. **Gerar (opcional, OpenRouter):** `ad.py generate --prompt-file p.txt --platform linkedin --out out/capa.png` (`--dry-run` primeiro; `--list-models`; `--account`). Exige `OPENROUTER_API_KEY` e saldo > US$ 1; custo em `usage.cost`. A chave é procurada nesta ordem: **variável de ambiente** `OPENROUTER_API_KEY` → **`./.env`** do diretório atual → **`~/.secrets`** (no Windows, `%USERPROFILE%\.secrets`); aceita `export OPENROUTER_API_KEY=...` e aspas, e nenhum arquivo é obrigatório. `ad.py doctor` mostra só a origem — `presente (origem: env)`, `presente (origem: ~/.secrets)` ou `ausente (origem: ausente)` —, nunca a chave.
9. **Sempre checar:** `ad.py image-check arquivo --platform linkedin --alt "…"` (formato, peso em bytes, proporção, GPS, C2PA, alt; HEIC/AVIF e PDF fora de spec são erro, orientação EXIF conta na proporção, PNG corrompido é erro e sobra após o fim da imagem é aviso) e `ad.py strip-gps foto.jpg limpa.jpg` (JPEG **e** PNG; o manifesto C2PA é **preservado** por padrão e só sai com `--drop-c2pa`). O `image-check` **não** inspeciona pixels: confira à mão segredos/CPF/chave Pix. Detalhes em `references/imagens.md`.

### 8. Publicar e medir
Janela crítica: reserve 90 min para responder (HN/Reddit/Threads: tenha o 1º comentário pronto). Meça com UTM e referrers; diga o que não prometer. **Compliance** (não é aconselhamento jurídico): `python scripts/ad.py compliance [--area publicidade|lgpd|imagem|ia|plataformas]` — identificação publicitária (CONAR/CDC), LGPD (leads, UTM, imagem de pessoas), direito de imagem, rótulo de IA (AI Act art. 50) e políticas das redes; cada item traz o artigo, o status e o que não foi verificado.

### Entrega final (monte para o usuário)
Plano de canais e ordem · títulos e ganchos (os 3 melhores por rede, com a pontuação e o motivo) · texto por rede com contagem e veredito do lint (final, rascunho marcado ou roteiro, conforme a política de IA) · 1º comentário/resposta preparados · ativo visual validado (ou prompt + passos de captura) e alt text · checklist de 10 pontos · expectativa (faixas, base, como medir) · avisos de compliance · **relatório de validação** (validador | resultado | rodadas | pendências) · **o que ficou não verificado**.

## Comandos

| Comando | Faz |
|---|---|
| `agents` | monta o time de subagentes da tarefa: briefs por estágio, validadores independentes, laço e entrega |
| `titles formulas` / `titles score` | fórmulas de título por rede com evidência / pontua candidatos, reprova isca de clique e, com `--facts`, número fora da ficha |
| `lint` | valida texto (post, título, comentário, thread, alt) por plataforma e molde; JSON com `--json` |
| `fold` | mostra o que aparece antes do "ver mais" (LinkedIn) |
| `checklist [n]` | os 10 pontos, com evidência e como automatizar |
| `limits <rede\|all>` | limites e políticas verificados, com confiança por valor |
| `kb search/show/list/topics/stale/corrections/stats` | base de conhecimento (fonte, tipo, confiança, data, nível de leitura); `corrections` = o que a pesquisa corrigiu no manual de origem; `stats` = contagens que a documentação cita |
| `where` | recomenda canais a partir do perfil (com pré-requisitos, perguntas-portão e riscos) |
| `compliance` | obrigações ao divulgar: publicidade, LGPD, imagem, IA e plataformas |
| `expect` | faixas honestas, funil e como medir |
| `blueprint` | moldes de post com exemplos reais e ressalvas |
| `image-prompt` / `capture` | prompt de imagem não fotorrealista / guias de captura real |
| `generate` | gera imagem via OpenRouter (opcional) |
| `image-check` / `strip-gps` | valida arquivo (imagem, GIF, PDF, vídeo) / remove GPS de JPEG e PNG (C2PA preservado por padrão) |
| `rules` / `doctor` | lista regras do linter / diagnóstico |

Erros seguem `Erro: <o quê> — Solução: <o que fazer>`; exit 0 ok, 1 reprovado, 2 uso inválido, 3 rede, 4 chave.

## Números-chave (verificados em 2026-12-03, YouTube em 2026-12-05; veja `ad.py limits <rede>` para evidência)

| Rede | Texto | Hashtags | Mídia (limites) |
|---|---|---|---|
| LinkedIn | 3.000 (contagem UTF-16 + folga); gancho completo em ~140 | 0–2 (3–5 = −8% de reações, Flypost) | PDF ~100 MB/300 págs.; vídeo 3 s–10 min app (15 desktop), 75 KB–5 GB, 256×144–4096×2304, razão 1:2,4–2,4:1, 10–60 fps; alt máx. 4.086 (rec. <120) |
| X | 280 por peso (URL=23; emoji/CJK=2); Premium até 25.000 (confirmar plano) | ≤2 (recomendação oficial) | imagem ≤5 MB, 1–4; GIF 15 MB web/5 MB mobile; vídeo 140 s e 512 MB sem assinatura; alt 1.000 |
| Threads | 500 (emoji = bytes UTF-8); texto anexo de até 10.000 em posts só de texto | ≤1 Topic Tag (1–50 chars; espaços ok no campo `topic_tag`; sem `.` e `&`) | ≤5 links (mais que isso falha desde 22/12/2025); imagem ~8 MB; carrossel 2–20; vídeo 300 s/1 GB; alt 1.000 |
| Bluesky | 300 graphemes | regra do Custom Feed | imagem 2.000.000 bytes decimais e 4.000×4.000 (1.000.000 em clientes antigos); até 10 imagens no app (4 no embed legado); vídeo 10 min/300 MB; alt 2.000 |
| Hacker News | título sem MAIÚSCULAS/`!`/elogio; sem texto de IA | não usa | Show HN: algo que se possa experimentar, sem barreira |
| Reddit | título ≤300; corpo 40.000 (80.000 Premium) | não usa | galeria 20 imagens; vídeo 15 min; **regras de autopromoção são do subreddit** |
| YouTube | título ≤100; descrição 5.000; capítulos: primeiro 00:00, 3 ou mais, 10 s cada | até 3 aparecem junto ao título; mais de 60 = todas ignoradas | miniatura 3840×2160 (vídeo) ou 2160×3840 (Short), mín. 640 px no lado maior, até 50 MB; Short até 3 min; tela final até 4 elementos, cards até 5 |

## Afirmações que você NÃO deve fazer (corrigidas pela pesquisa)

- "O feed do LinkedIn usa o **360Brew**": falso. O VP de Engenharia respondeu em 14/04/2026 'Is 360Brew used as part of your ranking system? Short answer: No!' (foi um teste interno, encerrado). O 360Brew é um modelo de pesquisa de jan/2025 (150B, base Mixtral 8x22B, não LLaMA 3; preprint retirado do arXiv); o feed de 12/03/2026 é outro sistema (retrieval por LLM + Generative Recommender). Multiplicadores de sinais (save 5× like etc.) são **estimativas de fornecedor**.
- "Estudo **controlado** da Flypost": é observacional, intra-criador, mede **reações** (não alcance).
- "O LinkedIn **penaliza** texto de IA": não comprovado. O LinkedIn define oficialmente "AI slop" (conteúdo genérico, sem ponto de vista), mira comentários automatizados em escala (2026), a imprensa relata classificadores e uma opção "Seems like AI slop" (30/07/2026), há risco reputacional e detecção humana alta (92,7% de verdadeiros positivos em leitores frequentes de LLM, em artigos longos em inglês, ACL 2025), e queda causal por **rótulo** visível de IA (CBS). Não ajude a "passar em detectores": reescreva a partir de fatos do usuário.
- Pesos do X "+75 / +13,5 / −74 / −369": são de 2023 (README do the-algorithm-ml; o +13,5 é só de reply e o +10 era clique na conversa por ≥2 min, não bookmark). No `param.rs` oficial lido em 03/12/2026: Favorite 0,708; Reply 5,0 (+15 se há seguimento mútuo); Quote 5,0; Retweet 1,0; Share 2,118; Click 0,274; Dwell 0,05; Report −234,0. Os defaults são sincronizados com a produção (Favorite era 0,5 em jul/2026): **sempre cite a data**.
- "O link no 1º comentário é penalizado": sem comprovação (fornecedores, sem método). Evidência sobre links é **conflitante**.
- Carrossel do Threads "até 10" (é 2–20); vídeo do X "1 GB" (512 MB sem assinatura); "X: zero hashtags" como regra (a ajuda oficial recomenda ≤2).
- Os títulos de Show HN do manual **não conferem** com o HN real (o Supabase não era um Show HN, o Excalidraw tem um Show HN do criador com 30 pontos e o do Plausible tem outro título): use só os exemplos de `ad.py blueprint show-hn`.
- "Lacuna de curiosidade dá +4,4% de cliques", "número no título dá +2,1%": vêm de um rascunho de 2021 que os próprios autores pediram para não citar e que foi substituído (Banerjee & Urminsky, Marketing Science 2025). Em experimento controlado, clickbait não rendeu mais cliques e derrubou a credibilidade; "título curto dá mais clique" não tem direção consistente nos testes A/B.
- "Gregg tem seis perguntas": são **sete**. "Estrelas medem adoção": não. No Show HN a mediana é 2 pontos; só os que passam de ~50–258 pontos chegam a dezenas ou centenas de estrelas.
- "O Show HN foi fechado a todos em 2026": o moderador escreveu (08/03/2026) que restringiria Show HN de **contas novas** por um tempo; as diretrizes não registram isso (opinião, confiança baixa).
- "O fórum do Cursor": desde 30/11/2026 o Cursor é Grok Build e o forum.cursor.com virou "Grok - Community Forum".
- "No Product Hunt contas antigas pesam mais": a fórmula do ranking não é divulgada e o destaque na homepage é editorial.
- "LinkedIn Ads exige US$ 30/dia": o mínimo é US$ 10/dia; US$ 30/dia vale só com Dynamic Group Budget.
- "Hashnode dá domínio próprio grátis": desde 11/06/2026 domínio próprio e API GraphQL são do plano pago.
- "dev.to aceita texto de IA sem aviso": exige `#ABotWroteThis` ou nota, e artigo assistido por IA não pode promover o seu negócio.
- "Poste todo dia" ou "publique no horário certo" para o canal do YouTube crescer: o YouTube diz que pausa não é punida, que qualidade constante vale mais que volume e que não viu correlação entre intervalo de uploads e crescimento de views (declaração da plataforma, sem dados publicados).
- "Shorts canibalizam os vídeos longos": o YouTube diz que os sistemas de recomendação são separados e que não viu evidência disso (declaração sem dados; não há medição independente para canais pequenos).
- "O Teste A/B do YouTube escolhe pelo CTR": escolhe pela participação no tempo de exibição. Desde 2012 o YouTube recomenda por tempo assistido porque clique não é visualização: título e miniatura que enganam rendem clique sem tempo assistido (inferência da skill).
- "Miniatura de 1280×720 e até 2 MB", "no máximo 15 hashtags" e "tags são essenciais": a Ajuda atual (05/12/2026) traz 3840×2160, 50 MB e o corte em 60 hashtags, e diz que tags têm 'papel mínimo' na descoberta.
- "Colaboração no YouTube aceita até 5 criadores": são até 10 por vídeo, e o YouTube não promete ganho de alcance.
- "Use a aba Employee Advocacy do LinkedIn": descontinuada desde nov/2024; o admin da Página notifica funcionários e recompartilha posts do time.
- "Thought Leader Ads dão +252% de CTR" e "95% dos compradores B2B não estão comprando": números do próprio LinkedIn e do B2B Institute (financiado pelo LinkedIn), sem amostra nem método publicados; não use como expectativa.
- Lista completa das correções ao manual de origem: `python scripts/ad.py kb corrections`.

## Responder dúvidas

Mesmo uma dúvida roda com o time `duvida` (pesquisador + validador de fatos). Busque (`ad.py kb search "hashtags linkedin"`), leia o item (`kb show <id>`) e responda com: o fato, o **tipo e a confiança**, a **data** e a ressalva. Se o item for `nao-verificavel`, diga que não foi verificado. Nunca complete lacuna com memória: marque como não verificado.

## Referências (carregue só se precisar)

- `references/consultoria.md` — roteiro de entrevista, captação de clientes, marca de empresa, modelos de resposta, perfis exemplo, quando recusar.
- `references/youtube.md` — canal do YouTube técnico, dentro e fora do YouTube: título, miniatura, descrição, capítulos, Shorts, colaborações, políticas, mitos e o que não foi verificado.
- `references/escrita.md` — protocolo de redação, títulos e ganchos com evidência, voz PT-BR, anatomia por rede, como corrigir cada achado do lint.
- `references/imagens.md` — árvore visual, capturas, OpenRouter, alt text, privacidade, C2PA.
- `data/` — `agents` (times e briefs), `titles` (fórmulas, sinais e iscas de clique), `platforms`, `kb`, `sources`, `lexicon`, `blueprints`, `channels`, `benchmarks`, `assets`, `checklist`, `coverage` (cobertura do manual de origem, linha a linha).

Manutenção: `python scripts/check_skill.py` e `python -m unittest discover -s tests`. Ao reverificar um item, atualize `verified_on` em `data/kb.json`. Toda tarefa que corrige uma limitação remove a linha correspondente de "Limitações conhecidas" abaixo.

## Limitações conhecidas (v0.1; plano em `docs/DEBITO_TECNICO.md`, protocolo em `docs/COMO-VERIFICAR.md`)

- **"Aprovado" no linter significa só "sem achados de forma"**: ele não verifica fatos, autoria nem se passa em detectores. Marcadores `[PREENCHER: …]` e senha em URL de conexão são erro; credenciais em formatos incomuns e dados pessoais em texto livre podem passar: confira à mão. Reproduza: `python scripts/ad.py lint --text "password=abc e CPF 12345678901" --platform linkedin` devolve APROVADO.
- **`titles score` é heurística**: soma sinais com evidência graduada (muita dela de estudos em inglês, sobre manchetes de notícia) e não prevê cliques no seu público. Reproduza: `python scripts/ad.py titles score --text "Reduzi o build de 9 min para 2 min trocando o cache do CI" --platform linkedin` mostra a pontuação, os sinais e a confiança de cada um.
- **`image-check` não lê os pixels** (segredos, CPF, chave Pix, dados de clientes no print: confira à mão). Ele decide pelo cabeçalho; HEIC/AVIF são **erro** (`format.heic`) e a orientação EXIF entra na proporção, mas nenhum comando vê o conteúdo. Reproduza: `python scripts/ad.py image-check capa.png --platform linkedin` e leia o rodapé "não inspeciona os pixels".
- **A trava anti-fotorrealismo é por palavras-chave** (PT/EN) e pode deixar passar formulações muito indiretas. Reproduza: `ad.py image-prompt --type cover --platform linkedin --title "foto minha na equipe feliz" --json` sai com `exit 2` (bloqueado); para foto de pessoa use `ad.py capture person-photo`, e só `--allow-photoreal` libera.
- **`where` é heurística sobre um catálogo fechado**: a adequação é inferência da skill (confiança baixa), não probabilidade de sucesso. São 74 canais (`data/channels.json`); subreddits específicos, newsletters de nicho além de This Week in Rust e Postgres Weekly, grupos fechados e marketplaces que bloquearam a leitura automática (Upwork, Workana, Capterra, Indie Hackers) ficaram de fora e pedem pesquisa própria. Em 54 dos 74 canais a política de texto de IA **não foi verificada**. A revisão de 05/12/2026 submeteu a 3 verificadores independentes só os pontos críticos de 10 canais (Show HN, daily.dev, Peerlist, Uneed, BetaList, VS Code Marketplace, Open VSX, Chrome Web Store, JetBrains Marketplace e GitHub Marketplace); nos demais canais novos as regras foram lidas na fonte primária e os trechos conferidos na página, sem votação, e os números de audiência são autodeclarados pelos próprios canais. Reproduza: `python scripts/ad.py where --profile perfil.json`. Anúncio pago só depois de medir o orgânico, mesmo quando o ranking o põe no topo.
- **YouTube: a skill confere forma, não desempenho.** Limites, hashtags, capítulos e miniatura seguem a Ajuda oficial, mas a skill não mede retenção nem prevê visualizações. O peso das primeiras horas, "CTR ideal", o alcance de Shorts antigos e o efeito de colaborações e dublagem em canais pequenos **não foram verificados**; TikTok, Reels para B2B, imprensa tech e patrocínio de eventos também não. Reproduza: `python scripts/ad.py kb show yt.unverified.gaps` e `python scripts/ad.py kb show brand.unverified.gaps`.
- **`kb search` é por palavras** (sem sinônimos PT/EN, ignora tokens de 1 letra como "X"): use `ad.py kb list --topic/--platform` e `ad.py kb show <id>`. Reproduza: `ad.py kb search X` devolve `Erro: consulta vazia` (exit 2).
- **A base ainda é parcial**: a maioria das fontes foi lida por trechos, páginas do Reddit, do X e do Stack Overflow bloquearam a leitura automática, e muitos itens estão marcados `nao-verificavel` (com confiança baixa). Reproduza: `python scripts/ad.py kb stats` mostra as contagens de agora; `docs/COMO-VERIFICAR.md` descreve o protocolo para fechar isso.
