# Pesquisa que originou os dados

Esta pasta guarda os artefatos da pesquisa de 03/12/2026 que alimentou `data/` (leia [`../DEBITO_TECNICO.md`](../DEBITO_TECNICO.md) para o que falta).

| Arquivo | O que é |
|---|---|
| `dossie.md` | dossiê da pesquisa profunda (brief, síntese, FAQ de 54 nós, rondas, matriz de evidência, contradições, fontes). Estado `em-curso`: o crítico independente não terminou |
| `verificacao-adversarial.json` | 575 registros de 31 verificadores independentes sobre 184 afirmações centrais (confirmada/parcial/refutada, trecho literal, valor correto, URL lida) |
| `critico-b.json` | saída parcial do crítico: 33 lacunas (9 de prioridade alta), 18 afirmações frágeis, 20 inconsistências |

**Valores vigentes estão sempre em `data/kb.json`** (`python scripts/ad.py kb show <id>`): os resumos do dossiê são anteriores às correções da verificação.

## Protocolo de verificação (resumo)

1. Cada verificador recebe ~18 afirmações agrupadas por fonte primária e tenta **refutá-las** lendo a fonte ele mesmo (`urllib` primeiro; busca/extração só quando a página bloqueia).
2. Para cada afirmação devolve `confirmada`, `parcial`, `refutada` ou `nao-verificavel`, com trecho literal de até 200 caracteres e, se for o caso, o valor correto.
3. Cada afirmação central passa por 3 verificadores com agrupamentos diferentes (independência). Duas refutações derrubam a afirmação; uma rebaixa a confiança.
4. As correções são aplicadas em `data/kb.json` e o mesmo item recebe a nova data de verificação.

## Onde estão os geradores e o resto do material

Os geradores da base (módulos de curadoria `kb_*.py`, `gen_*.py`), os retornos brutos dos 48 investigadores, os briefs e uma cópia do manual de origem **não estão no repositório**: ficam num arquivo local do mantenedor (`C:\Users\kluse\Agent-Skills\.research\ad-agent-skill`). A tarefa T01 do plano declara os JSON de `data/` como fonte de verdade e a T72 descreve como reproduzir a verificação.