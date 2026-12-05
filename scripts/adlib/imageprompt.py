"""Prompts de imagem para ativos de post (NÃO fotorrealistas), guias de captura real e geração opcional via OpenRouter.

Política da skill (dados verificados): para post técnico/de produto, prefira ativo REAL (captura, diagrama, gráfico, foto autêntica).
Geração por IA serve a fundos/cards/diagramas estilizados com texto sobreposto por ferramenta determinística; não a "fotos" de gente/produto."""

from __future__ import annotations

import os
import re
import sys
from typing import Any

from . import kb
from . import textutil as tu
from .errors import AdError

ASSETS = "assets"
ALT_LIMIT = 120  # rascunho de alt text: recomendação do LinkedIn e limite duro da skill

# número/valor com unidade curta (a legenda de um stat-card não conta como segundo número)
_NUMBER_LIKE = re.compile(r"^[+-]?\s*(?:r\$|us\$|\$)?\s*\d[\d.,]*\s*(?:%|x|×|s|ms|min|h|k|mil|mi|m|gb|mb|kb|tb|px)?$", re.IGNORECASE)


# --------------------------------------------------------------------------- trava anti-fotorrealismo


def photoreal_hits(*texts: str | None) -> list[str]:
    """Trechos que pedem render fotorrealista de pessoas/produto/cena genérica (armadilha de imagens de IA)."""
    cfg = kb.load(ASSETS).get("photoreal_guard", {})
    hits: list[str] = []
    blob = kb.fold_text(" ".join(t for t in texts if t))
    for p in cfg.get("patterns", []):
        m = re.search(p, blob, re.IGNORECASE)
        if m:
            hits.append(m.group(0))
    return hits


def _guard_message() -> str:
    return kb.load(ASSETS).get("photoreal_guard", {}).get("message", "")


# --------------------------------------------------------------------------- alt text


def _looks_numeric(text: str) -> bool:
    """Valor com unidade curta ('-58%', '1,8 s', '200ms'); legenda como 'p99 caiu 58%' não é."""
    return bool(_NUMBER_LIKE.fullmatch(text.strip()))


def _truncate_words(text: str, limit: int) -> str:
    """Corta em fronteira de palavra e fecha com '…': nunca no meio de uma palavra."""
    if len(text) <= limit:
        return text
    out = ""
    for word in text.split(" "):
        candidate = word if not out else out + " " + word
        if len(candidate) + 1 > limit:
            break
        out = candidate
    return (out.rstrip(" ,;:-") if out else "") + "…"


def _alt_text(at: dict, subject: str, texts: list[str], limit: int = ALT_LIMIT) -> str:
    """Rascunho de alt text ≤ limit: primeiro encurta a lista de textos, depois trunca em palavra."""
    for n in range(len(texts), -1, -1):
        kept = texts[:n]
        alt = at["alt_template"].format(subject=subject, texts=", ".join(kept) if kept else subject)
        if len(alt) <= limit:
            return alt
    return _truncate_words(alt, limit)


# --------------------------------------------------------------------------- prompt


def _ratio_for(platform: str) -> dict:
    pr = kb.load(ASSETS)["platform_ratios"]
    key = kb.load("platforms").get("aliases", {}).get(platform.lower(), platform.lower())
    if key not in pr or not pr[key]:
        raise AdError(f"plataforma sem proporção de imagem configurada: {platform}", hint="use linkedin|x|threads|bluesky|reddit|youtube")
    return pr[key]


def _palette_desc(palette: str | None, style: str) -> tuple[str, str]:
    cfg = kb.load(ASSETS)["styles"][style]
    if palette:
        cols = [c.strip() for c in palette.split(",") if c.strip()]
        if not cols:
            raise AdError("paleta vazia", hint="informe cores hex separadas por vírgula, ex.: --palette '#0B1220,#2F6BFF,#F5F7FA'")
        for c in cols:
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
                raise AdError(f"cor inválida: {c}", hint="use hex de 6 dígitos, ex.: #2F6BFF")
        names = ["background", "primary accent", "secondary", "text"]
        desc = ", ".join(f"{c} ({names[i] if i < len(names) else 'accent'})" for i, c in enumerate(cols))
        return desc, cols[0]
    return cfg["default_palette_desc"], ""


