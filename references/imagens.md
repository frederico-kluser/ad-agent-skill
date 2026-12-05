# Imagens: do ativo real ao prompt e à validação

Regra de ouro: **prefira o ativo real** (print do produto, captura de terminal/código, diagrama, gráfico, foto autêntica). Gere por IA só fundos, cards e diagramas estilizados com texto sobreposto por ferramenta determinística, nunca "fotos" de pessoas ou produtos.

## 1. Por que evitar render fotorrealista de IA

- **Risco reputacional documentado:** Brand24 (mai/2026) vê imagens de produto de IA liderando a hostilidade; a pesquisa Sprout (1º tri/2026) mostra rejeição entre a Geração Z; experimentos da Copenhagen Business School mostram queda causal por **rótulo visível de IA**.
- **Efeito algorítmico não comprovado:** só um fornecedor (SocialNexis, nível D, sem método) relata alcance menor e "quase nenhum" salvamento; a mesma fonte vê gráficos e diagramas gerados como exceção funcional.
- **Procedência:** o LinkedIn exibe o ícone "CR" em imagem ou vídeo assinado com C2PA/Content Credentials. Modelos da OpenAI incluem C2PA e os do Gemini usam marca d'água SynthID. Não remova metadados para esconder a origem; divulgue o uso de IA quando for relevante.
- A trava da skill é prudência de produto, não um achado empírico definitivo. `ad.py image-prompt` e `ad.py generate` **bloqueiam** (exit 2) pedidos de foto de pessoa/equipe/retrato, "foto minha/de", imagem realista, `photo of`, `cinematic`/`DSLR` e banco de imagens; `--allow-photoreal` é o único bypass (não recomendado).

## 2. Árvore de decisão

| O post mostra… | Use | Comando |
|---|---|---|
| uma tela do produto | print real | `ad.py capture product-screenshot` |
| um comando no terminal | gravação com VHS (`.tape` versionado) | `ad.py capture terminal-demo --commands 'a; b' --out demo.tape` |
| código | captura 5–20 linhas, tema escuro, 2× | `ad.py capture code-screenshot` |
| arquitetura/fluxo | Excalidraw; ou fundo estilizado por IA com rótulos reais sobrepostos | `ad.py capture diagram` / `ad.py image-prompt --type diagram` |
| um resultado numérico | gráfico do seu notebook ou card com **o número real** | `ad.py capture chart` / `ad.py image-prompt --type stat-card` |
| a pessoa (fundador/dev) | foto real com consentimento | `ad.py capture person-photo` |
| uma sequência de passos | carrossel PDF 4:5 | `ad.py capture carousel` |
| capa tipográfica | card com headline | `ad.py image-prompt --type cover` |

## 3. Captura real

- **Print do produto:** responda uma pergunta por imagem; dados de demonstração; recorte só o painel relevante; exporte em 2×; cubra segredos e PII com **retângulo 100% opaco** (blur e mosaico podem ser revertidos); teste em ~600 px de largura (de 1920 para 600 px um rótulo de 24 px vira ~7,5 px). Recorte não é apagamento: o bug *aCropalypse* (CVE-2023-28303, corrigido em março/2023) deixava recuperar o trecho cortado.
  Em comprovantes/checkout, os campos que mais escapam são os de **Pix** (CPF/CNPJ, nome do pagador, chave Pix, `endToEndId`, QR code e o "copia e cola") e **`DATABASE_URL`/DSN** (host, usuário, senha) em terminais, `.env` e painéis de banco; e-mails, telefones e nomes de pessoas reais também saem da imagem. Se os dados da tela são inventados, escreva **"dados fictícios"** na legenda.
- **Gravação de tela:** uma ação em três tempos (estado inicial → comando → resultado); assuma reprodução **sem som** e ponha legenda; MP4/WebM para as redes e GIF leve (600–640 px, 10 fps) só para README. Screen Studio e CleanShot X são só macOS; nenhum borra dados ao vivo.
- **Terminal (VHS):** `ad.py capture terminal-demo --commands 'git clone …; ./run --bench@5s' --setup 'cargo install pgcrate' --pause 3s --size 1920x1080 --platform linkedin --out demo.tape` gera o arquivo com `Output`, `Set FontSize/Width/Height/Padding/TypingSpeed/Theme`, `Type/Enter/Sleep` e, se houver `--setup`, `Hide … Wait+Line /[$#%>][ ]*$/ … Show` para preparar o ambiente sem gravar. O `Wait` do VHS tem **timeout padrão de 15 s** (README, commit `ce3c02e8`, lido em 03/12/2026): builds mais longos que isso precisam rodar fora do tape ou já estar prontos. O `--size` explícito mantém a fonte em 46 px (~70 colunas em 1920×1080); sem ele, a fonte escala pela largura da rede e o comando mostra ~44 colunas em 1080 px — comandos longos quebram a linha, então encurte-os. Instalação: `brew install vhs` (macOS/Linux), `pacman -S vhs`, `scoop install vhs` (Windows) ou Docker.
- **Código:** o guia de estilo do Google contraindica imagens de código em documentação; em post social é aceitável **se** o código também estiver disponível em texto (alt text, Gist ou 1º comentário).

