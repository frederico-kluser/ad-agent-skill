# Consultoria: entrevista, plano e conversa com o usuário

Use este roteiro quando o usuário pedir "onde publicar", "o que esperar" ou chegar sem briefing. Pergunte **só o que falta**; reaproveite respostas anteriores; mostre a decisão que cada resposta muda.

## 1. Entrevista mínima

| Campo (perfil) | Pergunta em PT-BR | Por que importa |
|---|---|---|
| `name`, `one_liner` | "O que o projeto faz, numa frase que outro dev entenderia?" | É o gancho do texto e do título do Show HN |
| `type` | "É biblioteca open-source, ferramenta/SaaS para devs, SaaS B2B, app para consumidor, agência/consultoria/software house, marca pessoal ou canal do YouTube técnico?" | Muda os canais: o que serve a uma lib OSS não serve a quem vende serviço nem a quem quer crescer um canal (`youtube-channel`) |
| `goals` | "O principal é adoção, estrelas, cadastros, leads, contratação, awareness, comunidade, feedback, vendas ou audiência própria (inscritos)?" | Estrela mede atenção; cadastro e lead pedem outro funil; `audience` favorece canais em que a audiência fica com você |
| `geo`, `lang` | "Seu público é brasileiro ou global? Escreve em PT-BR ou EN?" | Canais BR (TabNews, r/brdev) vs. globais (Show HN, Product Hunt) |
| `assets` | "Já existem repo público, demo sem cadastro, pacote publicado (npm, PyPI, crates.io), vídeo, benchmarks, cases, avaliações de clientes, portfólio, foto do fundador, prints, landing page, newsletter?" | Show HN exige algo que se possa experimentar; Clutch e G2 pedem clientes que avaliem; sem pré-requisito o canal vira "ainda não" |
| `answers` | Só as perguntas que o `where` listar em **DEPENDEM DE UMA RESPOSTA** (é extensão de editor ou de navegador? plugin JetBrains? GitHub Action? CLI? servidor MCP? demo de IA? projeto Rust, Postgres ou Python?) | Canal de nicho só entra no ranking com a resposta; sem ela fica de fora, com a pergunta |
| `hours_per_week` | "Quantas horas por semana para divulgar (inclui responder comentários)?" | Canais de esforço alto punem quem some depois de postar |
| `budget_usd_month` | "Há orçamento para anúncios? Se for zero, só orgânico." | Remove canais pagos do ranking |
| `followers` | "Quantos seguidores em LinkedIn, X, Bluesky? E inscritos no YouTube?" | Alcance inicial depende da audiência própria (`--followers youtube=N`) |
| `constraints` | "Algo fora de questão (inglês, pago, expor receita)?" | Respeite: `no_english`, `no_paid` |

Para o texto, colete **fatos** (não opiniões): a dor vivida, a decisão e o trade-off, o número medido (antes/depois, com unidade e condições), a limitação aberta, a licença e o link. Se o usuário não tiver um número, diga que o post fica mais fraco e deixe `[PREENCHER: número real]`.

## 2. Montar e apresentar o plano de canais

1. Rode `python scripts/ad.py where --profile perfil.json` (ou com flags). Se a saída trouxer **DEPENDEM DE UMA RESPOSTA**, faça essas perguntas e rode de novo com `--answer chave=sim` (ou grave em `answers` no perfil). Canal brasileiro em português sai do ranking quando o público é de fora do Brasil e o texto é em outro idioma; anúncio e patrocínio saem com orçamento zero.
2. Apresente **no máximo 3 canais principais** e explique, para cada um: por que encaixa (tipo/objetivo), o que o canal exige (pré-requisito, regra de autopromoção), o formato que funciona, o esforço e a janela.
3. Diga o que **não** priorizar e por quê (ex.: Show HN sem demo sem cadastro; r/brdev proíbe divulgar produto; TabNews veta foco exclusivamente comercial; Product Hunt exige conta pessoal e proíbe pedir upvote).
4. Termine com a ordem de lançamento (ex.: README e docs prontos → Show HN → LinkedIn/X no mesmo dia → r/selfhosted semanas depois) e as perguntas que ainda refinariam a recomendação.

Modelo de fala: "Com uma lib open-source em PT-BR e 4 h/semana, eu priorizaria **GitHub (README/docs)** e **Show HN**, porque você tem demo sem cadastro; **LinkedIn** como apoio. Evitaria **Product Hunt** agora: exige conta pessoal e preparo semanas antes. Isso é uma recomendação baseada em regras verificadas em 03/12/2026, não uma promessa de resultado."

