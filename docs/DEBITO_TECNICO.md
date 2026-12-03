# Débito técnico e plano de conclusão (DAG)

Estado em **03/12/2026**, no lançamento da **v0.1.0**. Este documento lista **tudo o que ficou** (inclusive a verificação e as partes que modelos menores podem concluir sem perda de qualidade) e organiza o trabalho como um **grafo de tarefas (DAG)**. A versão legível por máquina está em [`tarefas.dag.json`](tarefas.dag.json).

## 1. Estado da v0.1.0 (o que está sólido e o que não está)

| Área | Estado |
|---|---|
| Pacote e dados | `check_skill.py` PASS; 1.242 itens de conhecimento, 671 fontes, cobertura de 106/106 unidades do manual de origem + 5 gráficos; o manual de origem foi removido do repositório |
| Verificação | 184 afirmações centrais relidas na fonte primária por ≥ 3 verificadores independentes (575 registros: 495 confirmações, 77 parciais, 3 refutações, todas corrigidas); **~1.050 itens não passaram por verificação adversarial** (T53) |
| Evidência | 645 de 671 fontes lidas só por trechos; 162 itens `nao-verificavel`, 351 `parcial`; 241 fontes de nível D (T50–T54) |
| Linter | 8 famílias de regras, golden tests PT; sinais de IA fracos só reprovam em acúmulo ou resíduo objetivo; **mede forma, não autoria** |
| Imagens | parsers próprios (PNG/JPEG/GIF/WebP/PDF/MP4/WebM), `image-check`, `strip-gps` (só JPEG), prompts não fotorrealistas, guias de captura, `generate` via OpenRouter **nunca exercitado com chave válida** (T27) |
| Planejador e expectativas | funcionam e são honestos, mas `where` é heurística de baixa confiança e o catálogo é voltado a devs (T40–T44) |
| Testes e CI | 286 testes offline (≈ 20 s); CI do primeiro push **verde em 4/4 combinações** (ubuntu/windows × Python 3.10/3.12), `build`, CodeQL e Scorecard; falta validar o fluxo de PR com checks obrigatórios e a matriz maior (T80–T82) |
| Pesquisa profunda | dossiê `em-curso` em [`pesquisa/dossie.md`](pesquisa/dossie.md): 4 rondas e verificação concluídas; crítico independente incompleto (T60–T62) |

**Origem das descobertas:** 4 simulações de usuário por agentes (Marina, OSS brasileira; Carlos, SaaS B2B; Dani, cética; Paulo, dev global em inglês), 1 agente de testes, 31 verificadores adversariais e o crítico da pesquisa. Os relatórios completos não foram versionados; os achados estão transcritos no inventário abaixo.

## 2. Já corrigido na v0.1.0 depois das simulações

- Linter: regra `draft.placeholder` (marcadores `[PREENCHER: …]`, TODO, XXX, lorem ipsum = ERRO); `secrets.leak` cobre senha em URL de conexão, `api_key=`, glpat-, hf_, sk_live_, npm_, ASIA, SendGrid.
- Segurança: TODA saída (stdout/stderr, inclusive mensagens de erro e uso do argparse) passa por máscara de segredos; `generate` e `capture` recusam prompts/comandos com credencial; `doctor` não mostra mais sufixo da chave.
- `lint --kind thread` valida cada post (limite por post) e não reprova o texto inteiro; erros de E/S (permissão, Unicode, recursão) viram `Erro: … — Solução:` com exit 2 (sem traceback).
- Fluxo `image-prompt` → `generate`: a linha `Exclude:` (que cita "photorealistic" para EXCLUIR) não aciona mais a trava.
- Planner: validação de tipos do perfil JSON (sem traceback), pré-requisito ausente ⇒ "ainda não" (nunca principal), lista "antes de divulgar", seguidores/orçamento não informados ≠ zero, `--top N`.
- `expect`: `--paid-rate` opcional; impressões inválidas (inf/nan/negativo) rejeitadas; `kb stale --today` inválido, `checklist 0` e `--palette ,` com erro claro; `strip-gps` aponta `--overwrite`.
- Dados: GIF do Bluesky aceito (sobe como vídeo), famílias `positive-only` sem negações, carrossel por rede, claim de estrelas do Show HN reescrita (mediana 2 pontos), 3 itens rebaixados por fonte única D, 46 correções vindas da verificação adversarial (ex.: Excalidraw tem Show HN; Bluesky até 10 imagens; 360Brew fonte primária de Jurka).
- Exemplos reais em `examples/` com testes dourados; instalador `scripts/install.py` testado em raiz temporária.

## 3. Inventário do débito

Severidade: **alta** = pode induzir o usuário a erro, vazar dado ou contradizer uma promessa da skill; **média** = funcionalidade incompleta ou evidência frágil; **baixa** = cosmético/higiene.

