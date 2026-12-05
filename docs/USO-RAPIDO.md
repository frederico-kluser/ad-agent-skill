# USO-RÁPIDO — a cola para usar a skill hoje

> Para o **agente** que opera a skill, o roteiro completo está em [`../SKILL.md`](../SKILL.md). Esta página é a **cola
> humana**: os fluxos, os comandos que importam e o que cada saída significa.

Tudo abaixo roda de qualquer pasta (os exemplos usam `python`; no Linux/macOS pode ser `python3`). Se a skill foi
instalada por link, o caminho é `~/.claude/skills/ad-agent-skill/scripts/ad.py` (ou a raiz do seu cliente).

## 0. Um comando de saúde

```bash
python scripts/ad.py doctor
```

Confere Python, os `data/*.json`, se toda fonte citada existe e se a base está dentro do prazo de verificação. Se algo
falhar, ele diz o que e o conserto. `python scripts/check_skill.py` é o portão do pacote (frontmatter, links, JSON,
segredos, cobertura).

## 0.1 O time de subagentes (todo pedido)

```bash
python scripts/ad.py agents --list
python scripts/ad.py agents --task post --platform linkedin --platform hn
```

Imprime os briefs por estágio: coletor de fatos → trabalhadores em paralelo (títulos, redação, visual, expectativa,
compliance), um por rede onde o papel é por rede → validadores independentes (`v-lint`, `v-fatos`, `v-cetico`,
`v-regras`) que não viram quem escreveu. O cabeçalho **REDES** diz o `--platform` certo de `lint` e de `titles` e a
política de IA de cada canal. O comando não chama modelo: o agente despacha cada brief para um subagente novo.

## 0.2 Títulos e ganchos

```bash
python scripts/ad.py titles formulas --platform linkedin
python scripts/ad.py titles score candidatos.txt --platform linkedin --facts ficha-de-fatos.md
```

`formulas` mostra regras do canal, fórmulas com exemplo e evidência, e as regras que valem em qualquer rede. `score`
ordena os candidatos (um por linha), mostra o peso de cada sinal (efeito medido × confiança) e reprova isca de clique,
promessa ao leitor, limite estourado e número que não está na ficha. A nota só ordena candidatos do mesmo pedido: nem
modelos com todos os traços do texto acertam a manchete vencedora em mais de 54–61% dos testes A/B.

## 1. Validar um texto antes de publicar

```bash
python scripts/ad.py lint post.txt --platform linkedin
python scripts/ad.py lint --text "Cortei o p99..." --platform x
python scripts/ad.py lint thread.txt --platform x --kind thread      # contagem por post
```

Saída: **veredito** (`APROVADO (sem achados de forma)`, `AJUSTAR`, `REPROVADO`), cada achado com evidência e como
corrigir, o checklist de 10 pontos e as fontes das regras acionadas. Exit `1` = há erro (bom para CI ou pre-commit).
O linter mede **forma** (limites, padrões, resíduos, segredos) — não fatos, autoria nem "passar em detector".

## 2. Onde publicar (a partir do perfil)

```bash
cp assets/profile.example.json perfil.json     # edite o perfil (tipo, metas, horas, orçamento, seguidores)
python scripts/ad.py where --profile perfil.json
python scripts/ad.py where --type b2b-saas --goal leads --budget 20   # atalho por flags
python scripts/ad.py where --profile perfil.json --answer self_hostable=nao
```

Saída: canais em ordem (**principal / secundário / opcional / evitar / "ainda não"**), "ANTES DE DIVULGAR", o plano em
passos (`launch_order`), **"IA no texto: proibida/tolerada/não verificada"** por canal, prós, riscos e o que falta.
A "adequação" é heurística declarada, **não** probabilidade de sucesso. Canais de nicho (extensão de editor ou de
navegador, plugin JetBrains, GitHub Action, CLI, servidor MCP, demo de IA, Rust, Postgres, Python) aparecem em
**DEPENDEM DE UMA RESPOSTA** até você responder, por exemplo `--answer editor_extension=sim`.