def build_prompt(asset: str, platform: str, title: str | None, texts: list[str] | None, palette: str | None, style: str, family: str,
                 allow_photoreal: bool = False) -> dict:
    data = kb.load(ASSETS)
    types = data["asset_types"]
    if asset not in types:
        raise AdError(f"tipo de ativo desconhecido: {asset}", hint="use: " + ", ".join(sorted(types)))
    fams = data["model_families"]
    if family not in fams:
        raise AdError(f"família de modelo desconhecida: {family}", hint="use: " + ", ".join(sorted(fams)))
    at = types[asset]
    fam = fams[family]
    ratio = _ratio_for(platform)
    texts = [t.strip() for t in (texts or []) if t and t.strip()]
    warnings: list[str] = []
    hits = photoreal_hits(title, " ".join(texts))
    if hits:
        detail = "o prompt pede imagem fotorrealista (" + ", ".join(sorted(set(hits))[:3]) + "). " + _guard_message()
        if not allow_photoreal:
            raise AdError(detail, hint="use ad.py capture person-photo|product-screenshot para o ativo real, ou reescreva como card/diagrama estilizado; --allow-photoreal ignora a trava (não recomendado)")
        warnings.append("pedido fotorrealista aceito por --allow-photoreal (" + ", ".join(sorted(set(hits))[:3]) + "): " + _guard_message())
    limits = data["text_limits"]
    if len(texts) > limits["max_items"]:
        warnings.append(f"mais de {limits['max_items']} textos na imagem: modelos erram ortografia/posição com muito texto; mande os rótulos reais para uma ferramenta determinística (Excalidraw/Figma/Canva).")
    for t in texts:
        if len(t.split()) > limits["max_words_each"]:
            warnings.append(f"o texto '{t[:40]}…' passa de {limits['max_words_each']} palavras; frases longas costumam sair com erro.")
    if asset == "stat-card" and sum(1 for t in texts if _looks_numeric(t)) >= 2:
        raise AdError("stat-card aceita um número: use --text uma vez para o número e --title para a legenda",
                      hint="ponha o segundo valor no texto do post; o card exclui números extras")
    if not palette:
        warnings.append("paleta padrão da skill; informe a da marca com --palette '#hex1,#hex2,…'")
    palette_desc, _bg = _palette_desc(palette, style)
    style_cfg = data["styles"][style]
    quoted = "; ".join(f'"{t}"' for t in texts) if texts else "(a text-free image with clear negative space reserved for an overlay)"
    subject = title or at.get("default_subject", "the key idea of the post")
    mode = fam["negative"]
    vals = dict(
        platform_name=kb.platform(platform)["name"], subject=subject, texts=quoted, palette=palette_desc, background=style_cfg["background"],
        ratio=ratio["ratio"], size=ratio["size"], margin=data["safe_zone"]["margin_pct"], bottom=data["safe_zone"]["bottom_pct"],
    )
    template = at["template"] if texts else at.get("template_no_text", at["template"])
    body = template.format(tail=data["tails"][mode].format(**vals), **vals)
    exclusions = list(at.get("exclusions", [])) + list(data.get("global_exclusions", []))
    if mode == "explicit":
        prompt = body + "\nExclude: " + "; ".join(exclusions) + "."
    else:
        prompt = body
    alt = _alt_text(at, subject, texts)
    return {
        "asset": asset,
        "label": at["label"],
        "platform": platform,
        "aspect_ratio": ratio["ratio"],
        "size_px": ratio["size"],
        "model_family": family,
        "prompt": prompt,
        "exclusions": exclusions,
        "negative_mode": mode,
        "negative_note": fam["negative_note"],
        "model_tips": fam.get("tips", []),
        "openrouter_models": fam.get("openrouter_models", []),
        "alt_text_draft": alt,
        "prefer_real": at["prefer_real"],
        "post_generation_checklist": data["post_generation_checklist"],
        "metadata_note": data["metadata_note"],
        "image_api_notes": data.get("image_api_notes", []),
        "warnings": warnings,
        "text_policy": at["text_policy"],
    }


