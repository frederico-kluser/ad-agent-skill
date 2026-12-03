"""Utilitários de texto: contagens (UTF-16, bytes, grafemas, peso do X), sentenças, sílabas, legibilidade,
links, hashtags, dobra e detecção de idioma. Somente biblioteca padrão."""

from __future__ import annotations

import codecs
import math
import re
import statistics
import unicodedata
from typing import Iterable

from .errors import AdError

# --------------------------------------------------------------------------- contagens

TLDS = r"(?:com|io|dev|org|net|app|ai|co|me|so|xyz|tech|cloud|gg|ly|to|sh|rs|ink|page|site|link|br)"
URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'\u201c\u201d]+"
    r"|\b(?:[a-z0-9-]+\.)+(?:com|io|dev|org|net|app|ai|co|me|so|xyz|tech|cloud|gg|ly|page|site|link)(?:\.br)?\b(?:/[^\s<>\"'\u201c\u201d]*)?",
    re.IGNORECASE,
)
_TRAIL = ".,;:!?)]}\u201d\u2019'\""


def utf16_len(s: str) -> int:
    """Unidades de código UTF-16 (é assim que o LinkedIn e várias APIs contam)."""
    return len(s.encode("utf-16-le")) // 2


def utf8_len(s: str) -> int:
    return len(s.encode("utf-8"))


def _is_pict(ch: str) -> bool:
    cp = ord(ch)
    return (
        cp >= 0x1F000
        or 0x2190 <= cp <= 0x2BFF
        or cp in (0x3030, 0x303D, 0x3297, 0x3299, 0x00A9, 0x00AE)
        or unicodedata.category(ch) == "So"
    )


def _is_extend(ch: str) -> bool:
    cp = ord(ch)
    return (
        unicodedata.category(ch) in ("Mn", "Me", "Mc")
        or cp == 0x200D
        or 0xFE00 <= cp <= 0xFE0F
        or 0x1F3FB <= cp <= 0x1F3FF
        or 0xE0020 <= cp <= 0xE007F
        or cp == 0x20E3
    )


def _is_ri(ch: str) -> bool:
    return 0x1F1E6 <= ord(ch) <= 0x1F1FF


def graphemes(s: str) -> list[str]:
    """Aproximação de UAX #29 (clusters de grafemas): marcas combinantes, ZWJ, seletores de variação,
    modificadores de tom de pele, pares de indicadores regionais (bandeiras), keycaps e CRLF."""
    out: list[str] = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        j = i + 1
        if ch == "\r" and j < n and s[j] == "\n":
            out.append(s[i : j + 1])
            i = j + 1
            continue
        if _is_ri(ch) and j < n and _is_ri(s[j]):
            j += 1
        while j < n:
            c = s[j]
            if c == "\u200d":
                if j + 1 < n and _is_pict(s[j + 1]):
                    j += 2
                    continue
                j += 1
                continue
            if _is_extend(c):
                j += 1
                continue
            break
        out.append(s[i:j])
        i = j
    return out


def grapheme_len(s: str) -> int:
    return len(graphemes(s))


_X_RANGES = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))


def _x_weight(cluster: str) -> int:
    cp = ord(cluster[0])
    for a, b in _X_RANGES:
        if a <= cp <= b:
            return 1
    return 2


def x_weighted_len(s: str, url_len: int = 23) -> int:
    """Comprimento ponderado do X (twitter-text v3): caracteres latinos = 1, CJK/emoji = 2, cada URL = 23."""
    s = unicodedata.normalize("NFC", s)
    total = 0
    pos = 0
    for m in URL_RE.finditer(s):
        start, end = m.start(), m.end()
        total += sum(_x_weight(g) for g in graphemes(s[pos:start]))
        total += url_len
        pos = end
    total += sum(_x_weight(g) for g in graphemes(s[pos:]))
    return total


def threads_len(s: str) -> int:
    """Contagem do Threads (Meta): texto em UTF-8; cada emoji conta pelos bytes que ocupa em UTF-8. Demais caracteres = 1 por grafema.
    Letras acentuadas: a Meta só cita emojis (o Buffer diz bytes): deixe folga."""
    total = 0
    for g in graphemes(s):
        if any(_is_pict(c) and ord(c) > 0x2000 for c in g):
            total += len(g.encode("utf-8"))
        else:
            total += 1
    return total


# --------------------------------------------------------------------------- estrutura

_PROTECT = "\u0001"
_ABBR = (
    "sr", "sra", "srta", "dr", "dra", "prof", "profa", "etc", "ex", "obs", "fig", "pag", "pág", "vs", "cap", "art",
    "mr", "mrs", "ms", "inc", "ltd", "approx", "est", "min", "max", "av", "tel", "nº", "no",
)


