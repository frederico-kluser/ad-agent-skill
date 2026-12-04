# Revisão jurídica dos textos de conformidade — PENDENTE

> **Estado: não revisado por advogado(a).** A tarefa T46 de [`DEBITO_TECNICO.md`](DEBITO_TECNICO.md) pede que uma pessoa
> com formação jurídica leia o que `ad.py compliance` afirma e registre o parecer aqui. Este arquivo é o **material de
> entrada** para essa revisão: exporta os itens e organiza o que precisa de decisão. Nada aqui é aconselhamento jurídico.

> **Revisão de fidelidade às fontes (03/12/2026):** o relatório
> [`pesquisa/revisao-fidelidade-conformidade.md`](pesquisa/revisao-fidelidade-conformidade.md) confere item a item se o
> `claim` e o `caveat` correspondem ao texto da fonte primária — **não é parecer jurídico**. Resultado: 70 itens ativos,
> 58 fiéis, 8 ajustados e 4 não verificáveis agora. A revisão jurídica humana continua **pendente**: a T46 segue
> **blocked** até um advogado(a) decidir os pontos de interpretação, enquadramento e risco listados no relatório.

## Como reproduzir o material

```bash
python scripts/ad.py compliance --json > compliance.json          # 70 itens em 03/12/2026
python scripts/ad.py compliance --area publicidade                  # CONAR/CDC/FTC
python scripts/ad.py compliance --area lgpd                         # LGPD + ANPD
python scripts/ad.py compliance --area plataformas                  # LinkedIn/X/Reddit + li.compliance.*
python scripts/ad.py kb show <id>                                   # fonte, trecho literal e ressalva de cada item
```

## Itens por área (03/12/2026)

| Área | Itens | Exemplos de id |
|---|---|---|
| publicidade | 16 | `cmp.conar.*` (9), `cmp.cdc.*` (6), `cmp.ftc.endorsement-guides-16cfr255` |
| LGPD + ANPD | 12 | `cmp.lgpd.art7-ix-legitimo-interesse`, `cmp.lgpd.art9-acesso-transparencia`, `cmp.anpd.*` |
| imagem e autoral | 5 | `cmp.imagem.*`, `cmp.autoral.foto-autorizacao` |
| IA | 9 | `cmp.aiact.*`, `cmp.pl2338.*` |
| plataformas | 21 | `cmp.linkedin.*`, `cmp.x.*`, `cmp.reddit.*`, `li.compliance.*` |
| GDPR | 2 | `cmp.gdpr.art6-base-legal`, `cmp.gdpr.art7-consentimento` |
| proveniência (C2PA) | 5 | `cmp.c2pa.*`, `cmp.provenance.*` |

## O que a revisão precisa decidir (checklist)

Para cada item, marque **correto**, **precisa de ressalva** ou **a skill não deve afirmar**:

- [ ] CONAR/CDC: a skill pode resumir os arts. 28–38 assim? O enquadramento de OSS/B2B no CDC (art. 29) está aceitável como "discussão não pacificada"?
- [ ] `#publi`: a regra do Guia CONAR 2026 para o **próprio projeto** (não para terceiros) está bem aplicada?
- [ ] LGPD: consentimento e legítimo interesse (arts. 7º IX, 8º, 9º, 10, 11) — o texto diz o suficiente para o leitor não errar a base legal?
- [ ] UTM/cookies: o resumo do guia da ANPD é fiel?
- [ ] Direito de imagem: foto de terceiros (consentimento, finalidade, art. 5º X) e foto própria estão separados corretamente?
- [ ] AI Act art. 50: o texto sobre marcação de conteúdo sintético e a carência de aplicação estão corretos para um dev brasileiro?
- [ ] FTC (16 CFR 255) e GDPR (arts. 6 e 7): o resumo serve para quem publica fora do Brasil sem virar promessa de conformidade?
- [ ] Automação: LinkedIn/X/Reddit — os termos citados bastam para dizer "comentar/DM automatizado viola"?
- [ ] Direito autoral de foto (Lei 9.610/98): o texto está correto ao exigir autorização prévia?
- [ ] A ressalva "não é aconselhamento jurídico" está visível em todo item e no cabeçalho do comando?

## O que a skill afirma hoje (amostra literal)

- Cabeçalho do comando: "CONFORMIDADE AO DIVULGAR (Brasil e global) — NÃO é aconselhamento jurídico; reconfirme a norma
  vigente e consulte um advogado em caso de dúvida."
- Cada item traz `claim` (o que a norma exige), `caveat` com trecho literal da fonte, a data de acesso e a ressalva
  "Não é aconselhamento jurídico."

## Como registrar o parecer

1. Abra um PR com a revisão item a item (sem dados pessoais).
2. Aplique em `data/kb.json` o que mudar (`claim`, `caveat`, `confidence`) e, se um item não puder ser afirmado, marque
   `manual_verdict: "nao-verificavel"` com o motivo.
3. Rode `python scripts/check_skill.py` e `python -m unittest discover -s tests`.
4. Marque a T46 como `done` em [`tarefas.dag.json`](tarefas.dag.json) com o link do PR.

Enquanto este parecer não existir, a T46 continua **blocked** (depende de pessoa com formação jurídica) e a skill mantém
a ressalva em todo item de conformidade.
