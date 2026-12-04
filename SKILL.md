---
name: ad-agent-skill
description: Consultor de divulgação para programadores, projetos open-source e empresas tech. Tira dúvidas, escreve e VALIDA textos de post e campanha (LinkedIn, X, Hacker News/Show HN, Reddit, Threads, Bluesky) com linter determinístico (dobra, hashtags, links, sinais de texto de IA, segredos), recomenda ONDE publicar a partir da empresa do usuário (inclui canais brasileiros), explica o que esperar de cada campanha sem prometer resultado e coordena a imagem, com prompt não fotorrealista (geração opcional via OpenRouter) ou guia para capturar o print do produto, a gravação do terminal e a foto da pessoa, com checagem de peso, proporção, GPS e alt text. Use para post, divulgação, campanha, lançamento, Show HN, hashtags, onde publicar, o que esperar de resultados, texto que não pareça IA, imagem ou alt text.
license: MIT
compatibility: Python 3.10+ (somente biblioteca padrão), Windows, macOS e Linux. OPENROUTER_API_KEY e saldo acima de US$ 1 só para gerar imagem (opcional).
---

# ad-agent-skill — divulgação para devs, open-source e empresas tech

Leva o usuário de "tenho um projeto/empresa" até **plano de canais + texto validado + imagem pronta + expectativa honesta**. Os números vêm de pesquisa em fontes originais feita em 2026-12-03 (a maior parte lida por trechos): cada fato tem **fonte, tipo (oficial, código aberto, estudo, estimativa de fornecedor, heurística), confiança e data**; as afirmações centrais passaram por verificação adversarial independente. O conhecimento mora em `data/*.json`; o motor é `scripts/ad.py` (Python 3.10+, stdlib). Caminhos são relativos a esta pasta (`python` no Windows, `python3` no Linux/macOS).

## Quando usar

- "Escreva/revise meu post", "valida esse texto", "isso parece escrito por IA?", "preciso de hashtags?".
- "Onde publico meu projeto/empresa?", "vale a pena Show HN/Product Hunt/LinkedIn?", "e no Brasil?".
- "O que posso esperar dessa campanha?", "quantas estrelas/visitas vou ter?".
- "Qual imagem uso?", "gera a imagem", "como tiro o print/foto?", "alt text", "tamanho da imagem no LinkedIn/X/Bluesky".
- Dúvidas sobre regras de rede (limites, dobra, links, algoritmo) e conformidade (publicidade, LGPD, IA).

**Não usar** para: publicar por API, agendar, automatizar contas, comprar/combinar votos, criar contas falsas, SEO, e-mail marketing, anúncios criativos de marca fora do universo dev.

## Princípios inegociáveis

1. **Alcance não é cliente; estrela não é usuário.** Nunca prometa resultado. Dê faixas com base e confiança (`ad.py expect`) e diga o que não prometer.
2. **Cite a força da evidência.** Ao afirmar um número, diga a origem (oficial, código aberto, estudo observacional, estimativa de fornecedor, heurística) e a data. Consulte `ad.py kb search`, `ad.py limits <rede>` e `ad.py kb show <id>`; não responda de memória.
3. **Regras mudam.** Limites foram verificados em 2026-12-03 (X Premium e Bluesky mudaram 4 vezes em 2026). `ad.py kb stale` lista o vencido; reconfirme antes de publicar.
4. **Escreva a partir de fatos do usuário.** Nunca invente número, cliente, métrica, citação ou depoimento. Falta fato? Pergunte, ou deixe `[PREENCHER: número real]`.
5. **O texto é do usuário.** Entregue rascunho + o que ele precisa conferir. No **Hacker News** o texto gerado ou editado por IA é proibido pelas diretrizes: ajude com roteiro e revisão, e peça que ele escreva o post e o 1º comentário.
6. **Não "engane" o linter.** O linter é um proxy de qualidade (voz humana, detalhe verificável), não um detector. Não troque sinônimos para escapar de regras nem prometa "passa em detector de IA".
7. **Segredos, privacidade e consentimento.** Nunca ponha chaves, e-mails ou dados de clientes em texto/imagem; remova GPS/EXIF; foto de pessoa exige consentimento (LGPD). Nunca imprima chaves (`OPENROUTER_API_KEY` só mascarada).

