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
| `data/titles.json` | regras e fórmulas de título por rede e sinais com efeito e confiança; o peso sai da tabela `scoring`, nunca de número escrito à mão. Sinal novo cita item vivo da base, com confiança não maior que a do item (`tests/test_titles.py`) |
| `data/agents.json` | papéis, tarefas e portões do time de subagentes (`ad.py agents`); todo comando citado num papel precisa existir (`tests/test_agents.py`) |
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

### Fonte de verdade: `data/*.json`

`data/*.json` **é** a fonte de verdade do conhecimento. Os geradores da v0.1 (scripts que montaram a base a
partir do manual de origem) ficam arquivados **fora** do repositório: não regenere os JSON a partir deles —
qualquer regeneração apagaria correções feitas à mão e o histórico de verificação. Edite os arquivos
diretamente e prove que continuam válidos com as validações abaixo.

O que `scripts/check_skill.py` e `tests/test_data_integrity.py` conferem em cada item de `data/kb.json`:

| Regra | Limite/valor |
|---|---|
| `title` | ≤ 80 caracteres |
| `claim` | ≤ 320 caracteres |
| `caveat` | ≤ 260 caracteres |
| `type` | `oficial`, `codigo-aberto`, `estudo-controlado`, `estudo-observacional`, `estimativa-de-fornecedor`, `opiniao`, `pratica`, `inferencia` |
| `confidence` | `alta`, `moderada`, `baixa`, `muito-baixa` |
| `manual_verdict` | `confirmada`, `parcial`, `corrigida`, `refutada`, `contexto`, `extensao`, `nao-verificavel` |
| `volatility` | `high`, `medium`, `low` |
| `sources` | cada slug existe em `data/sources.json`; fonte única de nível D ⇒ confiança `baixa`/`muito-baixa` |
| `manual_lines` | cada id (`L123`, `EXT`, `GRAFICO1`) existe em `data/coverage.json` |
| cobertura | toda linha de `coverage.json → expected_lines` tem ao menos um item que a cita |

### Editar um item de `data/kb.json`

Exemplo real (`med.linkedin.image.nocrop`, a ressalva de que "sem corte" não tem fonte oficial):

1. Leia o item e as fontes dele:

   ```bash
   python scripts/ad.py kb show med.linkedin.image.nocrop
   ```

2. Edite no `data/kb.json` só o que a fonte sustenta: `claim`, `value`, `caveat`, `type`, `confidence`.
   Se o texto mudou, atualize também `verified_on` (data em que **você** releu a fonte, `AAAA-MM-DD`).
   Mudou a confiança? Reveja `volatility` (`high` para limites/políticas que mudam).

3. Citou uma fonte nova? Acrescente-a em `data/sources.json` com a chave sendo o `slug`:

   ```json
   "linkedin-help-a518909": {
     "url": "https://www.linkedin.com/help/linkedin/answer/a518909",
     "title": "LinkedIn Help: ...",
     "type": "oficial",
     "tier": "A",
     "year": 2026,
     "venue": "LinkedIn Help",
     "read": "trechos",
     "accessed": "2026-12-03"
   }
   ```

   `tier` é A (oficial/código/artigo revisto), B (documentação de terceiro confiável), C (blog/imprensa) ou
   D (fornecedor, fórum, opinião); `read` é `trechos` ou `integral`. Prefira `integral` quando leu a página toda.

4. Rode as validações:

   ```bash
   python scripts/ad.py kb show med.linkedin.image.nocrop   # confira a leitura final
   python scripts/check_skill.py
   python -m unittest tests.test_data_integrity
   ```

### Adicionar um item novo

Copie este esqueleto (é o mínimo que o teste de integridade exige) e ajuste os valores; o `id` segue
`<área>.<tema>.<slug>` e nunca se repete:

```json
{
  "id": "med.linkedin.image.exemplo",
  "topic": "media",
  "platform": "linkedin",
  "title": "Título curto e específico (≤ 80 caracteres)",
  "claim": "Uma afirmação só, com número, data e escopo, ≤ 320 caracteres.",
  "value": "+25% de altura (4:5 vs 1:1)",
  "type": "oficial",
  "confidence": "moderada",
  "caveat": "O que a fonte NÃO garante; ≤ 260 caracteres.",
  "sources": ["linkedin-help-a518909"],
  "verified_on": "2026-12-03",
  "volatility": "medium",
  "tags": ["linkedin", "imagem"],
  "manual_lines": ["EXT"],
  "manual_verdict": "extensao",
  "q": "Q27"
}
```