def render_prompt(r: dict) -> str:
    L = [f"PROMPT DE IMAGEM · {r['label']} · {r['platform']} ({r['aspect_ratio']}, {r['size_px']}) · família {r['model_family']}", ""]
    if r["warnings"]:
        for w in r["warnings"]:
            L.append(f"AVISO: {w}")
        L.append("")
    L.append("Antes de gerar: " + r["prefer_real"])
    L.append("")
    L.append("PROMPT (cole no modelo):")
    L.append(r["prompt"])
    L.append("")
    L.append(f"Negativas: {r['negative_note']}")
    if r["negative_mode"] != "explicit":
        L.append("  (lista de exclusões, para referência): " + "; ".join(r["exclusions"][:6]) + "…")
    L.append(f"Texto na imagem: {r['text_policy']}")
    L.append("")
    L.append("Alt text (rascunho; ajuste ao resultado real): " + r["alt_text_draft"])
    L.append("")
    L.append("Dicas do modelo:")
    L += [f"  - {t}" for t in r["model_tips"]]
    if r["openrouter_models"]:
        L.append("Modelos sugeridos no OpenRouter (confirme com: ad.py generate --list-models): " + ", ".join(r["openrouter_models"]))
    L.append("")
    L.append("Revise o resultado ANTES de publicar:")
    L += [f"  [ ] {c}" for c in r["post_generation_checklist"]]
    L.append("")
    L.append(r["metadata_note"])
    if r.get("image_api_notes"):
        L.append("")
        L.append("Ao gerar via API (OpenRouter):")
        L += [f"  - {n}" for n in r["image_api_notes"]]
    return "\n".join(L)


def run_cli(a: Any) -> int:
    from .cli import emit

    r = build_prompt(a.type, a.platform, a.title, a.text, a.palette, a.style, a.model_family,
                     allow_photoreal=getattr(a, "allow_photoreal", False))
    emit(r, a.json, render_prompt)
    return 0


# --------------------------------------------------------------------------- captura real

# Sintaxe do .tape conferida no README oficial do VHS (branch main,
# commit ce3c02e8d90d4b59cd2489397c120e1e081997e8), lido em 03/12/2026 em
# https://raw.githubusercontent.com/charmbracelet/vhs/main/README.md:
# Output/Require/Set no topo; Type/Enter/Sleep; Hide/Show; Wait+Line /regex/
# (espera o regex na última linha; timeout padrão de 15 s).
# O item de kb `tool.vhs.wait` NÃO existe nesta base: precisa ser criado pelo integrador.
VHS_README = "https://raw.githubusercontent.com/charmbracelet/vhs/main/README.md"
VHS_COMMIT = "ce3c02e8d90d4b59cd2489397c120e1e081997e8"
TAPE_COLUMNS_MIN = 70  # abaixo disso um comando longo quebra a linha no vídeo
HEAVY_COMMANDS = ("install", "build", "compile", "cargo", "npm i", "pip install", "docker")
_TIME_RE = re.compile(r"^\d+(?:\.\d+)?(?:ms|s)$")
_COMMAND_PAUSE_RE = re.compile(r"^(.*\S)@(\d+(?:\.\d+)?(?:ms|s))$")


def _time_value(value: str | None, flag: str) -> str:
    text = (value or "").strip()
    if not _TIME_RE.fullmatch(text):
        raise AdError(f"{flag} inválido: {text or '(vazio)'}", hint="use milissegundos ou segundos, ex.: 3s ou 500ms")
    return text