## Fluxo (você conduz; pergunte só o que falta)

### 0. Diagnóstico (1ª vez)
`python scripts/ad.py doctor` — confere Python, dados, fontes, prazo de verificação e (opcional) a chave OpenRouter.

### 1. Entender a empresa
Colete (veja `references/consultoria.md` para o roteiro e modelos de fala): nome e frase de uma linha; **tipo** (`oss-library`, `devtool-saas`, `b2b-saas`, `b2c-app`, `agency-consultancy`, `personal-brand`); **objetivo** (`adoption`, `stars`, `signups`, `leads`, `hiring`, `awareness`, `community`, `feedback`, `sales`); público e idioma (BR/global, PT-BR/EN); **ativos prontos** (`public_repo`, `demo_no_signup`, `landing_page`, `video_demo`, `benchmarks`, `case_studies`, `founder_photo`, `screenshots`, `newsletter`); horas por semana; orçamento mensal (US$); seguidores por rede. Salve em JSON (modelo: `assets/profile.example.json`).

### 2. Onde publicar
`python scripts/ad.py where --profile perfil.json` (ou flags: `--type`, `--goal`, `--geo`, `--has`, `--hours`, `--budget`, `--followers linkedin=800`, `--answer self_hostable=nao`). Devolve ranking explícável (principal / secundário / opcional / evitar / "ainda não: falta pré-requisito"), a lista **"antes de divulgar"** (o que falta e o que isso destrava), o **plano em ordem** (todos os canais não evitados, com `launch_order` e "se sobrar tempo" pelo esforço declarado), prós, "evite quando" e os riscos. Seguidores ou orçamento não informados contam como **desconhecidos**, não como zero; orçamento abaixo do mínimo oficial de um canal pago o **exclui com o motivo**. A **adequação** é heurística da skill (alta ≥ 70, média 45–69, baixa), **não** probabilidade de sucesso. Perguntas em aberto: quem compra (`buyer`) em B2B/consultoria; canais pagos ficam "ainda não" até `organic_baseline: true`; `avoid_when` vira pergunta (`--answer`). Perfil sem tipo/objetivo devolve só perguntas. O manual de origem cobria 6 redes globais em inglês; a skill acrescenta canais brasileiros (TabNews, r/brdev) e globais (Product Hunt, Lobsters, dev.to, newsletters, GitHub), e mostra notas "No Brasil: …" só com `geo: BR`.

### 3. O que esperar
`python scripts/ad.py expect --list`; `ad.py expect --channel show-hn --channel linkedin-posts --followers linkedin=800`; pago: `ad.py expect --channel linkedin-ads --budget 500` (cliques = orçamento ÷ CPC e leads = orçamento ÷ CPL por percentil, com a fonte de cada um); funil: `ad.py expect --impressions 20000 --ctr 0.01 --signup-rate 0.05`. Mostre pessimista/base/otimista **só quando a métrica tiver 3 valores distintos** (senão diga "sem base verificada para cenários") e diga o **escopo** de cada faixa ("base global/anglófona; não validada para PT-BR" ou "sem base verificada"). Com as três taxas informadas, o funil imprime **uma** linha de resultado (aritmética, não previsão). Diga o que não prometer, como medir (UTM, referrers do GitHub) e o horizonte.

### 4. Escrever
`python scripts/ad.py blueprint` lista os 7 moldes (`show-hn`, `post-mortem`, `workflow-in-public`, `benchmark`, `saveable`, `humor`, `case-cliente`); `ad.py blueprint <nome>` mostra a estrutura, exemplos **reais verificados** e ressalvas. Protocolo de redação em `references/escrita.md`: fatos → molde → rascunho → lint → revisão humana. Entregue 2 variações (enxuta e detalhada) por rede, cada uma com a contagem.

