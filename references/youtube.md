# YouTube: canal técnico, dentro e fora do YouTube

Para quem quer crescer um canal de programação, de projeto open-source ou de empresa tech, e para quem divulga o vídeo em
outras redes. As regras abaixo foram lidas na Ajuda e no blog oficial do YouTube em 05/12/2026 (lidas por trechos); cada uma
cita o item da base (`python scripts/ad.py kb show <id>`). A skill confere **forma** (limites, hashtags, capítulos, miniatura)
e cita políticas: ela **não** mede retenção nem prevê visualizações.

## 1. O que o YouTube diz que conta

- O sistema quer ajudar cada pessoa a achar o que quer ver e **maximizar a satisfação de longo prazo**; aprende com mais de 80
  bilhões de sinais (clique, quanto e por quanto tempo assiste, buscas, likes, compartilhamentos, "não tenho interesse",
  pesquisas de satisfação) e não publica pesos (`yt.reco.satisfaction-signals`, oficial).
- Em 2012 o YouTube trocou cliques por **tempo de exibição** nas recomendações, aceitando queda imediata de 20% nas
  visualizações, porque clicar não é assistir (`yt.reco.watchtime-2012`, oficial). Inferência da skill: título e miniatura que
  prometem o que o vídeo não entrega rendem clique sem tempo assistido.
- Cada vídeo é julgado pelos **próprios dados recentes**: um experimento que não emplaca não prejudica necessariamente o canal,
  mas publicar com frequência o que não ressoa pode afetar o desempenho geral (`yt.growth.per-video-fresh-data`, oficial).
- Em 2021, página inicial e "A seguir" traziam mais audiência que inscrições ou busca, na plataforma inteira
  (`yt.reco.browse-over-search`, moderada). Em nicho técnico a busca pode pesar mais: confira as origens de tráfego do seu canal.

## 2. Antes de publicar

| O quê | Regra | Base | Como conferir |
|---|---|---|---|
| Título | até 100 caracteres; enganar é spam | `yt.limit.title-description`, `ch.youtube.spam-metadata` | `python scripts/ad.py titles score --text "pgcrate: migrar 40 tabelas em 3 minutos (demo)" --platform youtube` |
| Descrição | até 5.000 caracteres; o que o vídeo mostra no início e o link do projeto | `yt.limit.title-description` | `python scripts/ad.py lint rascunho.txt --platform youtube --blueprint video-youtube` |
| Capítulos | primeiro 00:00, 3 ou mais em ordem crescente, 10 s ou mais cada | `yt.chapters.rules` | o mesmo `lint` (regra `youtube.chapters`) |
| Hashtags | até 3 aparecem junto ao título; com mais de 60, todas são ignoradas | `yt.hashtags.rules` | o mesmo `lint` (regra `hashtags.count`) |
| Tags | "papel mínimo" na descoberta; título, miniatura e descrição pesam mais | `yt.tags.minimal-role` | — |
| Miniatura | 3840×2160 (vídeo) ou 2160×3840 (Short); mínimo de 640 px no lado maior; até 50 MB; miniatura própria exige conta verificada e tem limite diário | `yt.thumbnail.specs`, `yt.thumbnail.verified-and-daily-limit` | `python scripts/ad.py image-check capa.png --platform youtube` |
| IA | declarar só conteúdo realista alterado ou sintético; roteiro, título e miniatura com IA não exigem aviso | `ch.youtube.ai-disclosure` | — |
| Patrocínio | marcar "promoção paga" nos detalhes do vídeo | `yt.policy.branded-content` | — |

## 3. Fazer o espectador achar o próximo vídeo

- A Ajuda recomenda **estilo consistente** de título e miniatura ("instantly identifiable"), **séries**, chamadas claras para
  o próximo vídeo, **playlists** e **telas finais** (`yt.growth.official-levers`, oficial, sem número de efeito).
- Tela final: vídeo de 25 s ou mais, nos últimos 5–20 s, até 4 elementos em 16:9 (`yt.end-screens`). Cards: até 5 por vídeo; o
  card de link externo exige o Programa de Parcerias (`yt.cards`).
- **Teste A/B** do Studio: até 3 títulos, 3 miniaturas ou 3 combinações; o vencedor é o de maior participação no tempo de
  exibição, não o de mais cliques. Só no computador, com recursos avançados; não vale para Shorts (`yt.ab-test.watch-time`).
  Gere os candidatos com `python scripts/ad.py agents --task titulos --platform youtube` e teste os 3 melhores.
- Posts do canal: as páginas lidas não citam mínimo de inscritos; link externo clicável exige recursos avançados
  (`yt.posts.eligibility`, moderada).
- Áudio multilíngue e dublagem automática existem; o "mais de 25% do tempo vindo de outro idioma" é de um piloto pequeno e
  convidado, não resultado esperado (`yt.dubbing.multi-language`, moderada).

