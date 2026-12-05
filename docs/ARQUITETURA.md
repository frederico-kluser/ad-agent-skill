# Arquitetura e mapa do código

Este documento explica **como o ad-agent-skill funciona por dentro** para quem vai alterá-lo: as camadas, o caminho de
uma chamada da CLI até `data/*.json`, o papel de cada módulo e as receitas para acrescentar uma regra de lint, uma
plataforma, um canal ou um item da base. Para **usar** a skill, leia [`../SKILL.md`](../SKILL.md); para o protocolo de
verificação das afirmações, [`COMO-VERIFICAR.md`](COMO-VERIFICAR.md); para o que falta, [`DEBITO_TECNICO.md`](DEBITO_TECNICO.md).

Regra que vale para todo o código: **Python 3.10+, somente biblioteca padrão** e nenhuma dependência. A única rede
permitida é o gerador de imagens opcional (`scripts/adlib/openrouter.py`); `scripts/check_skill.py` recusa imports de
rede e de execução (`subprocess`, `ctypes`, `pty`) nos outros módulos.

## 1. Em uma tela

| Camada | Onde | Papel |
|---|---|---|
| Instruções | `SKILL.md`, `references/*.md` | o que o agente que USA a skill deve fazer (fluxo, princípios, afirmações proibidas) |
| Entrada | `scripts/ad.py` | ponto de entrada mínimo: põe `scripts/` no `sys.path` e chama `adlib.cli.main` |
| Motor | `scripts/adlib/*.py` | funções determinísticas: orquestração de subagentes, títulos, lint, planejamento, expectativa, imagens, parsers |
| Conhecimento | `data/*.json` | a fonte de verdade: afirmações, fontes, limites, léxicos e moldes |

O princípio central é a separação entre **código e números**: o motor não guarda limiares de plataforma nem textos de
evidência; ele lê `data/*.json` a cada execução (com cache por processo). Corrigir um número é editar o JSON e provar a
integridade com `scripts/check_skill.py` e `tests/test_data_integrity.py` — não é mexer no código (veja
[`../CONTRIBUTING.md`](../CONTRIBUTING.md)). `data/*.json` **é** a fonte de verdade; os geradores da v0.1 ficaram
arquivados fora do repositório e não devem ser rodados de novo.

## 2. O caminho de uma chamada

```
python scripts/ad.py limits bluesky
  scripts/ad.py            → sys.path + adlib.cli.main(argv)
  cli.main                 → _utf8, _RedactingStream, build_parser, dispatch
  cli.cmd_limits            → kb.platform("bluesky")
  adlib.kb                 → data/platforms.json (+ data/sources.json nos títulos)
  cli.render_platform       → texto no stdout (ou JSON com --json)
```

1. **`scripts/ad.py`** — insere o diretório `scripts/` no `sys.path`, importa `adlib.cli.main` e devolve o código de
   saída com `sys.exit(main(sys.argv[1:]))`. Não há lógica aqui.
2. **`cli.main`** — força UTF-8 (`_utf8`), troca `stdout`/`stderr` por `_RedactingStream` (toda saída passa pela máscara
   de segredos de `lint.redact_text`), monta o parser (`build_parser`), converte valores de texto que começam com `-`
   (`--text "-58%"` vira `--text=-58%`, em `_merge_dash_values`) e chama `args.fn(args)`.
3. **`cmd_*`** — cada comando lê a entrada (`read_input`: arquivo, `-` para stdin, ou `--text`), valida os argumentos,
   carrega a configuração com `kb.load("<arquivo>")` e delega ao módulo especializado. `where`, `expect`, `blueprint`,
   `image-prompt`, `capture`, `generate`, `image-check` e `strip-gps` importam o módulo **sob demanda** (import tardio).