Antes de escrever, leia a coluna **"IA no texto"** do `where` (proibida / tolerada / não verificada): onde for **proibida** ou **não verificada**, o agente entrega **roteiro e revisão, não o texto pronto** — o Hacker News, por exemplo, proíbe texto gerado ou editado por IA em posts e comentários.

### 5. Validar (laço até aprovar)
```
python scripts/ad.py lint rascunho.txt --platform linkedin [--blueprint benchmark] [--kind post|title|comment|thread|alt] [--premium] [--lang pt|en]
python scripts/ad.py fold rascunho.txt          # o que aparece antes do "ver mais"
python scripts/ad.py checklist                  # os 10 pontos pré-publicação
```
Leia **veredito** (`aprovado`, `ajustar`, `reprovado`), cada achado (evidência, como corrigir, **grau de evidência**) e o checklist. Corrija, rode de novo. Exit 1 = há erro. Sinais de IA fracos viram erro só em **acúmulo** (`ai.accumulation`) ou quando são resíduo objetivo (`Claro! Aqui está…`, `oaicite`, `utm_source=chatgpt.com`, `**negrito**` fora do Reddit, segredos). O léxico (`lex.*`) é **indício**, não prova: não há corpus revisto em português (a lista vem de tradução do inglês, de blogs e de uma medição pequena), e cada termo mostra a procedência.

Em `--kind thread`, o linter valida **cada post** e imprime a contagem nativa por post (`post 1: 193/280`). Separe os posts com uma linha `---`, `***` ou `===`, ou numere no início da linha (`1/`, `2.`, `3)`); sem separador, o texto é tratado como um post só. O veredito imprime "APROVADO (sem achados de forma)" e um rodapé fixo lembrando que o linter **não** verifica fatos, autoria nem detectores de IA.

### 6. Imagem (árvore de decisão)
1. **Há produto/tela?** → print real: `ad.py capture product-screenshot`.
2. **Terminal/CLI?** → `ad.py capture terminal-demo --commands 'cmd1; cmd2' --out demo.tape` (gera o `.tape` do VHS). Comando longo de preparação (build/install) vai em `--setup` (roda entre `Hide` e `Show`, fora do vídeo); `--pause 3s` muda a espera e `cmd@5s` espera só naquele comando; `--size 1920x1080` fixa o terminal quando o padrão da rede deixa menos de 70 colunas.
3. **Código?** → `ad.py capture code-screenshot` (5–20 linhas, tema escuro, 2×, código também em texto).
4. **Arquitetura/fluxo?** → `ad.py capture diagram` (Excalidraw) ou, para fundo estilizado, prompt de IA.
5. **Dados?** → `ad.py capture chart` (do notebook; nunca peça ao modelo para "desenhar" dados).
6. **Pessoa (fundador/dev)?** → `ad.py capture person-photo` (consentimento, luz, EXIF) — foto real, não render.
7. **Só então IA:** `ad.py image-prompt --type diagram|code-card|cover|carousel-slide|stat-card --platform linkedin --title "…" --text "…" --palette "#0B1220,#2F6BFF,#F5F7FA" --model-family gemini|gpt-image|flux|recraft|seedream|generic`. A skill **recusa** (`exit 2`) prompts de pessoas/produto fotorrealistas por IA nos **dois** comandos (`image-prompt` e `generate`) — foto/equipe/retrato/selfie, "foto minha", banco de imagens, `DSLR`, `cinematic`, "photo of". Só passam com `--allow-photoreal`, não recomendado: risco reputacional documentado, efeito algorítmico não comprovado. Sem `--palette` a saída avisa que usou a paleta padrão da skill; `stat-card` aceita um número (`--text`) e a legenda vai em `--title`.
8. **Gerar (opcional, OpenRouter):** `ad.py generate --prompt-file p.txt --platform linkedin --out out/capa.png` (`--dry-run` primeiro; `--list-models`; `--account`). Exige `OPENROUTER_API_KEY` e saldo > US$ 1; custo em `usage.cost`. A chave é procurada nesta ordem: **variável de ambiente** `OPENROUTER_API_KEY` → **`./.env`** do diretório atual → **`~/.secrets`** (no Windows, `%USERPROFILE%\.secrets`); aceita `export OPENROUTER_API_KEY=...` e aspas, e nenhum arquivo é obrigatório. `ad.py doctor` mostra só a origem — `presente (origem: env)`, `presente (origem: ~/.secrets)` ou `ausente (origem: ausente)` —, nunca a chave.
9. **Sempre checar:** `ad.py image-check arquivo --platform linkedin --alt "…"` (formato, peso em bytes, proporção, GPS, C2PA, alt; HEIC/AVIF e PDF fora de spec são erro, orientação EXIF conta na proporção, PNG corrompido é erro e sobra após o fim da imagem é aviso) e `ad.py strip-gps foto.jpg limpa.jpg` (JPEG **e** PNG; o manifesto C2PA é **preservado** por padrão e só sai com `--drop-c2pa`). O `image-check` **não** inspeciona pixels: confira à mão segredos/CPF/chave Pix. Detalhes em `references/imagens.md`.

