# Verificação adversarial — rodada 2 (T53)

Data: 2026-12-03. Seleção: itens `oficial`, `codigo-aberto`, `estudo-controlado` e `estudo-observacional` com confiança `alta` ou `moderada`, ao menos uma fonte, fora do conjunto já verificado na v0.1.

- Itens na rodada: **380**
- Registros de verificação: **1140** (3 verificadores por item)
- Vereditos: confirmada 908 · nao-verificavel 7 · parcial 217 · refutada 8
- Itens refutados por ≥ 2 verificadores (confiança → muito-baixa, veredito → nao-verificavel): **1** — `hook.postel.coorte-ia-nov2026`
- Itens com 1 refutação (confiança um nível abaixo + objeção no caveat): **6** — `style.burst.stylometric-14-features-2026`, `ai.humanizer.repo-stars-forks`, `bp.postmortem.measurement-5xx-baseline`, `x.rank.score-formula-468x`, `li.ranking.insumos-perfil-autor-q01a`, `priv.lgpd.public-data-art7`
- Itens com veredito parcial (evidência e valor correto registrados no caveat): **109**
- Confirmações: **908**

## Método

1. Agrupamento por fonte primária (até 8 fontes por lote de até 18 afirmações).
2. Três passagens com agrupamentos DIFERENTES (fonte crescente, decrescente e embaralhada com `random.Random(42)`), para que cada afirmação tenha três verificadores independentes.
3. Briefs em `docs/pesquisa/briefs/` (`brief-p<pass>-b<NN>.json`); respostas em `docs/pesquisa/verif/` (`v2-p<pass>b<NN>.json`).
4. Verificador lê a fonte primária (`web_fetch`/`urllib`), cita trecho literal ≤ 200 caracteres e não responde de memória: sem leitura ⇒ `nao-verificavel`.
5. Integração: `parcial` e `refutada` viram ressalva no `caveat` (limite de 260 caracteres) e, quando cabe, mudam `confidence`/`manual_verdict`.

## Limitações

- O veredito dos verificadores é uma leitura assistida; onde dois discordam, prevalece a regra do protocolo (≥ 2 refutações rebaixam), não a média.
- Lotes com fonte bloqueada (Reddit `403`, X Help e Product Hunt com desafio Cloudflare) geram `nao-verificavel` com o motivo, não confirmação.
- Os números de contagem citados no README vêm de `ad.py kb stats` e mudam com qualquer edição de dados.