| ID | Área | Sev. | Débito | Evidência / como reproduzir | Tarefas |
|---|---|---|---|---|---|
| TD-SEC-01 | Segurança | alta | Detecção/máscara de segredos incompleta (a v0.1 cobre os formatos comuns, não os exóticos) | dividido em 2 linhas, zero-width, `%2D`, prefixo colado, hex de 48 sem prefixo, placeholder `sk-or-v1-xxxx` marcado como segredo (sim-paulo) | T30, T31 |
| TD-SEC-04 | Segurança | alta | `image-check` não inspeciona pixels: CPF, chave Pix, DSN e nomes desenhados no print passam como APROVADO | print com CPF/chave Pix → `APROVADO (0 erros · 0 avisos)` (sim-carlos) | T20, T26 |
| TD-SEC-05 | Segurança | média | Limpeza de EXIF pode apagar credenciais de conteúdo (C2PA); `strip-gps` só aceita JPEG | `image-check x.png` manda rodar `strip-gps`; `strip-gps x.png` → `Erro: o arquivo não é um JPEG` | T22 |
| TD-LINT-02 | Linter | média | `--kind thread`: sem contagem nativa por post na saída; separadores não documentados | `lint x.txt --platform x --kind thread` (SKILL promete contagem em cada uma) | T11 |
| TD-LINT-03 | Linter | média | Regras medidas no LinkedIn (Flypost/AuthoredUp) aplicadas a todas as redes | tweet de fecho em pergunta → `hook.question` "caíram ~17% no LinkedIn"; checklist #1 `[ok]` em X/Bluesky/Threads | T10 |
| TD-LINT-04 | Linter | média | `hook.question` dispara em comentário de HN que termina em pergunta (fecho recomendado pelo próprio molde) | sim-marina M9 | T10 |
| TD-LINT-05 | Linter | média | Blueprints: regex sem `\b`, benchmark exige p50/p99 com n=3, falta molde de case de cliente | `lint --text "Fase 5 da base de classe." --blueprint saveable` → APROVADO | T12 |
| TD-LINT-06 | Linter | média | "APROVADO" sugere promessa de passar detector; checklist #3 "Filtro anti-IA" | texto da Dani parafraseado → APROVADO 0/0/0 (sim-dani P3) | T13 |
| TD-LINT-08 | Linter | baixa | `ai.accumulation` cita estudos em inglês sem ressalva; `ai.negative_parallelism`/`ai.dramatic_closer` sem a nota "adaptado do EN" | sim-dani P3 | T13 |
| TD-LINT-10 | Linter | baixa | HN: 🚀, "Check it out!" e "paradigm shift" não sinalizados; limite de 80 caracteres rotulado oficial no lint e "baixa" na base | sim-marina M2, sim-paulo | T13 |
| TD-PLAN-01 | Planner | alta | `where` v2: plano corta em 5, ordem e `launch_order` discordam, `docs-site` vira PRINCIPAL, limiares sem fonte, `avoid_when`/`pros` ocultos, orçamento só zero × não zero, "/100" parece medição | sim-marina M3, sim-carlos 5–6, sim-paulo | T40 |
| TD-PLAN-02 | Planner | alta | Catálogo voltado a devs: faltam r/rust, This Week in Rust, Postgres Weekly, crates.io, comunidades de agentes de IA, Google Ads/newsletters/parcerias para B2B não dev, canais BR | `grep crates.io|cargo install` → 0 ocorrências; `expect --channel google-ads` → "campanha desconhecida" | T44 |
| TD-PLAN-03 | Planner | média | Sem matriz de "IA no texto" por canal (crítico, lacuna alta) | docs/pesquisa/critico-b.json | T41 |
| TD-EXP-01 | Expect | alta | `expect` v2: sem `--budget`, `--followers` global, cenários prometidos pela SKILL não impressos, CPL do LinkedIn mais otimista que a base | `expect --channel linkedin-ads --budget 500` → "unrecognized arguments"; imprime "US$ 75–300" × kb mediana 376 | T42 |
| TD-IMG-01 | Imagens | alta | `image-check`: HEIC aprovado como MP4, EXIF Orientation ignorada, PDF aprovado em redes sem spec, PNG corrompido/aCropalypse aprovado, vídeo fora da spec aprovado, `limits` omite specs que o kb tem | sim-carlos 3/11, sim-paulo, sim-marina M5–M6 | T20, T21, T22, T43 |
| TD-IMG-02 | Imagens | alta | Trava anti-fotorrealismo é regex; `image-prompt` ecoa o pedido como headline/alt e não avisa; casos incoerentes de prompt | 7 prompts de "foto minha/equipe feliz" passam com exit 0 (sim-dani P1) | T23, T24 |
| TD-IMG-03 | Imagens | média | `.tape` com `Sleep 2s` fixo, sem Hide/Wait; tamanho incompatível com a saída | `capture terminal-demo --commands 'cargo install pgcrate; pgcrate demo'` (sim-marina M5) | T25 |
| TD-IMG-04 | Imagens | média | Guias de captura sem Pix/DSN, HEIC, autoria da foto | sim-carlos 14 | T26 |
| TD-IMG-05 | Imagens | média | `generate` real nunca exercitado (chave de teste devolveu 401) | `ad.py generate --account` → "chave OpenRouter inválida ou ausente" | T27 |
| TD-CLI-01 | CLI | média | Números em formato brasileiro | `--followers linkedin=3.200` → 3; `--ctr 1%` → argparse cru | T04 |
| TD-CLI-02 | CLI | alta | `kb search`: tokens de 1 letra descartados, sem sinônimos PT/EN, empate por id, limite 6 sem "N de M", `manual_verdict` só em JSON | `kb search "X"` → "consulta vazia"; "salvar vale 5 vezes curtida" não acha `li.rank.save-5x-like` (sim-dani P6) | T10, T50 |
| TD-CLI-03 | CLI | média | `compliance --query` sem resultado imprime só o cabeçalho; temas não cobertos sem aviso | `compliance --query privacidade|FTC|GDPR` | T45 |
| TD-CLI-06 | CLI | média | Entrada UTF-16/cp1252 vira lixo e passa | arquivo do PowerShell 5.1 (`>`) | T05 |
| TD-CLI-07 | CLI | baixa | Cosméticos de mensagem e checklist | ver T03 | T03 |
| TD-CLI-08 | CLI | baixa | `limits` transforma unidade ambígua em exata e omite itens do kb | X "5 MB" → 5242880 B | T43 |
| TD-KB-01 | Base de conhecimento | alta | 162 itens `nao-verificavel`, 351 `parcial`; leitura bloqueada (HN, Reddit, X, LinkedIn, Product Hunt) | `ad.py kb list --confidence muito-baixa` | T54, T61 |
| TD-KB-02 | Base de conhecimento | alta | Rótulos inflam a evidência: 74 itens oficial/código-aberto sem fonte A, 27 `alta` sem fonte A, 11 só com fonte D, 122 sem fonte | sim-dani P8, sim-paulo | T51 |
| TD-KB-03 | Base de conhecimento | alta | Itens que se contradizem, sem `superseded_by` | ver T52 | T50, T52 |
| TD-KB-04 | Base de conhecimento | média | `verified_on` idêntico (2026-12-03) em todos os itens; 645/671 fontes lidas só por trechos | `kb stale` e `doctor` nunca disparam | T50 |
| TD-KB-05 | Base de conhecimento | média | ~1.050 itens sem verificação adversarial (opinião, estimativa, extensão e itens fora das 184 centrais) | docs/pesquisa/verificacao-adversarial.json | T53 |
| TD-KB-07 | Base de conhecimento | média | Reddit/X/Product Hunt bloqueiam leitura automática (403/JS) | verificadores V07, V13, V22 usaram Tavily/snapshots | T54 |
| TD-KB-08 | Base de conhecimento | baixa | Cobertura do manual ligada por curadores, sem amostragem independente | `coverage.json` | T55 |
| TD-KB-10 | Base de conhecimento | média | Geradores da base fora do repositório (caminhos absolutos) | `C:\Users\kluse\Agent-Skills\.research\ad-agent-skill\gen` | T01 |
| TD-RES-01 | Pesquisa | média | Dossiê `em-curso`: crítico incompleto (2 tentativas estouraram contexto), nós anteriores às correções, critérios do brief reabertos | docs/pesquisa/dossie.md | T60, T62 |
| TD-RES-02 | Pesquisa | alta | Texto exato/datado e escopo da regra do HN sobre IA não lido integralmente na página viva | critico-b lacuna 1 | T41, T54, T61 |
| TD-RES-03 | Pesquisa | alta | Brasil: regras completas de r/brdev/TabNews, comunidades, newsletters e eventos; números globais/US$ | critico-b lacuna 3 | T44, T61 |
| TD-RES-04 | Pesquisa | média | Conformidade: LGPD art. 9, legítimo interesse, ANPD/UTM, #publi do próprio projeto, FTC/GDPR, direito autoral de foto | `compliance` (itens "não lido") | T45, T46 |
| TD-RES-05 | Pesquisa | alta | Expectativas só para HN e Product Hunt; sem taxa-base/viés de sobrevivência; números de fornecedores não validados para PT-BR | critico-b lacunas 4, 5, 7 | T42, T61 |
| TD-DOC-01 | Docs | baixa | Números digitados no README podem divergir dos dados | já divergiu uma vez (1.175 × 1.242) | T02 |
| TD-DOC-02 | Docs | média | Falta arquitetura e protocolo de verificação documentados | — | T72 |
| TD-DOC-03 | Docs | baixa | Exemplos idênticos às personas de teste; `show-hn-title.txt` é um título pronto | sim-marina M10 | T70 |
| TD-DOC-04 | Docs | baixa | SKILL.md não menciona `./.env` e `~/.secrets` | sim-marina B5 | T73 |
| TD-DOC-05 | Docs | baixa | Instalação em outras raízes de skills não testada | — | T83 |
| TD-I18N-01 | Idioma | média | Saída e léxico só em português; `lint` assume LinkedIn | sim-paulo | T71 |
| TD-CI-01 | CI e release | média | CI verde no primeiro push (4/4 combinações); o fluxo de PR com checks obrigatórios (`build`, `CodeQL`) ainda não foi exercitado por um PR de código | o PR que registrou o lançamento é o primeiro | T80 |
| TD-CI-02 | CI e release | baixa | Suíte de ~20 s; sem matriz 3.11/3.13/macOS | — | T81 |
| TD-CI-03 | CI e release | média | release-please: GITHUB_TOKEN não dispara CI no PR de release | comentário do workflow | T82 |
| TD-CI-04 | CI e release | baixa | Pontuação do Scorecard desconhecida; checks obrigatórios `build`/`CodeQL` | — | T82 |
| TD-GOV-01 | CI e release | baixa | Discussions/tópicos/About/idioma dos issues | — | T84 |

## 4. Plano em DAG

### 4.1 Níveis de modelo (campo `tier`)

- **S**: modelo pequeno/barato: tarefa mecânica, critérios objetivos, nenhuma decisão de evidência
- **M**: modelo médio: julgamento moderado, mudança em vários arquivos, testes novos
- **L**: modelo forte: decisão de evidência, arquitetura ou texto sensível (legal, reputacional)
- **H**: humano: chaves, contas, decisões jurídicas/éticas ou de produto

Esforço: **P** < 1 h · **M** 1–3 h · **G** > 3 h (referência para um agente com o contexto da tarefa).

### 4.2 Grafo