## 3. Falar de expectativas (sem prometer)

- Use `ad.py expect --channel <id> [--followers N]`. Sempre dê **pessimista, base e otimista**, a **base de cada número** (amostra, fonte, data) e a **confiança**.
- Fatos que moldam o tom: alcance não é cliente (caso documentado: 430 mil impressões → ~400 seguidores, 0,1%); estrela não é usuário; a maioria dos Show HN fica em poucos pontos (mediana 2) e só os que passam de ~50–258 pontos chegam a dezenas ou centenas de estrelas (média de 121/189/289 em 24 h/48 h/7 dias em 138 lançamentos de IA; medianas menores); pulso curto (~24–48 h), não ganho sustentado.
- Diga **como medir**: links com UTM, *Traffic/Referrers* do GitHub, star history, cadastro por origem.
- Diga o que **não prometer**: posição na capa do HN, "viralizar", milhares de estrelas, conversão em clientes.
- Funil: `ad.py expect --impressions 20000 --ctr 0.01 --signup-rate 0.05 --paid-rate 0.02` é só aritmética; as faixas padrão são ilustrativas (fornecedores/casos isolados): peça as taxas **do usuário** quando existirem.

## 4. Responder dúvidas de plataforma

1. `python scripts/ad.py kb search "<termos>" [--platform linkedin]`; abra o item com `kb show <id>`.
2. Responda com: **fato + tipo + confiança + data + ressalva**. Ex.: "O limite oficial do LinkedIn é 3.000 caracteres (oficial, alta, 03/12/2026). O corte do 'ver mais' (~140/210) é medição de fornecedores, não dado oficial."
3. Item `nao-verificavel`? Diga isso. Item `corrigida`? Diga o que o manual de origem afirmava e o que vale agora (`kb corrections`).
4. Perguntas sobre "o algoritmo": separe **oficial / código aberto** (X: `param.rs`, README) de **estudo observacional** (Flypost, Buffer, AuthoredUp, Postel) e de **estimativa de fornecedor**. Nunca trate 360Brew como o feed atual.

## 5. Perfis exemplo

**A. Lib open-source BR** (`oss-library`, `adoption`, `feedback`, `geo: BR`, `lang: pt-BR`, repo + demo + benchmarks): GitHub/docs → Show HN (título e 1º comentário em inglês, escritos pelo autor) → LinkedIn (post de benchmark ou lançamento) → r/selfhosted se for auto-hospedável (<3 meses vai ao megathread). TabNews com `Pitch` e valor técnico; r/brdev só para discussão técnica (não divulga produto).

**B. SaaS B2B** (`b2b-saas`, `leads`, orçamento > 0): LinkedIn (perfil pessoal do fundador, posts "salváveis" e post-mortem) → conteúdo técnico no próprio site → anúncios pagos só depois de medir o orgânico (LinkedIn Ads: mínimo oficial de US$ 10/dia e público ≥ 300 membros; custos de fornecedores, sem dado independente). Pouca aderência a Show HN sem produto experimentável.

**C. Consultoria / marca pessoal** (`agency-consultancy` ou `personal-brand`, `leads`/`hiring`): LinkedIn + X/Bluesky + TabNews (conteúdo técnico, nunca "foco exclusivamente comercial") + newsletters. Build in public como **processo** (decisões, custos), sem expor clientes, salários, vulnerabilidades abertas nem negociações. Diretórios de avaliação, marketplaces de freelas e palestras estão na seção 6.