def _split_command_pause(command: str) -> tuple[str, str | None]:
    """`cmd@5s` -> ('cmd', '5s'); o sufixo só vale quando é um tempo (e-mail/URL com @ ficam intactos)."""
    m = _COMMAND_PAUSE_RE.fullmatch(command.strip())
    if m:
        return m.group(1).strip(), m.group(2)
    return command.strip(), None


def _parse_size(value: str | None) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", (value or "").strip().lower())
    if not m:
        raise AdError(f"--size inválido: {value}", hint="use LARGURAxALTURA em pixels, ex.: 1920x1080")
    return int(m.group(1)), int(m.group(2))


def _tape_geometry(size: tuple[int, int] | None, platform: str, cfg: dict) -> tuple[int, int, int]:
    """(largura, altura, fonte): no padrão a fonte escala do exemplo oficial (46 px @ 1200 px) pela largura da rede."""
    if size:
        return size[0], size[1], int(cfg["font_at_1200"])
    ratio = _ratio_for(platform)
    w, h = (int(x) for x in ratio["size"].split("x"))
    return w, h, max(24, round(cfg["font_at_1200"] * w / 1200))


def _tape_escape(command: str) -> str:
    return command.replace("\\", "\\\\").replace('"', '\\"')


def _tape(name: str, commands: list[str], platform: str, title: str | None, setup: list[str] | None = None,
          pause: str | None = None, size: tuple[int, int] | None = None) -> str:
    """Gera o .tape do VHS (v2): preparação escondida com Wait, pausa por comando (`cmd@5s`) e tamanho explícito.

    Sintaxe validada no README do VHS (VHS_README, commit VHS_COMMIT, acesso 03/12/2026): `Hide`/`Show`,
    `Type`/`Enter`/`Sleep` e `Wait+Line /regex/`. Atenção: o `Wait` tem timeout padrão de 15 s; builds mais
    longos que isso devem rodar fora do tape. O item de kb `tool.vhs.wait` ainda precisa ser criado.
    """
    cfg = kb.load(ASSETS)["tape"]
    default_pause = _time_value(pause or cfg["pause_after_command"], "--pause")
    w, h, font = _tape_geometry(size, platform, cfg)
    L = [f"# {title or name}: gerado por ad.py capture terminal-demo (revise antes de usar)",
         f"Output {name}.mp4", f"Output {name}.gif",
         f"Set FontSize {font}", f"Set Width {w}", f"Set Height {h}", f"Set Padding {cfg['padding']}",
         f"Set TypingSpeed {cfg['typing_speed']}", f'Set Theme "{cfg["theme"]}"', "",
         "Hide", f'Type "{cfg["prep"]}"', "Enter"]
    for raw in setup or []:
        cmd, custom = _split_command_pause(raw)
        L += [f'Type "{_tape_escape(cmd)}"', "Enter", f"Sleep {custom}" if custom else cfg["setup_wait"]]
    L += ["Show", "Sleep 500ms", ""]
    for raw in commands:
        cmd, custom = _split_command_pause(raw)
        L += [f'Type "{_tape_escape(cmd)}"', "Enter", f"Sleep {custom or default_pause}"]
    L += ["", f"Sleep {cfg['hold_result']}"]
    return "\n".join(L) + "\n"