## 4. Foto da pessoa

1. **De quem é a foto?** Se é a **própria pessoa** (o fundador/dev se autorretrata), o consentimento dela é implícito: confirme o uso (posts e anúncios) e a legenda. Se é de **terceiros** (cliente, colega, convidado, plateia), obtenha **consentimento por escrito e para finalidade determinada** e guarde o registro. LGPD: foto que identifica é dado pessoal; consentimento livre, informado, inequívoco e para finalidade determinada (art. 5, 7 e 8); por escrito, em cláusula destacada (art. 8 §1); o ônus da prova é do controlador (art. 8 §2). Criança: consentimento específico de ao menos um dos pais (art. 14). Direito de imagem: CF art. 5º X e Código Civil art. 20. Cada aviso legal de `ad.py capture person-photo` cita o id correspondente da base (ex.: `cmp.lgpd.art8-consentimento-forma-prova`); não é aconselhamento jurídico.
2. Luz natural suave de janela, fundo liso a ~1 m, câmera na altura dos olhos; enquadramento vertical 4:5 para o feed. (Orientações de blogs de retrato, nível D: heurística, sem estudo; a superioridade da foto real sobre imagem de IA **não** tem estudo em feeds.)
3. **iPhone grava HEIC por padrão: exporte como JPEG antes** de `ad.py strip-gps` (o `strip-gps` atual reescreve JPEG; HEIC/AVIF não é reescrito). Remova GPS/EXIF: `ad.py strip-gps foto.jpg foto-limpa.jpg` (mantém a orientação). No iPhone: Ajustes › Privacidade e Segurança › Serviços de Localização › Câmera › Nunca.
4. Confira: `ad.py image-check foto-limpa.jpg --platform linkedin`.
5. **Direito autoral de quem clicou a foto: não verificado nesta pesquisa.** Não afirme que a empresa pode reutilizar a imagem; confirme a licença com o fotógrafo.

## 5. Prompt de imagem (IA)

`ad.py image-prompt --type <diagram|code-card|cover|carousel-slide|stat-card> --platform <rede> --title "…" --text "rótulo 1" --text "rótulo 2" --palette "#0B1220,#2F6BFF,#8AA4FF,#F5F7FA" --style dark|light --model-family gemini|gpt-image|flux|recraft|seedream|generic`

A estrutura vem das orientações da OpenAI, do Google e da BFL: tipo da peça e assunto; **texto exato entre aspas**, uma vez, com posição e tipografia; paleta (hex); composição com margens e espaço livre; proporção; exclusões. Diferenças por família:

- **gpt-image / generic:** declare as exclusões numa linha curta ("Exclude: …"); `quality` domina custo e latência.
- **gemini:** enquadramento **positivo** ("rua vazia", não "sem carros"); descreva a fonte de forma descritiva; todas as imagens levam SynthID.
- **flux:** sem prompt negativo; cores por hex associadas a objetos; modelos menores ainda erram texto.
- **recraft:** modelos vetoriais devolvem SVG (base64 de UTF-8).
- **seedream (ByteDance):** tratado como "só positivo" por prudência (não verificado); o teste do OpenRouter devolveu 2048×2048, então redimensione para o `size_px` da rede.

Casos que a skill trata explicitamente: `--type cover` sem `--text` usa um molde **sem headline**, com espaço reservado para sobrepor o texto depois; `--type stat-card` aceita **um** número em `--text` (dois valores numéricos dão erro; a legenda pode ir em `--title` ou como segundo texto não numérico); sem `--palette` o prompt usa a paleta padrão da skill e avisa para informar a da marca; o rascunho de alt text é encurtado para **≤120 caracteres**, sem cortar palavra.