def split_paragraphs(s: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", s.replace("\r\n", "\n").replace("\r", "\n")) if p.strip()]


def split_lines(s: str) -> list[str]:
    return s.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _protect_url(m: "re.Match[str]") -> str:
    raw = m.group(0)
    core = raw.rstrip(_TRAIL)
    return core.replace(".", _PROTECT) + raw[len(core) :]


def _protect(text: str) -> str:
    text = URL_RE.sub(_protect_url, text)
    text = re.sub(r"(?<=\d)[.,](?=\d)", _PROTECT, text)  # decimais e versões
    text = re.sub(r"(?<=\w)\.(?=\w)", _PROTECT, text)  # node.js, a.k.a, README.md
    text = re.sub(r"\.\.\.|\u2026", "\u0002", text)  # reticências não terminam frase por si só
    pattern = r"\b(" + "|".join(re.escape(a) for a in _ABBR) + r")\."
    text = re.sub(pattern, lambda m: m.group(1) + _PROTECT, text, flags=re.IGNORECASE)
    text = re.sub(r"\b([A-ZÁÉÍÓÚ])\.(?=\s*[A-ZÁÉÍÓÚ])", lambda m: m.group(1) + _PROTECT, text)  # iniciais
    return text


def split_sentences(s: str) -> list[str]:
    """Divide em sentenças tratando cada quebra de linha como fronteira (posts usam linhas curtas)."""
    out: list[str] = []
    for line in split_lines(s):
        line = line.strip()
        if not line:
            continue
        prot = _protect(line)
        parts = re.split(r"(?<=[.!?])[\"'\u201d\u2019)\]]*\s+(?=[\"'\u201c\u2018(\[¿¡*#@\-\u2014]?[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ0-9])", prot)
        for p in parts:
            p = p.replace(_PROTECT, ".").replace("\u0002", "...").strip()
            if p:
                out.append(p)
    return out


WORD_RE = re.compile(r"[^\W_]+(?:['\u2019\-][^\W_]+)*", re.UNICODE)


def words(s: str) -> list[str]:
    return WORD_RE.findall(s)


def find_links(s: str) -> list[dict]:
    """Localiza URLs e domínios nus (com TLD conhecido). Retorna [{start,end,url,kind}]."""
    out = []
    for m in URL_RE.finditer(s):
        raw = m.group(0)
        trimmed = raw.rstrip(_TRAIL)
        # evita falsos positivos: nome.extensao de arquivo (ex.: index.io não, mas 'ad.py' não está na lista)
        kind = "url" if re.match(r"(?i)(https?://|www\.)", trimmed) else "bare"
        out.append({"start": m.start(), "end": m.start() + len(trimmed), "url": trimmed, "kind": kind})
    return out


HASHTAG_RE = re.compile(r"(?<![\w/&#])#([^\W\d_][\w]*)", re.UNICODE)


def find_hashtags(s: str) -> list[dict]:
    spans = [(l["start"], l["end"]) for l in find_links(s)]
    out = []
    for m in HASHTAG_RE.finditer(s):
        if any(a <= m.start() < b for a, b in spans):
            continue
        out.append({"start": m.start(), "end": m.end(), "tag": m.group(1)})
    return out


def fold_preview(s: str, mobile: int = 140, desktop: int = 210, lines: int = 3) -> dict:
    """O que aparece antes do 'ver mais' (LinkedIn): limites de caracteres e de linhas (linha em branco conta)."""
    text = s.replace("\r\n", "\n").strip("\n")
    ls = text.split("\n")
    first_lines = ls[:lines]
    first_sentences = split_sentences(text)
    first = first_sentences[0] if first_sentences else ""
    return {
        "mobile_chars": mobile,
        "desktop_chars": desktop,
        "visible_lines": lines,
        "mobile_text": text[:mobile],
        "desktop_text": text[:desktop],
        "first_lines": first_lines,
        "cut_by_chars_mobile": len(text) > mobile,
        "blank_in_visible_lines": any(not l.strip() for l in first_lines[:lines]),
        "first_sentence": first,
        "first_sentence_len": len(first),
        "first_sentence_fits_mobile": len(first) <= mobile,
        "first_sentence_fits_desktop": len(first) <= desktop,
    }


def mask_secret(s: str) -> str:
    s = s.strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}…({len(s)} caracteres)"


# --------------------------------------------------------------------------- idioma e legibilidade

_PT_STOP = set(
    "de que e o a os as um uma para com não nao em do da dos das no na é foi por mais como mas se eu nós nos você voce seu sua ao à ou já ja quando muito também "
    "só so pela pelo isso esse essa isto tem são ser ter fazer entre depois sem mesmo até onde meu minha nosso nossa vamos fiz era estou está".split()
)
_EN_STOP = set(
    "the of and to in is that for it with as was on are this be by at or from have an not but we you i my our they what which when how can will would if about "
    "into than them has had been were your just so".split()
)


