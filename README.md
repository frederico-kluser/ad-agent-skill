# ad-agent-skill

[![CI](https://github.com/frederico-kluser/ad-agent-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/frederico-kluser/ad-agent-skill/actions/workflows/ci.yml)
[![CodeQL](https://github.com/frederico-kluser/ad-agent-skill/actions/workflows/codeql.yml/badge.svg)](https://github.com/frederico-kluser/ad-agent-skill/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)

**Consultor de divulgação e captação de clientes para programadores, projetos open-source, empresas tech e canais do YouTube técnicos — com números verificados, não folclore.**

> **TL;DR (English):** an agent skill that helps developers promote their own projects, helps tech and services
> companies build their brand and win clients, and helps technical YouTube channels grow. Every request runs as a
> **team of independent subagents plus separate validators** (`ad.py agents`). It recommends **where to publish**
> among 74 channels (social networks, YouTube and Shorts, communities, extension and package marketplaces, launch
> directories, events, B2B directories, ads; Brazilian channels included), proposes **titles and hooks** scored
> against graded evidence (`ad.py titles`), drafts and **lints** posts and video descriptions (LinkedIn, X, Hacker
> News/Show HN, Reddit, Threads, Bluesky, YouTube chapters and hashtags), explains **what to expect** without
> promising results, and coordinates the **image** (non-photorealistic prompt, real capture, thumbnail, alt text, GPS). Pure Python stdlib. Every fact in
> `data/` carries a source, a type (official / open-source / study / vendor estimate / heuristic), a confidence grade
> and a verification date.

## O que a skill faz

| Você pede | A skill entrega |
|---|---|
| "Escreve o post de lançamento do meu projeto" | rascunhos a partir de **fatos seus** (nunca inventa número), moldes verificados (Show HN, post-mortem, benchmark…) e validação por `lint` |
| "Esse texto parece escrito por IA?" | achados com **evidência, grau de evidência e como corrigir**; sinais fracos só reprovam em **acúmulo**; resíduos objetivos (`Claro! Aqui está…`, `utm_source=chatgpt.com`, segredos) reprovam sempre |
| "Onde publico minha empresa?" | ranking explicável entre 74 canais (GitHub, Show HN, LinkedIn, X, YouTube e Shorts, TabNews, marketplaces de extensões e pacotes, diretórios de lançamento, CFPs e meetups, newsletters, anúncios…) a partir do **seu perfil**, com pré-requisitos, perguntas-portão para canais de nicho, riscos e ordem de lançamento |
| "Como consigo clientes para minha consultoria/SaaS?" | canais de captação com regra oficial citada: página da empresa e de serviços no LinkedIn, Clutch, G2, Perfil da Empresa no Google, 99Freelas, Toptal, WhatsApp Business, palestras e meetups, anúncios só depois de medir o orgânico |
| "Como faço meu canal do YouTube técnico crescer?" | plano dentro e fora do YouTube com a regra oficial citada: título (até 100), descrição e capítulos validados pelo `lint`, miniatura pelo `image-check`, Teste A/B decidido por tempo de exibição, Shorts com vídeo relacionado, colaborações, políticas (spam, engajamento falso, promoção paga), mitos desmontados e o que **não** foi verificado |
| "Como divulgo a marca da minha empresa?" | Página do LinkedIn (newsletter, Live, sem a antiga aba de advocacy), posts das pessoas do time, casos autorizados e Thought Leader Ads só depois de medir o orgânico; números de marca B2B marcados como estimativa de quem vende mídia |
| "Qual título eu uso? Isso é clickbait?" | `ad.py titles`: fórmulas por rede com a evidência de cada uma, pontuação com peso derivado do efeito medido × confiança, e reprovação de isca de clique, promessa ao leitor e número que não está na ficha de fatos |
| qualquer pedido | um **time de subagentes** (`ad.py agents`): fatos → produção em paralelo → validadores independentes que não viram o raciocínio de quem escreveu, em até 3 rodadas |
| "O que posso esperar dessa campanha?" | faixas pessimista/base/otimista **com a base de cada número**, funil, como medir (UTM, referrers do GitHub) e o que **não prometer** |
| "Que imagem uso? Como pego o print/foto?" | árvore de decisão, **prompt não fotorrealista** por família de modelo, `.tape` do VHS, guia de captura, remoção de GPS, checagem de peso/proporção/alt |
| "Qual é o limite de X no LinkedIn/Bluesky…?" | o valor, o **tipo** (oficial ou estimativa), a **confiança** e a **data** |
| "Preciso identificar como publicidade? E a LGPD?" | `ad.py compliance`: CONAR/CDC, LGPD, direito de imagem, rótulo de IA (AI Act art. 50), políticas das plataformas — **não é aconselhamento jurídico** |

## Início rápido

```bash
git clone https://github.com/frederico-kluser/ad-agent-skill.git
cd ad-agent-skill
python scripts/ad.py doctor                                    # diagnóstico (Python, dados, fontes, prazo de verificação)

# 0) o time de subagentes do pedido (briefs, validadores, laço)
python scripts/ad.py agents --task post --platform linkedin

# 1) validar um texto
python scripts/ad.py lint rascunho.txt --platform linkedin
python scripts/ad.py fold rascunho.txt                         # o que aparece antes do "ver mais"
python scripts/ad.py lint rascunho.txt --platform youtube      # descrição de vídeo: limite, hashtags e capítulos

# 2) onde publicar (perfil em JSON; modelo em assets/profile.example.json)
python scripts/ad.py where --profile perfil.json
python scripts/ad.py where --type oss-library --goal adoption --geo BR --has public_repo,demo_no_signup --hours 4 --budget 0
python scripts/ad.py where --type youtube-channel --goal audience --geo BR --has video_demo --hours 6 --budget 0

# 3) títulos e ganchos com evidência
python scripts/ad.py titles formulas --platform hn
python scripts/ad.py titles score --text "Cortei o p99 da nossa API de 200 ms para 84 ms sem cache" --platform linkedin

# 4) o que esperar
python scripts/ad.py expect --channel show-hn
python scripts/ad.py expect --impressions 20000 --ctr 0.01 --signup-rate 0.05 --paid-rate 0.02

# 5) imagem
python scripts/ad.py capture terminal-demo --commands 'git clone https://github.com/a/b; ./run --bench' --out demo.tape
python scripts/ad.py image-prompt --type diagram --platform linkedin --title "Pool de conexões" --text "API" --text "PgBouncer" --text "Postgres"
python scripts/ad.py image-check capa.png --platform linkedin --alt "Gráfico: p99 caiu de 200 ms para 84 ms"
python scripts/ad.py strip-gps foto.jpg foto-limpa.jpg

# 6) dúvidas e correções ao manual de origem
python scripts/ad.py limits bluesky
python scripts/ad.py kb search "hashtags linkedin"
python scripts/ad.py kb corrections
```

Exemplo de saída do `lint` (post com sinais de IA, em português):

```text
LINT · linkedin · post · idioma pt  →  VEREDITO: REPROVADO  (2 erros · 13 avisos · 3 infos)
[ERRO ] ai.accumulation ×6 — Acúmulo de sinais de texto de IA: 6 famílias independentes (paralelismo negativo, fecho dramático, arranque encenado, espantalho, léxico de IA, emojis como marcadores). Cada sinal é fraco sozinho; juntos pesam: leitores frequentes de LLM detectaram texto de IA com 92,7% de verdadeiros positivos e 3,3% de falsos positivos em artigos longos (ACL 2025)…
[ERRO ] format.chatbot_residue — Markdown residual de chatbot ('**negrito**') em LinkedIn: aparece como asteriscos literais.  (evidência: resíduo objetivo)
[AVISO] cta.engagement_bait — 'Comente PALAVRA para receber…': a fórmula rendia ≈+13% de reações e passou a ≈−24% desde jul/2026 (Flypost, n=120, observacional); a reversão é medida, o motivo não está comprovado.
[AVISO] hashtags.count ×5 — 5 hashtag(s) em LinkedIn. No LinkedIn, 1–2 hashtags não mudaram as reações; 3–5 custaram ~8% e 6+ ~6% (Flypost, intra-criador, observacional)…
```

## Instalação como skill de agente

Funciona com qualquer cliente que leia `SKILL.md` (Claude Code, Codex, DSH, OpenCode…). Escolha **explicitamente** a raiz de
skills do seu cliente:

| Cliente | Raiz típica |
|---|---|
| Claude Code | `~/.claude/skills` |
| Codex | `~/.codex/skills` |
| DSH | `~/.dsh/skills` |
| OpenCode | `~/.config/opencode/skill` |
| agentes em geral | `~/.agents/skills` |
| agentes em geral (config) | `~/.config/agents/skills` |

> O `SKILL.md` precisa de **frontmatter YAML válido**: um valor plano com `: ` (dois-pontos + espaço) faz o cliente
> ignorar a skill **sem erro visível**. `python scripts/check_skill.py` recusa esse caso — mantenha-o verde.

### Por cópia (recomendado para usar)

```bash
python scripts/install.py --root ~/.claude/skills --dry-run     # mostra o que será copiado
python scripts/install.py --root ~/.claude/skills               # exemplos de raiz: ~/.agents/skills, ~/.codex/skills, ~/.dsh/skills
```

O instalador grava em `<raiz>/ad-agent-skill` os arquivos do pacote (só texto: `.md`, `.py`, `.json`, `.yml`, `.yaml`,
`.txt`, `.tape`) e imprime um JSON com `state`, `destination`, `file_count` e a lista `files`. Ele **não** copia `docs/`
nem `tests/` (documentação de desenvolvimento fica no repositório), **não** altera a configuração de nenhum agente
(`"configuration_changed": false`) e **não sobrescreve** nada: rodar de novo sobre a mesma versão devolve
`"state": "unchanged"`; se um arquivo instalado foi editado, ele recusa com
`instalação existente foi alterada; nada foi sobrescrito` (não existe `--force`). O destino precisa ficar **fora** da
árvore do repositório e não pode ser um link: se `<raiz>/ad-agent-skill` já existir (link da seção seguinte ou uma
instalação de outra versão), o instalador responde `destino é link/junction` ou `destino contém uma instalação
diferente` — apague o destino antes de trocar de forma. **Cópia e link não convivem no mesmo caminho.**

Confira a instalação rodando o diagnóstico **de dentro da raiz**:

```bash
python ~/.claude/skills/ad-agent-skill/scripts/ad.py doctor
```

### Por link simbólico (recomendado para desenvolver)

O link mantém a raiz apontando para o seu clone: editar o repositório altera a skill na hora, sem reinstalar.
A pasta da raiz precisa existir antes (o link só cria o último nome).

**Windows** (PowerShell; execute uma vez, com o PowerShell aberto normalmente ou como administrador):

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills"
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\skills\ad-agent-skill" -Target "C:\caminho\para\ad-agent-skill"
```

**Linux e macOS**:

```bash
mkdir -p ~/.claude/skills
ln -s /caminho/para/ad-agent-skill ~/.claude/skills/ad-agent-skill
```

> **Aviso (Windows):** o `ln -s` do **Git Bash** cria uma **cópia** da pasta (um diretório real, não um link) — na v0.1
> isso já causou confusão: editar o repositório não refletia na skill. No Windows use
> `New-Item -ItemType SymbolicLink` (o modo de desenvolvedor ou uma sessão elevada é necessário para criar links).
> Confira com `Get-Item <raiz>\ad-agent-skill | Select-Object LinkType`: deve mostrar `SymbolicLink` (numa pasta comum,
> a mesma consulta mostra `Directory`).

### Como atualizar

| Instalação | Atualizar |
|---|---|
| link simbólico | `git pull` no repositório — o link já aponta para o código novo; nada a reinstalar |
| cópia (`install.py`) | `git pull` no repositório, **apague** `<raiz>/ad-agent-skill` e rode `python scripts/install.py --root <raiz>` de novo (o instalador não sobrescreve) |

Depois de qualquer atualização, rode `python <raiz>/ad-agent-skill/scripts/ad.py doctor` para conferir dados e fontes.

## Como o agente usa a skill

Todo pedido vira um **time de subagentes** montado por `ad.py agents`: um coletor de fatos, trabalhadores em paralelo
(títulos, redação, visual, expectativa, compliance) e **validadores independentes** (`v-lint` roda as ferramentas,
`v-fatos` confere cada afirmação na ficha, `v-cetico` lê como o público do canal, `v-regras` confere as regras oficiais).
Quem escreve nunca valida o próprio texto, porque autocorreção sem retorno externo não melhora o resultado e juízes de
LLM favorecem o próprio texto (evidência em `ad.py kb list --topic orquestracao`). O agente entende a empresa (tipo,
objetivo, público, ativos, horas, orçamento, seguidores), recomenda canais, propõe títulos, escreve a partir dos fatos
do usuário, valida até aprovar e fecha com um pacote: plano de canais, títulos com pontuação, texto por rede com
contagem, 1º comentário, ativo visual validado, checklist de 10 pontos, expectativa com base, avisos de compliance,
relatório de validação e a lista do que **ficou não verificado**. O roteiro completo está em [SKILL.md](SKILL.md) e em
`references/`.

## Comandos

| Comando | Faz |
|---|---|
| `agents` | monta o time de subagentes do pedido: briefs por estágio, validadores independentes, laço e entrega |
| `titles formulas` / `titles score` | fórmulas de título por rede com evidência / pontua candidatos e reprova isca de clique |
| `lint` | valida texto (post, título, comentário, thread, alt) por plataforma e molde (`--blueprint`) |
| `fold` / `checklist` | dobra do "ver mais" / os 10 pontos pré-publicação com evidência |
| `limits` | limites e políticas verificados por rede, com confiança por valor |
| `kb search/show/list/topics/stale/corrections` | base de conhecimento verificada |
| `kb stats` | contagens da base (itens, fontes por nível e leitura, vereditos, cobertura) — a fonte dos números deste README |
| `where` / `expect` / `blueprint` | canais, expectativas honestas e moldes de post |
| `image-prompt` / `capture` / `generate` | prompt de imagem, guias de captura real, geração opcional (OpenRouter) |
| `image-check` / `strip-gps` | valida arquivo (formato, bytes, proporção, GPS, C2PA, alt) / remove GPS de JPEG |
| `compliance` | obrigações ao divulgar (Brasil e global) |
| `rules` / `doctor` | regras do linter / diagnóstico |

Erros seguem `Erro: <o quê> — Solução: <o que fazer>`; códigos de saída: 0 ok, 1 reprovado, 2 uso inválido, 3 rede, 4 chave.

## De onde vêm os números

A skill nasceu de um manual técnico de construção de posts para devs (2026). Em vez de copiá-lo, o projeto
**pesquisou cada afirmação nas fontes originais** (modo de pesquisa profunda com subagentes em paralelo, escudo contra
injeção de prompts, auditoria de lacunas e revisão adversarial) e guardou só o que se sustenta.

- Os números abaixo saem de `python scripts/ad.py kb stats` (e `tests/test_readme_counts.py` falha se este texto divergir dos dados).
- **1.555 itens** verificados em `data/kb.json`, ligados a **911 fontes** (449 de nível A: documentação oficial,
  código aberto e artigos revistos; 805 foram lidas por trechos e 106 na íntegra).
- **Cobertura total do manual de origem:** cada uma das 106 unidades substantivas e os 5 gráficos têm item na base
  (`data/coverage.json`; o `check_skill.py` falha se alguma ficar sem cobertura).
- **Verificação adversarial independente:** 184 afirmações centrais (limites, políticas, correções, canais, expectativas,
  conformidade) foram relidas na fonte primária por 3 ou mais verificadores cada: 495 confirmações, 77 parciais e 3 refutações,
  todas corrigidas na base (ex.: existe um Show HN do Excalidraw; o Bluesky aceita até 10 imagens por post desde jun/2026).
  Na revisão de canais de 05/12/2026, 25 afirmações sobre 10 canais passaram por 3 votos: 22 confirmações e 3 refutações
  (preços pagos do Uneed, blog como fonte no daily.dev e uma suposta aposentadoria de tokens no VS Code Marketplace).
- **Catálogo de canais revisto:** os 33 canais originais foram auditados contra as fontes (ex.: o fórum do Cursor virou
  Grok Build em 30/11/2026; Lobsters e a lista awesome principal recusam texto feito por IA) e 37 canais entraram com
  regras lidas na fonte primária e trechos conferidos automaticamente na página.
- **YouTube e marca de empresa (05/12/2026):** pesquisa profunda com 5 ângulos e 26 fontes buscadas; 25 afirmações
  centrais passaram por 3 verificadores independentes (21 confirmações e 4 refutações, deixadas fora da base, como o
  antigo limite de 5 colaboradores por vídeo) e os demais itens citam trechos conferidos na página. Entraram 45 itens e
  43 fontes, 39 delas oficiais ou revistas (Ajuda e blog do YouTube, Ajuda do LinkedIn, artigo da RecSys 2019);
  "os limiares do YPP dobraram" e "Shorts com mais de 30 dias perdem alcance" ficaram como não verificados.
- **A pesquisa corrigiu o manual:** 46 afirmações corrigidas, 9 refutadas, 337 parcialmente confirmadas e 190 que **não
  foi possível verificar** (marcadas como tal). Veja `python scripts/ad.py kb corrections`. Exemplos:
  - o **360Brew** é um modelo de pesquisa de jan/2025 (base Mixtral 8x22), não o feed de 2026, e o VP de Engenharia do
    LinkedIn respondeu em 14/04/2026 que ele não é usado no ranking (foi um teste encerrado);
  - os pesos "+75/+13,5/−74/−369" do X são de **2023**; o `param.rs` de 2026 usa Favorite 0,708, Reply 5,0, Report −234,0;
  - o carrossel do Threads vai até **20** itens (não 10), o vídeo do X sem assinatura tem **140 s e 512 MB** (não 1 GB);
  - o checklist de benchmarks de Gregg tem **sete** perguntas (não seis);
  - os títulos de Show HN do manual **não conferem** com o Hacker News real;
  - o estudo da Flypost é **observacional, intra-criador** (não "controlado").
- **Cada fato diz o que é:** `oficial`, `codigo-aberto`, `estudo-controlado`, `estudo-observacional`,
  `estimativa-de-fornecedor`, `opiniao`, `pratica` ou `inferencia`, com confiança (`alta` a `muito-baixa`),
  `verified_on` (03 a 05/12/2026) e `volatility`. `python scripts/ad.py kb stale` lista o que venceu.

> **Limites honestos.** Esta é a v0.1 (SemVer pré-1.0): o que ainda falta (linter, imagens, planejador, pesquisa) está em [docs/DEBITO_TECNICO.md](docs/DEBITO_TECNICO.md). Regras de rede mudam (só em 2026 o Bluesky mudou limites de mídia ao menos 3 vezes e o Cursor virou Grok Build): reconfirme antes de publicar.
> Faixas de resultado de fornecedores e agências são estimativas, não benchmarks oficiais. O linter mede **forma**, não
> verdade nem autoria. A conformidade legal é orientação, **não aconselhamento jurídico**.

## Privacidade e segurança

- **Sem dependências e sem rede**, exceto `generate` (opcional), que fala só com `openrouter.ai`.
- A chave `OPENROUTER_API_KEY` vem do ambiente, de `./.env` ou de `~/.secrets`, e **nunca é impressa** (só máscara). A Image API exige saldo acima de US$ 1.
- O linter procura **segredos e dados pessoais** no texto e os mascara na saída; `image-check` sinaliza GPS, C2PA e prompt embutido.
- `strip-gps` reescreve JPEG sem EXIF/GPS/XMP/IPTC, preservando a orientação.
- Imagens fotorrealistas de pessoas/produto por IA são **bloqueadas por padrão** (risco reputacional documentado; efeito algorítmico não comprovado).

## Estrutura

```text
SKILL.md              instruções para o agente (fluxo, princípios, afirmações a evitar)
references/           consultoria, escrita e imagens (leia sob demanda)
scripts/ad.py         CLI;  scripts/adlib/  motor (agents, titles, lint, planner, expect, imagens, OpenRouter, parsers)
data/                 conhecimento verificado (kb, sources, platforms, lexicon, blueprints, channels, agents, titles, benchmarks…)
assets/               perfil de exemplo
tests/                testes offline;  scripts/check_skill.py  integridade do pacote e dos dados
examples/             posts e perfis de exemplo
docs/                 arquitetura, protocolo de verificação, dossiê da pesquisa e débito técnico (tarefas em DAG)
```

## Desenvolvimento

```bash
python scripts/check_skill.py                 # pacote, frontmatter, links, JSON, segredos, fontes e cobertura
python -m unittest discover -s tests          # testes offline (sem rede, sem chaves)
```

Para entender o código e acrescentar uma regra de lint, uma plataforma, um canal ou um item da base, leia
[docs/ARQUITETURA.md](docs/ARQUITETURA.md); para o protocolo de verificação das afirmações (incluindo o prompt do
verificador adversarial), [docs/COMO-VERIFICAR.md](docs/COMO-VERIFICAR.md).

Contribuições são bem-vindas, principalmente **correções de números com a fonte primária**: veja [CONTRIBUTING.md](CONTRIBUTING.md).
Vulnerabilidades: [SECURITY.md](SECURITY.md).

## Licença

[MIT](LICENSE) © frederico-kluser