```mermaid
graph LR
  T01["T01 · Declarar `data/*.json` como fonte de v"]
  T02("T02 · Teste de deriva README ↔ dados (contag")
  T03("T03 · Cosméticos de CLI e mensagens (um PR ú")
  T04("T04 · Números no formato brasileiro nos argu")
  T05("T05 · Detectar encoding da entrada (UTF-16/B")
  T10["T10 · Regras derivadas do estudo do LinkedIn"]
  T11("T11 · `--kind thread`: contagem nativa por p")
  T12["T12 · Blueprints v2: regex com `\b`, benchma"]
  T13["T13 · Semântica do veredito e ressalvas de i"]
  T20["T20 · `image-check` v2: HEIC/AVIF, orientaçã"]
  T21("T21 · Specs oficiais de vídeo e imagem do Li")
  T22["T22 · `strip-gps` v2: PNG/WebP, HEIC com ori"]
  T23["T23 · Trava anti-fotorrealismo v2 (pessoas, "]
  T24["T24 · `image-prompt` v2: casos incoerentes e"]
  T25["T25 · Gerador de `.tape` (VHS) v2"]
  T26("T26 · Guias de captura por setor, HEIC e aut")
  T27(("T27 · Teste real de `generate` com chave vál"))
  T30["T30 · Detecção e máscara de segredos v3"]
  T31("T31 · Matriz 'nenhum comando imprime segredo")
  T40{{"T40 · `where` v2: plano completo, pesos docu"}}
  T41["T41 · Matriz 'IA no texto' por canal (proibi"]
  T42["T42 · `expect` v2: orçamento, seguidores por"]
  T43("T43 · `limits` v2: unidades ambíguas, valore")
  T44{{"T44 · Catálogo de canais v2: ecossistemas, B"}}
  T45{{"T45 · Backlog de conformidade (LGPD art. 9, "}}
  T46(("T46 · Revisão jurídica humana dos textos de "))
  T50["T50 · Esquema: `supersedes`/`superseded_by`,"]
  T51("T51 · Invariantes de evidência no `check_ski")
  T52["T52 · Resolver as contradições entre itens ("]
  T53("T53 · Verificação adversarial, rodada 2: ite")
  T54["T54 · Fontes críticas lidas por rotas altern"]
  T55("T55 · Amostragem de cobertura do manual de o")
  T60["T60 · Reconciliar o dossiê com a base e a ma"]
  T61{{"T61 · Rodada 5 da pesquisa: lacunas de prior"}}
  T62["T62 · Crítico independente completo e fecham"]
  T70("T70 · Exemplos independentes das personas de")
  T71["T71 · Saída e regras em inglês (`--output-la"]
  T72("T72 · `docs/ARQUITETURA.md` e `docs/COMO-VER")
  T73("T73 · SKILL.md: manutenção contínua e leitur")
  T80("T80 · Validar o fluxo de PR com checks obrig")
  T81("T81 · Matriz de versões e tempo da suíte")
  T82("T82 · Validar release-please, rulesets, push")
  T83("T83 · Instalação nas raízes de skills (Claud")
  T84(("T84 · Repositório: Discussions, tópicos, Abo"))
  T01 --> T12
  T10 --> T13
  T01 --> T21
  T20 --> T22
  T23 --> T24
  T01 --> T26
  T24 --> T27
  T30 --> T31
  T01 --> T40
  T40 --> T41
  T54 --> T41
  T04 --> T42
  T01 --> T43
  T21 --> T43
  T01 --> T44
  T50 --> T44
  T01 --> T45
  T50 --> T45
  T45 --> T46
  T01 --> T50
  T50 --> T51
  T50 --> T52
  T50 --> T53
  T51 --> T53
  T50 --> T54
  T01 --> T55
  T52 --> T60
  T54 --> T60
  T54 --> T61
  T44 --> T61
  T60 --> T62
  T61 --> T62
  T10 --> T71
  T01 --> T72
  T11 --> T73
  T80 --> T81
  T80 --> T82
  T80 --> T83
  T82 --> T84
```

Formas: `( )` pequeno · `[ ]` médio · `{{ }}` forte · `(( ))` humano.

### 4.3 Ondas (tudo na mesma onda pode rodar em paralelo)

| Onda | Tarefas | Observação |
|---|---|---|
| 0 | T01, T02, T03, T04, T05, T10, T11, T20, T23, T25, T30, T70, T80 | sem dependências: comece por aqui, em paralelo, uma branch por tarefa |
| 1 | T12, T13, T21, T22, T24, T26, T31, T40, T42, T50, T55, T71, T72, T73, T81, T82, T83 | depende de tarefas das ondas anteriores |
| 2 | T27, T43, T44, T45, T51, T52, T54, T84 | depende de tarefas das ondas anteriores |
| 3 | T41, T46, T53, T60, T61 | depende de tarefas das ondas anteriores |
| 4 | T62 | depende de tarefas das ondas anteriores |

### 4.4 Divisão por tipo de executor

- **S** (modelo pequeno/barato): T02, T03, T04, T05, T11, T21, T26, T31, T43, T51, T53, T55, T70, T72, T73, T80, T81, T82, T83
- **M** (modelo médio): T01, T10, T12, T13, T20, T22, T23, T24, T25, T30, T41, T42, T50, T52, T54, T60, T62, T71
- **L** (modelo forte): T40, T44, T45, T61
- **H** (humano): T27, T46, T84

### 4.5 Protocolo para quem executar (vale para qualquer modelo)

1. Leia `AGENTS.md` e `CONTRIBUTING.md`; rode `python scripts/check_skill.py` e `python -m unittest discover -s tests` **antes** de começar (devem passar).
2. Uma tarefa = uma branch `<tipo>/<slug>` = um PR com título Convencional (`fix(lint): …`). Nunca commit direto em `main`; sincronize por **merge**, nunca rebase.
3. **Nunca invente número.** Todo fato novo cita fonte primária, tipo (`oficial`, `codigo-aberto`, `estudo-*`, `estimativa-de-fornecedor`, `opiniao`, `pratica`, `inferencia`), confiança honesta e `verified_on`; fonte única de nível D ⇒ `baixa`.
4. Cada mudança de comportamento leva teste (regressão que falha sem a correção). Não afrouxe teste para passar.
5. Dados: edite `data/*.json` diretamente (T01 documenta); rode `check_skill.py`. Não imprima nem grave chaves; use chaves falsas montadas em tempo de execução nos testes.
6. Tarefas de pesquisa/verificação: leia a fonte primária você mesmo (`urllib` primeiro; ferramentas de busca só quando houver bloqueio), cite trecho literal ≤ 200 caracteres, distinga `confirmada`/`parcial`/`refutada`/`nao-verificavel` e **nunca** confirme por memória.
7. Ao terminar, atualize a seção "Limitações conhecidas" da `SKILL.md` e marque a tarefa aqui (ou em `tarefas.dag.json`).

## 5. Tarefas

### T01 · Declarar `data/*.json` como fonte de verdade e documentar o fluxo de edição de dados

- **Área:** Fundação · **Tier:** M · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-KB-10
- **Escopo:** `CONTRIBUTING.md`, `AGENTS.md`, `docs/pesquisa/README.md`
- **Fazer:** Os geradores usados na v0.1 (módulos `kb_*.py`, `gen_*.py`) NÃO estão no repositório (caminhos absolutos do Windows; arquivo local em `C:\Users\kluse\Agent-Skills\.research\ad-agent-skill`). A partir de agora os JSON são editados diretamente. Documente: como editar um item de `kb.json`, como citar fonte nova em `sources.json`, como atualizar `coverage.json`, e o que o `check_skill.py` valida.
- **Aceite:**
  - CONTRIBUTING.md explica o passo a passo com um exemplo real (corrigir 1 item)
  - `docs/pesquisa/README.md` descreve cada arquivo (dossiê, críticos, verificação) e onde está o arquivo local
  - `python scripts/check_skill.py` PASS
- **Verificar:** `python scripts/check_skill.py`; `python -m unittest tests.test_data_integrity`

### T02 · Teste de deriva README ↔ dados (contagens geradas, não digitadas)

- **Área:** Fundação · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-DOC-01
- **Escopo:** `tests/test_documented_commands.py`, `scripts/adlib/cli.py (doctor)`, `README.md`
- **Fazer:** O README traz números digitados (1.242 itens, 671 fontes, 213 de nível A, 46 corrigidas…). Crie `ad.py kb stats` (ou reaproveite `doctor`) que imprime as contagens e um teste que compara com o README.
- **Aceite:**
  - `ad.py kb stats --json` devolve itens, fontes por nível, vereditos e verificações
  - teste falha se o README divergir dos dados
  - README atualizado
- **Verificar:** `python -m unittest tests.test_documented_commands`; `python scripts/ad.py kb stats`

### T03 · Cosméticos de CLI e mensagens (um PR único, sem mudar comportamento)

- **Área:** Fundação · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-CLI-07
- **Escopo:** `scripts/adlib/cli.py`, `scripts/adlib/planner.py`, `scripts/adlib/imagecheck.py`, `data/*.json (textos)`
- **Fazer:** (1) `checklist`: trocar `[x]` (falha) e `[ok]` por `[falhou]`/`[ok]` e não imprimir o checklist de post em `--kind comment`; (2) gramática "em o LinkedIn", "não é aceito para gif em o X"; (3) plano repete "X — X:"; (4) "−25%" (where) × "≈24%" (lint) para o mesmo efeito; (5) `--min-severity error` imprime "AJUSTAR (1 avisos)" ao lado de "Nenhum achado"; (6) `lint --kind banana` cai no usage em inglês do argparse; (7) `strip-gps` imprime "orientação mantida: None"; (8) linha vazia "gif:" em `limits linkedin`.
- **Aceite:**
  - cada item acima tem um teste de regressão de 1 linha
  - nenhuma saída muda além do texto citado
- **Verificar:** `python -m unittest discover -s tests`

### T04 · Números no formato brasileiro nos argumentos (3.200, 0,01, 1%)

- **Área:** Fundação · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-CLI-01
- **Escopo:** `scripts/adlib/cli.py`, `scripts/adlib/planner.py`, `scripts/adlib/expect.py`, `tests/test_cli_e2e.py`
- **Fazer:** `--followers linkedin=3.200` hoje vira 3; `--budget 1.500` vira US$ 1,5; `--ctr 0,01` e `--ctr 1%` caem no argparse cru. Aceite `.` como milhar e `,` como decimal em PT, `%` como fração, e erro claro (`Erro: … — Solução:`) quando for ambíguo.
- **Aceite:**
  - `where --followers linkedin=3.200` usa 3200
  - `expect --ctr 1%` equivale a 0.01 e `--ctr 0,01` também
  - entrada ambígua (`1.5`) gera erro com a sugestão
- **Verificar:** `python -m unittest tests.test_planner tests.test_expect tests.test_cli_e2e`

### T05 · Detectar encoding da entrada (UTF-16/BOM, cp1252) em vez de `errors="replace"`

- **Área:** Fundação · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-CLI-06
- **Escopo:** `scripts/adlib/cli.py (read_input)`, `scripts/adlib/imageprompt.py`, `scripts/adlib/planner.py`
- **Fazer:** PowerShell 5.1 grava `>` em UTF-16: `lint` devolve APROVADO em 82 caracteres de lixo; cp1252 vira `cobran�as`. Detecte BOM UTF-16/UTF-8, tente cp1252 só com aviso, e recuse arquivo binário.
- **Aceite:**
  - arquivo UTF-16 com BOM é lido corretamente
  - arquivo inválido → `Erro:` claro (exit 2)
  - `generate --prompt-file` e `where --profile` usam a mesma função
- **Verificar:** `python -m unittest tests.test_cli_e2e`

### T10 · Regras derivadas do estudo do LinkedIn só valem onde foram medidas

- **Área:** Linter · **Tier:** M · **Esforço:** M · **Onda:** 0 · **Depende de:** — · **Débito:** TD-LINT-03, TD-LINT-04
- **Escopo:** `scripts/adlib/lint.py`, `data/checklist.json`, `data/lint_config.json`, `tests/test_lint.py`
- **Fazer:** `hook.question`, `hook.number`, `voice.first_person`, `fold.*` e o item 1 do checklist ("dobra") usam números da Flypost/AuthoredUp e hoje disparam em X, Bluesky, Threads e HN (`hook.question` em tweet que abre com afirmação e TERMINA com pergunta; INFO `hook.number` em todo post fora do LinkedIn; checklist #1 `[ok]` em X). Gate por plataforma e avalie a PRIMEIRA cláusula, não o parágrafo.
- **Aceite:**
  - o tweet "I'm after feedback, not applause: … what should…?" não gera `hook.question`
  - item 1 do checklist vira `n/a` fora do LinkedIn
  - testes dourados PT e EN para as 6 plataformas
- **Verificar:** `python -m unittest tests.test_lint`

### T11 · `--kind thread`: contagem nativa por post e documentação dos separadores

- **Área:** Linter · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-LINT-02
- **Escopo:** `scripts/adlib/lint.py`, `scripts/adlib/cli.py`, `SKILL.md`, `tests/test_lint.py`
- **Fazer:** A v0.1 já valida cada post da thread (separadores `---`, `***`, `===` ou numeração `1/`, `2.`, `3)`), mas a saída não mostra a contagem nativa ("X 193/280") que a SKILL.md promete "em cada uma". Imprima por post e no cabeçalho para todas as redes e documente os separadores.
- **Aceite:**
  - `lint --kind thread` imprime `post 1: 193/280 (peso do X)` etc.
  - SKILL.md lista os separadores aceitos
  - teste com thread de 5 posts em X, Threads e Bluesky
- **Verificar:** `python -m unittest tests.test_lint tests.test_documented_commands`

### T12 · Blueprints v2: regex com `\b`, benchmark com n pequeno e novo molde `case-cliente`

- **Área:** Linter · **Tier:** M · **Esforço:** M · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-LINT-05
- **Escopo:** `data/blueprints.json`, `scripts/adlib/lint.py`, `tests/test_lint.py`
- **Fazer:** (1) `saveable.decision_rule` (`se |quando |…`) casa "base de": use `\b`; (2) `benchmark` pede p50/p99/máx. e dá AVISO com "mediana de 3 execuções": aceite mín/mediana/máx quando n < 30; (3) falta molde para case de cliente (número antes/depois, método de contagem, autorização do cliente, o que mais mudou, limite); (4) o INFO de limites passa com "não prova" mas não com "trate como ponto de partida": use lista de sinônimos.
- **Aceite:**
  - novo molde aparece em `ad.py blueprint`
  - `lint --text "Fase 5 da base de classe." --blueprint saveable` deixa de aprovar
  - teste dourado com benchmark n=3
- **Verificar:** `python scripts/ad.py blueprint case-cliente`; `python -m unittest tests.test_lint tests.test_planner`

### T13 · Semântica do veredito e ressalvas de idioma

- **Área:** Linter · **Tier:** M · **Esforço:** P · **Onda:** 1 · **Depende de:** T10 · **Débito:** TD-LINT-06, TD-LINT-08, TD-LINT-10
- **Escopo:** `scripts/adlib/cli.py`, `scripts/adlib/lint.py`, `data/checklist.json`, `data/lexicon.json`
- **Fazer:** "APROVADO" é lido como "pronto": mostre "sem achados de forma" + rodapé fixo "não verifica fatos, autoria nem detectores". Renomeie o item 3 do checklist ("Filtro anti-IA"). Marque `ai.negative_parallelism` e `ai.dramatic_closer` como adaptados do inglês (só `ai.staged_opener` tem a nota). `ai.accumulation` cita ACL 2025 (inglês, 5 avaliadores; não-experts ficam perto do acaso): acrescente a ressalva. Em HN, sinalize emoji e "Check it out!".
- **Aceite:**
  - rodapé presente em texto e em `--json` (`footer`)
  - nenhuma mensagem sugere detecção de IA
  - teste de HN com 🚀
- **Verificar:** `python -m unittest tests.test_lint tests.test_cli_e2e`

### T20 · `image-check` v2: HEIC/AVIF, orientação EXIF, PDF fora de spec e integridade de PNG

- **Área:** Imagens · **Tier:** M · **Esforço:** M · **Onda:** 0 · **Depende de:** — · **Débito:** TD-IMG-01
- **Escopo:** `scripts/adlib/imageparse.py`, `scripts/adlib/imagecheck.py`, `tests/test_imageparse.py`, `tests/test_imagecheck.py`
- **Fazer:** (1) `ftyp` com marca heic/heif/avif é lido como MP4 e APROVADO: detecte a marca e mande converter para JPEG; (2) a EXIF Orientation não entra na proporção (foto de iPhone 4032×3024 com Orientation=6 aparece como 4:3); (3) PDF em Bluesky/X/Threads é APROVADO (sem spec de documento = erro `format.accepted`); (4) IDAT corrompido, CRC ruim e bytes após IEND (risco aCropalypse) são APROVADOS: valide CRC/zlib/trailing; (5) rodapé fixo "não inspeciona pixels (segredos, CPF, chave Pix, nomes)"; (6) rotule "sem corte" como não oficial.
- **Aceite:**
  - 5 arquivos sintéticos (HEIC, JPEG girado, PDF, PNG com CRC ruim, PNG com sobra) têm veredito correto
  - nenhuma dependência nova
  - testes dos parsers continuam verdes
- **Verificar:** `python -m unittest tests.test_imageparse tests.test_imagecheck tests.test_mediaparse`

### T21 · Specs oficiais de vídeo e imagem do LinkedIn em `platforms.json`, `limits` e `image-check`

- **Área:** Imagens · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-IMG-01
- **Escopo:** `data/platforms.json`, `scripts/adlib/imagecheck.py`, `scripts/adlib/cli.py`
- **Fazer:** A base tem (item `med.linkedin.video`, alta): MP4, 3 s–10 min no app (15 min no desktop), 75 KB–5 GB, 256×144–4096×2304, razão 1:2,4–2,4:1, 10–60 fps. Hoje `limits linkedin` e `image-check` só conferem largura ≥256 px, 600 s e peso: um vídeo 4200×400 a 5 fps de 2 s é APROVADO. Leve a spec inteira, com `evidence` apontando o item. Marque tamanhos "recomendados" (1080×1350, 1200×627…) como convenção da skill.
- **Aceite:**
  - `image-check demo-bad.mp4 --platform linkedin --asset video` (4200×400, 5 fps, 2 s) reprova com 4 erros
  - `limits linkedin` mostra a faixa de resolução e de razão
  - testes
- **Verificar:** `python -m unittest tests.test_imagecheck tests.test_data_integrity`

### T22 · `strip-gps` v2: PNG/WebP, HEIC com orientação e política C2PA

- **Área:** Imagens · **Tier:** M · **Esforço:** M · **Onda:** 1 · **Depende de:** T20 · **Débito:** TD-SEC-05, TD-IMG-01
- **Escopo:** `scripts/adlib/imagestrip.py`, `scripts/adlib/imagecheck.py`, `tests/test_imagestrip.py`, `references/imagens.md`
- **Fazer:** `image-check` manda rodar `strip-gps` para GPS em PNG, mas o comando só aceita JPEG (`Erro: o arquivo não é um JPEG`). Suporte `eXIf`/XMP em PNG e WebP; HEIC → erro com instrução de exportar como JPEG. Verifique se a limpeza de EXIF/XMP apaga o manifesto C2PA (JUMBF/APP11) e decida: preservar (padrão) ou avisar. O crítico da pesquisa levantou o risco.
- **Aceite:**
  - `image-check` e `strip-gps` dão o mesmo conselho
  - teste com PNG contendo eXIf com GPS
  - decisão sobre C2PA documentada em `references/imagens.md` com fonte
- **Verificar:** `python -m unittest tests.test_imagestrip`

### T23 · Trava anti-fotorrealismo v2 (pessoas, equipe, retrato, "foto minha") em PT e EN

- **Área:** Imagens · **Tier:** M · **Esforço:** M · **Onda:** 0 · **Depende de:** — · **Débito:** TD-IMG-02
- **Escopo:** `data/assets.json (photoreal_guard)`, `scripts/adlib/imageprompt.py`, `tests/test_imageprompt.py`
- **Fazer:** A trava é regex e deixa passar, com exit 0: "foto minha para o post de apresentação, mulher de 38 anos, sorrindo", "gere uma foto minha com IA", "foto de uma equipe feliz de banco de imagem", "uma equipe feliz de 5 pessoas sorrindo em um escritório moderno", "imagem realista de uma pessoa programando", "photo of a happy team", "a cinematic shot of a developer … DSLR". Cubra pessoa/equipe/retrato/selfie/avatar/"foto de|minha"/DSLR/cinematic. `image-prompt` também deve avisar (hoje só `generate` bloqueia) e NUNCA ecoar o pedido como headline ou alt. Remova `seedream` do `--help` ou suporte a família.
- **Aceite:**
  - os 7 prompts acima são bloqueados por `generate` e geram aviso em `image-prompt`
  - prompts de card/diagrama estilizado continuam passando (golden tests dos dois lados)
  - `--allow-photoreal` continua sendo o único bypass
- **Verificar:** `python -m unittest tests.test_imageprompt tests.test_cli_e2e`

### T24 · `image-prompt` v2: casos incoerentes e paleta da marca

- **Área:** Imagens · **Tier:** M · **Esforço:** P · **Onda:** 1 · **Depende de:** T23 · **Débito:** TD-IMG-02
- **Escopo:** `scripts/adlib/imageprompt.py`, `data/assets.json`, `tests/test_imageprompt.py`
- **Fazer:** (1) `--type cover` sem `--text` gera "headline … exactly as quoted: (a text-free image …)"; (2) `stat-card` com dois `--text` numéricos pede "one very large number" e exclui "extra numbers"; (3) paleta padrão não pergunta a da marca (avisar e pedir `--palette`); (4) `alt_text_draft` com 127 caracteres viola o "<120" da própria skill; (5) famílias `positive-only` nunca com negação (já testado: manter).
- **Aceite:**
  - cada caso acima tem teste
  - alt do rascunho ≤ 120
  - prompt de cover sem texto é coerente
- **Verificar:** `python -m unittest tests.test_imageprompt`

### T25 · Gerador de `.tape` (VHS) v2

- **Área:** Imagens · **Tier:** M · **Esforço:** M · **Onda:** 0 · **Depende de:** — · **Débito:** TD-IMG-03
- **Escopo:** `scripts/adlib/imageprompt.py (_tape)`, `data/assets.json (tape)`, `tests/test_imageprompt.py`
- **Fazer:** O gerador põe `Sleep 2s` fixo entre comandos: `cargo install` compila por muito mais e o 2º comando é digitado com o 1º rodando. Acrescente bloco `Hide … Show` para a instalação, pausa por comando (`--pause`), aviso de comando longo, tamanho coerente com a saída (1080×1350 com fonte 41 dá ~40 colunas) e `--size`. Confirme na documentação oficial do VHS a existência e a sintaxe de `Wait` antes de usá-lo.
- **Aceite:**
  - `capture terminal-demo --commands 'cargo install x; x demo'` gera `.tape` com Hide/Show e pausas configuráveis
  - sintaxe validada contra o README do VHS (citar versão)
  - testes
- **Verificar:** `python -m unittest tests.test_imageprompt`

### T26 · Guias de captura por setor, HEIC e autoria da foto

- **Área:** Imagens · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-IMG-04
- **Escopo:** `data/assets.json (capture)`, `references/imagens.md`, `tests/test_imageprompt.py`
- **Fazer:** Acrescente aos guias: campos a cobrir em prints de Pix (CPF/CNPJ, nome do pagador, chave Pix, endToEndId, QR/copia e cola), `DATABASE_URL`/DSN e e-mails; rotular "dados fictícios"; iPhone grava HEIC (exportar como JPEG); "consentimento escrito" não se aplica à foto da própria pessoa, mas à de terceiros; direito autoral do fotógrafo (não verificado: marcar). Cite a fonte de cada afirmação legal.
- **Aceite:**
  - `capture product-screenshot` lista os campos de Pix e DSN
  - `capture person-photo` separa autora × terceiros e cita HEIC
- **Verificar:** `python scripts/ad.py capture product-screenshot`; `python -m unittest tests.test_imageprompt`

### T27 · Teste real de `generate` com chave válida (custo mínimo)

- **Área:** Imagens · **Tier:** H · **Esforço:** P · **Onda:** 2 · **Depende de:** T24 · **Débito:** TD-IMG-05
- **Escopo:** `(nenhum arquivo; registrar resultado em docs/DEBITO_TECNICO.md)`
- **Fazer:** Na validação da v0.1 a chave de `~/.secrets` devolveu 401 ("User not found"), então só o caminho de erro foi exercitado contra a API real. Com chave válida e saldo > US$ 1: `ad.py generate --account`, `--list-models`, uma imagem barata (ex.: `google/gemini-3.1-flash-image`) com `image-check`, e registre custo e latência.
- **Aceite:**
  - `--account` mostra saldo mascarado
  - arquivo gerado passa em `image-check --platform linkedin`
  - custo registrado em `usage.cost`
- **Verificar:** `python scripts/ad.py generate --account`; `python scripts/ad.py generate --prompt-file p.txt --platform linkedin --out out/capa.png`

### T30 · Detecção e máscara de segredos v3

- **Área:** Segurança · **Tier:** M · **Esforço:** M · **Onda:** 0 · **Depende de:** — · **Débito:** TD-SEC-01
- **Escopo:** `data/lexicon.json (secrets)`, `scripts/adlib/lint.py`, `scripts/adlib/cli.py`, `tests/test_lint.py`
- **Fazer:** A v0.1 mascara a saída de todos os comandos e recusa segredo em `generate`/`capture`, e cobre sk-, gh*_, glpat-, hf_, sk_live_, npm_, AKIA/ASIA, SG., xox, AIza, tvly-, JWT, Bearer, `api_key=…` e senha em URL. Falta: segredo dividido em duas linhas, zero-width space, `%2D`, prefixo colado (`abcsk-or-v1-…`), hex longo (48) sem prefixo perto de KEY/TOKEN, e falso positivo em placeholder (`sk-or-v1-xxxxxxxx`).
- **Aceite:**
  - os 6 casos acima têm teste (positivo e negativo)
  - a máscara nunca imprime mais de 4 caracteres do valor
- **Verificar:** `python -m unittest tests.test_lint tests.test_cli_e2e`

### T31 · Matriz "nenhum comando imprime segredo" (comando × argumento) no CI

- **Área:** Segurança · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T30 · **Débito:** TD-SEC-01
- **Escopo:** `tests/test_cli_e2e.py`
- **Fazer:** Gere o teste a partir de `ad.py --help`: para cada subcomando e cada opção de texto, passe uma chave falsa e confirme ausência em stdout/stderr e em arquivos gravados.
- **Aceite:**
  - ≥ 80 combinações
  - falha se um subcomando novo ecoar o valor
- **Verificar:** `python -m unittest tests.test_cli_e2e`

### T40 · `where` v2: plano completo, pesos documentados e perfil que pergunta

- **Área:** Planner · **Tier:** L · **Esforço:** G · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-PLAN-01
- **Escopo:** `scripts/adlib/planner.py`, `data/channels.json`, `tests/test_planner.py`, `SKILL.md`
- **Fazer:** (1) o plano corta em 5 canais (`[:5]`) e omite LinkedIn/Bluesky/Threads mesmo ranqueados; ordene todos os não evitados ou diga que não ordena; (2) `launch_order` e passos do plano discordam; (3) `docs-site` (não é canal) sai PRINCIPAL #1: vire pré-requisito; (4) seguidores/horas/orçamento têm limiares sem fonte (5 mil: +1; <200: −0,8; orçamento só zero × não zero): documente como heurística e compare orçamento com os mínimos da base (`paid.*`: LinkedIn US$ 10/dia; Reddit ≥ US$ 100/dia); (5) valide nomes de rede em `--followers` (`linkdin=900` é aceito); (6) imprima `pros`/`avoid_when` (hoje só `--json`) e AVALIE `avoid_when` perguntando (ex.: "o projeto é auto-hospedável?" para r/selfhosted); (7) perfil vazio imprime ranking completo: pergunte antes; (8) para B2B não dev pergunte quem compra e se há base orgânica; Ads só depois de medir o orgânico mesmo quando o score o põe no topo; (9) `risks[:3]` esconde risco de alta volatilidade (restrição a Show HN em 2026, "pedir votos é proibido"); (10) "pontuação 94/100" e rodapé "regras verificadas" vs `fit_basis` ("inferência, confiança baixa"): troque por faixa rotulada; (11) texto só do Brasil em perfil global.
- **Aceite:**
  - os 11 itens têm teste
  - persona Marina (OSS BR), Carlos (SaaS B2B) e Paulo (EN global) produzem planos sem os defeitos relatados
  - nenhum "/100" sem rótulo de inferência
- **Verificar:** `python -m unittest tests.test_planner tests.test_examples`; `python scripts/ad.py where --profile examples/profile-b2b-saas.json`

### T41 · Matriz "IA no texto" por canal (proibida / tolerada / não verificada, com fonte e data)

- **Área:** Planner · **Tier:** M · **Esforço:** M · **Onda:** 3 · **Depende de:** T40, T54 · **Débito:** TD-PLAN-03, TD-RES-02
- **Escopo:** `data/channels.json`, `scripts/adlib/planner.py`, `SKILL.md`
- **Fazer:** O crítico da pesquisa (lacuna alta) pede que o planner diga, por canal, se texto gerado ou editado por IA é permitido: HN (diretrizes: proibido; escopo comentários × Show HN a confirmar na página viva), Lobsters, TabNews, subreddits, Product Hunt, LinkedIn, X, Threads, Bluesky. Onde proibido ou não verificado, o agente entrega roteiro e revisão, não texto.
- **Aceite:**
  - cada canal tem `ai_text` ∈ {proibida, tolerada, nao-verificada} com `kb` e data
  - `where` imprime a coluna
  - SKILL.md remete à coluna
- **Verificar:** `python -m unittest tests.test_planner tests.test_data_integrity`

### T42 · `expect` v2: orçamento, seguidores por rede e cenários de verdade

- **Área:** Planner · **Tier:** M · **Esforço:** M · **Onda:** 1 · **Depende de:** T04 · **Débito:** TD-EXP-01, TD-RES-05
- **Escopo:** `scripts/adlib/expect.py`, `data/benchmarks.json`, `tests/test_expect.py`, `SKILL.md`
- **Fazer:** (1) falta `--budget` (US$ 500 → 23–89 cliques e ~1,3 lead na mediana de CPL US$ 376, p75 658, p90 1.340, segundo `paid.linkedin.cpl-benchmarks-q31c`; hoje imprime "US$ 75–300 (mediana 292)"); (2) `--followers` é global (usa 2000 para tudo): aceite `canal=N`; (3) a SKILL.md promete pessimista/base/otimista, mas `expect --channel show-hn` não imprime cenários e o funil com taxas do usuário imprime 3 linhas idênticas; (4) "princípios" repetidos em toda chamada; (5) faixas por seguidores do LinkedIn são fonte nível D e iguais para 1.000 e 4.999; (6) rotule "base global/anglófona; não validada para PT-BR nem para devs brasileiros"; (7) canais sem base verificável (LinkedIn pequeno, X, Threads, Bluesky, Reddit) devem dizer "sem base verificada".
- **Aceite:**
  - `expect --channel linkedin-ads --budget 500` imprime cliques/leads por percentil com a fonte
  - cenários só quando há 3 valores distintos
  - rótulo de base em toda faixa
- **Verificar:** `python -m unittest tests.test_expect`

### T43 · `limits` v2: unidades ambíguas, valores inferidos e itens faltantes

- **Área:** Planner · **Tier:** S · **Esforço:** P · **Onda:** 2 · **Depende de:** T01, T21 · **Débito:** TD-IMG-01, TD-CLI-08
- **Escopo:** `scripts/adlib/cli.py`, `data/platforms.json`
- **Fazer:** Unidade ambígua vira exata (X "5 MB" → 5242880; "512 MB" → 536870912; Threads 8 MB → 8388608): mostre "5 MB (unidade indefinida; mire < 5.000.000 B)". Rotule valores inferidos pela skill. Acrescente o 4000×4000 do Bluesky, o texto anexo de 10.000 caracteres do Threads, e marque mp4/mov do X e os pixels "recomendados" de Threads/Bluesky como não verificados.
- **Aceite:**
  - `limits x`/`threads`/`bluesky` mostram os itens acima
  - `kb show med.bluesky.image` e `limits` concordam
- **Verificar:** `python scripts/ad.py limits bluesky`; `python -m unittest tests.test_data_integrity`

### T44 · Catálogo de canais v2: ecossistemas, B2B não dev, agentes de IA e Brasil

- **Área:** Canais · **Tier:** L · **Esforço:** G · **Onda:** 2 · **Depende de:** T01, T50 · **Débito:** TD-PLAN-02, TD-RES-03
- **Escopo:** `data/channels.json`, `data/kb.json`, `data/sources.json`, `tests/test_planner.py`
- **Fazer:** Pesquisar e verificar (regra lida na fonte, confiança, data): Rust/Postgres (r/rust, This Week in Rust, Postgres Weekly, r/PostgreSQL, métricas do crates.io); comunidades de agentes de IA (r/ClaudeAI, r/cursor, r/ChatGPTCoding, MCP, Discord); B2B não dev (Google Ads: a base já tem `paid.google-search.metadata-b2b-2025-q31c`, newsletters e comunidades de finanças, parcerias com ERP/contadores); Brasil (Bluesky BR, Discord/Telegram/WhatsApp, Dev.to/Hashnode em PT, eventos além do TDC, regras completas do r/brdev). Cada canal com `fit` justificado, `ai_text` e `avoid_when`.
- **Aceite:**
  - ≥ 12 canais novos, cada um com ≥ 1 item de kb de fonte A/B
  - `where` para as 3 personas inclui canais do seu ecossistema
  - `expect --channel google-ads` existe
- **Verificar:** `python -m unittest tests.test_data_integrity tests.test_planner`

### T45 · Backlog de conformidade (LGPD art. 9, legítimo interesse, ANPD/UTM, #publi, FTC/GDPR)

- **Área:** Canais · **Tier:** L · **Esforço:** G · **Onda:** 2 · **Depende de:** T01, T50 · **Débito:** TD-CLI-03, TD-RES-04
- **Escopo:** `data/kb.json`, `scripts/adlib/cli.py (compliance)`, `tests/test_cli_e2e.py`
- **Fazer:** Não lidos na v0.1: LGPD art. 9 e art. 7º IX (legítimo interesse), guia da ANPD de cookies/rastreadores (UTM), direito autoral de foto, rótulo "Promovido" do LinkedIn, #publi para o PRÓPRIO projeto (Guia CONAR 2026), CDC em B2B, FTC (endorsements) e GDPR para público global, termos de automação de comentário/DM por rede. `compliance --query` vazio deve dizer "tema não coberto" e listar temas.
- **Aceite:**
  - cada tema tem item com artigo, status, fonte oficial e ressalva "não é aconselhamento jurídico"
  - `compliance --query privacidade|FTC|GDPR` devolve itens
  - `li.compliance.pods-automacao` aparece em `--area plataformas`
- **Verificar:** `python scripts/ad.py compliance --query privacidade`; `python -m unittest tests.test_cli_e2e`

### T46 · Revisão jurídica humana dos textos de conformidade

- **Área:** Canais · **Tier:** H · **Esforço:** M · **Onda:** 3 · **Depende de:** T45 · **Débito:** TD-RES-04
- **Escopo:** `(parecer; registrar em docs/)`
- **Fazer:** Advogado(a) revisa `ad.py compliance` (CONAR/CDC/LGPD/AI Act): o que está certo, o que precisa de ressalva e o que a skill não deve afirmar.
- **Aceite:**
  - parecer anexado ou resumo em `docs/`
  - ajustes aplicados em kb.json
- **Verificar:** `python scripts/ad.py compliance`

### T50 · Esquema: `supersedes`/`superseded_by`, `verification_level` e `verified_on` por item

- **Área:** Base de conhecimento · **Tier:** M · **Esforço:** M · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-KB-04, TD-KB-03
- **Escopo:** `data/kb.json`, `scripts/adlib/kb.py`, `scripts/adlib/cli.py`, `scripts/check_skill.py`, `tests/test_data_integrity.py`
- **Fazer:** Todos os 1.242 itens têm `verified_on` = 2026-12-03, então `kb stale` e `doctor` nunca disparam; 645 de 671 fontes foram lidas só por trechos; não há como marcar que um item substitui outro. Acrescente `verification_level` (`integral`, `trechos`, `snippet`, `dados-api`), `verified_on` real por item (do registro das verificações em `docs/pesquisa/verificacao-adversarial.json`), `supersedes`/`superseded_by`; `kb show` e `kb search` exibem e `kb search` rebaixa itens substituídos.
- **Aceite:**
  - campos presentes e validados
  - `kb stale --today 2027-06-01` lista itens por volatilidade real
  - itens substituídos não aparecem no topo da busca
- **Verificar:** `python -m unittest tests.test_data_integrity`; `python scripts/ad.py kb stale --today 2027-06-01`

### T51 · Invariantes de evidência no `check_skill` e saneamento dos itens que as violam

- **Área:** Base de conhecimento · **Tier:** S · **Esforço:** M · **Onda:** 2 · **Depende de:** T50 · **Débito:** TD-KB-02
- **Escopo:** `scripts/check_skill.py`, `tests/test_data_integrity.py`, `data/kb.json`
- **Fazer:** Hoje: 74 itens tipados `oficial`/`codigo-aberto` sem fonte nível A; 27 itens `alta` sem fonte A; 11 itens alta/moderada só com fonte D (ex.: `li.fold.safe-zone-140`, que alimenta `fold.hook_cut`; `hn.ai-comments-banned` tipado oficial); 122 itens sem fonte (12 moderada/alta: `chk.*`). Regras: todas as fontes D ⇒ `baixa`; `oficial`/`codigo-aberto` exige fonte A; `alta` exige ≥ 1 fonte A/B; item sem fonte só como `nao-verificavel`. Corrija os itens (rebaixe ou cite).
- **Aceite:**
  - `check_skill.py` falha com cada violação (teste com item sintético)
  - 0 violações nos dados
  - diff dos dados listado no PR
- **Verificar:** `python scripts/check_skill.py`; `python -m unittest tests.test_data_integrity`

### T52 · Resolver as contradições entre itens (com `superseded_by`)

- **Área:** Base de conhecimento · **Tier:** M · **Esforço:** M · **Onda:** 2 · **Depende de:** T50 · **Débito:** TD-KB-03
- **Escopo:** `data/kb.json`, `data/blueprints.json`, `data/channels.json`
- **Fazer:** Pares conhecidos: `li.rank.save-5x-like` (moderada) × itens que chamam o 5× de mito; `x.rank.score-formula-468x` × `x.rank.report-468-vs-738`; Jurka/360Brew (`li.rank.jurka…` alta × `li.360brew.status-2026-q01a` e `li.compliance.pods…` ainda dizem "post primário não lido"); Mixtral (SKILL.md afirma × `li.360brew.base-llama3…` diz "não resolvido"); `hn.ai.generated-text` (alta) × `hn.ai-comments-banned` ("página não abriu"); datas do botão de slop (30/07, ~31/07, "jun–jul"); Plausible (molde × SKILL.md); `exp.hn.show-hn-volume-dilution` (~200/dia) × `exp.hn.show-hn-baseline-median-2pts` ("não usar o 200/dia"); `reddit.ai-rules-unverified` × `rd.localllama.texto-llm-afiliacao`; citação do r/webdev só em `channels.json` (sem id) × `rd.webdev.showoff-saturday`; `ch.hn-show.restriction-2026` (fonte D) aparece sem rótulo em `where`.
- **Aceite:**
  - cada par resolvido: um item `superseded_by` o outro ou ambos reescritos com a ressalva
  - citação do r/webdev vira item de kb
  - `kb search 360Brew` não devolve itens obsoletos no topo
- **Verificar:** `python -m unittest tests.test_data_integrity`; `python scripts/ad.py kb search 360brew`

### T53 · Verificação adversarial, rodada 2: itens `oficial`/`codigo-aberto`/`estudo-*` ainda não verificados

- **Área:** Base de conhecimento · **Tier:** S · **Esforço:** G · **Onda:** 3 · **Depende de:** T50, T51 · **Débito:** TD-KB-05
- **Escopo:** `docs/pesquisa/verificacao-adversarial.json`, `data/kb.json`
- **Fazer:** 184 afirmações centrais foram verificadas por ≥ 3 verificadores independentes (575 registros: 495 confirmações, 77 parciais, 3 refutações). Restam ~1.050 itens; priorize os de tipo oficial/código-aberto/estudo com confiança ≥ moderada fora dessas 184. Protocolo em `docs/pesquisa/README.md`: brief por verificador (18 afirmações agrupadas por fonte), leitura por `urllib` primeiro (Tavily só se 403), citação literal ≤ 200 caracteres, veredito confirmada/parcial/refutada/nao-verificavel. 3 verificadores por afirmação com agrupamentos diferentes. Integrador aplica as correções no JSON.
- **Aceite:**
  - ≥ 300 itens novos com ≥ 3 verificações cada, registrados no JSON consolidado
  - todas as parciais/refutadas corrigidas em kb.json com `verified_on` novo
  - relatório de saldo (confirmadas/parciais/refutadas)
- **Verificar:** `python scripts/check_skill.py`; `python -m unittest tests.test_data_integrity`

### T54 · Fontes críticas lidas por rotas alternativas (HN, Reddit, LinkedIn 12/03/2026, X Help, Product Hunt)

- **Área:** Base de conhecimento · **Tier:** M · **Esforço:** M · **Onda:** 2 · **Depende de:** T50 · **Débito:** TD-KB-01, TD-KB-07, TD-RES-02
- **Escopo:** `data/kb.json`, `data/sources.json`
- **Fazer:** Itens `nao-verificavel`/`parcial` de maior impacto por causa de leitura bloqueada (403/JS/login): texto integral e datado de `news.ycombinator.com/newsguidelines.html`; regras do r/brdev, r/webdev, r/selfhosted, r/LocalLLaMA (API pública do Help Center, Wayback, `old.reddit.com`); post de engenharia do LinkedIn de 12/03/2026 na íntegra; Central de Ajuda do X (Premium 25.000 × 4.000 no móvel; mídia combinada); Product Hunt Help (campos de submissão). Registrar `verification_level` e a versão/data da página.
- **Aceite:**
  - ≥ 8 itens saem de `nao-verificavel`/`parcial` ou ganham o motivo exato
  - citações literais ≤ 200 caracteres no campo `caveat`
- **Verificar:** `python -m unittest tests.test_data_integrity`

### T55 · Amostragem de cobertura do manual de origem

- **Área:** Base de conhecimento · **Tier:** S · **Esforço:** M · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-KB-08
- **Escopo:** `data/coverage.json`, `docs/pesquisa/`
- **Fazer:** `coverage.json` diz que as 106 unidades substantivas + 5 gráficos têm item, mas a ligação foi feita por curadores. Sorteie 10% (11 unidades) e confira se o item realmente cobre a afirmação da linha. O manual está arquivado em `C:\Users\kluse\Agent-Skills\.research\ad-agent-skill\ads-search.md.bak` (e na lixeira do Windows). Relate falsas coberturas e corrija.
- **Aceite:**
  - relatório com as 11 linhas, veredito e correção
  - 0 falsas coberturas restantes na amostra
- **Verificar:** `python scripts/check_skill.py`

### T60 · Reconciliar o dossiê com a base e a matriz de verificação

- **Área:** Pesquisa · **Tier:** M · **Esforço:** M · **Onda:** 3 · **Depende de:** T52, T54 · **Débito:** TD-RES-01
- **Escopo:** `docs/pesquisa/dossie.md`
- **Fazer:** Os nós Q5.1, Q31.2 e Q34.2 dizem que `newsguidelines.html` nunca foi lida e que as regras do HN "NÃO foram lidas", mas a síntese cita a página e `hn.ai.generated-text` foi lido na fonte oficial; os resumos por nó são anteriores às correções da verificação; os critérios do brief foram reabertos (todos `[ ]`). Atualize nós, matriz (31 verificadores) e §8.
- **Aceite:**
  - `tavily.py research lint --deep-research` sem erros
  - nenhuma afirmação do nó contradiz `kb show`
  - critérios do brief marcados só quando satisfeitos
- **Verificar:** `python 'C:\Users\kluse\.dsh\skills\tavily-agent-skill\scripts\tavily.py' research lint --deep-research docs/pesquisa/dossie.md`

### T61 · Rodada 5 da pesquisa: lacunas de prioridade alta do crítico

- **Área:** Pesquisa · **Tier:** L · **Esforço:** G · **Onda:** 3 · **Depende de:** T54, T44 · **Débito:** TD-RES-02, TD-RES-03, TD-RES-05
- **Escopo:** `docs/pesquisa/`, `data/kb.json`
- **Fazer:** Nove lacunas altas em `docs/pesquisa/critico-b.json`: (1) texto exato/datado/escopo da regra do HN sobre IA; (2) política de IA por canal; (3) Brasil (regras completas, tamanho e atividade de r/brdev, TabNews, comunidades, newsletters, eventos); (4) distribuição verificável de impressões/engajamento/cliques de contas pequenas em LinkedIn, X, Threads, Bluesky e Reddit; (5) taxa-base e viés de sobrevivência dos blueprints e dos "posts virais" (Postel); (6) evidência primária sobre links externos (Q4/Q16 contestadas); (7) validade dos números de fornecedores para PT-BR; (8) reenquadrar lançamento como "pergunta técnica" no r/brdev é contornar a regra? (a skill já não o recomenda para divulgar); (9) fontes oficiais bloqueadas. Usar o protocolo de pesquisa profunda (investigadores com orçamento de contexto, curadores, verificação). Créditos Tavily podem ser necessários.
- **Aceite:**
  - cada lacuna alta fechada, ou marcada `inatingivel` com onde se procurou
  - kb.json atualizado e verificado (≥ 2 verificadores)
  - novo estado do dossiê
- **Verificar:** `python scripts/check_skill.py`

### T62 · Crítico independente completo e fechamento do dossiê

- **Área:** Pesquisa · **Tier:** M · **Esforço:** M · **Onda:** 4 · **Depende de:** T60, T61 · **Débito:** TD-RES-01
- **Escopo:** `docs/pesquisa/`
- **Fazer:** O crítico da primeira metade estourou o contexto (2 tentativas) e o da segunda devolveu 33 lacunas. Rode críticos em fatias de ~15 nós, consolide, rode `research lint --deep-research` e marque `estado: concluido` só se não restar lacuna de prioridade alta.
- **Aceite:**
  - `critico-a.json` e `critico-b.json` completos
  - veredito `pronto` ou lacunas registradas como `inatingivel` com justificativa
- **Verificar:** `python 'C:\Users\kluse\.dsh\skills\tavily-agent-skill\scripts\tavily.py' research lint --deep-research docs/pesquisa/dossie.md`

### T70 · Exemplos independentes das personas de teste

- **Área:** Docs · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-DOC-03
- **Escopo:** `examples/`, `tests/test_examples.py`, `assets/profile.example.json`
- **Fazer:** Os exemplos (`profile-oss-br`, `profile-b2b-saas`, `show-hn-title.txt`) são idênticos às personas das simulações (Marina, Carlos), o que contamina os testes; `show-hn-title.txt` traz um título de Show HN pronto, contra o princípio 5 (o agente não escreve título de HN). Crie 3 perfis novos (dev solo EN, consultoria de dados, app B2C), rotule os textos como fictícios e troque o título por um exemplo explicitamente de formato.
- **Aceite:**
  - perfis novos com plano sensato nos testes
  - `show-hn-title.txt` removido ou marcado como exemplo de formato
- **Verificar:** `python -m unittest tests.test_examples`

### T71 · Saída e regras em inglês (`--output-lang en`)

- **Área:** Docs · **Tier:** M · **Esforço:** G · **Onda:** 1 · **Depende de:** T10 · **Débito:** TD-I18N-01
- **Escopo:** `scripts/adlib/*.py`, `data/lexicon.json`, `SKILL.md`
- **Fazer:** Toda a saída é em português e `lex.*` diz "não existe corpus revisto em português" para texto em inglês; o `image-prompt` devolve alt em PT; `lint` assume `--platform linkedin`. Acrescente `--output-lang en`, mensagens bilíngues para `Erro:/Solução:`, aviso de plataforma padrão e decida se haverá `SKILL.en.md`.
- **Aceite:**
  - `lint --output-lang en` imprime mensagens em inglês
  - nenhuma regra de léxico PT é aplicada a texto EN
  - testes PT e EN
- **Verificar:** `python -m unittest tests.test_lint tests.test_cli_e2e`

### T72 · `docs/ARQUITETURA.md` e `docs/COMO-VERIFICAR.md`

- **Área:** Docs · **Tier:** S · **Esforço:** M · **Onda:** 1 · **Depende de:** T01 · **Débito:** TD-DOC-02
- **Escopo:** `docs/`
- **Fazer:** Mapa de módulos e fluxo de dados; como adicionar regra de lint, plataforma, canal e item de kb; protocolo para verificadores pequenos (formato do brief, leitura urllib-first, citação literal, JSON de retorno) com o gerador de briefs descrito (script arquivado em `.research`).
- **Aceite:**
  - um colaborador novo adiciona uma regra de lint seguindo só o documento
  - o protocolo de verificação é executável sem contexto adicional
- **Verificar:** `python scripts/check_skill.py`

### T73 · SKILL.md: manutenção contínua e leitura de chaves

- **Área:** Docs · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T11 · **Débito:** TD-DOC-04
- **Escopo:** `SKILL.md`, `references/*.md`
- **Fazer:** Documente que a chave vem de ambiente → `./.env` → `~/.secrets`; atualize "Limitações conhecidas" a cada tarefa concluída; mantenha ≤ 499 linhas e a descrição ≤ 1.024 caracteres.
- **Aceite:**
  - `check_skill.py` PASS
  - lista de limitações coerente com o código
- **Verificar:** `python scripts/check_skill.py`

### T80 · Validar o fluxo de PR com checks obrigatórios (build, CodeQL) e a política de merge

- **Área:** CI e release · **Tier:** S · **Esforço:** P · **Onda:** 0 · **Depende de:** — · **Débito:** TD-CI-01
- **Escopo:** `.github/workflows/ci.yml`, `.github/rulesets/`
- **Fazer:** O CI do primeiro push passou em 4/4 combinações (ubuntu/windows × Python 3.10/3.12). Falta exercitar um PR de código real: título Convencional validado pelo job `build`, checks `build` e `CodeQL` exigidos pelo ruleset, squash merge e exclusão da branch.
- **Aceite:**
  - PR de teste integrado só com checks verdes
  - PR com título fora do padrão é bloqueado pelo `build`
- **Verificar:** `gh pr checks --watch`; `gh run list --repo frederico-kluser/ad-agent-skill --limit 5`

### T81 · Matriz de versões e tempo da suíte

- **Área:** CI e release · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T80 · **Débito:** TD-CI-02
- **Escopo:** `.github/workflows/ci.yml`, `tests/`
- **Fazer:** Adicione 3.11, 3.13 e macOS; a suíte e2e leva ~20 s (subprocess): paralelize ou marque lentos.
- **Aceite:**
  - suíte < 30 s em cada job
  - matriz estável por 3 execuções seguidas
- **Verificar:** `python -m unittest discover -s tests`

### T82 · Validar release-please, rulesets, push protection e Scorecard

- **Área:** CI e release · **Tier:** S · **Esforço:** M · **Onda:** 1 · **Depende de:** T80 · **Débito:** TD-CI-03, TD-CI-04
- **Escopo:** `.github/`, `release-please-config.json`, `.release-please-manifest.json`
- **Fazer:** Confirme que o workflow `Prepare Release PR` abre o PR de release com versão calculada (`oss-version.py next`), que os rulesets estão ativos (`oss-doctor.sh` sem `[FALTA]`), que o contexto dos checks obrigatórios bate com o nome dos jobs e que o Scorecard fica ≥ 7. Observação do workflow: o GITHUB_TOKEN não dispara CI no PR de release; documente a alternativa (rodar manualmente ou GitHub App).
- **Aceite:**
  - `oss-doctor.sh` sem `[FALTA]`
  - PR de release criado e integrável
  - pontuação do Scorecard registrada
- **Verificar:** `bash ~/.dsh/skills/opensource-project/scripts/oss-doctor.sh`

### T83 · Instalação nas raízes de skills (Claude Code, Codex, DSH, OpenCode)

- **Área:** CI e release · **Tier:** S · **Esforço:** P · **Onda:** 1 · **Depende de:** T80 · **Débito:** TD-DOC-05
- **Escopo:** `scripts/install.py`, `README.md`
- **Fazer:** Teste `install.py` e o link simbólico em cada raiz; `ad.py doctor` roda a partir da raiz instalada; documente atualização (`git pull` + reinstalar).
- **Aceite:**
  - 4 raízes testadas (ou simuladas)
  - instruções de atualização no README
- **Verificar:** `python scripts/install.py --root <raiz> --dry-run`

### T84 · Repositório: Discussions, tópicos, About, homepage e política de idioma

- **Área:** CI e release · **Tier:** H · **Esforço:** P · **Onda:** 2 · **Depende de:** T82 · **Débito:** TD-GOV-01
- **Escopo:** `(configurações do GitHub)`
- **Fazer:** Habilitar Discussions (o `config.yml` dos issues já aponta para elas), definir tópicos (`agent-skills`, `marketing`, `linkedin`, `hacker-news`, `python`…), About e imagem social; decidir se issues serão em PT, EN ou ambos.
- **Aceite:**
  - itens configurados
  - decisão registrada no CONTRIBUTING
- **Verificar:** `gh repo view frederico-kluser/ad-agent-skill --json repositoryTopics,hasDiscussionsEnabled`

## 6. Mapa de cobertura (débito → tarefas)

Todo item do inventário aponta para pelo menos uma tarefa, e toda tarefa aponta para pelo menos um item (validado por `build_debt.py` na geração).

## 7. Critérios para promover a **1.0.0**

A versão **0.1.0** é a calculada pelos commits (SemVer pré-1.0: `feat` sem tag anterior). A promoção a 1.0.0 deve esperar o fechamento (ou a aceitação explícita e documentada) dos débitos de severidade **alta**, que correspondem às tarefas: T10, T20, T21, T22, T23, T24, T26, T30, T31, T40, T41, T42, T43, T44, T50, T51, T52, T54, T61.

Além delas: (a) pelo menos um teste real de `generate` com chave válida (T27); (b) `check_skill.py` e a suíte verdes em CI por 3 execuções seguidas; (c) dossiê da pesquisa com crítico concluído (T62) ou lacunas altas registradas como `inatingivel`.

## 8. O que **não** é débito (decisões)

- O manual de origem (`ads-search.md`) foi removido do repositório de propósito; todo o conhecimento está em `data/` e `references/`. Cópia local fora do git: `C:\Users\kluse\Agent-Skills\.research\ad-agent-skill\ads-search.md.bak`.
- A skill **não** escreve texto para o Hacker News (as diretrizes proíbem texto gerado ou editado por IA): ela entrega roteiro e revisão. Isso é regra de produto, não limitação.
- A pontuação do planejador é inferência declarada (`fit_basis`), não probabilidade de sucesso.