4. **Módulo** (`agents`, `titles`, `lint`, `planner`, `expect`, `imageprompt`, `imagecheck`, `imagestrip`) — as funções de cálculo recebem os
   dados já carregados e devolvem `dict`/lista de achados; as entradas `run_cli`, `run_blueprint_cli`,
   `run_capture_cli` e `run_generate_cli` imprimem com `emit`.
5. **`cli.emit(objeto, as_json, render)`** — imprime o JSON pedido com `--json` ou o texto montado por uma função
   `render_*`. A saída de erro segue `Erro: <o quê> — Solução: <o que fazer>` (classe `adlib.errors.AdError`), **nunca
   traceback**.

Códigos de saída:

| Código | Significado | Quem produz |
|---|---|---|
| 0 | sucesso (inclusive `aprovado` no lint) | qualquer comando |
| 1 | veredito negativo: `reprovado` no lint (algum **erro**; com `--strict`, aviso também), erro em `image-check` ou instalação recusada | `lint`, `image-check`, `install.py` |
| 2 | uso inválido, entrada ilegível, dado ausente | `AdError` padrão e erros de `argparse` |
| 3 | falha de rede (só `generate`) | `openrouter` |
| 4 | chave ausente/inválida ou saldo insuficiente (só `generate`) | `openrouter`/`imageprompt` |

Exemplo real de traço completo, com a saída de `limits` encurtada:

```
$ python scripts/ad.py limits bluesky
Bluesky — limites e políticas (verificado em 2026-12-03; confiança: alta)
  Texto: até 300 (graphemes); 3000 bytes
  ...
  Evidência (valor · confiança · tipo · item da base):
    - text.max_chars: 300 graphemes (≤3.000 bytes) · alta · oficial · bsky.limit.text-300
```

O bloco `Evidência` vem direto de `platforms.evidence`: cada linha é `field` · `value` · `confidence` · `type` ·
`kb` (o id do item da base que sustenta o número).

## 3. Mapa dos módulos

### 3.1 `scripts/`

| Arquivo | Papel |
|---|---|
| `ad.py` | ponto de entrada da CLI: só prepara o `sys.path` e chama `adlib.cli.main` |
| `install.py` | copia o pacote para uma raiz de skills explícita, com manifesto SHA-256, sem sobrescrever nada |
| `check_skill.py` | verificação offline do pacote: frontmatter, links, JSON, Python, formato, fontes, cobertura e pins |

### 3.2 `scripts/adlib/`

| Módulo | Papel em uma linha | Dados que lê |
|---|---|---|
| `__init__.py` | identidade do pacote e `__version__` | — |
| `errors.py` | `AdError` com mensagem, solução e código de saída; nunca carrega segredo | — |
| `textutil.py` | contagens (UTF-16, bytes, grafemas, peso do X), sentenças, sílabas, legibilidade, links, hashtags, dobra, idioma e números em formato brasileiro | — |
| `kb.py` | carrega `data/*.json` com cache, resolve aliases de plataforma, busca por palavras e lista itens vencidos | `sources`, `platforms`, `kb` |
| `lint.py` | regras do linter (`RULES`/`RULE_META`/`GRADES`), contexto por plataforma, veredito, checklist e máscara de segredos | `platforms`, `lexicon`, `lint_config`, `blueprints`, `checklist` |
| `agents.py` | `agents`: monta o time de subagentes do pedido (briefs por estágio, um por rede onde o papel é por rede, validadores independentes, portões, laço e entrega); não chama modelo nenhum | `agents`, `channels`, `titles` |
| `titles.py` | `titles formulas` / `titles score`: fórmulas por rede, sinais com peso = efeito × confiança, iscas, limites, reuso do linter (`--kind title`) e checagem de números contra a ficha de fatos | `titles`, `lexicon`, `kb` |
| `planner.py` | `where`: ranking explicável de canais, plano em ordem, perguntas-portão (`ask[].gate`), exclusão por geografia/idioma e por orçamento; `blueprint`: estrutura dos moldes | `channels`, `blueprints` |
| `expect.py` | `expect`: faixas pessimista/base/otimista com base, funil e como medir | `benchmarks` |
| `imageprompt.py` | `image-prompt`, `capture` e `generate`: prompt não fotorrealista, guias de captura real, trava e cliente opcional | `assets`, `platforms` |
| `imagecheck.py` | `image-check`: valida formato, bytes, proporção, metadados e alt contra as specs da plataforma | `platforms` (recebidas do `cli`) |
| `imageparse.py` | leitura leve de PNG/JPEG/GIF/WebP (dimensões, alpha, animação, EXIF/XMP/ICC) | — |
| `mediaparse.py` | leitura leve de PDF/MP4/MOV/WebM/MKV (páginas, duração, criptografia, C2PA) | — |
| `imagestrip.py` | `strip-gps`: reescreve JPEG sem EXIF/GPS/XMP/IPTC, preservando a orientação | — |
| `openrouter.py` | cliente mínimo da Image API do OpenRouter — **único módulo com rede** — e leitura da chave | — |
| `cli.py` | parser, comandos, renderização, `doctor` e a máscara de saída | `platforms`, `kb`, `coverage`, `checklist` |