### 7. Publicar e medir
Janela crítica: reserve 90 min para responder (HN/Reddit/Threads: tenha o 1º comentário pronto). Meça com UTM e referrers; diga o que não prometer. **Compliance** (não é aconselhamento jurídico): `python scripts/ad.py compliance [--area publicidade|lgpd|imagem|ia|plataformas]` — identificação publicitária (CONAR/CDC), LGPD (leads, UTM, imagem de pessoas), direito de imagem, rótulo de IA (AI Act art. 50) e políticas das redes; cada item traz o artigo, o status e o que não foi verificado.

### Entrega final (monte para o usuário)
Plano de canais e ordem · texto final por rede com contagem e veredito do lint · 1º comentário/resposta preparados · ativo visual validado (ou prompt + passos de captura) e alt text · checklist de 10 pontos · expectativa (faixas, base, como medir) · avisos de compliance · **o que ficou não verificado**.

## Comandos

| Comando | Faz |
|---|---|
| `lint` | valida texto (post, título, comentário, thread, alt) por plataforma e molde; JSON com `--json` |
| `fold` | mostra o que aparece antes do "ver mais" (LinkedIn) |
| `checklist [n]` | os 10 pontos, com evidência e como automatizar |
| `limits <rede\|all>` | limites e políticas verificados, com confiança por valor |
| `kb search/show/list/topics/stale/corrections/stats` | base de conhecimento (fonte, tipo, confiança, data, nível de leitura); `corrections` = o que a pesquisa corrigiu no manual de origem; `stats` = contagens que a documentação cita |
| `where` | recomenda canais a partir do perfil (com pré-requisitos e riscos) |
| `compliance` | obrigações ao divulgar: publicidade, LGPD, imagem, IA e plataformas |
| `expect` | faixas honestas, funil e como medir |
| `blueprint` | moldes de post com exemplos reais e ressalvas |
| `image-prompt` / `capture` | prompt de imagem não fotorrealista / guias de captura real |
| `generate` | gera imagem via OpenRouter (opcional) |
| `image-check` / `strip-gps` | valida arquivo (imagem, GIF, PDF, vídeo) / remove GPS de JPEG e PNG (C2PA preservado por padrão) |
| `rules` / `doctor` | lista regras do linter / diagnóstico |

Erros seguem `Erro: <o quê> — Solução: <o que fazer>`; exit 0 ok, 1 reprovado, 2 uso inválido, 3 rede, 4 chave.

## Números-chave (verificados em 2026-12-03; veja `ad.py limits <rede>` para evidência)