## 4. Shorts

- Até 3 minutos, quadrado ou vertical (`yt.shorts.length`).
- URL na descrição ou nos comentários do Short **não é clicável**; o caminho oficial é o **vídeo relacionado**, exibido abaixo do
  nome do canal. Short cortado de um vídeo longo no Studio já recebe a origem como relacionado (`yt.shorts.links-not-clickable`,
  `yt.shorts.related-video`).
- O YouTube diz que Shorts e vídeos longos têm sistemas de recomendação separados e que não viu evidência de que Shorts
  prejudiquem os longos (`yt.myth.shorts-cannibalize`; declaração sem dados).
- Short com mais de 1 minuto e reivindicação de direitos autorais ativa é bloqueado: evite música de terceiros (`yt.copyright.shorts-claims`).

## 5. Colaborações e anúncio

- **Colaborações**: até 10 criadores por vídeo; o YouTube tenta recomendar o vídeo às audiências de todos, avisa que o efeito
  pode demorar e não dá número de alcance; a receita fica com o canal que publica (`yt.collab.up-to-10`). No `where`, o canal só
  entra com `--answer collab_partner=sim`.
- **Promote**: anúncio do próprio vídeo feito no Studio, via Google Ads, com objetivo de inscritos, visualizações ou cliques
  (`yt.promote`). A página não informa mínimo nem resultado esperado: só depois de o vídeo mostrar retenção no orgânico.

## 6. Fora do YouTube: divulgar o vídeo

- O que a divulgação trouxe aparece na origem de tráfego **Externo** do YouTube Analytics: sites e apps que incorporam ou
  linkam o vídeo (`yt.traffic.external-definition`). Ligar cada rede a essa origem é inferência a partir da definição.
- Se compartilhar fora ajuda ou atrapalha: só há declarações de pessoas do YouTube relatadas pela imprensa (2021: "só pode
  ajudar"; 2025: cada origem de tráfego afeta sobretudo a si mesma), confiança baixa (`yt.offsite.sharing-helps-2021`,
  `yt.offsite.traffic-source-isolated-2025`).
- Divulgue onde o vídeo responde a uma dúvida real e siga a regra de cada canal: no Hacker News, marque `[video]` no título
  (`hn.title.site-and-media`); no TabNews, foco exclusivamente comercial é proibido (`ch.tabnews.faq-commercial-ban`); no Reddit,
  valem as regras de cada subreddit; no LinkedIn, a evidência sobre link no corpo é conflitante.
- Plano: `python scripts/ad.py where --type youtube-channel --goal audience --has video_demo` (vídeo longo e Shorts primeiro;
  ordem e notas de encaixe são inferência da skill, `ch.matrix.youtube-channel`). Campanha com time de subagentes:
  `python scripts/ad.py agents --task campanha --platform youtube --platform linkedin`.

## 7. Políticas que derrubam o canal ou a monetização

- Título, miniatura ou descrição enganosos e vídeo feito **só** para levar o público para fora são spam (`ch.youtube.spam-metadata`).
  Link para o repositório ou a documentação do projeto é permitido; proibido é o link para conteúdo contra as Diretrizes
  (`yt.policy.external-links`).
- **Engajamento falso** (sub4sub, bots, views compradas) é proibido; quem contrata um promotor responde pelo que ele faz
  (`yt.policy.fake-engagement`). No Programa de Parcerias, tráfego inválido retém ganhos e pode encerrar canais
  (`yt.policy.ypp-invalid-traffic`).
- Para monetizar: nada produzido em massa, genérico ou repetitivo (`yt.policy.inauthentic-content`, moderada, voto 2-1) e nada
  reaproveitado sem acréscimo próprio (`yt.policy.reused-content`). Inferência: o risco é tutorial genérico em série, não o uso de IA.
- Direitos autorais: 3 strikes em 90 dias levam ao encerramento; reivindicação do Content ID normalmente não gera strike
  (`yt.copyright.strikes`).

## 8. Mitos e números que a skill não usa

- "Poste todo dia" ou "no horário certo": o YouTube diz que pausa não é punida, que qualidade constante vale mais que volume e
  que não viu correlação entre intervalo de uploads e crescimento de views (`yt.myth.frequency-and-timing`).
- "Miniatura 1280×720 e 2 MB", "no máximo 15 hashtags", "colaboração com até 5 criadores": desatualizados ou ausentes da Ajuda
  atual (veja as seções 2 e 5).
- **Não verificados** (`yt.unverified.gaps`): o peso das primeiras horas depois de publicar, qualquer "CTR ideal" ou "retenção
  mínima", a perda de alcance de Shorts com mais de ~30 dias e o efeito de colaborações, dublagem e frequência em canais
  pequenos e técnicos. Diga que são relatos sem confirmação do YouTube.
