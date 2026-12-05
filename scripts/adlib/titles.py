"""Títulos e ganchos: fórmulas por canal e pontuação de candidatos com evidência graduada (data/titles.json).

A pontuação é inferência da skill (confiança baixa), não previsão de cliques: parte da `base` e soma os sinais
detectados. O peso de cada sinal sai das tabelas de data/titles.json → scoring (tamanho do efeito medido na fonte ×
confiança do item da base); nenhum peso mora no código.

Reprovam o candidato: lacuna de curiosidade, isca de engajamento, promessa de resultado, limite do canal estourado,
erro do linter (`--kind title`) e, com `--facts`, número que não aparece na ficha de fatos."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from typing import Any

from . import kb
from . import lint
from . import textutil as tu
from .errors import AdError

SEVERITY_ORDER = {"error": 0, "warn": 1, "info": 2}
VERDICT_ORDER = {"aprovado": 0, "ajustar": 1, "reprovado": 2}
_GROUP = r"[    ]"  # espaço comum, rígido, fino e estreito: separadores de milhar ('1 200')
_NUMBER = r"\d{1,3}(?:" + _GROUP + r"\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)*"
# Número medido no título: não vem colado a letra, ponto ou vírgula ('v1.0', 'p99', 'K8s', 'Python3.12') nem depois de
# 'letra-' ('UTF-8', 'GPT-4'): esses são nomes. Na ficha de fatos a leitura é solta (FACTS_NUMBER_RE): 'v1.0' na ficha
# sustenta '1.0' no título.
NUMBER_RE = re.compile(r"(?<![^\W\d_]-)(?<![\w.,])(?:" + _NUMBER + ")")
FACTS_NUMBER_RE = re.compile(_NUMBER)
APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "′": "'"})
ACRONYM_RE = re.compile(r"\b[A-ZÀ-Ý]{2,}\b|\b[A-Z](?:/[A-Z])+\b")  # EU, US, AI, I/O: sigla, não pronome
LIST_MARKER_RE = re.compile(r"^(?:[-*•]\s+|\d{1,2}[.)]\s+)")  # '1. ', '2) ', '- ': numeração de lista, não título
UNITS = {
    "chars": (len, "caracteres"),
    "utf16": (tu.utf16_len, "unidades UTF-16"),
    "x_weighted": (tu.x_weighted_len, "peso do X (URL = 23, emoji/CJK = 2)"),
    "graphemes": (tu.grapheme_len, "grafemas"),
    "threads": (tu.threads_len, "unidades do Threads (emoji = bytes UTF-8)"),
}
DISCLAIMER = ("Pontuação = heurística da skill (base ± sinais com evidência graduada), não previsão de cliques: em testes A/B "
              "de manchetes, nem modelos com todos os traços do texto acertam a vencedora em mais de 54–61% dos pares "
              "(title.ab.weakly-predictable). Confira cada número do título na ficha de fatos e se o texto entrega o que o "
              "título promete; escolha entre os melhores com validadores independentes ou com um teste real.")


def data() -> dict:
    return kb.load("titles")


def platforms() -> dict[str, dict]:
    return data()["platforms"]


def resolve_platform(name: str | None) -> str:
    """Nome da rede/canal → chave de data/titles.json (aceita apelidos como twitter, show-hn, devto)."""
    if not name or not str(name).strip():
        raise AdError("informe a rede ou o canal do título", hint="use --platform " + "|".join(sorted(platforms())))
    key = str(name).strip().lower()
    key = data().get("aliases", {}).get(key, key)
    if key not in platforms():
        raise AdError(f"rede ou canal sem regras de título: {name}", hint="use uma de: " + ", ".join(sorted(platforms())))
    return key


def weight(signal: dict, scoring: dict | None = None) -> int:
    """Peso de um sinal = pontos do tamanho do efeito × fator da confiança (tabelas em data/titles.json → scoring)."""
    sc = scoring or data()["scoring"]
    effect = signal["effect"]
    if effect == "0":
        return 0
    sign = 1 if effect[0] == "+" else -1
    return sign * round(sc["effect_points"][effect[1:]] * sc["confidence_factor"][signal["confidence"]])


def _applies(entry: dict, platform: str) -> bool:
    plats = entry.get("platforms") or ["all"]
    return "all" in plats or platform in plats


def _langs(lang: str) -> tuple[str, ...]:
    return ("pt", "en") if lang == "auto" else (lang,)


def _view(text: str, on: str | None) -> str:
    if on == "folded":
        return kb.fold_text(text)
    if on == "lower":
        return text.lower()
    return text


def _lexicon_regexes(name: str, langs: tuple[str, ...], platform: str) -> list[str]:
    """Regexes do léxico do linter (data/lexicon.json), para título e texto usarem a mesma lista."""
    entry = kb.load("lexicon").get(name)
    out: list[str] = []
    if isinstance(entry, dict):
        out += [rx for lang, rx in entry.items() if lang in langs]
    elif isinstance(entry, list):
        for x in entry:
            if isinstance(x, str):
                out.append(x)
            elif x.get("lang", "any") in langs + ("any",) and (not x.get("platforms") or platform in x["platforms"]):
                out.append(x["regex"])
    return out


def _mask_acronyms(s: str) -> str:
    """Troca siglas por '_' do mesmo tamanho ('EU AI Act' não é 'eu'; 'I/O' não é 'I'), sem mudar as posições."""
    return ACRONYM_RE.sub(lambda m: "_" * len(m.group(0)), s)


def _opening_question(first: str) -> str | None:
    """A primeira frase termina em '?'. O ponto de 'Next.js' ou de '17.2' não corta a frase (tu.split_sentences)."""
    sents = tu.split_sentences(first)
    s0 = sents[0] if sents else ""
    return s0 if re.search(r"\?[\"'”’)\]]*$", s0) else None


def _detect(signal: dict, text: str, lang: str, platform: str) -> str | None:
    """Trecho que dispara o sinal, ou None."""
    det = signal["detect"]
    first = text.strip().splitlines()[0] if text.strip() else ""
    if det.get("question_opening"):
        return _opening_question(first)
    if det.get("numbers"):  # número medido (mesma leitura da checagem da ficha): 'K8s' e 'p99' não contam
        nums = numbers_in(first)
        return nums[0] if nums else None
    src = _mask_acronyms(first) if det.get("skip_acronyms") else first
    view = _view(src, det.get("on"))
    rx_cfg = det.get("regex")
    if isinstance(rx_cfg, dict):  # uma regex por idioma: {"pt": ..., "en": ...}
        regexes = [rx for lg, rx in rx_cfg.items() if lg in _langs(lang)]
    else:
        regexes = [rx_cfg] if rx_cfg else []
    if det.get("lexicon"):
        regexes += _lexicon_regexes(det["lexicon"], _langs(lang), platform)
    for rx in regexes:
        m = re.search(rx, view, re.IGNORECASE)
        if m:
            return first[m.start():m.end()] if len(view) == len(first) else m.group(0)
    return None


def _finding(fid: str, severity: str, message: str, fix: str = "", evidence: str = "", kbs: list[str] | None = None) -> dict:
    return {"id": fid, "severity": severity, "message": message, "fix": fix, "evidence": evidence, "kb": kbs or []}


def _bait_findings(text: str, lang: str, platform: str) -> list[dict]:
    out: list[dict] = []
    allowed_caps = set(kb.load("lexicon").get("allowed_caps", []))
    for b in data()["bait"]:
        if not _applies(b, platform):
            continue
        if platform in b.get("skip_lint_platforms", []):
            continue  # o linter já cobre esta checagem nesta rede
        hit = None
        if b.get("caps_min_letters"):
            n = int(b["caps_min_letters"])
            caps = [w for w in re.findall(r"\b[A-ZÀ-Ý]{%d,}\b" % n, text) if w not in allowed_caps]
            hit = ", ".join(caps[:3]) if caps else None
        else:
            view = _view(text, b.get("on"))
            regexes = [b["regex"]] if b.get("regex") else []
            for lg in _langs(lang):
                regexes += b.get("patterns", {}).get(lg, [])
            if b.get("lexicon"):
                regexes += _lexicon_regexes(b["lexicon"], _langs(lang), platform)
            for rx in regexes:
                m = re.search(rx, view, re.IGNORECASE)
                if m:
                    hit = text[m.start():m.end()] if len(view) == len(text) else m.group(0)
                    break
        if hit:
            out.append(_finding(b["id"], b["severity"], b["message"], b.get("fix", ""), hit, b.get("kb")))
    return out


def _limit_findings(text: str, pcfg: dict) -> tuple[list[dict], dict | None]:
    out: list[dict] = []
    shown = None
    for lim in pcfg.get("limits", []):
        fn, unit = UNITS[lim["unit"]]
        value = fn(text)
        shown = shown or {"value": value, "max": lim["max"], "unit": unit, "what": lim["what"]}
        if value > lim["max"]:
            out.append(_finding("title.limit", lim["severity"], f"{lim['what'].capitalize()} com {value} {unit}; o limite é {lim['max']}.",
                                "Corte o que não é fato nem diferencial.", "", lim.get("kb")))
    if shown is None:  # sem limite próprio: mostra o do linter (HN 80, Reddit 300), que é quem reprova (limit.title)
        lint_max = ((kb.load("platforms")["platforms"].get(pcfg["lint_platform"]) or {}).get("text") or {}).get("title_max_chars")
        shown = {"value": len(text), "max": lint_max if isinstance(lint_max, int) else None, "unit": "caracteres",
                 "what": pcfg.get("unit_of_work", "título")}
    return out, shown


def _duplicates(f: dict) -> str | None:
    """Id da checagem própria que já cobre este achado do linter (evita dizer a mesma coisa duas vezes)."""
    if f["id"] == "cta.engagement_bait":
        return "bait.engagement"
    if f["id"] == "hn.title" and f["message"].startswith("Superlativo"):
        return "hype.superlative"
    return None


def _lint_findings(text: str, pcfg: dict, lang: str, own: set[str]) -> list[dict]:
    """Regras de título do linter (HN: prefixo, MAIÚSCULAS, exclamação, emoji, hype; limites de título)."""
    res = lint.lint_text(text, platform=pcfg["lint_platform"], kind="title", lang=lang)
    out = []
    for f in res["findings"]:
        if _duplicates(f) in own:
            continue
        out.append(_finding(f["id"], f["severity"], f["message"], f.get("fix", ""), "; ".join(f.get("evidence") or [])[:120], []))
    return out


def numbers_in(text: str) -> list[str]:
    return NUMBER_RE.findall(text)


def _number_keys(token: str) -> set:
    """Leituras de um número escrito: o texto sem espaços e o valor lido em pt (1.200,5) e em en (1,200.5).

    '15' não casa com '1,5', '200' não casa com '2,00' e '2.000' não casa com '20,00'; '1.200' casa com '1200'."""
    raw = re.sub(_GROUP, "", token)
    keys: set = {raw}
    for thousands, decimal in ((r"\.", ","), (",", r"\.")):
        m = re.fullmatch(r"(\d{1,3}(?:" + thousands + r"\d{3})+|\d+)(?:" + decimal + r"(\d+))?", raw)
        if m:
            integer = re.sub(r"\D", "", m.group(1))
            keys.add(Decimal(integer + ("." + m.group(2) if m.group(2) else "")))
    return keys


def _readings(token: str) -> list[list[set]]:
    """'1 200' pode ser mil e duzentos ou dois números: vale se a ficha sustentar uma das leituras inteira."""
    parts = re.split(_GROUP + "+", token)
    out = [[_number_keys(token)]]
    if len(parts) > 1:
        out.append([_number_keys(p) for p in parts])
    return out


FACT_ID_RE = re.compile(r"\b[Ff]\d+\b")  # ids da ficha (F1, F2...) não são números de fato
FILE_LINE_RE = re.compile(r"(\.[A-Za-z][A-Za-z0-9]{0,7}):\d+(?:-\d+)?\b")  # 'bench.md:12' na coluna de origem
URL_RE = re.compile(r"https?://\S+")  # URL é a origem do fato, não o fato ('issues/123' não sustenta '123')


def _facts_keys(facts: str) -> set:
    """Todas as leituras dos números da ficha, sem ids (F1), URLs e linhas de arquivo. Porta ('localhost:8080') e
    proporção ('16:9') continuam: só sai o ':linha' depois de 'arquivo.ext'."""
    t = unicodedata.normalize("NFC", facts)
    t = FACT_ID_RE.sub(" ", FILE_LINE_RE.sub(r"\1", URL_RE.sub(" ", t)))
    have: set = set()
    for tok in FACTS_NUMBER_RE.findall(t):
        for reading in _readings(tok):
            for part in reading:
                have |= part
    return have


def _facts_findings(text: str, facts: str | None) -> tuple[list[dict], list[str]]:
    if facts is None:
        return [], []
    have = _facts_keys(facts)
    missing = [n for n in numbers_in(text) if not any(all(part & have for part in reading) for reading in _readings(n))]
    out = []
    if missing:
        out.append(_finding("title.number_not_in_facts", "error", f"Número(s) fora da ficha de fatos: {', '.join(missing)}.",
                            "Use só números que estão na ficha (com unidade e condições) ou tire o número do título.", ", ".join(missing), []))
    return out, missing


def _clean(text: str) -> str:
    """NFC, sem BOM e com espaços colapsados: 'você' decomposto (NFD) e o BOM do stdin não escapam das checagens."""
    return " ".join(unicodedata.normalize("NFC", text).replace("﻿", "").split())


def score_one(text: str, platform: str, lang: str = "auto", facts: str | None = None) -> dict:
    """Pontua um candidato: sinais com peso, achados (iscas, limites, linter, ficha de fatos), veredito."""
    key = resolve_platform(platform)
    pcfg = platforms()[key]
    sc = data()["scoring"]
    t = _clean(text)
    if not t:
        raise AdError("candidato vazio", hint="um título ou gancho por linha")
    probe = t.translate(APOSTROPHES)  # "won’t" = "won't" nas checagens; o texto mostrado fica como veio
    lg = lang if lang in ("pt", "en") else tu.detect_lang(t) if hasattr(tu, "detect_lang") else "auto"
    lg = lg if lg in ("pt", "en") else "auto"
    signals = []
    total = float(sc["base"])
    for s in data()["signals"]:
        if not _applies(s, key):
            continue
        hit = _detect(s, probe, lg, key)
        if hit is None:
            continue
        w = weight(s, sc)
        total += w
        signals.append({"id": s["id"], "label": s["label"], "weight": w, "effect": s["effect"], "confidence": s["confidence"],
                        "evidence": hit, "kb": s.get("kb", []), "why": s.get("why", "")})
    findings = _bait_findings(probe, lg, key)
    lim, length = _limit_findings(t, pcfg)
    findings += lim
    findings += _lint_findings(probe, pcfg, lg, {f["id"] for f in findings})
    fact_f, missing = _facts_findings(t, facts)
    findings += fact_f
    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["id"]))
    score = max(0, min(100, round(total)))
    bands = sc["bands"]
    band = "forte" if score >= bands["forte"] else "neutra" if score >= bands["neutra"] else "fraca"
    errors = sum(1 for f in findings if f["severity"] == "error")
    warns = sum(1 for f in findings if f["severity"] == "warn")
    verdict = "reprovado" if errors else "ajustar" if warns else "aprovado"
    return {"text": t, "platform": key, "lang": lg, "score": score, "band": band, "verdict": verdict, "signals": signals,
            "findings": findings, "length": length, "numbers": numbers_in(t), "numbers_missing": missing}


def score_many(candidates: list[str], platform: str, lang: str = "auto", facts: str | None = None) -> dict:
    """Pontua e ordena. `input_line` é a linha na entrada (linhas em branco contam); numeração de lista sai do texto."""
    key = resolve_platform(platform)
    lines = []
    for n, c in enumerate(candidates, 1):
        c = LIST_MARKER_RE.sub("", _clean(c))
        if c:
            lines.append((n, c))
    if not lines:
        raise AdError("nenhum candidato para pontuar", hint="passe um arquivo com um título por linha ou use --text")
    results = [score_one(c, key, lang, facts) for _, c in lines]
    order = sorted(range(len(results)), key=lambda i: (VERDICT_ORDER[results[i]["verdict"]], -results[i]["score"], i))
    ranked = [dict(results[i], position=n + 1, input_line=lines[i][0]) for n, i in enumerate(order)]
    return {"platform": key, "name": platforms()[key]["name"], "facts_checked": facts is not None, "total": len(ranked),
            "results": ranked, "disclaimer": DISCLAIMER,
            "scoring": {"base": data()["scoring"]["base"], "bands": data()["scoring"]["bands"]}}


def formulas(platform: str) -> dict:
    key = resolve_platform(platform)
    pcfg = platforms()[key]
    sc = data()["scoring"]
    sigs = [{"id": s["id"], "label": s["label"], "weight": weight(s, sc), "effect": s["effect"], "confidence": s["confidence"],
             "kb": s.get("kb", []), "why": s.get("why", "")} for s in data()["signals"] if _applies(s, key)]
    bait = [{"id": b["id"], "severity": b["severity"], "label": b["label"], "kb": b.get("kb", [])} for b in data()["bait"] if _applies(b, key)]
    return {"platform": key, "name": pcfg["name"], "unit_of_work": pcfg.get("unit_of_work", "título"), "limits": pcfg.get("limits", []),
            "rules": pcfg.get("rules", []), "general_rules": data().get("general_rules", []),
            "formulas": pcfg.get("formulas", []), "signals": sigs, "bait": bait,
            "scoring": {"base": sc["base"], "effect_rule": sc["effect_rule"], "bands_note": sc["bands_note"]}}


# --------------------------------------------------------------------------- texto


def _kb_ref(ids: list[str]) -> str:
    return ", ".join(ids) if ids else "sem item na base"


def render_formulas(d: dict) -> str:
    L = [f"TÍTULOS · {d['name']} (--platform {d['platform']})", ""]
    if d["limits"]:
        L.append("Limites: " + "; ".join(f"{x['what']} ≤ {x['max']} ({UNITS[x['unit']][1]}; {_kb_ref(x.get('kb', []))})" for x in d["limits"]))
    L.append("Regras do canal:")
    L += [f"  - {r['text']} [{_kb_ref(r.get('kb', []))}]" for r in d["rules"]]
    if d.get("general_rules"):
        L.append("")
        L.append("Valem em qualquer rede (testes A/B e experimentos com manchetes de notícia em inglês):")
        L += [f"  - {r['text']} [{_kb_ref(r.get('kb', []))}]" for r in d["general_rules"]]
    L.append("")
    L.append("Fórmulas (preencha só com fatos da ficha):")
    for f in d["formulas"]:
        L.append(f"  [{f['id']}] {f['name']}")
        L.append(f"      molde:   {f['template']}")
        L.append(f"      exemplo: {f['example']}")
        L.append(f"      base:    {_kb_ref(f.get('kb', []))}")
    if d["signals"]:
        L.append("")
        L.append("Sinais que a pontuação considera nesta rede (peso = efeito × confiança):")
        for s in d["signals"]:
            L.append(f"  {s['weight']:+d}  {s['label']} (efeito {s['effect']}, confiança {s['confidence']}; {_kb_ref(s['kb'])})")
            if s["why"]:
                L.append(f"       {s['why']}")
    L.append("")
    L.append("Reprovam ou pedem ajuste: " + "; ".join(f"{b['label']} ({'erro' if b['severity'] == 'error' else 'aviso'})" for b in d["bait"]) + ".")
    L.append("")
    L.append(d["scoring"]["effect_rule"])
    L.append(d["scoring"]["bands_note"])
    return "\n".join(L)


def render_score(r: dict) -> str:
    shown, total = len(r["results"]), r.get("total", len(r["results"]))
    count = f"{shown} de {total} candidato(s)" if total > shown else f"{shown} candidato(s)"
    L = [f"TÍTULOS · {r['name']} · {count}" + (" · números conferidos na ficha de fatos" if r["facts_checked"] else ""), ""]
    for x in r["results"]:
        ln = x["length"]
        size = f"{ln['value']}/{ln['max']} {ln['unit']}" if ln.get("max") else f"{ln['value']} {ln['unit']}"
        L.append(f"{x['position']}. [{x['verdict'].upper()}] {x['score']} ({x['band']}) · {x['text']}")
        L.append(f"   comprimento: {size}")
        for s in x["signals"]:
            L.append(f"   {s['weight']:+d} {s['label']} (confiança {s['confidence']}; {_kb_ref(s['kb'])})")
        for f in x["findings"]:
            mark = {"error": "✗", "warn": "!", "info": "·"}[f["severity"]]
            ev = f" «{f['evidence']}»" if f.get("evidence") else ""
            L.append(f"   {mark} {f['id']}: {f['message']}{ev}")
            if f.get("fix"):
                L.append(f"     → {f['fix']}")
        L.append("")
    if not r["facts_checked"] and any(x["numbers"] for x in r["results"]):
        L.append("Números não conferidos: rode com --facts ficha-de-fatos.md para reprovar número que não está na ficha.")
    L.append(r["disclaimer"])
    return "\n".join(L)