`imagecheck` importa `imageparse` e `mediaparse` **dentro das funções** (`importlib`), para que `import adlib.imagecheck`
não carregue os parsers.

## 4. Comando → função → módulo → dados

| Comando | Função em `cli.py` | Módulo | Dados principais |
|---|---|---|---|
| `lint` | `cmd_lint` | `lint` | `platforms`, `lexicon`, `lint_config`, `blueprints` |
| `fold` | `cmd_fold` | `textutil` + `kb` | `platforms` |
| `limits` | `cmd_limits` | `kb` | `platforms`, `sources` |
| `kb …` | `cmd_kb` | `kb` | `kb`, `sources`, `coverage` |
| `checklist` | `cmd_checklist` | `kb` | `checklist` |
| `compliance` | `cmd_compliance` | `kb` | `kb` (itens `cmp.*`) |
| `rules` | `cmd_rules` | `lint` | código (`RULE_META`, `GRADES`) |
| `agents` | `cmd_agents` | `agents` | `agents`, `channels`, `titles` |
| `titles formulas` / `titles score` | `cmd_titles` | `titles` (+ `lint`) | `titles`, `lexicon` |
| `where` | `cmd_where` | `planner` | `channels` |
| `blueprint` | `cmd_blueprint` | `planner` | `blueprints` |
| `expect` | `cmd_expect` | `expect` | `benchmarks` |
| `image-prompt` / `capture` / `generate` | `cmd_image_prompt` / `cmd_capture` / `cmd_generate` | `imageprompt` | `assets`, `platforms` |
| `image-check` | `cmd_image_check` | `imagecheck` + parsers | `platforms` |
| `strip-gps` | `cmd_strip_gps` | `imagestrip` | — |
| `doctor` | `cmd_doctor` | `kb` + `openrouter` | todos os `data/*.json` + chave |

## 5. Onde ficam os números (`data/`)