def detect_lang(s: str) -> str:
    """'pt', 'en' ou 'und' (indefinido) por contagem de palavras funcionais e acentos."""
    toks = [w.lower() for w in words(s)]
    pt = sum(1 for t in toks if t in _PT_STOP)
    en = sum(1 for t in toks if t in _EN_STOP)
    pt += 2 * len(re.findall(r"[ãõçáàâéêíóôú]", s.lower())) // 3
    if pt + en < 3:
        return "und"
    if pt > en * 1.15:
        return "pt"
    if en > pt * 1.15:
        return "en"
    return "und"


def _syl_en(w: str) -> int:
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def _syl_pt(w: str) -> int:
    w = w.lower()
    groups = re.findall(r"[aeiouyáàâãéêíóôõúü]+", w)
    if not groups:
        return 1 if w else 0
    n = 0
    for g in groups:
        n += 1 + len(re.findall(r"(?<=[aeiouáàâãéêóôõ])[íú]", g))
    return max(1, n)


def count_syllables(word: str, lang: str = "en") -> int:
    return _syl_pt(word) if lang == "pt" else _syl_en(word)


def sentence_stats(sentences: Iterable[str]) -> dict:
    lens = [len(words(x)) for x in sentences]
    lens = [n for n in lens if n > 0]
    if not lens:
        return {"count": 0, "mean": 0.0, "stdev": 0.0, "cv": 0.0, "min": 0, "max": 0, "median": 0.0, "lengths": []}
    mean = statistics.fmean(lens)
    sd = statistics.pstdev(lens) if len(lens) > 1 else 0.0
    return {
        "count": len(lens),
        "mean": round(mean, 2),
        "stdev": round(sd, 2),
        "cv": round(sd / mean, 3) if mean else 0.0,
        "min": min(lens),
        "max": max(lens),
        "median": float(statistics.median(lens)),
        "lengths": lens,
    }


def readability(s: str, lang: str | None = None) -> dict:
    """Legibilidade aproximada. EN: Flesch-Kincaid grade. PT: índice Flesch adaptado (Martins et al.).
    São estimativas para triagem, não notas exatas."""
    lang = lang or detect_lang(s)
    sents = split_sentences(s)
    toks = words(s)
    if not toks or not sents:
        return {"lang": lang, "words": 0, "sentences": 0}
    syl = sum(count_syllables(w, "pt" if lang == "pt" else "en") for w in toks)
    asl = len(toks) / len(sents)
    asw = syl / len(toks)
    long_words = sum(1 for w in toks if len(w) >= 9)
    out = {
        "lang": lang,
        "words": len(toks),
        "sentences": len(sents),
        "avg_sentence_words": round(asl, 2),
        "avg_syllables_per_word": round(asw, 3),
        "long_word_pct": round(100 * long_words / len(toks), 1),
    }
    if lang == "pt":
        flesch = 248.835 - 1.015 * asl - 84.6 * asw
        out["flesch_pt"] = round(flesch, 1)
        out["band"] = (
            "muito fácil" if flesch >= 75 else "fácil" if flesch >= 50 else "difícil (ensino médio)" if flesch >= 25 else "muito difícil"
        )
        out["too_hard"] = flesch < 50
    else:
        grade = 0.39 * asl + 11.8 * asw - 15.59
        out["fk_grade"] = round(grade, 1)
        out["band"] = "fácil" if grade <= 8 else "médio" if grade <= 10 else "difícil (acima do 10º ano)"
        out["too_hard"] = grade > 10
    return out


def snippet(s: str, start: int, end: int, pad: int = 28) -> str:
    """Trecho curto com contexto, para evidência de regra."""
    a = max(0, start - pad)
    b = min(len(s), end + pad)
    t = s[a:b].replace("\n", " ⏎ ")
    return ("…" if a else "") + t + ("…" if b < len(s) else "")


# --------------------------------------------------------------------------- números (formato brasileiro)

NUM_KINDS = ("int", "money", "rate")


def _ambiguous(raw: str, kind: str) -> AdError:
    if kind == "int":
        hint = "use ponto só como milhar (3.200 = três mil e duzentos); para mil e quinhentos escreva 1.500"
    else:
        hint = "use ponto só como milhar (3.200 = três mil e duzentos) e vírgula como decimal (0,01 = um centésimo)"
    return AdError(f"número ambíguo: {raw!r}", hint=hint)


