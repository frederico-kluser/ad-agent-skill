# Contribuindo com o ad-agent-skill

Obrigado pelo interesse! Este documento explica o fluxo, as convenções e o padrão de qualidade de toda
mudança em `frederico-kluser/ad-agent-skill`. O projeto segue o [Código de Conduta](CODE_OF_CONDUCT.md).

O que mais ajuda: **corrigir um número com a fonte primária**, **acrescentar um canal ou regra verificados**,
**melhorar o linter sem aumentar falsos positivos** e **relatar uma regra de rede que mudou**.

## Começando

```bash
git clone https://github.com/<seu-usuario>/ad-agent-skill.git
cd ad-agent-skill
git remote add upstream https://github.com/frederico-kluser/ad-agent-skill.git
python --version                                  # 3.10 ou superior; nenhuma dependência para instalar
python scripts/check_skill.py                     # pacote, dados, fontes e cobertura
python -m unittest discover -s tests              # testes offline (sem rede, sem chaves)
python scripts/ad.py doctor                       # diagnóstico
```

O projeto usa **somente a biblioteca padrão**. Não adicione dependências. A única rede é a do gerador de
imagens opcional (`scripts/adlib/openrouter.py`); `check_skill.py` recusa imports de rede em outros módulos.

## Como o conhecimento é organizado

| Arquivo | O que guarda |
|---|---|
| `data/kb.json` | afirmações verificadas: `claim`, `value`, `type`, `confidence`, `caveat`, `sources`, `verified_on`, `volatility` |
| `data/sources.json` | fontes citadas (URL, nível A–D, tipo, ano) |
| `data/platforms.json` | limites e políticas por rede, cada campo com `evidence` ligado a um item da base |
| `data/lexicon.json`, `data/lint_config.json` | padrões, vocabulário, pesos e limiares do linter |
| `data/blueprints.json`, `data/channels.json`, `data/benchmarks.json`, `data/assets.json`, `data/checklist.json` | moldes de post, canais, expectativas, imagens e checklist |
| `data/coverage.json` | cobertura linha a linha do manual de origem que deu partida à pesquisa |

### Regras para mexer em dados (o coração do projeto)

1. **Fonte primária primeiro.** Todo fato novo ou corrigido cita a fonte (documentação oficial, código aberto,
   paper) e a data de acesso. Blog de fornecedor serve de pista, não de prova.
2. **Separe sempre o tipo:** `oficial`, `codigo-aberto`, `estudo-controlado`, `estudo-observacional`,
   `estimativa-de-fornecedor`, `opiniao`, `pratica`, `inferencia`. Dado de ferramenta de analytics não é oficial.
3. **Confiança honesta:** `alta` só para texto oficial ou código lido; fonte única de nível D é `baixa` ou `muito-baixa`.
   O que não foi verificado entra como `nao-verificavel`, nunca como fato.
4. **Número exato, com data e base** (amostra, método). Nada de "arredondei de cabeça".
5. **Atualize `verified_on`** ao reverificar e marque `volatility` (`high` para limites que mudam, como X Premium e Bluesky).
6. Citou um slug novo? Ele precisa existir em `data/sources.json`. `check_skill.py` confere.
7. Mudou um limiar do linter? Atualize `tests/test_lint.py` (testes dourados) e diga a evidência no PR.

`python scripts/ad.py kb stale` lista o que passou do prazo de verificação.

## Como enviar uma mudança

- **Nunca envie direto para `main`**: rulesets recusam. Tudo entra por pull request.
- Contribuidores externos usam um **fork**; mantenedores usam uma **branch efêmera** no repositório principal.
- Mantenha cada branch focada em uma única mudança.
- Para atualizar a branch, **faça merge** (`git fetch origin && git merge origin/main`); **nunca rebase**.

## Nome de branch (imposto, não apenas recomendado)

Um ruleset **rejeita nomes fora de `<tipo>/<slug>`**. Tipos: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`,
`test`, `build`, `ci`, `chore`, `revert`, `hotfix`, `release`. O slug é curto, em kebab-case
(`fix/bluesky-image-limit`), sem datas nem nomes de pessoas. Exceções: `dependabot/*`, `release-please--*`,
`gh-readonly-queue/*`.

## Commits Convencionais

Usamos [Conventional Commits](https://www.conventionalcommits.org/); a mensagem vira entrada do changelog e
define a versão (`feat` → MINOR, `fix` → PATCH, `!` ou `BREAKING CHANGE` → MAJOR).

```text
feat(lint): detect engagement bait in portuguese
fix(platforms): correct the Threads carousel limit to 20 items
docs: explain how evidence grades are assigned
feat!: rename the --blueprint flag
```

Tipos: `feat fix docs style refactor perf test build ci chore revert`; cabeçalho de até **72 caracteres**.

## Antes de abrir o PR

```bash
python scripts/check_skill.py
python -m unittest discover -s tests
python -m compileall -q scripts tests
```

Toda mudança de comportamento leva teste; uma correção de bug leva um teste de regressão que falha sem ela.
O CI roda a mesma coisa em Ubuntu e Windows, com Python 3.10 e 3.12.

## Processo do pull request

1. **O título é a mensagem do squash** e segue Conventional Commits (o check `build` valida).
2. Descreva o quê e o porquê, com a **evidência** (links das fontes e datas) quando mexer em dados.
3. Relacione issues (`Closes #123`).
4. Os checks obrigatórios (`build`, `CodeQL`) precisam estar verdes; conversas de revisão resolvidas.
5. O mantenedor integra com **squash** e apaga a branch. Rebase-merge está desativado.

## Segurança e privacidade

- **Nunca** commite chaves, tokens, e-mails ou dados de clientes (nem em testes: monte chaves falsas em tempo de execução).
- Vulnerabilidades: use o canal privado de [SECURITY.md](SECURITY.md), não issues públicas.

## Relatando problemas

Use os modelos de [bug](.github/ISSUE_TEMPLATE/bug_report.md) e de
[funcionalidade](.github/ISSUE_TEMPLATE/feature_request.md). Regra de rede mudou? Abra uma issue com o link
oficial e a data: é a contribuição mais valiosa.

## Reconhecimento

O changelog e as notas de release atribuem as mudanças a quem as fez. Obrigado por ajudar a manter
as regras verificadas.