| Arquivo | O que guarda | Lido por |
|---|---|---|
| `kb.json` | afirmações verificadas (`claim`, `value`, `type`, `confidence`, `caveat`, `sources`, `verified_on`, `volatility`, `manual_lines`, `manual_verdict`) | `kb`, `lint`, `cli`, `planner` (referências) |
| `sources.json` | fontes citadas (URL, nível A–D, tipo, ano, profundidade de leitura) | `kb`, `doctor`, `check_skill` |
| `platforms.json` | limites e políticas por rede; cada número tem `evidence` apontando para um item da base | `lint`, `imagecheck`, `imageprompt`, `cli` |
| `lexicon.json` | padrões, vocabulário, fechos, iscas, artefatos de chatbot, superlativos, segredos e dados pessoais | `lint` |
| `lint_config.json` | limiares numéricos do linter (`thresholds`) | `lint` |
| `blueprints.json` | os moldes de post (estrutura, exemplos, ressalvas) | `lint` (`--blueprint`), `planner` |
| `channels.json` | catálogo de canais (encaixe, esforço, pré-requisitos, perguntas-portão, política de IA no texto, riscos, itens de `kb`) | `planner`, `agents` |
| `agents.json` | papéis (trabalhador/validador), tarefas em estágios, personas por rede, portões de validação, laço, ordem de conflito e princípios com `kb` | `agents` |
| `titles.json` | perfis de título por rede (limites, regras, fórmulas), regras gerais, sinais com efeito e confiança, iscas e a tabela `scoring` de onde saem os pesos | `titles`, `agents` |
| `benchmarks.json` | campanhas de `expect`: faixas, princípios, funil | `expect` |
| `assets.json` | tipos de ativo visual, famílias de modelo, proporções, paletas, trava anti-fotorrealismo, `.tape` | `imageprompt` |
| `checklist.json` | os 10 pontos pré-publicação (pergunta, evidência, como, modo) | `lint`, `cli` |
| `coverage.json` | cobertura linha a linha do manual de origem (quais itens citam cada linha e os vereditos) | `cli` (`kb stats`), testes |

## 6. Receitas

As quatro receitas abaixo foram executadas numa **cópia temporária** do repositório e passaram em
`python scripts/check_skill.py` e `python -m unittest discover -s tests`. Rode sempre as duas verificações no fim.

### 6.1 Adicionar uma regra de lint

Uma regra é uma função que recebe o `Ctx` da análise e devolve `Finding`s. Os passos:

1. **Escolha o id** no formato `<família>.<slug>` (`ai.*`, `format.*`, `hook.*`, `secrets.*`…). O prefixo é a família que
   aparece em `ai.accumulation` e no relatório.
2. **Descreva e classifique** em `scripts/adlib/lint.py`: acrescente o id em `RULE_SUMMARY` (a frase que `ad.py rules`
   mostra) e em `GRADES` (a força da evidência que o agente deve comunicar ao usuário — não é severidade).
3. **Escreva a função** com o decorador `@rule(...)`:

   ```python
   @rule("format.exclamation_spam")
   def r_exclaim(ctx: Ctx) -> list[Finding]:
       """Exclamações repetidas (sinal fraco de texto promocional)."""
       return _pattern_rule(ctx, "format.exclamation_spam", "warn", "Exclamações repetidas",
                            "Troque '!!!' por um fato medido.", ["blader-humanizer"])
   ```

   `@rule` registra a função em `RULES` (o primeiro id vai junto, mas não é usado na execução) e todos os ids em
   `RULE_META`, que é o que `ad.py rules` lista e o que o teste de integridade confere. `Ctx` traz `text`, `folded`,
   `pcfg` (a plataforma), `lex`, `cfg`/`th` (limiares), `platform`, `kind`, `lang`, `paragraphs`, `sentences` e `lines`.
4. **Guarde os padrões em `data/lexicon.json`** quando a regra for de padrão textual: cada entrada de `patterns` tem
   `id`, `rule`, `lang` (`pt`/`en`), `regex`, `example` e `grade` (`documented` ou `heuristic`). A regex é aplicada ao
   texto **dobrado** (minúsculo e sem acentos) — o mesmo contrato de `kb.fold_text`, que troca 1 caractere por 1. Com
   `grade: heuristic`, `_pattern_rule` rebaixa o achado para `info` e acrescenta a ressalva de que a frequência em
   português não foi validada.
5. **Cite as fontes**: `Finding(..., src=["slug"])` só aceita slugs de `data/sources.json` — `check_skill.py` varre os
   blocos `src=[...]` de `lint.py` e falha se o slug não existir.