def run_capture_cli(a: Any) -> int:
    from .cli import emit

    guides = kb.load(ASSETS)["capture"]
    if not a.kind:
        rows = [{"id": k, "label": v["label"]} for k, v in sorted(guides.items())]
        emit(rows, a.json, lambda rs: "Tipos de captura (ad.py capture <tipo>):\n" + "\n".join(f"  {r['id']:20} {r['label']}" for r in rs))
        return 0
    if a.kind not in guides:
        raise AdError(f"tipo de captura desconhecido: {a.kind}", hint="use: " + ", ".join(sorted(guides)))
    g = dict(guides[a.kind])
    if a.platform:
        _ratio_for(a.platform)  # valida a plataforma (erro claro se desconhecida)
    setup_raw = getattr(a, "setup", None)
    pause_raw = getattr(a, "pause", None)
    size_raw = getattr(a, "size", None)
    if a.kind != "terminal-demo" and any((setup_raw, pause_raw, size_raw)):
        raise AdError("--setup, --pause e --size só valem para terminal-demo", hint="remova as opções ou use: ad.py capture terminal-demo --commands '...'")
    if a.kind == "terminal-demo" and (a.commands or setup_raw):
        cmds = [c.strip() for c in (a.commands or "").split(";") if c.strip()]
        setup = [c.strip() for c in (setup_raw or "").split(";") if c.strip()]
        if setup_raw and not setup:
            raise AdError("--setup não contém nenhum comando", hint="separe os comandos com ponto e vírgula, ex.: --setup 'cargo install pgcrate'")
        if setup and not cmds:
            raise AdError("--setup sem --commands: o .tape ficaria só com a preparação escondida", hint="passe os comandos visíveis em --commands")
        from . import lint as _lint

        leaked = _lint.find_secret_names((a.commands or "") + ";" + (setup_raw or ""))
        if leaked:
            raise AdError("os comandos contêm uma credencial (" + ", ".join(leaked[:2]) + "): o .tape iria para o git e para o vídeo", hint="use uma variável de ambiente já exportada (ex.: $OPENROUTER_API_KEY) em vez do valor")
        if not cmds:
            raise AdError("--commands não contém nenhum comando", hint="separe os comandos com ponto e vírgula, ex.: --commands 'git clone URL; ./run --bench'")
        pause = _time_value(pause_raw, "--pause") if pause_raw else None
        size = _parse_size(size_raw) if size_raw else None
        for raw in cmds:
            plain, _custom = _split_command_pause(raw)
            heavy = [token for token in HEAVY_COMMANDS if token in plain.lower()]
            if heavy:
                print(f"AVISO: o comando '{plain[:60]}' parece instalar/compilar ({heavy[0]}); mova para --setup "
                      "(entre Hide e Show) para não ser digitado com o build rodando.", file=sys.stderr)
        cfg = kb.load(ASSETS)["tape"]
        w, h, font = _tape_geometry(size, a.platform, cfg)
        name = os.path.splitext(os.path.basename(a.out))[0] if a.out else "demo"
        tape = _tape(name, cmds, a.platform, a.title, setup=setup, pause=pause, size=size)
        g["tape"] = tape
        g["terminal"] = {"width": w, "height": h, "font": font, "columns": round(w / (font * 0.6)),
                         "columns_min": TAPE_COLUMNS_MIN}
        if a.out:
            out_dir = os.path.dirname(os.path.abspath(a.out))
            os.makedirs(out_dir, exist_ok=True)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(tape)
            g["tape_path"] = os.path.abspath(a.out)

    def render(x):
        L = [f"CAPTURA · {x['label']}", ""]
        L.append("Passo a passo:")
        L += [f"  {i}. {s}" for i, s in enumerate(x["steps"], 1)]
        if x.get("tools"):
            L.append("")
            L.append("Ferramentas:")
            L += [f"  - {k}: {v}" for k, v in x["tools"].items()]
        L.append("")
        L.append("Checagens antes de publicar:")
        L += [f"  [ ] {c}" for c in x["checks"]]
        if x.get("legal"):
            L.append("")
            L.append("Privacidade/consentimento (não é aconselhamento jurídico):")
            for c in x["legal"]:
                if isinstance(c, dict):
                    refs = c.get("kb") or []
                    L.append(f"  ! {c['text']}" + (f"  [kb: {', '.join(refs)}]" if refs else ""))
                else:
                    L.append(f"  ! {c}")
        if x.get("caveats"):
            L.append("")
            L.append("O que NÃO está verificado:")
            L += [f"  ? {c}" for c in x["caveats"]]
        if x.get("tape"):
            terminal = x.get("terminal")
            if terminal:
                L.append("")
                L.append(f"Terminal: {terminal['width']}×{terminal['height']} px · fonte {terminal['font']} px ≈ {terminal['columns']} colunas")
                if terminal["columns"] < terminal["columns_min"]:
                    L.append(f"  AVISO: ~{terminal['columns']} colunas (< {terminal['columns_min']}): comandos longos quebram a linha no vídeo; "
                             "encurte os comandos ou use --size 1920x1080 (≈70 colunas com a fonte padrão).")
            L.append("")
            L.append("Arquivo .tape gerado" + (f" em {x['tape_path']}" if x.get("tape_path") else "") + " (rode: vhs " + (os.path.basename(x.get("tape_path", "demo.tape"))) + "):")
            L.append(x["tape"])
        L.append("Depois de capturar: ad.py image-check <arquivo> --platform " + a.platform)
        return "\n".join(L)

    emit(g, a.json, render)
    return 0


