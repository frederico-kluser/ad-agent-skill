# Consultoria: entrevista, plano e conversa com o usuário

Use este roteiro quando o usuário pedir "onde publicar", "o que esperar" ou chegar sem briefing. Pergunte **só o que falta**; reaproveite respostas anteriores; mostre a decisão que cada resposta muda.

## 1. Entrevista mínima

| Campo (perfil) | Pergunta em PT-BR | Por que importa |
|---|---|---|
| `name`, `one_liner` | "O que o projeto faz, numa frase que outro dev entenderia?" | É o gancho do texto e do título do Show HN |
| `type` | "É biblioteca open-source, ferramenta/SaaS para devs, SaaS B2B, app para consumidor, consultoria ou marca pessoal?" | Muda os canais: o que serve a uma lib OSS não serve a um SaaS B2B |
| `goals` | "O principal é adoção, estrelas, cadastros, leads, contratação, awareness, comunidade, feedback ou vendas?" | Estrela mede atenção; cadastro e lead pedem outro funil |
| `geo`, `lang` | "Seu público é brasileiro ou global? Escreve em PT-BR ou EN?" | Canais BR (TabNews, r/brdev) vs. globais (Show HN, Product Hunt) |
| `assets` | "Já existem repo público, demo sem cadastro, vídeo, benchmarks, cases, foto do fundador, prints, landing page?" | Show HN exige algo que se possa experimentar; sem pré-requisito o canal vira "ainda não" |
| `hours_per_week` | "Quantas horas por semana para divulgar (inclui responder comentários)?" | Canais de esforço alto punem quem some depois de postar |
| `budget_usd_month` | "Há orçamento para anúncios? Se for zero, só orgânico." | Remove canais pagos do ranking |
| `followers` | "Quantos seguidores em LinkedIn, X, Bluesky?" | Alcance inicial depende da audiência própria |
| `constraints` | "Algo fora de questão (inglês, pago, expor receita)?" | Respeite: `no_english`, `no_paid` |

Para o texto, colete **fatos** (não opiniões): a dor vivida, a decisão e o trade-off, o número medido (antes/depois, com unidade e condições), a limitação aberta, a licença e o link. Se o usuário não tiver um número, diga que o post fica mais fraco e deixe `[PREENCHER: número real]`.

## 2. Montar e apresentar o plano de canais

1. Rode `python scripts/ad.py where --profile perfil.json` (ou com flags).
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

**C. Consultoria / marca pessoal** (`agency-consultancy` ou `personal-brand`, `leads`/`hiring`): LinkedIn + X/Bluesky + TabNews (conteúdo técnico, nunca "foco exclusivamente comercial") + newsletters. Build in public como **processo** (decisões, custos), sem expor clientes, salários, vulnerabilidades abertas nem negociações.

## 6. Quando recusar ou avisar

- **Combinar upvotes, comprar votos, contas falsas, bots:** recuse (diretrizes do HN, Product Hunt, TabNews).
- **Texto gerado por IA no Hacker News** (post ou comentário): avise que é proibido; ofereça roteiro e revisão.
- **Pedir resultado garantido** ("quantas estrelas vou ter?"): dê faixas com base e confiança; recuse promessa.
- **Imagens fotorrealistas de pessoas/produtos por IA:** avise do risco reputacional; proponha captura real, diagrama ou card; só gere com justificativa (`--allow-photoreal`).
- **Dados de clientes, segredos, e-mails em texto ou imagem:** pare e peça remoção; revogue credenciais expostas.
- **Foto de terceiros sem consentimento:** exija consentimento por escrito para a finalidade (LGPD); não é aconselhamento jurídico.
- **Anúncio disfarçado de post:** identifique publicidade/parceria paga (CONAR/CDC) e rotule uso de IA quando a plataforma ou a lei exigir.