6. **Acrescente o teste dourado** em `tests/test_lint.py` (exemplo real da receita):

   ```python
   def test_exclamation_spam_is_flagged(self):
       r = lint.lint_text("Lancei!!! O p99 caiu de 200ms para 84ms.", platform="linkedin")
       self.assertIn("format.exclamation_spam", flagged(r))
       ok = lint.lint_text("Cortei o p99 de 200ms para 84ms. Sem cache.", platform="linkedin")
       self.assertNotIn("format.exclamation_spam", flagged(ok))
   ```

7. **Valide**:

   ```bash
   python scripts/ad.py rules
   python scripts/ad.py lint --text "Lancei!!! O p99 caiu de 200ms para 84ms." --platform linkedin
   python -m unittest tests.test_lint
   python scripts/check_skill.py
   python -m unittest discover -s tests
   ```

   Saída real da receita: `ad.py rules` passa a listar `format.exclamation_spam … [sinal fraco]`; o lint do texto com
   `!!!` devolve `VEREDITO: AJUSTAR (0 erros · 1 avisos)` com o achado `format.exclamation_spam`.

Cuidados: a regex precisa compilar, **não** casar com a string vazia (dispararia em todo texto) e, nas seções que o
motor dobra, não pode ter maiúsculas nem acentos (`tests/test_data_integrity.py`, classe `LexiconTests`). Se a regra
for de severidade alta, prefira `warn`/`error` só com evidência forte: o linter mede forma, não autoria.

### 6.2 Adicionar ou corrigir uma plataforma

O bloco de `data/platforms.json` tem `name`, `text`, `fold`, `hashtags`, `links`, `media`, `evidence`, `notes`,
`sources` e `confidence`; `aliases` no topo mapeia apelidos (`twitter` → `x`, `bsky` → `bluesky`).

1. **Edite só o que a fonte sustenta.** Cada número novo ou alterado ganha uma entrada em `evidence`:

   ```json
   {"field": "text.max_chars", "value": 3000, "confidence": "alta", "type": "oficial", "kb": "li.limit.post-3000"}
   ```

   `field` é o caminho conceitual do valor, `kb` é um item **existente** de `data/kb.json` (o teste recusa id
   inexistente) e `type`/`confidence` vêm do vocabulário de `kb.json`.
2. **Atualize `sources`** com slugs de `data/sources.json` e, se o valor mudou, a `verified_on` do arquivo.
3. **Se a rede é nova**, acrescente também a proporção de imagem em `data/assets.json → platform_ratios` (o
   `image-prompt` **falha** para plataforma sem proporção configurada: `Erro: plataforma sem proporção de imagem
   configurada: <rede>`) e, se necessário, o alias em `platforms.aliases`.
4. **Valide**:

   ```bash
   python scripts/ad.py limits bluesky
   python -m unittest tests.test_data_integrity
   python scripts/check_skill.py
   ```

O que os testes conferem: `evidence` bem formada (campos, `confidence`, `type`, `kb` existente); `text.max_chars`
inteiro e positivo; `count_method` em `utf16`, `x_weighted`, `chars`, `threads` ou `graphemes`; blocos de mídia
coerentes (`advisory_max_bytes` ≤ `max_bytes`, `ideal_pages` dentro de `max_pages`, `ideal_seconds` dentro de
`max_seconds`, `recommended` com largura e altura); aliases apontando para plataformas existentes e sem colidir com um
nome real. O bloco `Números-chave` do `SKILL.md` repete os valores de LinkedIn, X, Threads, Bluesky e Reddit:
`tests/test_data_integrity.py` compara os dois e falha se um mudar sem o outro.

### 6.3 Adicionar um canal