# --------------------------------------------------------------------------- geração (OpenRouter, opcional)


def _supported_params(models: list[dict], model: str) -> set[str] | None:
    for m in models:
        if m["id"] == model:
            return set(m.get("supported_parameters", []))
    return None


def run_generate_cli(a: Any) -> int:
    from . import openrouter
    from .cli import emit

    key, origin = openrouter.load_api_key()
    if a.account and not key:
        raise AdError("OPENROUTER_API_KEY ausente", hint="exporte a variável (sk-or-v1-...; crie em https://openrouter.ai/keys) ou ponha OPENROUTER_API_KEY=... num .env (fora do git)", code=4)
    if a.account:
        st = openrouter.account_status(key)
        emit(st, a.json, lambda s: f"Conta OpenRouter: {s.get('key_masked')} · limite {s.get('limit')} · restante {s.get('limit_remaining')} · uso {s.get('usage')} · "
             f"{'saldo suficiente para a Image API (> US$ 1)' if s.get('enough_for_images') else 'ATENÇÃO: a Image API exige saldo acima de US$ 1' if s.get('enough_for_images') is False else 'saldo não informado'}")
        return 0
    if a.list_models:
        models = openrouter.list_image_models(key)
        rec = openrouter.RECOMMENDED_MODELS
        out = {"count": len(models), "recommended": rec, "models": models}

        def render(o):
            L = [f"{o['count']} modelos na Image API do OpenRouter (parâmetros aceitos por modelo):"]
            for m in o["models"]:
                L.append(f"  {m['id']:48} {', '.join(m['supported_parameters'])}")
            L.append("")
            L.append("Curadoria (pista, não garantia): " + str(o["recommended"]))
            return "\n".join(L)

        emit(out, a.json, render)
        return 0
    prompt = a.prompt
    if a.prompt_file:
        if not os.path.isfile(a.prompt_file):
            raise AdError(f"arquivo de prompt não encontrado: {a.prompt_file}", hint="gere um com: ad.py image-prompt --type cover --json > prompt.json e extraia o campo prompt")
        with open(a.prompt_file, "rb") as fh:
            _data = fh.read()
        prompt, _encoding, _warning = tu.decode_bytes(_data)
        if _warning:
            import sys

            print(_warning, file=sys.stderr)
    if not prompt or not prompt.strip():
        raise AdError("prompt vazio", hint="use --prompt '...' ou --prompt-file arquivo.txt (veja: ad.py image-prompt)")
    from . import lint as _lint

    leaked = _lint.find_secret_names(prompt)
    if leaked:
        raise AdError("o prompt contém uma credencial (" + ", ".join(leaked[:2]) + "): ele seria enviado ao provedor de imagens", hint="remova a credencial do prompt e rotacione-a se ela já saiu da sua máquina")
    request = re.split(r"\n\s*Exclude:", prompt, maxsplit=1)[0]  # a linha 'Exclude:' do image-prompt cita 'photorealistic' para EXCLUIR; não é pedido
    hits = photoreal_hits(request)
    if hits and not a.allow_photoreal:
        raise AdError("o prompt pede imagem fotorrealista (" + ", ".join(sorted(set(hits))[:3]) + "). " + _guard_message(),
                      hint="use ad.py capture person-photo|product-screenshot para o ativo real, ou reescreva como card/diagrama estilizado; --allow-photoreal ignora a trava (não recomendado)")
    model = a.model or kb.load(ASSETS)["default_model"]
    aspect = a.aspect_ratio or (_ratio_for(a.platform)["ratio"] if a.platform else None)
    kwargs: dict[str, Any] = dict(aspect_ratio=aspect, quality=a.quality, n=a.n, overwrite=a.overwrite, dry_run=a.dry_run)
    notes: list[str] = []
    if not a.dry_run and not key:
        raise AdError("OPENROUTER_API_KEY ausente", hint="exporte a variável (sk-or-v1-...; crie em https://openrouter.ai/keys) ou ponha OPENROUTER_API_KEY=... num .env (fora do git); use --dry-run para ver a requisição sem chave", code=4)
    if not a.dry_run:
        models = openrouter.list_image_models(key)
        sup = _supported_params(models, model)
        if sup is None:
            raise AdError(f"modelo não encontrado na Image API: {model}", hint="liste com: ad.py generate --list-models")
        res = a.resolution or kb.load(ASSETS).get("default_resolution")
        if res and "resolution" in sup:
            kwargs["resolution"] = res
        elif res and a.resolution:
            raise AdError(f"o modelo {model} não aceita 'resolution'", hint="remova --resolution ou escolha outro modelo (ad.py generate --list-models)")
        if aspect and "aspect_ratio" not in sup:
            notes.append("o modelo não declara 'aspect_ratio'; a proporção pedida pode não ser respeitada")
            kwargs["aspect_ratio"] = None
        if a.quality and "quality" not in sup:
            raise AdError(f"o modelo {model} não aceita 'quality'", hint="remova --quality ou escolha outro modelo")
        kwargs["models_cache"] = models
    elif a.resolution:
        kwargs["resolution"] = a.resolution
    res_out = openrouter.generate_image(prompt, model, a.out, key=key, validate_params=not a.dry_run, **kwargs)
    res_out["notes"] = list(res_out.get("notes", [])) + notes
    if a.dry_run:
        emit(res_out, a.json, lambda r: "DRY-RUN (nada foi enviado nem gasto):\n" + f"  POST {r['url']}\n  corpo: {r['body']}\n  saída: {r['out_path']}\n  chave: origem {origin}")
        return 0
    # valida o arquivo gerado contra as specs da plataforma
    checks = []
    if a.platform:
        try:
            from . import imagecheck

            specs = dict(kb.platform(a.platform).get("media", {}))
            specs["platform"] = a.platform
            for f in res_out["files"]:
                checks.append(imagecheck.check_file(f["path"], specs))
        except Exception as exc:  # noqa: BLE001
            notes.append(f"image-check indisponível: {exc.__class__.__name__}")
    res_out["image_check"] = [{"file": c["file"], "verdict": c["verdict"], "counts": c["counts"]} for c in checks]

    def render(r):
        L = [f"OK · modelo {r['model']} · custo {r.get('cost')}"]
        for f in r["files"]:
            L.append(f"  arquivo: {f['path']} ({f['bytes']} bytes, {f['media_type']}, {f.get('width')}×{f.get('height')})")
        for c in r["image_check"]:
            L.append(f"  image-check: {c['verdict']} {c['counts']}")
        for n in r.get("notes", []):
            L.append(f"  nota: {n}")
        L.append("  Lembrete: revise ortografia/rótulos no resultado; imagens de IA podem trazer C2PA/SynthID (o LinkedIn pode exibir o selo CR).")
        return "\n".join(L)

    emit(res_out, a.json, render)
    return 0
