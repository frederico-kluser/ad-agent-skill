# Exemplos

> **Todos os exemplos são fictícios.** Nomes de produto, empresas, números, seguidores, links e citações
> foram inventados para exercitar a skill; nenhum é cliente, caso real ou promessa de resultado. Eles são
> independentes das personas usadas nos testes de simulação de usuário (os testes não reaproveitam estes arquivos
> como se fossem casos reais).

Arquivos de exemplo para experimentar a skill:

| Arquivo | Para quê |
|---|---|
| `post-good-pt.txt` / `post-good-en.txt` | post sem sinais de IA: número real, erro vivido, decisão e limitação (`lint` aprova) |
| `post-slop-pt.txt` | post com acúmulo de sinais de texto de IA (`lint` reprova e explica cada achado) |
| `show-hn-format.txt` | o **formato** de um título de Show HN (a skill não escreve o título: entrega o formato e a revisão) |
| `profile-oss-br.json` | biblioteca open-source brasileira, 4 h/semana, sem orçamento |
| `profile-b2b-saas.json` | SaaS B2B com orçamento de US$ 500/mês |
| `profile-consultancy.json` | consultoria com a restrição `no_paid` |
| `profile-solo-dev-en.json` | marca pessoal de dev solo, em inglês, geo global |
| `profile-data-consultancy.json` | consultoria de dados, leads + comunidade, sem orçamento |
| `profile-b2c-app.json` | app de consumidor com orçamento pequeno (abaixo do mínimo dos Ads) |
| `profile-youtube-channel.json` | canal do YouTube técnico brasileiro (audiência própria), sem orçamento |
| `profile-company-brand.json` | marca de software house (awareness + leads), com orçamento ainda sem medir o orgânico |

```bash
python scripts/ad.py lint examples/post-good-pt.txt --platform linkedin
python scripts/ad.py lint examples/post-slop-pt.txt --platform linkedin
python scripts/ad.py where --profile examples/profile-b2b-saas.json
python scripts/ad.py where --profile examples/profile-consultancy.json
python scripts/ad.py where --profile examples/profile-solo-dev-en.json
python scripts/ad.py where --profile examples/profile-data-consultancy.json
python scripts/ad.py where --profile examples/profile-b2c-app.json
python scripts/ad.py where --profile examples/profile-youtube-channel.json
python scripts/ad.py where --profile examples/profile-company-brand.json
```

O `lint` devolve 0 quando aprova (avisos informativos não reprovam) e 1 quando há erro.
