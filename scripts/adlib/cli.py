"""CLI da ad-agent-skill: agents, titles, lint, fold, limits, kb, rules, where, expect, blueprint, compliance, checklist, image-prompt, capture, image-check, strip-gps, generate, doctor."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from . import __version__, kb
from . import textutil as tu
from .errors import AdError

SEV_LABEL = {"error": "ERRO ", "warn": "AVISO", "info": "INFO "}
VERDICT_LABEL = {"reprovado": "REPROVADO", "ajustar": "AJUSTAR", "aprovado": "APROVADO"}
LINT_KINDS = ("post", "title", "comment", "thread", "alt")
LINT_LANGS = ("auto", "pt", "en")
SEVERITIES = ("info", "warn", "error")
OUTPUT_LANGS = ("pt", "en", "auto")

_OUTPUT_LANG = "pt"


def _scan_output_lang(argv: list[str]) -> str:
    """Descobre `--output-lang en` antes do argparse, para os erros também saírem em inglês."""
    for i, token in enumerate(argv):
        if token == "--output-lang" and i + 1 < len(argv):
            return "en" if argv[i + 1] == "en" else "pt"
        if token.startswith("--output-lang="):
            return "en" if token.split("=", 1)[1] == "en" else "pt"
    return "pt"


def _t(key: str, default: str, **params) -> str:
    """Texto de interface em inglês (fallback `[pt]`); só chamado quando a saída pedida é inglês."""
    from .lint import ui_text

    return ui_text(key, default, **params)


def _fmt_error(exc: AdError) -> str:
    if _OUTPUT_LANG != "en":
        return exc.format()
    if exc.hint:
        return f"Error: {exc.message} — Fix: {exc.hint}"
    return f"Error: {exc.message}"


def _choice(value: str, allowed: tuple[str, ...], name: str) -> str:
    """Valida um valor de opção com mensagem em português (o `choices` do argparse fala inglês)."""
    if value not in allowed:
        if _OUTPUT_LANG == "en":
            raise AdError(f"{name} invalid: {value}", hint="use: " + ", ".join(allowed))
        raise AdError(f"{name} inválido: {value}", hint="use: " + ", ".join(allowed))
    return value


# --------------------------------------------------------------------------- E/S


def _utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass


def read_input(path: str | None, text: str | None) -> str:
    if text is not None:
        return text
    if path in (None, "-"):
        if sys.stdin is None or sys.stdin.isatty():
            if _OUTPUT_LANG == "en":
                raise AdError("no text received", hint="pass a file (ad.py lint post.txt), --text '...' or pipe it through stdin (ad.py lint -)")
            raise AdError("nenhum texto recebido", hint="passe um arquivo (ad.py lint post.txt), --text '...' ou envie por stdin (ad.py lint -)")
        return sys.stdin.read()
    if not os.path.isfile(path):
        if _OUTPUT_LANG == "en":
            raise AdError(f"file not found: {path}", hint="check the path; quote it if it contains spaces")
        raise AdError(f"arquivo não encontrado: {path}", hint="confira o caminho; use aspas se houver espaços")
    with open(path, "rb") as fh:
        data = fh.read()
    text, _encoding, warning = tu.decode_bytes(data)
    if warning:
        print(warning, file=sys.stderr)
    return text


def emit(obj, as_json: bool, render=None) -> None:
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    elif render:
        print(render(obj))
    else:
        print(obj)


# --------------------------------------------------------------------------- lint


def _src_titles(slugs: list[str]) -> list[str]:
    try:
        srcs = kb.sources()
    except AdError:
        return slugs
    out = []
    for s in slugs:
        e = srcs.get(s)
        out.append(f"[{e.get('tier', '?')}|{e.get('type', '?')}] {e['title']} — {e.get('url', '')}" if e else s)
    return out


def render_lint(r: dict, show_sources: bool = True, max_evidence: int = 3, out_lang: str = "pt") -> str:
    en = out_lang == "en"

    def t(key: str, pt: str, **params) -> str:
        return _t(key, pt, **params) if en else pt

    c = r["counts"]
    st = r["stats"]
    hidden = int(r.get("hidden") or 0)
    sev_label = {"error": "ERROR", "warn": "WARN", "info": "INFO"} if en else SEV_LABEL
    verdict = ({"reprovado": "FAILED", "ajustar": "ADJUST", "aprovado": "APPROVED"}[r["verdict"]] if en else VERDICT_LABEL[r["verdict"]]) \
        + (t("lint.approved_note", " (sem achados de forma)") if r["verdict"] == "aprovado" else "")
    lines = []
    lines.append(t("lint.header", f"LINT · {r['platform']} · {r['kind']} · idioma {r['lang']}  →  VEREDITO: {verdict}  "
                   f"({c['error']} erros · {c['warn']} avisos · {c['info']} infos)", platform=r["platform"], kind=r["kind"], lang=r["lang"],
                   verdict=verdict, errors=c["error"], warnings=c["warn"], infos=c["info"]))
    if hidden:
        lines.append(t("lint.hidden", f"({hidden} achado(s) de severidade menor oculto(s) por --min-severity)", n=hidden))
    lines.append(t("lint.stats", f"Texto: {st['chars']} caracteres (UTF-16: {st['utf16']}; grafemas: {st['graphemes']}) · {st['words']} palavras · {st['paragraphs']} parágrafos · "
                   f"{st['sentences']['count']} frases (média {st['sentences']['mean']} palavras, CV {st['sentences']['cv']}) · {st['hashtags']} hashtags · {st['links']} links",
                   chars=st["chars"], utf16=st["utf16"], graphemes=st["graphemes"], words=st["words"], paragraphs=st["paragraphs"],
                   sentences=st["sentences"]["count"], mean=st["sentences"]["mean"], cv=st["sentences"]["cv"],
                   hashtags=st["hashtags"], links=st["links"]))
    native = r.get("native") or {}
    if native.get("posts"):
        lines.append(t("lint.native_posts", f"Contagem nativa ({native.get('label', 'da plataforma')}) por post:", label=native.get("label", "da plataforma")))
        for post in native["posts"]:
            lines.append(t("lint.native_post", f"  post {post['post']}: {post['count']}/{post['limit']}",
                           post=post["post"], count=post["count"], limit=post["limit"]))
    elif native.get("count") is not None:
        limit = native.get("limit")
        shown = limit if limit is not None else "?"
        lines.append(t("lint.native_count", f"Contagem: {native['count']}/{shown} ({native.get('label', 'da plataforma')})",
                       count=native["count"], limit=shown, label=native.get("label", "da plataforma")))
    if "fold" in r:
        f = r["fold"]
        lines.append(t("lint.fold_title", "Dobra (o leitor vê antes do 'ver mais'):"))
        lines.append(t("lint.fold_mobile", f"  celular  : {f['mobile']!r}", text=f["mobile"]))
        lines.append(t("lint.fold_desktop", f"  desktop  : {f['desktop']!r}", text=f["desktop"]))
    lines.append("")
    used: list[str] = []
    for f in r["findings"]:
        lines.append(f"[{sev_label[f['severity']]}] {f['id']}" + (f" ×{f['count']}" if f["count"] > 1 else "") + f" — {f['message']}"
                     + (t("lint.grade", f"  (evidência: {f['grade']})", grade=f["grade"]) if f.get("grade") else ""))
        if f["fix"]:
            lines.append(t("lint.fix", f"        Como corrigir: {f['fix']}", fix=f["fix"]))
        for ev in f["evidence"][:max_evidence]:
            lines.append(t("lint.evidence", f"        Evidência: {ev}", text=ev))
        used.extend(f["src"])
    if not r["findings"]:
        lines.append(t("lint.no_findings", "Nenhum achado nesta severidade."))
    lines.append("")
    if r["kind"] in ("comment", "title", "alt"):
        lines.append(t("lint.checklist_na", f"Checklist de post não se aplica a {r['kind']} (ele mede o post completo, não a peça isolada).", kind=r["kind"]))
    else:
        lines.append(t("lint.checklist_title", "Checklist pré-publicação (10 pontos):"))
        mark = ({"ok": "[ok]", "falhou": "[failed]", "manual": "[?]", "n/a": "[n/a]"} if en
                else {"ok": "[ok]", "falhou": "[falhou]", "manual": "[?]", "n/a": "[n/a]"})
        for it in r["checklist"]:
            m = mark.get(it["status"], "[~]")
            extra = f"  → {', '.join(it['rules'])}" if it["rules"] else ""
            note = (t("lint.manual_note", "  (julgamento humano/agente)") if it["status"] == "manual"
                    else (t("lint.partial_note", "  (confirme manualmente / use image-check)") if it["status"].startswith("ok-parcial") else ""))
            lines.append(f"  {it['n']:>2}. {m} {it['title']}{extra}{note}")
    if r.get("footer"):
        lines.append("")
        lines.append(r["footer"])
    if show_sources and used:
        uniq = sorted(set(used))
        lines.append("")
        lines.append(t("lint.sources_title", "Fontes das regras acionadas:"))
        for s in _src_titles(uniq):
            lines.append(f"  - {s}")
    return "\n".join(lines)


def cmd_lint(a: argparse.Namespace) -> int:
    from . import lint

    _choice(a.kind, LINT_KINDS, "kind")
    _choice(a.lang, LINT_LANGS, "lang")
    _choice(a.min_severity, SEVERITIES, "min-severity")
    _choice(a.output_lang, OUTPUT_LANGS, "output-lang")
    text = read_input(a.file, a.text)
    if a.output_lang in ("pt", "en"):
        out_lang = a.output_lang
    else:
        lang_eff = a.lang if a.lang in ("pt", "en") else tu.detect_lang(text)
        out_lang = "en" if lang_eff == "en" else "pt"
    r = lint.lint_text(text, platform=a.platform, kind=a.kind, lang=a.lang, premium=a.premium, blueprint=a.blueprint, output_lang=out_lang)
    if a.min_severity != "info":
        keep = {"error": ("error",), "warn": ("error", "warn")}[a.min_severity]
        r["hidden"] = sum(1 for f in r["findings"] if f["severity"] not in keep)
        r["findings"] = [f for f in r["findings"] if f["severity"] in keep]
    emit(r, a.json, lambda x: render_lint(x, max_evidence=a.max_evidence, out_lang=out_lang))
    if r["counts"]["error"]:
        return 1
    if a.strict and r["counts"]["warn"]:
        return 1
    return 0


def cmd_fold(a: argparse.Namespace) -> int:
    p = kb.platform(a.platform)
    fold = p.get("fold")
    if not fold:
        raise AdError(f"{p['name']} não tem dobra configurada", hint="a regra de dobra existe para o LinkedIn (ad.py fold --platform linkedin)")
    text = read_input(a.file, a.text)
    pv = tu.fold_preview(text, fold["mobile_chars"], fold["desktop_chars"], fold["lines"])
    out = {"platform": a.platform, **pv}
    def render(o):
        lines = [f"Dobra · {p['name']} (~{fold['mobile_chars']} caracteres no celular / ~{fold['desktop_chars']} no desktop / {fold['lines']} linhas; linha em branco conta)",
                 f"  celular  : {o['mobile_text']!r}{'  ← corte' if o['cut_by_chars_mobile'] else ''}",
                 f"  desktop  : {o['desktop_text']!r}",
                 f"  1ª frase : {o['first_sentence_len']} caracteres → cabe no celular? {'sim' if o['first_sentence_fits_mobile'] else 'NÃO'} · no desktop? {'sim' if o['first_sentence_fits_desktop'] else 'NÃO'}",
                 f"  linha em branco nas {fold['lines']} primeiras linhas: {'sim' if o['blank_in_visible_lines'] else 'não'}"]
        return "\n".join(lines)
    emit(out, a.json, render)
    return 0


# --------------------------------------------------------------------------- limites e base de conhecimento


def _fmt_bytes(n: int, en: bool = False) -> str:
    if en:
        return f"{n} bytes ({n / 1_000_000:.2f} MB decimal; {n / 1048576:.2f} MiB)"
    return f"{n} bytes ({n / 1_000_000:.2f} MB decimais; {n / 1048576:.2f} MiB)"


def _fmt_limit_bytes(spec: dict, en: bool = False) -> str:
    """Tamanho máximo com honestidade sobre a unidade (T43): '5 MB' sem unidade não vira 5.000.000 exatos."""
    adv = spec.get("advisory_max_bytes")
    mx = spec.get("max_bytes")
    note = str(spec.get("advisory_note") or "")
    unidade_indefinida = adv and any(w in note.lower() for w in ("unidade", "sem definir", "não tem fonte oficial", "nao tem fonte oficial"))
    if unidade_indefinida:
        mib = adv / 1_048_576
        if abs(mib - round(mib)) < 1e-9:  # '5 MB' de quem escreveu pensava em 5 MiB
            if en:
                return f"up to ~{int(round(mib))} MiB (unit undefined; aim for < {_fmt_int(int(round(mib)) * 1_000_000)} B)"
            return f"até ~{int(round(mib))} MiB (unidade indefinida; mire < {_fmt_int(int(round(mib)) * 1_000_000)} B)"
        if en:
            return f"up to ~{adv / 1_000_000:g} MB (unit undefined; aim for < {_fmt_int(int(adv))} B)"
        return f"até ~{adv / 1_000_000:g} MB (unidade indefinida; mire < {_fmt_int(int(adv))} B)"
    if mx:
        out = ("up to " if en else "até ") + _fmt_bytes(int(mx), en)
        if adv and int(adv) != int(mx):
            out += f" ({'warning' if en else 'aviso'}: {_fmt_int(int(adv))} B — {note})"
        elif note:
            out += f" — {note}"
        return out
    if adv:
        return f"{'up to' if en else 'até'} ~{adv / 1_000_000:g} MB — {note}"
    return ""


def render_platform(name: str, p: dict, out_lang: str = "pt") -> str:
    en = out_lang == "en"
    L = [_t("limits.header", f"{p['name']} — limites e políticas (verificado em {p.get('verified_on', kb.load('platforms').get('verified_on'))}; confiança: {p.get('confidence', '?')})",
            name=p["name"], verified=p.get("verified_on", kb.load("platforms").get("verified_on")), confidence=p.get("confidence", "?")) if en
         else f"{p['name']} — limites e políticas (verificado em {p.get('verified_on', kb.load('platforms').get('verified_on'))}; confiança: {p.get('confidence', '?')})"]
    t = p.get("text", {})
    if en:
        line = f"  Text: up to {t.get('max_chars')} ({t.get('count_method')})" + (f"; premium {t['premium_max_chars']}" if t.get("premium_max_chars") else "") \
            + (f"; title up to {t['title_max_chars']}" if t.get("title_max_chars") else "") + (f"; {t['max_bytes']} bytes" if t.get("max_bytes") else "")
    else:
        line = (f"  Texto: até {t.get('max_chars')} ({t.get('count_method')})" + (f"; premium {t['premium_max_chars']}" if t.get("premium_max_chars") else "")
                + (f"; título até {t['title_max_chars']}" if t.get("title_max_chars") else "") + (f"; {t['max_bytes']} bytes" if t.get("max_bytes") else ""))
    L.append(line)
    if p.get("fold"):
        f = p["fold"]
        L.append(_t("limits.fold", f"  Dobra: ~{f['mobile_chars']} (celular) / ~{f['desktop_chars']} (desktop) / {f['lines']} linhas; linha em branco conta",
                    mobile=f["mobile_chars"], desktop=f["desktop_chars"], lines=f["lines"]) if en
                 else f"  Dobra: ~{f['mobile_chars']} (celular) / ~{f['desktop_chars']} (desktop) / {f['lines']} linhas; linha em branco conta")
    h = p.get("hashtags", {})
    if h:
        L.append(_t("limits.hashtags", f"  Hashtags: recomendado {h.get('recommended')} — {h.get('message', '')}", recommended=h.get("recommended"), message=h.get("message", "")) if en
                 else f"  Hashtags: recomendado {h.get('recommended')} — {h.get('message', '')}")
    lk = p.get("links", {})
    if lk and lk.get("message"):
        L.append(_t("limits.links", f"  Links: {lk['message']}", message=lk["message"]) if en else f"  Links: {lk['message']}")
    m = p.get("media", {})
    for kind in ("image", "gif", "document", "video", "alt_text", "text_attachment"):
        spec = m.get(kind)
        if not spec:
            continue
        parts = []
        if spec.get("formats"):
            parts.append(("formats " if en else "formatos ") + "/".join(spec["formats"]))
        if spec.get("formats_note"):
            parts.append(spec["formats_note"])
        tamanho = _fmt_limit_bytes(spec, en)
        if tamanho:
            parts.append(tamanho)
        if spec.get("max_pages"):
            parts.append(f"{'up to' if en else 'até'} {spec['max_pages']} {'pages' if en else 'páginas'}")
        if spec.get("ideal_pages"):
            parts.append(f"ideal {spec['ideal_pages'][0]}–{spec['ideal_pages'][1]} {'pages' if en else 'páginas'}")
        if spec.get("min_seconds") and spec.get("max_seconds"):
            parts.append(f"{spec['min_seconds']}–{spec['max_seconds']} s")
        elif spec.get("max_seconds"):
            parts.append(f"{'up to' if en else 'até'} {spec['max_seconds']} s")
        minw, minh, maxw, maxh = spec.get("min_width"), spec.get("min_height"), spec.get("max_width"), spec.get("max_height")
        lo = f"{minw}×{minh}" if minw is not None and minh is not None else ""
        hi = f"{maxw}×{maxh}" if maxw is not None and maxh is not None else ""
        if lo and hi:
            parts.append(f"{lo}–{hi} px")
        elif lo:
            parts.append(f"{'min.' if en else 'mín.'} {lo} px")
        elif hi:
            parts.append(f"{'max.' if en else 'máx.'} {hi} px")
        elif minw is not None:
            parts.append(f"{'width' if en else 'largura'} ≥{minw} px")
        if spec.get("min_long_side"):
            parts.append(f"{'long side' if en else 'lado maior'} ≥{spec['min_long_side']} px")
        if spec.get("ratio_range"):
            parts.append(("ratio " if en else "razão ") + "–".join(spec["ratio_range"]))
        if spec.get("fps_range"):
            parts.append(f"{spec['fps_range'][0]}–{spec['fps_range'][1]} fps")
        if spec.get("max_pixels"):
            if en:
                parts.append(f"up to {spec['max_pixels']:,} pixels")
            else:
                parts.append(f"até {spec['max_pixels']:,} pixels".replace(",", "."))
        if spec.get("max_frames"):
            parts.append(f"{'up to' if en else 'até'} {spec['max_frames']} {'frames' if en else 'quadros'}")
        if spec.get("max_chars"):
            parts.append(f"{'up to' if en else 'até'} {spec['max_chars']} {'characters' if en else 'caracteres'}")
        if spec.get("recommended_max_chars"):
            parts.append(f"{'recommended up to' if en else 'recomendado até'} {spec['recommended_max_chars']} {'characters' if en else 'caracteres'}")
        if spec.get("format"):
            parts.append(str(spec["format"]))
        for r in spec.get("recommended", []) if isinstance(spec.get("recommended"), list) else []:
            parts.append(f"{r['name']} {r['width']}×{r['height']}")
        if spec.get("no_crop_ratio_range"):
            parts.append(("no crop between " if en else "sem corte entre ") + (" and " if en else " e ").join(spec["no_crop_ratio_range"]))
        if spec.get("recommended_note"):
            parts.append(str(spec["recommended_note"]))
        if spec.get("kb"):
            parts.append(f"(kb: {spec['kb']})")
        if parts:
            label = {"alt_text": "alt text", "text_attachment": "text attachment"}.get(kind, kind) if en else kind
            L.append(f"  {label}: " + "; ".join(parts))
    ev = p.get("evidence") or []
    if ev:
        L.append(_t("limits.evidence_title", "  Evidência (valor · confiança · tipo · item da base):") if en else "  Evidência (valor · confiança · tipo · item da base):")
        for e in ev:
            note = f" — {e['note']}" if e.get("note") else ""
            inferido = (" (inferred by the skill)" if en else " (inferido pela skill)") if e.get("type") == "inferencia" else ""
            L.append(f"    - {e['field']}: {e['value']} · {e['confidence']} · {e['type']}{inferido} · {e['kb']}{note}")
    if p.get("notes"):
        for n in p["notes"]:
            L.append(f"  {'Note' if en else 'Nota'}: {n}")
    srcs = p.get("sources", [])
    if srcs:
        L.append(("  Sources: " if en else "  Fontes: ") + "; ".join(_src_titles(srcs)))
    return "\n".join(L)


def cmd_limits(a: argparse.Namespace) -> int:
    _choice(a.output_lang, OUTPUT_LANGS, "output-lang")
    en = a.output_lang == "en"
    if a.platform == "all":
        names = [n for n in kb.platform_names() if n != "generic"]
        data = {n: kb.platform(n) for n in names}
        emit(data, a.json, lambda d: "\n\n".join(render_platform(n, p, "en" if en else "pt") for n, p in d.items()))
        return 0
    p = kb.platform(a.platform)
    emit(p, a.json, lambda d: render_platform(a.platform, d, "en" if en else "pt"))
    return 0


def render_kb_item(it: dict) -> str:
    extra = f", leitura da fonte {it['verification_level']}" if it.get("verification_level") else ""
    L = [f"[{it['id']}] {it['title']}  ({it.get('type', '?')}, confiança {it.get('confidence', '?')}, verificado {it.get('verified_on', '?')}, volatilidade {it.get('volatility', '?')}{extra})",
         f"    {it['claim']}"]
    if it.get("superseded_by"):
        L.append(f"    SUBSTITUÍDO por {it['superseded_by']}")
    if it.get("supersedes"):
        L.append("    Substitui: " + ", ".join(it["supersedes"]))
    if it.get("value") not in (None, ""):
        L.append(f"    Valor: {it['value']}")
    if it.get("caveat"):
        L.append(f"    Ressalva: {it['caveat']}")
    if it.get("sources"):
        L.append("    Fontes: " + "; ".join(_src_titles(it["sources"])))
    return "\n".join(L)


def cmd_kb(a: argparse.Namespace) -> int:
    if a.kb_cmd == "stats":
        out = kb_stats()
        emit(out, a.json, render_stats)
        return 0
    if a.kb_cmd == "search":
        res = kb.search(a.query, limit=a.limit, platform=a.platform, topic=a.topic)
        emit(res, a.json, lambda rs: "\n\n".join(render_kb_item(x) for x in rs) if rs else "Nenhum item encontrado. Tente outros termos ou rode: ad.py kb topics")
        return 0
    if a.kb_cmd == "show":
        it = kb.get_item(a.id)
        if not it:
            raise AdError(f"item não encontrado: {a.id}", hint="use ad.py kb search '<termos>' para achar o id")
        emit(it, a.json, render_kb_item)
        return 0
    if a.kb_cmd == "stale":
        today = a.today or date.today().isoformat()
        res = kb.stale_items(today)
        emit(res, a.json, lambda rs: ("Itens a reverificar (passaram do prazo da volatilidade):\n" + "\n".join(f"  - {x['id']} ({x.get('volatility')}, {x.get('_age_days')} dias): {x['title']}" for x in rs)) if rs else f"Nenhum item vencido em {today}.")
        return 0
    if a.kb_cmd == "corrections":
        items = [i for i in kb.load("kb")["items"] if i.get("manual_verdict") in (("corrigida", "refutada") if not a.all else ("corrigida", "refutada", "parcial"))]
        if a.platform:
            items = [i for i in items if i.get("platform") in (a.platform, "all")]
        items.sort(key=lambda i: (i.get("manual_verdict"), i.get("platform"), i["id"]))

        def render_corr(rows):
            L = [f"{len(rows)} correção(ões) ao manual de origem (veredito da pesquisa de {kb.load('kb')['verified_on']}):"]
            for i in rows:
                L.append(f"\n[{i['manual_verdict'].upper()}] {i['id']} ({i['platform']}, {i['confidence']}) — {i['title']}")
                L.append(f"    Afirme: {i['claim']}")
                if i.get("caveat"):
                    L.append(f"    O manual dizia/ressalva: {i['caveat']}")
            return "\n".join(L)

        emit(items, a.json, render_corr)
        return 0
    if a.kb_cmd == "list":
        items = kb.load("kb")["items"]
        for field, val in (("topic", a.topic), ("platform", a.platform), ("type", a.type), ("confidence", a.confidence)):
            if val:
                items = [i for i in items if i.get(field) == val]
        emit(items[: a.limit], a.json, lambda rows: f"{len(items)} item(ns) (mostrando {len(rows)}):\n" + "\n".join(f"  {i['id']:48} {i['platform']:9} {i['confidence']:12} {i['title'][:70]}" for i in rows))
        return 0
    if a.kb_cmd == "topics":
        items = kb.load("kb")["items"]
        topics: dict[str, int] = {}
        for it in items:
            topics[it.get("topic", "?")] = topics.get(it.get("topic", "?"), 0) + 1
        emit(topics, a.json, lambda t: "\n".join(f"  {k}: {v}" for k, v in sorted(t.items())))
        return 0
    return 2


def _fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def kb_stats() -> dict:
    """Contagens que a documentação cita — a fonte é sempre data/*.json (T02)."""
    items = kb.load("kb")["items"]
    srcs = kb.sources()
    cov = kb.load("coverage")

    def count(field: str, rows) -> dict:
        acc: dict[str, int] = {}
        for row in rows:
            key = str(row.get(field) or "?")
            acc[key] = acc.get(key, 0) + 1
        return dict(sorted(acc.items(), key=lambda kv: (-kv[1], kv[0])))

    return {
        "items": len(items),
        "items_by_type": count("type", items),
        "items_by_confidence": count("confidence", items),
        "items_by_manual_verdict": count("manual_verdict", items),
        "items_by_verification_level": count("verification_level", items) if any("verification_level" in i for i in items) else {},
        "sources": {
            "total": len(srcs),
            "by_tier": {t: sum(1 for s in srcs.values() if s.get("tier") == t) for t in ("A", "B", "C", "D")},
            "read": {r: sum(1 for s in srcs.values() if s.get("read") == r) for r in ("trechos", "integral")},
        },
        "coverage": {
            "expected_lines": len(cov.get("expected_lines", [])),
            "structural": len(cov.get("structural", [])),
        },
    }


def render_stats(s: dict) -> str:
    lines = [f"BASE DE CONHECIMENTO · {_fmt_int(s['items'])} itens · {_fmt_int(s['sources']['total'])} fontes", ""]
    lines.append("Itens por tipo: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["items_by_type"].items()))
    lines.append("Itens por confiança: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["items_by_confidence"].items()))
    lines.append("Itens por veredito do manual: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["items_by_manual_verdict"].items()))
    if s.get("items_by_verification_level"):
        lines.append("Itens por nível de leitura da fonte: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["items_by_verification_level"].items()))
    lines.append("Fontes por nível: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["sources"]["by_tier"].items()))
    lines.append("Fontes por profundidade de leitura: " + " · ".join(f"{k} {_fmt_int(v)}" for k, v in s["sources"]["read"].items()))
    lines.append(f"Cobertura do manual de origem: {_fmt_int(s['coverage']['expected_lines'])} unidades substantivas · {_fmt_int(s['coverage']['structural'])} estruturais")
    return "\n".join(lines)


COMPLIANCE_AREAS = {
    "publicidade": ("cmp.conar.", "cmp.cdc.", "cmp.ftc."),
    "lgpd": ("cmp.lgpd.", "cmp.anpd."),
    "imagem": ("cmp.imagem.",),
    "autoral": ("cmp.autoral.",),
    "ia": ("cmp.aiact.", "cmp.pl2338."),
    "plataformas": ("cmp.linkedin.", "cmp.x.", "cmp.reddit.", "li.compliance."),
    "gdpr": ("cmp.gdpr.",),
}


def cmd_compliance(a: argparse.Namespace) -> int:
    items = [i for i in kb.load("kb")["items"] if i["id"].startswith(("cmp.", "li.compliance.")) and not i.get("superseded_by")]
    if a.area:
        if a.area not in COMPLIANCE_AREAS:
            raise AdError(f"área desconhecida: {a.area}", hint="use: " + ", ".join(sorted(COMPLIANCE_AREAS)))
        items = [i for i in items if i["id"].startswith(COMPLIANCE_AREAS[a.area])]
    if a.query:
        q = kb.fold_text(a.query)
        items = [i for i in items if q in kb.fold_text(i["title"] + " " + i["claim"] + " " + " ".join(i.get("tags", [])))]
    if a.query and not items:
        if a.json:
            print(json.dumps({"items": [], "notice": "tema não coberto", "themes": sorted(COMPLIANCE_AREAS)}, ensure_ascii=False, indent=2))
        else:
            print("tema não coberto")
            print("Temas cobertos: " + " · ".join(sorted(COMPLIANCE_AREAS)))
        return 0

    def render(rows):
        L = ["CONFORMIDADE AO DIVULGAR (Brasil e global) — NÃO é aconselhamento jurídico; reconfirme a norma vigente e consulte um advogado em caso de dúvida.", ""]
        groups = {name: [r for r in rows if r["id"].startswith(pref)] for name, pref in COMPLIANCE_AREAS.items()}
        for name, rs in groups.items():
            if not rs:
                continue
            L.append(f"## {name.upper()} ({len(rs)})")
            for r in rs:
                L.append(f"- [{r['confidence']}] {r['title']}  ({r['id']})")
                L.append(f"    {r['claim']}")
                if r.get("caveat"):
                    L.append(f"    Ressalva: {r['caveat']}")
            L.append("")
        return "\n".join(L)

    emit(items, a.json, render)
    return 0


def cmd_checklist(a: argparse.Namespace) -> int:
    items = kb.load("checklist")["items"]
    if a.n is not None:
        items = [i for i in items if i["n"] == a.n]
        if not items:
            raise AdError(f"item inexistente: {a.n}", hint="use 1 a 10")

    def render(rows):
        L = ["CHECKLIST PRÉ-PUBLICAÇÃO (lint de produção; ~2 minutos antes de publicar)"]
        for i in rows:
            mode = {"auto": "automático", "manual": "manual", "auto+manual": "automático + conferência", "image-check": "image-check", "manual+image-check": "manual + image-check"}.get(i["mode"], i["mode"])
            L.append(f"\n{i['n']:>2}. {i['title']}  [{mode}]")
            L.append(f"    Pergunta: {i['check']}")
            L.append(f"    Evidência: {i['evidence']}")
            L.append(f"    Como: {i['how']}")
        return "\n".join(L)

    emit(items, a.json, render)
    return 0


def cmd_rules(a: argparse.Namespace) -> int:
    from . import lint

    rows = [{"id": k, "grade": lint.GRADES.get(k, ""), "doc": v["doc"].splitlines()[0] if v["doc"] else ""} for k, v in sorted(lint.RULE_META.items())]
    emit(rows, a.json, lambda rs: "\n".join(f"  {r['id']:26} {r['doc']}" + (f"  [{r['grade']}]" if r["grade"] else "") for r in rs))
    return 0


# --------------------------------------------------------------------------- planejamento e imagens (módulos tardios)


def cmd_where(a: argparse.Namespace) -> int:
    from . import planner

    _choice(a.output_lang, OUTPUT_LANGS, "output-lang")
    a.hours = _num_arg(a.hours, "hours", "money")
    a.budget = _num_arg(a.budget, "budget", "money")
    return planner.run_cli(a)


def cmd_expect(a: argparse.Namespace) -> int:
    from . import expect

    _choice(a.output_lang, OUTPUT_LANGS, "output-lang")
    a.impressions = _num_arg(a.impressions, "impressions", "money")
    a.ctr = _num_arg(a.ctr, "ctr", "rate")
    a.signup_rate = _num_arg(a.signup_rate, "signup-rate", "rate")
    a.paid_rate = _num_arg(a.paid_rate, "paid-rate", "rate")
    a.budget = _num_arg(a.budget, "budget", "money")
    return expect.run_cli(a)


def _num_arg(value, name: str, kind: str):
    """Converte número em formato brasileiro (3.200, 0,01, 1%) em valor — com erro claro, exit 2."""
    if value is None:
        return None
    try:
        return tu.parse_pt_number(value, kind)
    except AdError as exc:
        raise AdError(f"--{name}: {exc.message}", hint=exc.hint) from exc


def cmd_blueprint(a: argparse.Namespace) -> int:
    from . import planner

    return planner.run_blueprint_cli(a)


def cmd_agents(a: argparse.Namespace) -> int:
    from . import agents

    return agents.run_cli(a)


TITLE_ACTIONS = ("formulas", "score")


def cmd_titles(a: argparse.Namespace) -> int:
    from . import titles

    _choice(a.action, TITLE_ACTIONS, "ação de titles")
    if a.action == "formulas":
        emit(titles.formulas(a.platform), a.json, titles.render_formulas)
        return 0
    _choice(a.lang, LINT_LANGS, "lang")
    if a.top is not None and a.top < 1:
        raise AdError(f"--top inválido: {a.top}", hint="use um inteiro maior que zero, ex.: --top 3")
    if a.text:
        candidates = list(a.text)
    else:
        try:
            candidates = read_input(a.file, None).splitlines()
        except AdError as e:
            if a.file not in (None, "-"):
                raise
            raise AdError("nenhum candidato recebido", hint="passe um arquivo com um título por linha "
                          "(ad.py titles score candidatos.txt --platform hn), --text '...' ou '-' para ler do stdin") from e
    facts = read_input(a.facts, None) if a.facts else None
    r = titles.score_many(candidates, a.platform, a.lang, facts)
    failed = any(x["verdict"] == "reprovado" for x in r["results"])
    if a.top:
        r["results"] = r["results"][: a.top]
    emit(r, a.json, titles.render_score)
    return 1 if failed else 0


def cmd_image_prompt(a: argparse.Namespace) -> int:
    from . import imageprompt

    return imageprompt.run_cli(a)


def cmd_capture(a: argparse.Namespace) -> int:
    from . import imageprompt

    return imageprompt.run_capture_cli(a)


def cmd_image_check(a: argparse.Namespace) -> int:
    from . import imagecheck

    if a.asset:
        _choice(a.asset, ("image", "gif", "document", "video"), "asset")
    _choice(a.output_lang, OUTPUT_LANGS, "output-lang")
    en = a.output_lang == "en"
    p = kb.platform(a.platform)
    specs = dict(p.get("media", {}))
    specs["platform"] = a.platform
    r = imagecheck.check_file(a.file, specs, asset=a.asset, alt=a.alt)
    def render(x):
        verdict = {"reprovado": "FAILED", "ajustar": "ADJUST", "aprovado": "APPROVED"}[x["verdict"]] if en else VERDICT_LABEL[x["verdict"]]
        if en:
            head = _t("imagecheck.header", "IMAGE-CHECK · {file} · {kind} {width}×{height} (ratio {ratio}) · {bytes} bytes · platform {platform} → {verdict} "
                      "({errors} errors · {warnings} warnings)", file=x["file"], kind=x["kind"], width=x.get("width"), height=x.get("height"),
                      ratio=x.get("ratio"), bytes=x["bytes"], platform=x.get("platform"), verdict=verdict,
                      errors=x["counts"]["error"], warnings=x["counts"]["warn"])
        else:
            head = (f"IMAGE-CHECK · {x['file']} · {x['kind']} {x.get('width')}×{x.get('height')} (razão {x.get('ratio')}) · {x['bytes']} bytes · plataforma {x.get('platform')} → {verdict} "
                    f"({x['counts']['error']} erros · {x['counts']['warn']} avisos)")
        L = [head]
        for c in x["checks"]:
            if c["severity"] == "ok" and not a.verbose:
                continue
            sev = ({"error": "ERROR", "warn": "WARN", "info": "INFO"}.get(c["severity"], c["severity"].upper()) if en
                   else SEV_LABEL.get(c["severity"], c["severity"].upper()))
            hint = _t("imagecheck.fix", f"\n          Como corrigir: {c['hint']}", hint=c["hint"]) if en else f"\n          Como corrigir: {c['hint']}"
            L.append(f"  [{sev}] {c['id']} — {c['message']}" + (hint if c.get("hint") else ""))
        return "\n".join(L)
    emit(r, a.json, render)
    return 1 if r["counts"]["error"] else 0


def cmd_strip_gps(a: argparse.Namespace) -> int:
    from . import imagestrip

    strip = getattr(imagestrip, "strip_gps", None)
    if strip is not None:
        r = strip(a.src, a.dst, overwrite=a.overwrite, drop_c2pa=getattr(a, "drop_c2pa", False))
    else:  # compatibilidade enquanto o strip-gps v2 não chega
        r = imagestrip.strip_gps_jpeg(a.src, a.dst, overwrite=a.overwrite)
    def render(x):
        line = f"OK · removido: {', '.join(x['removed']) or 'nada'} · tinha GPS: {'sim' if x.get('had_gps') else 'não'}"
        if x.get("kept_orientation") is not None:
            line += f" · orientação mantida: {x['kept_orientation']}"
        c2pa = x.get("c2pa") or {}
        if c2pa.get("present"):
            line += f" · manifesto C2PA: {'removido' if c2pa.get('action') == 'removido' else 'preservado (use --drop-c2pa para remover)'}"
        return line + f" · {x['bytes_before']} → {x['bytes_after']} bytes · {x['dst']}"
    emit(r, a.json, render)
    return 0


def cmd_generate(a: argparse.Namespace) -> int:
    from . import imageprompt

    return imageprompt.run_generate_cli(a)


# --------------------------------------------------------------------------- doctor


def cmd_doctor(a: argparse.Namespace) -> int:
    checks = []

    def add(name, ok, detail="", level="ok"):
        checks.append({"check": name, "ok": ok, "detail": detail, "level": level if ok else "falhou"})

    v = sys.version_info
    add("Python >= 3.10", v >= (3, 10), f"{v.major}.{v.minor}.{v.micro}")
    for name in ("platforms", "lexicon", "lint_config", "sources", "kb", "blueprints", "channels", "benchmarks", "assets", "checklist",
                 "agents", "titles"):
        try:
            data = kb.load(name)
            n = len(data.get("items", data.get("sources", data.get("platforms", data.get("channels", data.get("blueprints",
                    data.get("roles", data.get("vocab", data))))))))
            add(f"data/{name}.json", True, f"{n} entradas")
        except AdError as e:
            add(f"data/{name}.json", False, e.message)
    try:
        srcs = kb.sources()
        missing = set()
        for pl in kb.load("platforms")["platforms"].values():
            missing |= {s for s in pl.get("sources", []) if s not in srcs}
        for it in kb.load("kb")["items"]:
            missing |= {s for s in it.get("sources", []) if s not in srcs}
        add("referências de fontes resolvem", not missing, ", ".join(sorted(missing)[:6]))
    except AdError as e:
        add("referências de fontes resolvem", False, e.message)
    try:
        stale = kb.stale_items(date.today().isoformat())
        add("base de conhecimento dentro do prazo", not stale, f"{len(stale)} item(ns) a reverificar" if stale else "ok", level="ok" if not stale else "aviso")
    except Exception as e:  # noqa: BLE001
        add("base de conhecimento dentro do prazo", False, str(e))
    try:
        from . import openrouter

        key, origin = openrouter.load_api_key()
        add("OPENROUTER_API_KEY (opcional, só para gerar imagem)", True, f"{'presente' if key else 'ausente'} (origem: {origin})", level="ok" if key else "aviso")
    except Exception as e:  # noqa: BLE001
        add("OPENROUTER_API_KEY (opcional)", True, f"módulo indisponível: {e.__class__.__name__}", level="aviso")
    emit(checks, a.json, lambda cs: "\n".join(f"  [{'ok' if c['ok'] and c['level'] == 'ok' else 'aviso' if c['ok'] else 'FALHOU'}] {c['check']}" + (f" — {c['detail']}" if c["detail"] else "") for c in cs))
    return 0 if all(c["ok"] for c in checks) else 1


# --------------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ad.py", description="ad-agent-skill: validar textos, planejar canais, estimar expectativas e preparar imagens de campanhas de divulgação.")
    p.add_argument("--version", action="version", version=f"ad-agent-skill {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("lint", help="valida um texto (post, título, comentário, thread, alt) contra as regras verificadas")
    s.add_argument("file", nargs="?", help="arquivo de texto ou '-' para stdin")
    s.add_argument("--text", help="texto inline (alternativa ao arquivo)")
    s.add_argument("--platform", "-p", default="linkedin", help="linkedin|x|hn|reddit|threads|bluesky|youtube|generic")
    s.add_argument("--kind", "-k", default="post", help="post|title|comment|thread|alt")
    s.add_argument("--lang", default="auto", help="auto|pt|en")
    s.add_argument("--premium", action="store_true", help="X Premium (post longo)")
    s.add_argument("--blueprint", "-b", help="checa a estrutura de um blueprint (ex.: show-hn, post-mortem, benchmark)")
    s.add_argument("--min-severity", default="info", help="info|warn|error")
    s.add_argument("--max-evidence", type=int, default=3)
    s.add_argument("--strict", action="store_true", help="avisos também retornam exit 1")
    s.add_argument("--output-lang", default="pt", help="idioma da saída: pt|en|auto (padrão: pt; auto segue o texto)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_lint)

    s = sub.add_parser("fold", help="mostra o que aparece antes do 'ver mais' (LinkedIn)")
    s.add_argument("file", nargs="?")
    s.add_argument("--text")
    s.add_argument("--platform", "-p", default="linkedin")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_fold)

    s = sub.add_parser("limits", help="limites e políticas verificados de uma plataforma (ou 'all')")
    s.add_argument("platform")
    s.add_argument("--output-lang", default="pt", help="idioma da saída: pt|en|auto (padrão: pt)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_limits)

    s = sub.add_parser("kb", help="base de conhecimento verificada (afirmações com fonte, data e confiança)")
    ksub = s.add_subparsers(dest="kb_cmd", required=True)
    k = ksub.add_parser("search")
    k.add_argument("query")
    k.add_argument("--platform")
    k.add_argument("--topic")
    k.add_argument("--limit", type=int, default=6)
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("show")
    k.add_argument("id")
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("stats", help="contagens da base: itens, fontes por nível e leitura, vereditos e cobertura")
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("stale")
    k.add_argument("--today")
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("topics")
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("corrections", help="o que a pesquisa corrigiu/refutou no manual de origem")
    k.add_argument("--platform")
    k.add_argument("--all", action="store_true", help="inclui as parcialmente confirmadas")
    k.add_argument("--json", action="store_true")
    k = ksub.add_parser("list", help="lista itens com filtros")
    k.add_argument("--topic")
    k.add_argument("--platform")
    k.add_argument("--type")
    k.add_argument("--confidence")
    k.add_argument("--limit", type=int, default=40)
    k.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_kb)

    s = sub.add_parser("checklist", help="os 10 pontos pré-publicação (com evidência e como automatizar cada um)")
    s.add_argument("n", nargs="?", type=int, help="número do item (1-10); vazio = todos")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_checklist)

    s = sub.add_parser("compliance", help="obrigações ao divulgar: publicidade (CONAR/CDC), LGPD, imagem, rótulo de IA e políticas das plataformas")
    s.add_argument("--area", help="publicidade|lgpd|imagem|ia|plataformas")
    s.add_argument("--query", help="filtra por palavra")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_compliance)

    s = sub.add_parser("rules", help="lista as regras do linter")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_rules)

    s = sub.add_parser("where", help="recomenda onde publicar a partir do perfil da empresa")
    s.add_argument("--profile", help="JSON do perfil (veja assets/profile.example.json)")
    s.add_argument("--type", help="oss-library|devtool-saas|b2b-saas|b2c-app|agency-consultancy|personal-brand|youtube-channel")
    s.add_argument("--goal", action="append", help="adoption|stars|signups|leads|hiring|awareness|community|feedback|sales|audience (repetível)")
    s.add_argument("--geo", help="BR|global")
    s.add_argument("--lang", help="pt-BR|en")
    s.add_argument("--hours", help="horas por semana disponíveis (aceita 1.500, 1,5 e 1%%)")
    s.add_argument("--budget", help="orçamento mensal em US$ (0 = só orgânico; aceita 3.200 e 0,01)")
    s.add_argument("--has", help="ativos disponíveis, separados por vírgula: public_repo,demo_no_signup,video_demo,benchmarks,case_studies,founder_photo,screenshots,landing_page,newsletter,published_package,portfolio,client_reviews")
    s.add_argument("--followers", action="append", help="canal=N (ex.: linkedin=500) repetível")
    s.add_argument("--answer", action="append", help="responde uma pergunta de avoid_when: chave=sim|nao (repetível)")
    s.add_argument("--top", type=int, default=8, help="quantos canais detalhar (padrão 8)")
    s.add_argument("--output-lang", default="pt", help="idioma da saída: pt|en|auto (padrão: pt)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_where)

    s = sub.add_parser("expect", help="o que esperar de uma campanha: faixas honestas, funil e como medir")
    s.add_argument("--channel", "-c", action="append", help="id do canal (veja: ad.py expect --list)")
    s.add_argument("--list", action="store_true", help="lista os canais/campanhas disponíveis")
    s.add_argument("--followers", action="append", help="canal=N repetível (ex.: linkedin=900); usa o valor da rede do canal")
    s.add_argument("--budget", help="orçamento mensal em US$ para campanhas pagas (aceita 5.000,50)")
    s.add_argument("--principles", action="store_true", help="imprime também os princípios gerais")
    s.add_argument("--impressions", help="impressões (aceita 20.000)")
    s.add_argument("--ctr", help="taxa de clique (0-1; aceita 1%% = 0,01)")
    s.add_argument("--signup-rate", help="taxa de cadastro por clique (0-1; aceita 5%% = 0,05)")
    s.add_argument("--paid-rate", help="taxa de pagantes por cadastro (0-1; aceita 2%% = 0,02)")
    s.add_argument("--output-lang", default="pt", help="idioma da saída: pt|en|auto (padrão: pt)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_expect)

    s = sub.add_parser("blueprint", help="esqueleto e regras de um dos blueprints de post")
    s.add_argument("name", nargs="?", help="show-hn|post-mortem|workflow-in-public|benchmark|saveable|humor (vazio = lista)")
    s.add_argument("--platform", "-p")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_blueprint)

    s = sub.add_parser("agents", help="monta o time de subagentes do pedido: trabalhadores em paralelo + validadores independentes, com portões")
    s.add_argument("--task", "-t", help="duvida|canais|post|campanha|titulos|revisao|imagem")
    s.add_argument("--platform", "-p", action="append", help="rede do linter (linkedin, x, hn, reddit, threads, bluesky, youtube) ou id de canal (ex.: tabnews); repetível")
    s.add_argument("--request", "--pedido", dest="request", help="resumo do pedido do usuário (entra em todos os briefs)")
    s.add_argument("--profile", help="caminho do perfil JSON (entra nos briefs que usam o perfil)")
    s.add_argument("--list", action="store_true", help="lista as tarefas e os papéis")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_agents)

    s = sub.add_parser("titles", help="títulos e ganchos: fórmulas por rede com evidência (formulas) e pontuação de candidatos que reprova isca de clique (score)")
    s.add_argument("action", help="formulas | score")
    s.add_argument("file", nargs="?", help="score: arquivo com um candidato por linha ('-' lê do stdin)")
    s.add_argument("--text", action="append", help="score: candidato direto (repetível)")
    s.add_argument("--platform", "-p", help="hn, reddit, linkedin, x, threads, bluesky, tabnews, product-hunt, blog, youtube, generic (ou o id do canal)")
    s.add_argument("--lang", default="auto", help="auto|pt|en")
    s.add_argument("--facts", help="score: ficha de fatos; número do título fora dela reprova o candidato")
    s.add_argument("--top", type=int, help="score: mostra só os N melhores (o código de saída considera todos)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_titles)

    s = sub.add_parser("image-prompt", help="monta o prompt de geração de imagem (não fotorrealista) + especificações + alt text")
    s.add_argument("--type", "-t", required=True, help="diagram|code-card|cover|carousel-slide|stat-card")
    s.add_argument("--platform", "-p", default="linkedin")
    s.add_argument("--title", help="título/mensagem principal")
    s.add_argument("--text", action="append", help="textos curtos que devem aparecer na imagem (repetível)")
    s.add_argument("--palette", help="cores em hex separadas por vírgula (ex.: '#0B1220,#2F6BFF,#FFFFFF')")
    s.add_argument("--style", default="dark", choices=["dark", "light"])
    s.add_argument("--model-family", default="generic", help="generic|gpt-image|gemini|flux|recraft|seedream")
    s.add_argument("--allow-photoreal", action="store_true", help="ignora a trava contra pessoas/produtos fotorrealistas gerados por IA (não recomendado)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_image_prompt)

    s = sub.add_parser("capture", help="como obter o ativo REAL: print do produto, terminal, código, foto da pessoa...")
    s.add_argument("kind", nargs="?", help="product-screenshot|ui-recording|terminal-demo|code-screenshot|diagram|person-photo|whiteboard-photo|chart|carousel (vazio = lista)")
    s.add_argument("--platform", "-p", default="linkedin")
    s.add_argument("--commands", help="(terminal-demo) comandos separados por ';' para gerar o arquivo .tape do VHS; use cmd@5s para esperar 5 s depois do comando")
    s.add_argument("--setup", help="(terminal-demo) comandos de preparação (ex.: 'cargo install pgcrate'), executados entre Hide e Show")
    s.add_argument("--pause", help="(terminal-demo) pausa depois de cada comando (padrão do data/assets.json, ex.: 3s)")
    s.add_argument("--size", help="(terminal-demo) tamanho do terminal (ex.: 1920x1080); padrão: o da rede")
    s.add_argument("--title")
    s.add_argument("--out", help="grava o arquivo gerado (ex.: demo.tape)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_capture)

    s = sub.add_parser("image-check", help="valida arquivo de imagem/PDF/vídeo contra as specs da plataforma (dimensão, peso, GPS, C2PA, alt)")
    s.add_argument("file")
    s.add_argument("--platform", "-p", default="linkedin")
    s.add_argument("--asset", help="image|gif|document|video")
    s.add_argument("--alt")
    s.add_argument("--verbose", "-v", action="store_true")
    s.add_argument("--output-lang", default="pt", help="idioma da saída: pt|en|auto (padrão: pt)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_image_check)

    s = sub.add_parser("strip-gps", help="reescreve um JPEG sem GPS/EXIF identificador (preserva a orientação)")
    s.add_argument("src")
    s.add_argument("dst")
    s.add_argument("--overwrite", action="store_true")
    s.add_argument("--drop-c2pa", action="store_true", help="remove também o manifesto C2PA (APP11/JUMBF), que é preservado por padrão")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_strip_gps)

    s = sub.add_parser("generate", help="(opcional) gera a imagem via OpenRouter /api/v1/images (precisa de OPENROUTER_API_KEY e saldo > US$ 1)")
    s.add_argument("--prompt")
    s.add_argument("--prompt-file")
    s.add_argument("--model", default=None, help="id do modelo (ex.: google/gemini-3.1-flash-image); veja --list-models")
    s.add_argument("--platform", "-p", help="define a proporção recomendada da plataforma")
    s.add_argument("--aspect-ratio")
    s.add_argument("--resolution")
    s.add_argument("--quality")
    s.add_argument("--n", type=int, default=1)
    s.add_argument("--out", default="out/imagem.png")
    s.add_argument("--dry-run", action="store_true", help="mostra a requisição sem gastar nada")
    s.add_argument("--allow-photoreal", action="store_true", help="ignora a trava contra pessoas/produtos fotorrealistas gerados por IA (não recomendado)")
    s.add_argument("--overwrite", action="store_true")
    s.add_argument("--list-models", action="store_true")
    s.add_argument("--account", action="store_true", help="mostra limite/saldo da chave (mascarada)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_generate)

    s = sub.add_parser("doctor", help="diagnóstico: Python, dados, fontes, prazo de verificação, chave OpenRouter (opcional)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_doctor)
    return p


TEXT_OPTIONS = {"--text", "--title", "--alt", "--prompt", "--commands", "--palette", "--query"}


def _merge_dash_values(argv: list[str]) -> list[str]:
    """Permite valores que começam com '-' (ex.: --text "-58%") em opções de texto: vira --text=-58%."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in TEXT_OPTIONS and i + 1 < len(argv) and argv[i + 1].startswith("-") and argv[i + 1] != "--" and not argv[i + 1].startswith("--"):
            out.append(f"{a}={argv[i + 1]}")
            i += 2
            continue
        out.append(a)
        i += 1
    return out


class _RedactingStream:
    """Envolve stdout/stderr e mascara qualquer segredo conhecido antes de escrever (nenhum comando ecoa credenciais)."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def write(self, s):
        if isinstance(s, str) and len(s) > 8:
            try:
                from . import lint

                s = lint.redact_text(s)
            except Exception:  # noqa: BLE001 - a máscara nunca pode derrubar a saída
                pass
        return self._inner.write(s)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def main(argv: list[str] | None = None) -> int:
    global _OUTPUT_LANG
    _utf8()
    real_out, real_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = _RedactingStream(real_out), _RedactingStream(real_err)
    try:
        parser = build_parser()
        argv_list = _merge_dash_values(list(sys.argv[1:] if argv is None else argv))
        _OUTPUT_LANG = _scan_output_lang(argv_list)
        try:
            args = parser.parse_args(argv_list)
        except SystemExit as exc:  # argparse: o aviso de uso também passa pela máscara
            return int(exc.code or 0) if isinstance(exc.code, int) else 2
        try:
            return int(args.fn(args) or 0)
        except AdError as e:
            print(_fmt_error(e), file=sys.stderr)
            return e.code
        except BrokenPipeError:
            return 141
        except KeyboardInterrupt:
            print("Interrupted." if _OUTPUT_LANG == "en" else "Interrompido.", file=sys.stderr)
            return 130
        except (OSError, UnicodeError, RecursionError, ValueError) as e:
            if _OUTPUT_LANG == "en":
                print(f"Error: could not finish ({e.__class__.__name__}) — Fix: check the file/input (UTF-8, read permission, existing path) and try again", file=sys.stderr)
            else:
                print(f"Erro: não foi possível concluir ({e.__class__.__name__}) — Solução: confira o arquivo/entrada (UTF-8, permissão de leitura, caminho existente) e tente de novo", file=sys.stderr)
            return 2
    finally:
        sys.stdout, sys.stderr = real_out, real_err
        _OUTPUT_LANG = "pt"