## 3. O que esperar da campanha

```bash
python scripts/ad.py expect --list
python scripts/ad.py expect --channel linkedin-posts --followers linkedin=900
python scripts/ad.py expect --channel linkedin-ads --budget 500
python scripts/ad.py expect --impressions 20000 --ctr 0.01 --signup-rate 0.05 --paid-rate 0.02
```

Saída: faixas com **fonte, tipo e escopo** (ex.: "base global/anglófona; não validada para PT-BR"), funil com
**uma** linha quando você dá as três taxas, e o que **não** prometer. Sem base verificada, ele diz "sem base verificada".

## 4. Imagem: capturar de verdade ou gerar com trava

```bash
python scripts/ad.py capture product-screenshot       # o que esconder num print (Pix, CPF, DSN, e-mail)
python scripts/ad.py capture person-photo             # própria pessoa × terceiros (LGPD), HEIC
python scripts/ad.py capture terminal-demo --setup 'cargo install pgcrate' --commands 'pgcrate demo' --out demo.tape
python scripts/ad.py image-prompt --type stat-card --platform linkedin --title "Latência p99" --text "-58%" --json
python scripts/ad.py image-check capa.png --platform linkedin --alt "Gráfico: p99 de 200 ms para 84 ms"
python scripts/ad.py strip-gps foto.jpg limpa.jpg      # JPEG e PNG; C2PA preservado por padrão
```

Regras que o comando aplica por você: **fotorrealismo de pessoa/produto é recusado** (exit 2) no `image-prompt` e no
`generate` — o bypass é `--allow-photoreal` e não é recomendado; **HEIC/AVIF e PDF fora de spec são erro**; **PNG
corrompido é erro**; sobra depois do fim da imagem é aviso (aCropalypse). O `image-check` **não** lê pixels: confira à
mão segredos/CPF/chave Pix no print.

## 5. Dúvida factual e conformidade

```bash
python scripts/ad.py kb search "hashtags linkedin"
python scripts/ad.py kb show li.hashtags.0-2-regra-nao-verificada-q01a
python scripts/ad.py kb stats                     # contagens que o README cita
python scripts/ad.py limits linkedin              # limites e políticas, com evidência por valor
python scripts/ad.py compliance --area lgpd       # CONAR/CDC, LGPD/ANPD, imagem, autoral, IA, GDPR, plataformas
python scripts/ad.py blueprint --json             # os 8 moldes (show-hn, post-mortem, benchmark, case-cliente, video-youtube…)
```

Toda resposta sai com **fonte, tipo, confiança e data**; item `nao-verificavel` diz exatamente por quê. `compliance`
não é aconselhamento jurídico.

## Atalhos que economizam tempo

| Quero… | Comando |
|---|---|
| ver o que o leitor vê antes do "ver mais" | `ad.py fold post.txt` |
| validar a descrição de um vídeo do YouTube (limite, hashtags, capítulos) | `ad.py lint descricao.txt --platform youtube --blueprint video-youtube` |
| validar o título e a miniatura do vídeo | `ad.py titles score --text "…" --platform youtube` e `ad.py image-check miniatura.png --platform youtube` |
| plano para um canal do YouTube técnico | `ad.py where --type youtube-channel --goal audience --has video_demo` |
| checar os 10 pontos | `ad.py checklist` |
| listar as regras do linter | `ad.py rules` |
| ler em inglês | `ad.py lint post.txt --output-lang en` |
| números no formato brasileiro | `--budget 1.500`, `--ctr 1%`, `--followers linkedin=3.200` |
| JSON para encadear com outra ferramenta | qualquer comando com `--json` |

## Se algo der errado

Todo erro segue `Erro: <o quê> — Solução: <o que fazer>` com exit ≠ 0: `1` reprovado/negado, `2` uso inválido, `3` rede,
`4` chave. Nunca há traceback para o usuário. `ad.py doctor` é o primeiro lugar para olhar.