def _parse_plain(raw: str, kind: str, original: str) -> int | float:
    """Recebe só dígitos, '.' e ',' já sem sinal e sem '%'."""
    has_comma = "," in raw
    if has_comma:
        int_part, _, dec_part = raw.rpartition(",")
        if "," in int_part:
            raise _ambiguous(original, kind)
        if "." in dec_part:
            raise _ambiguous(original, kind)
        int_part = int_part.replace(".", "")
        if not int_part or not int_part.isdigit() or not dec_part.isdigit():
            raise _ambiguous(original, kind)
        if kind == "int":
            raise AdError(f"número inteiro esperado (recebi {original!r})", hint="remova a parte decimal ou use um valor inteiro")
        text = int_part + "." + dec_part
    elif "." in raw:
        if kind == "rate":
            # em taxa o ponto é sempre decimal (0.01 continua válido)
            text = raw
            if not re.fullmatch(r"\d*\.?\d+", text) or text.count(".") > 1:
                raise _ambiguous(original, kind)
        else:
            parts = raw.split(".")
            if not all(p.isdigit() for p in parts):
                raise _ambiguous(original, kind)
            # milhar: grupos de 1-3 dígitos separados por ponto, o último com exatamente 3
            if len(parts[-1]) != 3 or not all(1 <= len(p) <= 3 for p in parts[:-1]):
                raise _ambiguous(original, kind)
            int_part = "".join(parts)
            if len(int_part) > 1 and int_part.startswith("0"):
                raise _ambiguous(original, kind)
            text = int_part
    else:
        if not raw.isdigit():
            raise _ambiguous(original, kind)
        text = raw
    try:
        n = float(text)
    except ValueError as exc:  # pragma: no cover - _parse_plain já valida os separadores
        raise _ambiguous(original, kind) from exc
    if not math.isfinite(n):
        raise AdError(f"número inválido: {original!r}", hint="informe um número finito")
    if kind == "int":
        return int(n)
    return n


def parse_pt_number(text: str, kind: str = "int") -> int | float:
    """Lê número digitado à brasileira: `3.200` = 3200, `0,01` = 0,01, `1%` = 0,01.

    Regras: vírgula é decimal; em `int`/`money` o ponto seguido de exatamente três dígitos é milhar;
    em `rate` o ponto é sempre decimal e `%` divide por 100. Qualquer forma ambígua levanta `AdError` —
    melhor errar com instrução do que adivinhar o valor de um orçamento."""
    if kind not in NUM_KINDS:
        raise ValueError(f"kind inválido: {kind!r} (use: {', '.join(NUM_KINDS)})")
    raw = str(text).strip()
    if not raw:
        raise AdError("número vazio", hint="informe um número, ex.: 3.200, 0,01 ou 1%")
    percent = raw.endswith("%")
    if percent:
        raw = raw[:-1].strip()
        if kind != "rate":
            raise AdError(f"'%' só vale para taxa (recebi {text!r})", hint="use 0,01 para 1% ou informe um valor inteiro")
    sign = 1
    if raw[:1] in ("+", "-"):
        sign = -1 if raw[0] == "-" else 1
        raw = raw[1:].strip()
    if not raw or not re.fullmatch(r"[0-9.,]+", raw) or not re.search(r"\d", raw):
        raise AdError(f"número inválido: {text!r}", hint="use só dígitos, ponto (milhar) e vírgula (decimal)")
    value = _parse_plain(raw, kind, text)
    if percent:
        value = value / 100  # type: ignore[operator]
    if kind == "int":
        return int(value) * sign
    return float(value) * sign


# --------------------------------------------------------------------------- decodificação de entrada

_BOMS: tuple[tuple[bytes, str], ...] = (
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def decode_bytes(data: bytes) -> tuple[str, str, str | None]:
    """Decodifica entrada de texto: BOM (UTF-8/16/32) → UTF-8 estrito → cp1252 com aviso.

    Bytes nulos sem BOM indicam binário: `AdError` em vez de lixo aprovado pelo lint.
    Devolve `(texto, encoding, aviso)`; o aviso vai para stderr e não invalida a leitura."""
    for bom, enc in _BOMS:
        if data.startswith(bom):
            try:
                return data.decode(enc), enc, None
            except UnicodeDecodeError as exc:
                raise AdError(f"arquivo com marca {enc} inválida: {exc.reason}", hint="abra o arquivo no editor e salve como UTF-8") from exc
    if b"\x00" in data[:4096]:
        raise AdError("o arquivo não parece texto (tem bytes nulos)", hint="passe um arquivo de texto; para imagens use ad.py image-check")
    try:
        return data.decode("utf-8"), "utf-8", None
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "cp1252", "arquivo não é UTF-8: lido como cp1252"
    except UnicodeDecodeError as exc:
        raise AdError("não foi possível decodificar o arquivo (nem UTF-8 nem cp1252)", hint="salve o arquivo como UTF-8 e tente de novo") from exc