`data/channels.json` tem `company_types`, `goals` e `channels`. Cada canal é um objeto com `name`, `kind`
(`owned`, `launch`, `community`, `social`, `newsletter`, `paid`, `marketplace`, `directory`, `event`), `platform` (id de `platforms.json` ou `null`),
`languages`, `geo`, `fit`, `goal_fit`, `effort_level`, `effort`, `cadence`, `launch_order`, `window`, `blueprints`,
`pros`, `risks`, `kb`, `expect_campaign`, `paid`, `needs_audience`, `requires_all`, `requires_any`, `avoid_when`,
`ai_text` (`proibida`, `tolerada` ou `nao-verificada`, com `kb`/`note` e `checked`) e, opcionalmente, `ask` (perguntas;
com `"gate": true` o canal só entra no ranking depois da resposta, porque serve a um tipo de produto só) e
`min_budget_usd_month`. Patrocínio e anúncio são `paid: true` com `kind: "paid"`: saem do plano com orçamento zero.

1. **Notas de encaixe**: `fit` precisa ter **todos** os `company_types` e `goal_fit` **todos** os `goals`, com inteiros de
   1 a 5. São inferência da skill (confiança baixa) — os fatos vão em `kb`/`risks`.
2. **Evidência**: `kb` não pode ser vazio e cada id precisa existir em `data/kb.json`; é esse bloco que sustenta os
   `risks`/`pros` do canal (e que o teste de referências cruzadas confere).
3. **Coerência**: `kind` coerente com `paid`; `expect_campaign`, se existir, precisa estar em
   `data/benchmarks.json → campaigns` e ter a mesma flag `paid`; `blueprints` só com nomes de `data/blueprints.json`;
   `requires_all`/`requires_any` só com ativos de `planner.KNOWN_ASSETS`; `launch_order` de 1 a 9; `languages` ⊆
   `{en, pt, any}`, `geo` ⊆ `{global, BR}`; `name` único e `effort`/`cadence`/`window` preenchidos.
4. **Valide**:

   ```bash
   python scripts/ad.py where --profile perfil.json
   python -m unittest tests.test_data_integrity
   python scripts/check_skill.py
   ```

Na cópia de teste, um canal de exemplo apareceu no ranking do `where` (`Mastodon (instância do nicho) (54)`) sem
alterar mais nada — o ranking é determinístico e explicado por `fit`, `goal_fit`, idioma, geografia, audiência, tempo e
pré-requisitos.

### 6.4 Adicionar um item de `data/kb.json`

O item mínimo (campos que o teste de integridade exige) e os limites de tamanho:

| Campo | Regra |
|---|---|
| `id` | único, `[a-z0-9][a-z0-9._-]*`, no formato `<área>.<tema>.<slug>` |
| `title` / `claim` / `caveat` | ≤ 80 / ≤ 320 / ≤ 260 caracteres |
| `type` | `oficial`, `codigo-aberto`, `estudo-controlado`, `estudo-observacional`, `estimativa-de-fornecedor`, `opiniao`, `pratica`, `inferencia` |
| `confidence` | `alta`, `moderada`, `baixa`, `muito-baixa` |
| `platform` | id de `platforms.json`, `all` ou `other` |
| `manual_verdict` | `confirmada`, `parcial`, `corrigida`, `refutada`, `contexto`, `extensao`, `nao-verificavel` |
| `manual_lines` | ≥ 1 id existente em `data/coverage.json → lines` (`L123`, `EXT`, `GRAFICO1`…) |
| `sources` | cada slug existe em `data/sources.json`; fonte única de nível D ⇒ confiança `baixa`/`muito-baixa` |
| `verified_on` | data ISO; `nao-verificavel` nunca com confiança `alta`/`moderada` |
| `volatility` | `high`, `medium` ou `low` |

```json
{
  "id": "med.mastodon.limit",
  "topic": "media",
  "platform": "mastodon",
  "title": "Mastodon: 500 caracteres no post",
  "claim": "Uma afirmação só, com número, data e escopo, ≤ 320 caracteres.",
  "value": "500 caracteres",
  "type": "oficial",
  "confidence": "moderada",
  "caveat": "O que a fonte NÃO garante; ≤ 260 caracteres.",
  "sources": ["slug-existente"],
  "verified_on": "2026-12-03",
  "volatility": "medium",
  "tags": ["mastodon", "limite"],
  "manual_lines": ["EXT"],
  "manual_verdict": "extensao",
  "q": "Q99"
}
```

