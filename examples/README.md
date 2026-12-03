# Exemplos

Arquivos de exemplo para experimentar a skill (todos os nomes, números e links são fictícios):

| Arquivo | Para quê |
|---|---|
| `post-good-pt.txt` / `post-good-en.txt` | post sem sinais de IA: número real, erro vivido, decisão e limitação (`lint` aprova) |
| `post-slop-pt.txt` | post com acúmulo de sinais de texto de IA (`lint` reprova e explica cada achado) |
| `show-hn-title.txt` | título de Show HN (`lint --kind title --platform hn`) |
| `profile-oss-br.json`, `profile-b2b-saas.json`, `profile-consultancy.json` | perfis para `where` |

```bash
python scripts/ad.py lint examples/post-good-pt.txt --platform linkedin
python scripts/ad.py lint examples/post-slop-pt.txt --platform linkedin
python scripts/ad.py lint examples/show-hn-title.txt --platform hn --kind title
python scripts/ad.py where --profile examples/profile-b2b-saas.json
python scripts/ad.py where --profile examples/profile-consultancy.json
```

O `lint` devolve 0 quando aprova (avisos informativos não reprovam) e 1 quando há erro.