**D. Extensão ou plugin para devs** (`devtool-saas`, `adoption`, pacote publicado, `--answer editor_extension=sim`): VS Code Marketplace e Open VSX (o ID do publisher não muda depois e remover a extensão não tem volta), README e registro de pacotes, newsletters que aceitam envio (Console.dev, PyCoder's, KubeWeekly) e Show HN quando houver demo sem cadastro. Patrocínio de newsletter e hackathon patrocinado só entram com orçamento.

**E. Canal do YouTube técnico** (`youtube-channel`, `audience`, `video_demo`; programação, projeto open-source ou empresa tech): o próprio YouTube primeiro (`--platform youtube`: título até 100, descrição até 5.000 com capítulos válidos, miniatura 3840×2160), Shorts cortados do vídeo longo no Studio (o vídeo de origem vira o relacionado, o único link clicável do Short) e, quando houver parceiro, colaborações (`--answer collab_partner=sim`). Fora do YouTube, divulgue onde o vídeo responde a uma dúvida real (LinkedIn, X, Bluesky, newsletters, comunidades que aceitam autopromoção) e meça na origem **Externo** do YouTube Analytics. Detalhes, mitos e lacunas em `references/youtube.md`.

**F. Marca de empresa tech ou de serviços** (`b2b-saas`, `devtool-saas` ou `agency-consultancy`, `awareness`): Página do LinkedIn com conteúdo original (newsletter da Página com mais de 150 seguidores; Live com mais de 150 seguidores, 30 dias e bom histórico), posts das pessoas do time (a aba Employee Advocacy foi descontinuada; use "notificar funcionários"), casos de cliente autorizados, palestras e meetups, e YouTube com demos. Thought Leader Ads e anúncios só depois de medir o orgânico (seção 7).

## 6. Captar clientes (agência, consultoria, freelancer, SaaS B2B)

Rode o `where` com o objetivo certo (`--goal leads` ou `sales`) e os ativos de prova (`portfolio`, `client_reviews`, `case_studies`). Com `agency-consultancy`, `leads`, Brasil, 4 h/semana e orçamento zero, o ranking põe LinkedIn (perfil pessoal) e WhatsApp Business no topo e, em seguida, Clutch, LinkedIn Services Page, Página da empresa, meetups, TDC, o tópico de freelancer do HN, TabNews, 99Freelas e Google Perfil da Empresa. O que cada canal exige, segundo a regra oficial lida em 05/12/2026:

| Canal | Regra que muda a recomendação | Base |
|---|---|---|
| LinkedIn (perfil e Página) | Mensagem promocional a desconhecidos pelo convite viola as políticas; newsletter da Página só com mais de 150 seguidores e conteúdo original recente | `ch.linkedin-pagina.mensagem-nao-solicitada`, `ch.linkedin-pagina.newsletter-criterios` |
| LinkedIn Services Page | O cliente pede proposta sem custo; termos e pagamento ficam fora do LinkedIn; custo de criar a página não verificado | `ch.linkedin-servicos.fluxo-proposta` |
| WhatsApp Business | Só contate quem deu o número e o opt-in; fora da janela de 24 h, só modelo aprovado; lista comprada viola o opt-in (inferência) | `ch.whatsapp-b2b.optin`, `ch.whatsapp-b2b.spam-limits` |
| Clutch | Perfil grátis; avaliação passa por checagem de identidade; destaque pago exige contrato de 12 meses, sem preço publicado | `ch.clutch.perfil-gratis`, `ch.clutch.verificacao-avaliacoes`, `ch.clutch.anuncio-12-meses` |
| G2 (SaaS B2B) | Incentivo por avaliação precisa de rótulo e teto de US$ 100; pedir só avaliações positivas leva a remoção e até banimento | `ch.g2.incentivo-rotulo-teto`, `ch.g2.proibicoes-fornecedor` |
| Google Perfil da Empresa | Nome real, sem slogan nem palavra-chave; vetado pedir avaliação só a clientes satisfeitos ou dar brinde por avaliação | `ch.google-perfil.nome-sem-palavras-chave`, `ch.google-perfil.avaliacoes-falsas` |
| 99Freelas | Taxa de 10% a 20% (mín. R$ 5,00) embutida na proposta; pedir contato ou pagamento por fora gera aviso e banimento | `ch.99freelas.taxa-comissao`, `ch.99freelas.fora-da-plataforma` |
| HN: "Freelancer? Seeking freelancer?" | Post abre com SEEKING WORK, local e remoto; agência de 2 a 5 pessoas pode postar; tração baixa observada | `ch.hn-contratacao.formato-freelancer` |
| Toptal | Triagem com sessão ao vivo e projeto, que leva semanas; "top 3%" é autodeclarado; taxas não verificadas | `ch.toptal.triagem` |

Como conduzir:

- **Prova antes de vitrine.** Os diretórios de avaliação só funcionam com clientes reais dispostos a avaliar. Use o molde `case-cliente` (`ad.py blueprint case-cliente`) com autorização por escrito do cliente para citar nome, números e logotipo.
- **Nunca invente nem compre prova social**: depoimento, avaliação, logotipo de cliente ou número de projeto. Clutch, G2, Google e Chrome Web Store removem avaliação falsa ou condicionada e punem a empresa.
- **Prospecção fria em massa não entra no plano**: convite com pitch, InMail em escala e lista comprada de WhatsApp batem nas regras acima. Conteúdo técnico no perfil de quem entrega (post-mortem, benchmark, "como resolvemos") e palestras em meetups e CFPs (`cfp-conferences`, `tdc-call4papers`, `meetups-user-groups`) são o caminho orgânico.
- **Anúncio só depois de medir o orgânico**: para `b2b-saas` e `agency-consultancy` o `where` deixa anúncio em "ainda não" até o perfil informar `organic_baseline=true`.

## 7. Marca da empresa (além de captar leads)

Marca é o que faz o cliente lembrar da empresa quando a necessidade aparece; captação (seção 6) é atender quem já precisa. Rode o `where` com `--goal awareness` (e `leads`, se houver as duas metas). O que está verificado:

| Ponto | O que vale | Base (tipo, confiança) |
|---|---|---|
| Advocacy no LinkedIn | As abas Meu Negócio e Employee Advocacy e o papel de curador foram descontinuados a partir de nov/2024; o admin notifica funcionários dos posts importantes e recompartilha posts e menções do time | `brand.linkedin.advocacy-discontinued` (oficial, alta) |
| LinkedIn Live | Membros e Páginas com mais de 150 seguidores, 30 dias de existência e bom histórico podem ser avaliados; exige ferramenta de transmissão | `brand.linkedin.live-criteria` (oficial, alta) |
| Thought Leader Ads | Patrocina o post orgânico de uma pessoa (funcionário, cliente, parceiro), com aprovação dela; sem editar o post; objetivos de reconhecimento, engajamento ou vídeo | `brand.linkedin.thought-leader-ads` (oficial, alta) |
| "+252% de CTR" dos Thought Leader Ads | Número do próprio LinkedIn, sem método: não use como expectativa | `brand.linkedin.tla-vendor-ctr` (fornecedor, baixa) |
| Marca × ativação | O B2B Institute (financiado pelo LinkedIn) diz que só ~5% dos compradores estão comprando agora e recomenda investir em marca para a categoria inteira; Binet e Field resumem 5 princípios (share of voice, equilíbrio marca/ativação, base ampla, disponibilidade mental, emoção) | `brand.b2b.95-5-rule` (fornecedor, baixa), `brand.b2b.binet-field-principles` (opinião, baixa) |
| TikTok, Reels B2B, imprensa tech, patrocínio de eventos | Sem fonte primária verificável na pesquisa de 05/12/2026: sem regra nem número; meça no próprio funil | `brand.unverified.gaps` (não verificado) |

Como conduzir:

- **A voz é de pessoas, a vitrine é da empresa.** Post do fundador ou de quem entregou (post-mortem, benchmark, caso) costuma ser o conteúdo que a Página recompartilha; a ordem e o peso são inferência da skill (`ch.matrix.tech-company-brand`, confiança baixa).
- **Caso de cliente só com autorização por escrito** (molde `case-cliente`).
- **Não prometa efeito de marca**: os números de marca B2B lidos são de quem vende mídia, sem método publicado.

## 8. Quando recusar ou avisar

- **Combinar upvotes, comprar votos, contas falsas, bots:** recuse (diretrizes do HN, Product Hunt, TabNews).
- **Comprar visualizações ou inscritos, sub4sub, serviço que "garante" views no YouTube:** recuse; a política de engajamento falso proíbe e quem contrata um promotor responde pelo que ele faz (`yt.policy.fake-engagement`).
- **Vídeo patrocinado sem marcar "promoção paga" no YouTube:** avise que a marcação é obrigatória (`yt.policy.branded-content`).
- **Avaliação falsa, paga ou condicionada; pedir avaliação só a quem gostou:** recuse (Clutch, G2, Google Perfil da Empresa, Chrome Web Store).
- **Mensagem promocional em massa a desconhecidos (LinkedIn, WhatsApp sem opt-in, lista comprada):** recuse e proponha conteúdo e palestra.
- **Texto gerado por IA no Hacker News** (post ou comentário): avise que é proibido; ofereça roteiro e revisão.
- **Pedir resultado garantido** ("quantas estrelas vou ter?"): dê faixas com base e confiança; recuse promessa.
- **Imagens fotorrealistas de pessoas/produtos por IA:** avise do risco reputacional; proponha captura real, diagrama ou card; só gere com justificativa (`--allow-photoreal`).
- **Dados de clientes, segredos, e-mails em texto ou imagem:** pare e peça remoção; revogue credenciais expostas.
- **Foto de terceiros sem consentimento:** exija consentimento por escrito para a finalidade (LGPD); não é aconselhamento jurídico.
- **Anúncio disfarçado de post:** identifique publicidade/parceria paga (CONAR/CDC) e rotule uso de IA quando a plataforma ou a lei exigir.