Além do item, **duas atualizações são obrigatórias** e não estão no esqueleto do `CONTRIBUTING.md`:

1. **`data/coverage.json`**: a linha citada em `manual_lines` mantém a lista `items` com **todos** os ids que a citam e o
   dicionário `verdicts` com a contagem por veredito. Acrescente o id novo à lista e some 1 no veredito correspondente —
   `test_coverage_matches_the_kb_both_ways` compara os dois lados.
2. **`README.md`**: as contagens de itens e fontes saem de `ad.py kb stats` e `tests/test_readme_counts.py` falha se o
   texto divergir (`o total de itens: README diz N, os dados dizem M`).

Valide na ordem:

```bash
python scripts/ad.py kb show med.linkedin.image.nocrop
python scripts/ad.py kb stats
python -m unittest tests.test_data_integrity
python scripts/check_skill.py
python -m unittest discover -s tests
```

## 7. Armadilhas reais

- **`@rule("a", "b")`**: a função entra em `RULES` uma vez (o primeiro id fica registrado ali, sem uso) e todos os ids
  entram em `RULE_META`, o catálogo de `ad.py rules`. Um id emitido por `Finding` e ausente de `RULE_META` não aparece
  no catálogo.
- **Grade ≠ severidade**: `GRADES` diz a força da evidência (o que o agente comunica ao usuário); a severidade
  (`error`, `warn`, `info`) é decidida pela regra. `info` não reprova.
- **Texto dobrado**: `kb.fold_text` preserva o comprimento (1 caractere → 1 caractere), então offsets achados em
  `ctx.folded` podem ser recortados em `ctx.text` com `tu.snippet`. Regex em seção dobrada do lexicon não pode ter
  acento nem maiúscula.
- **`src=[...]`**: qualquer slug citado no código precisa existir em `data/sources.json`; `check_skill.py` recusa o
  contrário.
- **Plataforma nova sem proporção**: `image-prompt` falha com `Erro: plataforma sem proporção de imagem configurada` até
  você acrescentar a entrada em `data/assets.json → platform_ratios`.
- **Item de kb novo**: mexe em `coverage.json` (items e verdicts) **e** nas contagens do `README.md`.
- **Máscara de saída**: `cli.main` envolve `stdout`/`stderr`; qualquer segredo reconhecido pelo lexicon é mascarado antes
  de aparecer. Não imprima chave nem para depurar.
- **`install.py` não copia `docs/` nem `tests/`**: a skill instalada tem `SKILL.md`, `README.md`, `LICENSE`,
  `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md` e as pastas `references/`, `scripts/`, `assets/`, `data/` e
  `examples/` (só extensões `.md`, `.py`, `.json`, `.yml`, `.yaml`, `.txt` e `.tape`, sem `__pycache__`).
  Documentação de desenvolvimento não vai junto.
- **`kb.search`** tokeniza palavras com 2+ caracteres: buscar `X` devolve `Erro: consulta vazia` (limitação conhecida,
  não bug).

## 8. O que o código não faz

- Não publica, agenda nem automatiza contas; não compra votos nem cria contas.
- Não mede verdade nem autoria: o linter mede **forma** (limites, dobra, hashtags, resíduos, segredos).
- Não lê pixels: `imagecheck` inspeciona cabeçalhos e metadados, não o conteúdo da imagem.
- Não fala com a rede, exceto `generate` (OpenRouter) — e `--dry-run` mostra a requisição sem chave.
- Não regenera `data/*.json` a partir do manual de origem: os geradores da v0.1 estão arquivados fora do repositório.
