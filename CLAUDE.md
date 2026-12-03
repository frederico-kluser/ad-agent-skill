# AGENTS.md — contrato para agentes de código neste repositório

Vale para qualquer agente (Claude Code, Codex, DSH, OpenCode…) que **altere** o ad-agent-skill. Para **usar** a skill,
leia [SKILL.md](SKILL.md). Este arquivo e `CLAUDE.md` são idênticos (o `check_skill.py` confere).

## Antes de mexer

```bash
python scripts/check_skill.py             # pacote, dados, fontes, links, segredos e cobertura do manual de origem
python -m unittest discover -s tests      # testes offline: sem rede, sem chaves, sem gastar créditos
```

Python 3.10+, **somente biblioteca padrão**. Não adicione dependências. A única rede permitida é o gerador de
imagens opcional (`scripts/adlib/openrouter.py`); `check_skill.py` recusa imports de rede e de execução em outros módulos.

## Mapa

| Caminho | Papel |
|---|---|
| `SKILL.md`, `references/` | instruções para o agente que USA a skill (fluxo, princípios, afirmações proibidas) |
| `scripts/ad.py`, `scripts/adlib/` | CLI e motor: `lint`, `planner` (where), `expect`, `imageprompt`, `imagecheck`, `imageparse`, `mediaparse`, `imagestrip`, `openrouter`, `kb`, `textutil` |
| `data/` | o conhecimento verificado (veja `CONTRIBUTING.md`) |
| `tests/` | testes dourados do linter, parsers, CLI e integridade dos dados |

## Regras de dados (o coração do projeto)

1. **Nunca ponha número de memória.** Todo fato cita fonte primária, tipo (`oficial`, `codigo-aberto`, `estudo-*`,
   `estimativa-de-fornecedor`, `opiniao`, `pratica`, `inferencia`), confiança honesta e `verified_on`.
2. O que não foi verificado entra como `nao-verificavel`, nunca como fato. Fonte única de nível D = `baixa` ou `muito-baixa`.
3. Mudou um limiar ou regra do linter? Atualize o teste dourado e declare a evidência no PR.
4. **Zero segredos** no código, nos dados e nos testes (monte chaves falsas em tempo de execução). Nunca imprima chaves.
5. O linter mede **forma**, não verdade nem autoria: nada de promessa de "passar em detector de IA".
6. **`data/*.json` é a fonte de verdade**: os geradores da v0.1 ficam arquivados fora do repositório; não regenere
   os JSON a partir deles (a regeneração apagaria correções à mão e o histórico de verificação). Edite os arquivos
   e prove a integridade com `check_skill.py` e `tests/test_data_integrity.py`.

<!-- oss:merge-policy:begin -->
## Política de integração: merge, nunca rebase

A integração é **merge**; rebase é proibido. Merge commit e squash merge são
merges — rebase não é.

- **Sincronizar a ramificação**: `git fetch origin && git merge origin/main` (ou
  `git pull`, que faz merge). **Nunca** `git rebase`, `git pull --rebase` nem
  `git rebase origin/main`.
- **Integrar o PR**: `gh pr merge --squash --delete-branch` no cofre (`main` é
  squash-only por ruleset; squash é merge e mantém o histórico linear). Onde o
  ruleset permitir, `gh pr merge --merge` também é merge; **rebase-merge nunca**.
- **PR desatualizado**: `gh pr update-branch` (merge) ou merge de `origin/main` na
  ramificação; depois `gh pr checks --watch`. Sem rebase e sem force-push.
- **Configuração imposta**: `oss-enforce.sh` deteta rebase no projeto
  (`pull.rebase`, `branch.*.rebase`, `allow_rebase_merge`, `allowed_merge_methods`)
  e corrige — `[CONFIGURADO]` — sem perguntar. Diagnóstico dedicado:
  `oss-merge-policy.sh check` (na instalação da skill).
<!-- oss:merge-policy:end -->

## Fluxo Git

1. **Nunca escreva direto em `main`** (ruleset recusa): ramo efêmero `<tipo>/<slug>` → PR com título Convencional → checks
   `build` e `CodeQL` verdes → **squash merge** → apagar o ramo. Tipos: `feat fix docs style refactor perf test build ci revert hotfix release`.
2. **Commits Convencionais** (`tipo(escopo)!: descrição`, ≤72 caracteres, imperativo). A versão é calculada pelos commits
   (`feat`→MINOR, `fix`→PATCH, `!`→MAJOR); o CHANGELOG é gerado (release-please), nunca escrito à mão.
3. **Workflows**: `permissions` mínimos, `timeout-minutes` em todos os jobs e actions fixadas por SHA completo.
4. Nunca contorne um gate (`--no-verify`, force-push, rebase). Corrija a causa.
5. Antes de encerrar: `check_skill.py` e os testes verdes; relate o que mudou, as fontes e o que ficou não verificado.

## Semântica de erro

`Erro: <o quê aconteceu> — Solução: <o que fazer a seguir>` e código de saída diferente de zero. Nunca imprima traceback para o usuário final.