Texto dentro de imagem melhorou mas **não é garantido** (teste do OpenRouter, 18/09/2026, 1 prompt, 6 modelos: 5 acertaram; um escreveu "SINGLE ORISION"). Revise letra por letra e, quando o texto for essencial, sobreponha-o com uma ferramenta determinística (Excalidraw, Figma, Canva).

Checklist depois de gerar: ortografia; rótulos e setas corretos; legível em 600 px; nenhum dado inventado; cores da marca; proporção/peso (`image-check`); sem segredos; alt text; decisão de divulgar o uso de IA.

## 6. Gerar via OpenRouter (opcional)

```
python scripts/ad.py generate --prompt-file prompt.txt --platform linkedin --out out/capa.png --dry-run   # mostra a requisição, não gasta
python scripts/ad.py generate --list-models        # catálogo vivo de /api/v1/images/models com os parâmetros de cada modelo
python scripts/ad.py generate --account            # limite/saldo da chave (mascarada)
python scripts/ad.py generate --prompt-file prompt.txt --platform linkedin --model google/gemini-3.1-flash-image --out out/capa.png
```

- Endpoint: `POST https://openrouter.ai/api/v1/images` (resposta em `data[].b64_json`, `usage.cost`). A Image API exige **saldo acima de US$ 1 antes de cada requisição**; nenhum modelo de imagem é gratuito.
- A chave vem de `OPENROUTER_API_KEY` (ambiente → `./.env` → `~/.secrets`); **nunca é impressa** (só máscara). Sem chave, tudo o mais da skill funciona.
- A skill consulta `GET /images/models` e **recusa antes de gastar** qualquer parâmetro que o modelo não declare (`resolution`, `quality`, `aspect_ratio`, `n`…); 429/5xx/timeouts fazem retry com backoff honrando `Retry-After`; 400/401/402/404 nunca repetem.
- Modelos de partida (confirme no catálogo; ele muda): `google/gemini-3.1-flash-image` (padrão), `openai/gpt-image-2` (qualidade/texto; mais caro), `recraft/recraft-v4.1-vector` (SVG), `black-forest-labs/flux-3-image-klein` (rascunho barato).
- Depois de gerar, a skill roda `image-check` do arquivo contra as specs da rede.

## 7. Validar o arquivo (`image-check`)

`ad.py image-check arquivo --platform <rede> [--asset image|gif|document|video] [--alt "…"] [-v]` lê os cabeçalhos (PNG, JPEG, GIF, WebP, PDF, MP4, WebM) **sem bibliotecas** e confere:

- formato aceito; **peso em bytes** (o aviso "MB decimal vs MiB": o Explorer do Windows mostra MiB com o rótulo "MB"; um "1,98 MB" lá pode passar de 2.000.000 bytes); limites consultivos quando a unidade é ambígua ou o cliente é antigo (Bluesky: 2.000.000 bytes, mas 1.000.000 em clientes antigos);
- dimensões, proporção sem corte, proporção recomendada; páginas e proporção do PDF (carrossel 4:5); duração do vídeo;
- **privacidade:** GPS no EXIF = erro; aparelho/software = informação;
- **procedência:** C2PA/Content Credentials, XMP de IA (`trainedAlgorithmicMedia`), prompt de gerador embutido em PNG;
- alt text (limite da rede, prefixo "imagem de", hashtags, URL, tamanho mínimo).

Miniatura do YouTube: `ad.py image-check miniatura.png --platform youtube` confere 3840×2160 (vídeo) ou 2160×3840 (Short) e o mínimo de 640 px no lado maior (a Ajuda pede largura na miniatura de vídeo e altura na de Short). O formato não é reprovado porque a Ajuda diz "such as JPG or PNG", lista aberta; o limite é 50 MB, sem unidade definida. Miniatura própria exige conta verificada e tem limite diário de envios (`yt.thumbnail.verified-and-daily-limit`). Título e miniatura que prometem o que o vídeo não mostra são spam (`ch.youtube.spam-metadata`).

## 8. Alt text

Comece pelo **fato principal** ("Gráfico de barras: latência p99 caiu de 200 ms para 84 ms após cache local"), não por "imagem de…"; transcreva o código ou o texto da captura; não repita o post nem cole hashtags. Limites: X 1.000, Bluesky 2.000, Threads 1.000, LinkedIn 4.086 (rec. <120). O Bluesky não permite editar post publicado: ative em Configurações › Acessibilidade a trava que exige alt text. Cerca de 74–80% dos posts do Bluesky com imagem estão sem alt: preencher destaca o seu.