| Rede | Texto | Hashtags | Mídia (limites) |
|---|---|---|---|
| LinkedIn | 3.000 (contagem UTF-16 + folga); gancho completo em ~140 | 0–2 (3–5 = −8% de reações, Flypost) | PDF ~100 MB/300 págs.; vídeo 3 s–10 min app (15 desktop), 75 KB–5 GB, 256×144–4096×2304, razão 1:2,4–2,4:1, 10–60 fps; alt máx. 4.086 (rec. <120) |
| X | 280 por peso (URL=23; emoji/CJK=2); Premium até 25.000 (confirmar plano) | ≤2 (recomendação oficial) | imagem ≤5 MB, 1–4; GIF 15 MB web/5 MB mobile; vídeo 140 s e 512 MB sem assinatura; alt 1.000 |
| Threads | 500 (emoji = bytes UTF-8); texto anexo de até 10.000 em posts só de texto | ≤1 Topic Tag (1–50 chars; espaços ok no campo `topic_tag`; sem `.` e `&`) | ≤5 links; imagem ~8 MB; carrossel 2–20; vídeo 300 s/1 GB; alt 1.000 |
| Bluesky | 300 graphemes | regra do Custom Feed | imagem 2.000.000 bytes decimais e 4.000×4.000 (1.000.000 em clientes antigos); até 10 imagens no app (4 no embed legado); vídeo 10 min/300 MB; alt 2.000 |
| Hacker News | título sem MAIÚSCULAS/`!`/elogio; sem texto de IA | não usa | Show HN: algo que se possa experimentar, sem barreira |
| Reddit | título ≤300; corpo 40.000 (80.000 Premium) | não usa | galeria 20 imagens; vídeo 15 min; **regras de autopromoção são do subreddit** |

## Afirmações que você NÃO deve fazer (corrigidas pela pesquisa)

- "O feed do LinkedIn usa o **360Brew**": falso. O VP de Engenharia respondeu em 14/04/2026 'Is 360Brew used as part of your ranking system? Short answer: No!' (foi um teste interno, encerrado). O 360Brew é um modelo de pesquisa de jan/2025 (150B, base Mixtral 8x22B, não LLaMA 3; preprint retirado do arXiv); o feed de 12/03/2026 é outro sistema (retrieval por LLM + Generative Recommender). Multiplicadores de sinais (save 5× like etc.) são **estimativas de fornecedor**.
- "Estudo **controlado** da Flypost": é observacional, intra-criador, mede **reações** (não alcance).
- "O LinkedIn **penaliza** texto de IA": não comprovado. O LinkedIn define oficialmente "AI slop" (conteúdo genérico, sem ponto de vista), a imprensa relata classificadores e uma opção "Seems like AI slop" (30/07/2026), há risco reputacional e detecção humana alta (92,7% de verdadeiros positivos em leitores frequentes de LLM, em artigos longos em inglês, ACL 2025), e queda causal por **rótulo** visível de IA (CBS). Não ajude a "passar em detectores": reescreva a partir de fatos do usuário.
- Pesos do X "+75 / +13,5 / −74 / −369": são de 2023 (README do the-algorithm-ml; o +13,5 é só de reply e o +10 era clique na conversa por ≥2 min, não bookmark). No `param.rs` oficial lido em 03/12/2026: Favorite 0,708; Reply 5,0 (+15 se há seguimento mútuo); Quote 5,0; Retweet 1,0; Share 2,118; Click 0,274; Dwell 0,05; Report −234,0. Os defaults são sincronizados com a produção (Favorite era 0,5 em jul/2026): **sempre cite a data**.
- "O link no 1º comentário é penalizado": sem comprovação (fornecedores, sem método). Evidência sobre links é **conflitante**.
- Carrossel do Threads "até 10" (é 2–20); vídeo do X "1 GB" (512 MB sem assinatura); "X: zero hashtags" como regra (a ajuda oficial recomenda ≤2).
- Os títulos de Show HN do manual **não conferem** com o HN real (o Supabase não era um Show HN, o Excalidraw tem um Show HN do criador com 30 pontos e o do Plausible tem outro título): use só os exemplos de `ad.py blueprint show-hn`.
- "Gregg tem seis perguntas": são **sete**. "Estrelas medem adoção": não. No Show HN a mediana é 2 pontos; só os que passam de ~50–258 pontos chegam a dezenas ou centenas de estrelas.
- Lista completa: `python scripts/ad.py kb corrections`.