`manual_lines: ["EXT"]` diz que o item **estende** a base (não veio de uma linha do manual de origem);
`manual_verdict: "extensao"` é o veredito correspondente. Se o item responde a uma linha do manual, use o id
real (`L164`) e o veredito certo (`confirmada`, `parcial`, `corrigida`, `refutada`, `contexto`). O que não foi
verificado entra como `nao-verificavel` com o motivo no `caveat`, nunca como fato — e nunca com confiança
`alta`/`moderada`.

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

O `build` também valida o **título do PR** contra Conventional Commits (é ele que vira a mensagem do squash):
título fora do padrão reprova o job, mesmo com os testes verdes. Como o evento `edited` não dispara o CI por
padrão, ao corrigir o título empurre um commit (vazio serve) para reexecutar os checks.

## Versão, changelog e release

A versão é **calculada pelos commits** (SemVer pré-1.0): `feat` → MINOR, `fix` → PATCH, `!` ou
`BREAKING CHANGE` → MAJOR. O CHANGELOG é gerado pelo release-please; **nunca** o escreva à mão.

```bash
python ~/.dsh/skills/opensource-project/scripts/oss-version.py next --json   # versão que os commits pedem
gh workflow run release-please.yml                                          # abre/atualiza o PR de release
```

`release-please-config.json` usa `bump-minor-pre-major: true` e **não** usa
`bump-patch-for-minor-pre-major`: antes da 1.0, um `feat` continua sendo MINOR, igual ao `oss-version.py next`
e ao AGENTS.md. Se um dia forem divergir de propósito, documente a exceção aqui.

**Limitação conhecida:** o `GITHUB_TOKEN` não dispara workflows a partir do PR de release (o GitHub suprime
eventos gerados por esse token). O PR de release nasce sem `build`/`CodeQL` e consequentemente não pode ser
integrado até alguém rodar os checks. Alternativas: (a) rodar `python scripts/check_skill.py` e
`python -m unittest discover -s tests` na branch do PR de release e anotar a evidência na conversa; ou
(b) configurar um GitHub App com token próprio (PAT de bot) para o release-please, que então dispara o CI.

**Configuração necessária (uma vez):** o GitHub precisa permitir que o workflow abra PRs. Em
Settings › Actions › General › Workflow permissions, marque **"Allow GitHub Actions to create and approve pull
requests"** (a permissão padrão continua `read`). Sem isso o release-please falha no último passo com
"GitHub Actions is not permitted to create or approve pull requests". O equivalente por CLI:

```bash
gh api -X PUT repos/frederico-kluser/ad-agent-skill/actions/permissions/workflow \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true
```

O repositório está em **pré-1.0**: a promoção à 1.0.0 segue os critérios de `docs/DEBITO_TECNICO.md` (débitos de
severidade alta fechados, teste real de geração de imagem, CI verde em 3 execuções seguidas e dossiê com crítico
concluído).

### Postura de segurança (OpenSSF Scorecard)

Nota em **03/12/2026** (commit `5bc4449`): **6,9/10** — consulta:
`https://api.scorecard.dev/projects/github.com/frederico-kluser/ad-agent-skill`. Checks abaixo de 10 e o motivo:

| Check | Nota | Motivo / decisão |
|---|---|---|
| Branch-Protection | 4 | exige PR, squash-only, checks `build`+`CodeQL` e histórico linear; a nota máxima pediria 1 aprovação humana — mantenedor único, aceito conscientemente (o bypass é `never`) |
| Code-Review | 0 | idem: exige aprovação de outra pessoa; aceito |
| Maintained | 0 | o repositório tem menos de 90 dias; sobe sozinho com o tempo |
| Signed-Releases | −1 | não há GitHub Release assinada (o release-please só prepara o PR; publicar é decisão humana) |
| CII-Best-Practices | 0 | exige inscrição no selo OpenSSF (formulário humano) |
| Fuzzing | 0 | exigiria integração com OSS-Fuzz; fora do escopo de um pacote stdlib |
| Packaging | −1 | a skill é instalada por cópia/link, não publicada em PyPI/npm |
| Contributors | 3 | melhorou com a integração via PR; sobe com contribuições de outras contas |

Alvo declarado: **≥ 7**. O que falta é estrutural (aprovador humano, release assinada, publicação em
registro); nenhum item é corrigível só pelo código. Reconsulte a nota a cada release.

## Idioma do projeto

O projeto é escrito em **português** — README, SKILL.md, `references/`, mensagens da CLI, dados e comentários.
Issues e pull requests podem vir em português ou em inglês; responda no idioma de quem abriu. Títulos de PR
seguem Conventional Commits em português (`fix(lint): …`) e a saída da CLI é em português.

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
