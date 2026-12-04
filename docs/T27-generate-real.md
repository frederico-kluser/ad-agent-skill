# T27 — teste real do `generate` com chave válida

> Registro da tarefa T27 de [`DEBITO_TECNICO.md`](DEBITO_TECNICO.md). Executado em **03/12/2026** com uma chave
> OpenRouter válida (a chave **não** é impressa, não está no repositório e não aparece neste arquivo: o comando mostra
> só a máscara e a origem). O arquivo gerado fica em `out/`, que está no `.gitignore`.

## 1. Chave e conta

```text
python scripts/ad.py generate --account
Conta OpenRouter: sk-or-v1-…9d4f · limite None · restante None · uso 402.709040498 · saldo não informado
```

`--account` funciona e mascara a chave (só os 4 últimos caracteres). A API não informa limite nem saldo para esta
chave; o campo `uso` é o total acumulado da conta, não o saldo disponível.

## 2. Prompt (saída do `image-prompt`)

```bash
python scripts/ad.py image-prompt --type stat-card --platform linkedin --title "Latência p99" --text "-58%" --json
```

- Asset: `stat-card` · plataforma LinkedIn · 4:5 · 1080×1350 px (pedido)
- Aviso esperado e correto: "paleta padrão da skill; informe a da marca com --palette"
- `negative_mode` conforme a família do modelo; prompt com 1.081 caracteres.

## 3. Geração (duas tentativas, dois modelos)

| Modelo | Latência | Custo (`usage.cost`) | Arquivo | Dimensão | `image-check` |
|---|---|---|---|---|---|
| `google/gemini-2.5-flash-image` | 6,9 s | US$ 0,038784 | `out/capa.png` | 896×1152 (7:9) | AJUSTAR — 0 erros, 3 avisos (razão 7:9 + C2PA + XMP de IA) |
| `openai/gpt-image-2` (`--quality medium`, `--aspect-ratio 4:5`) | 27,3 s | US$ 0,054620 | `out/capa-gpt.png` | **1232×1536 (4:5)** | AJUSTAR — **0 erros**, 1 aviso (`provenance.c2pa`) |

Comando da segunda (a que serve de referência):

```bash
python scripts/ad.py generate --prompt-file p.txt --platform linkedin \
  --model openai/gpt-image-2 --aspect-ratio 4:5 --quality medium --out out/capa-gpt.png
```

Detalhe do custo do `gpt-image-2`: US$ 0,00137 de prompt + US$ 0,05325 de completion (1.775 image tokens), total
US$ 0,05462. **Achado:** isso é ~4× o valor de "prompt curto" do item `img.openrouter.prices` (US$ 0,006–0,0135),
porque o custo escala com os **image tokens** (1.775 nesta peça) e não é tabela fixa. O item novo
[`img.openrouter.custo-medido-4x5-medium`](T27-generate-real.md) registra a medição, e o `caveat` do item de preços
segue valendo só para prompts curtos.

**Observação de campo (vale para a T24/T25):** o `gemini-2.5-flash-image` **ignora `--aspect-ratio`** e devolve
896×1152 (7:9), o que dispara `dims.ratio_no_crop`; ele também recusa `--resolution` com erro claro. Para 4:5 exato,
o `gpt-image-2` respeitou a proporção.

## 4. Verificação do arquivo e do texto

```text
python scripts/ad.py image-check out/capa-gpt.png --platform linkedin
IMAGE-CHECK · out/capa-gpt.png · png 1232×1536 (razão 4:5) · 1414699 bytes · plataforma linkedin → AJUSTAR (0 erros · 1 avisos)
  [AVISO] provenance.c2pa — metadados de procedência C2PA/Content Credentials: o LinkedIn pode exibir o selo CR
```

- **0 erros**: o arquivo passa nas specs da rede (formato, proporção, peso, dimensões).
- O único aviso é informativo: a imagem **tem** C2PA/Content Credentials (o LinkedIn pode exibir o selo CR). Não é
  defeito; é o comportamento esperado de imagem gerada por IA e está alinhado com a regra de rotular conteúdo sintético.
- **Texto correto**: a peça saiu com **"-58%"** e **"Latência p99"** (acento incluído), sem texto extra, sobre fundo
  azul-marinho com as linhas de acento da paleta padrão.
- Arquivo: `out/capa-gpt.png` (fora do git), 1.414.699 bytes, PNG.

## 5. O que este teste fecha e o que continua fora

- Fecha: o **caminho de sucesso** do `generate` contra a API real (chave válida, requisição, resposta, arquivo em
  disco, custo e latência lidos de `usage`), que a T27 pedia.
- Continua fora: **preços por modelo** não são medidos aqui além das duas amostras; `--list-models` lista 67 modelos,
  mas a tabela de preços por modelo é do item `img.openrouter.prices` (nível B, set/2026).
- A chave usada foi fornecida para este teste; **recomenda-se rotacioná-la** depois de qualquer teste que a tenha
  exposto em texto (histórico de chat, log, captura de tela).