## Responder dúvidas

Busque (`ad.py kb search "hashtags linkedin"`), leia o item (`kb show <id>`) e responda com: o fato, o **tipo e a confiança**, a **data** e a ressalva. Se o item for `nao-verificavel`, diga que não foi verificado. Nunca complete lacuna com memória: marque como não verificado.

## Referências (carregue só se precisar)

- `references/consultoria.md` — roteiro de entrevista, modelos de resposta, perfis exemplo, quando recusar.
- `references/escrita.md` — protocolo de redação, voz PT-BR, anatomia por rede, antes/depois, como corrigir cada achado do lint.
- `references/imagens.md` — árvore visual, capturas, OpenRouter, alt text, privacidade, C2PA.
- `data/` — `platforms`, `kb`, `sources`, `lexicon`, `blueprints`, `channels`, `benchmarks`, `assets`, `checklist`, `coverage` (cobertura do manual de origem, linha a linha).

Manutenção: `python scripts/check_skill.py` e `python -m unittest discover -s tests`. Ao reverificar um item, atualize `verified_on` em `data/kb.json`. Toda tarefa que corrige uma limitação remove a linha correspondente de "Limitações conhecidas" abaixo.

## Limitações conhecidas (v0.1; plano em `docs/DEBITO_TECNICO.md`, protocolo em `docs/COMO-VERIFICAR.md`)

- **"Aprovado" no linter significa só "sem achados de forma"**: ele não verifica fatos, autoria nem se passa em detectores. Marcadores `[PREENCHER: …]` e senha em URL de conexão são erro; credenciais em formatos incomuns e dados pessoais em texto livre podem passar: confira à mão. Reproduza: `python scripts/ad.py lint --text "password=abc e CPF 12345678901" --platform linkedin` devolve APROVADO.
- **`image-check` não lê os pixels** (segredos, CPF, chave Pix, dados de clientes no print: confira à mão). Ele decide pelo cabeçalho; HEIC/AVIF agora são **erro** (`format.heic`) e a orientação EXIF entra na proporção, mas nenhum comando vê o conteúdo. Reproduza: `python scripts/ad.py image-check capa.png --platform linkedin` e leia o rodapé "não inspeciona os pixels".
- **A trava anti-fotorrealismo é por palavras-chave** (PT/EN) e pode deixar passar formulações muito indiretas. Reproduza: `ad.py image-prompt --type cover --platform linkedin --title "foto minha na equipe feliz" --json` sai com `exit 2` (bloqueado); para foto de pessoa use `ad.py capture person-photo`, e só `--allow-photoreal` libera.
- **`where` é heurística**: a adequação (alta/média/baixa) é inferência da skill (confiança baixa), não probabilidade de sucesso, e o catálogo é fechado e majoritariamente voltado a desenvolvedores (não cobre nichos como r/rust, Postgres Weekly ou público de negócios fora dos canais dev) — os ids estão em `data/channels.json`. Reproduza: `python scripts/ad.py where --profile perfil.json`. Anúncio pago só depois de medir o orgânico, mesmo quando o ranking o põe no topo.
- **`kb search` é por palavras** (sem sinônimos PT/EN, ignora tokens de 1 letra como "X"): use `ad.py kb list --topic/--platform` e `ad.py kb show <id>`. Reproduza: `ad.py kb search X` devolve `Erro: consulta vazia` (exit 2).
- **A base ainda é parcial**: a maioria das fontes foi lida por trechos e muitos itens estão marcados `nao-verificavel` (com confiança baixa). Reproduza: `python scripts/ad.py kb stats` mostra as contagens de agora; `docs/COMO-VERIFICAR.md` descreve o protocolo para fechar isso.
