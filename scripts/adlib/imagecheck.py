"""Inspeção e verificação de imagens, GIFs, PDFs e vídeos contra as specs de uma plataforma (só stdlib).

Os analisadores `imageparse` e `mediaparse` são importados sob demanda, dentro das funções."""

from __future__ import annotations

import importlib
import math
import os
import re
from typing import Any

from .errors import AdError

MIB = 1024 * 1024
MAX_INPUT_BYTES = 2 * 1024 * MIB  # 2 GiB
IMAGE_KINDS = ("png", "jpeg", "gif", "webp")
HEIF_KINDS = ("heic", "avif")  # contentor BMFF: só o formato é reconhecido (sem decodificar pixels)
VIDEO_KINDS = ("mp4", "webm")
NOTICE = "Este comando não inspeciona os pixels (segredos, CPF, chave Pix, nomes): confira à mão."
HEIF_HINTS = {
    "heic": "exporte como JPEG (iPhone: Ajustes › Câmera › Formatos › Mais compatível)",
    "avif": "exporte como JPEG ou PNG (o AVIF não é aceito nessas redes; o JPEG é o formato universal)",
}
PLATFORM_NAMES = {"linkedin": "LinkedIn", "instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok",
                  "youtube": "YouTube", "pinterest": "Pinterest", "x": "X", "bluesky": "Bluesky", "threads": "Threads",
                  "hn": "Hacker News", "reddit": "Reddit"}
FILLER_RE = re.compile(r"(?:imagem de|foto de|print de|captura de|screenshot of|image of|picture of|photo of)\b", re.I)
META_DEFAULTS: dict[str, Any] = {
    "exif_present": False, "exif_gps": False, "exif_orientation": None, "device": None, "software": None,
    "xmp_present": False, "xmp_ai": [], "c2pa": False, "png_text_keys": [], "png_text_ai_hint": False, "iptc_present": False,
    "png_corrupt": None, "trailing_bytes": 0,
}


def _mod(name: str):
    """Importação tardia (via `sys.modules`) dos analisadores escritos em paralelo."""
    return importlib.import_module(f".{name}", __package__)


def _num(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def _int(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def _size(n: int) -> str:
    """Tamanho nas duas bases — 'MB decimal' (10^6) e MiB (2^20) — mais os bytes exatos."""
    return f"{_num(n / 1_000_000)} MB decimais = {_num(n / MIB)} MiB ({_int(n)} bytes)"


def _plat(specs: dict) -> str:
    name = specs.get("platform")
    return f"o {PLATFORM_NAMES.get(str(name).lower(), name)}" if name else "a plataforma"


def _em(specs: dict) -> str:
    """Contração para as mensagens: 'no LinkedIn', 'no X', 'no Hacker News'… e 'na plataforma' sem nome."""
    name = specs.get("platform")
    return f"no {PLATFORM_NAMES.get(str(name).lower(), name)}" if name else "na plataforma"


def _strip_hint(kind: str) -> str:
    """Mesmo conselho do strip-gps para o formato: o comando reescreve JPEG e PNG, não WebP/HEIC/AVIF."""
    if kind == "png":
        return ("rode ad.py strip-gps <arquivo> para remover a localização antes de publicar (o comando apaga o "
                "bloco eXIf e os textos XMP do PNG)")
    if kind == "jpeg":
        return "rode ad.py strip-gps <arquivo> para remover a localização antes de publicar (mantém a orientação)"
    return (f"exporte como JPEG ou PNG e rode ad.py strip-gps <arquivo>: o comando não reescreve {kind.upper()}")


def _c(cid: str, severity: str, message: str, hint: str | None = None) -> dict:
    return {"id": cid, "severity": severity, "message": message, "hint": hint}


def _flag(bad: bool, cid: str, sev: str, msg: str, hint: str | None, ok_msg: str) -> dict:
    """Check de severidade `sev` quando `bad`; check `ok` quando a verificação passa."""
    return _c(cid, sev, msg, hint) if bad else _c(cid, "ok", ok_msg)


def _parse_ratio(value: Any) -> float | None:
    """Aceita 4:5, '1.91:1', '16/9' ou um número; devolve largura/altura."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if value > 0 else None
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[:/xX]\s*(\d+(?:[.,]\d+)?)\s*", str(value))
    if not m:
        return None
    a, b = (float(g.replace(",", ".")) for g in m.groups())
    return a / b if a and b else None


def inspect_bytes(data: bytes, filename: str = "") -> dict:
    """Detecta o formato e delega a imageparse (imagens; HEIC/AVIF só como formato) ou mediaparse (PDF/vídeo)."""
    ip = _mod("imageparse")
    kind = ip.detect_kind(data)
    if kind in HEIF_KINDS:
        raw = {"kind": kind}  # HEIC/AVIF: reportados como formato, sem dimensões (o BMFF não é decodificado)
    elif kind in IMAGE_KINDS:
        raw = ip.inspect_image(data, kind=kind, filename=filename)
    elif kind == "pdf" or kind in VIDEO_KINDS:
        raw = _mod("mediaparse").inspect_media(data, kind=kind, filename=filename)
    else:
        raise AdError("formato de arquivo não reconhecido", hint="use PNG, JPEG, GIF, WebP, PDF, MP4 ou WebM")
    raw = raw or {}
    meta = dict(raw.get("metadata") or {})
    for key, default in META_DEFAULTS.items():
        if meta.get(key) is None:
            meta[key] = list(default) if isinstance(default, list) else default
    w = raw.get("page_width_pt") if kind == "pdf" else raw.get("width")
    h = raw.get("page_height_pt") if kind == "pdf" else raw.get("height")
    rotated = bool(meta["exif_orientation"] in (5, 6, 7, 8)) and bool(w and h)  # orientação 5–8 gira a imagem
    if rotated:
        w, h = h, w
    known = bool(w and h)
    return {
        "file": filename, "kind": kind, "bytes": len(data), "width": w, "height": h,
        "ratio": ip.ratio_label(int(round(w)), int(round(h))) if known else None,
        "ratio_float": round(w / h, 4) if known else None,
        "exif_rotated": rotated,
        "pages": raw.get("pages"), "page_width_pt": raw.get("page_width_pt"), "page_height_pt": raw.get("page_height_pt"),
        "duration_s": raw.get("duration_s"), "frames": raw.get("frames"), "animated": bool(raw.get("animated")),
        "has_alpha": bool(raw.get("has_alpha")), "encrypted": bool(raw.get("encrypted")), "metadata": meta,
    }


def inspect_file(path: str) -> dict:
    """Lê o arquivo (até 2 GiB) e devolve `inspect_bytes`; `file` é o caminho informado."""
    if not path or not os.path.isfile(path):
        raise AdError(f"arquivo não encontrado: {path}", hint="confira o caminho (use aspas se ele tiver espaços)")
    try:
        size = os.path.getsize(path)
        if size == 0:
            raise AdError(f"arquivo vazio: {path}", hint="exporte a peça novamente; o arquivo não tem nenhum byte")
        if size > MAX_INPUT_BYTES:
            raise AdError(f"arquivo maior que 2 GiB ({_size(size)}): {path}", hint="comprima o arquivo antes de verificar")
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise AdError(f"não foi possível ler {path}: {exc.strerror or exc}",
                      hint="verifique as permissões e se o arquivo não está aberto em outro programa") from exc
    info = inspect_bytes(data, os.path.basename(path))
    info["file"] = path
    return info


def _check_format(info: dict, block: dict, asset: str, specs: dict) -> list[dict]:
    formats = ["jpeg" if str(f).lower() == "jpg" else str(f).lower() for f in block.get("formats") or []]
    kind = info["kind"]
    out = []
    if kind in HEIF_KINDS:  # HEIC/AVIF nunca são aceitos: o celular entrega JPEG se configurado
        out.append(_c(f"format.{kind}", "error", f"formato {kind.upper()} não é aceito para {asset} {_em(specs)}",
                      HEIF_HINTS[kind]))
    if not formats:
        return out
    out.append(_flag(kind not in formats, "format.accepted", "error",
                     f"formato {kind.upper()} não é aceito para {asset} {_em(specs)}",
                     "converta para um destes formatos: " + ", ".join(f.upper() for f in formats),
                     f"formato {kind.upper()} aceito para {asset}"))
    return out


def _check_advisory(n: int, block: dict, limit: int | None) -> list[dict]:
    """Limite CONSULTIVO (unidade ambígua MB vs MiB ou clientes antigos): só avisa; `advisory_note` explica o porquê."""
    adv = block.get("advisory_max_bytes")
    if not adv or n <= adv or (limit and n > limit):
        return []
    why = block.get("advisory_note") or "alguns clientes e a unidade (MB decimal vs MiB) podem recusar acima deste valor"
    return [_c("size.advisory", "warn", f"arquivo com {_size(n)} passa de {_size(adv)}: {why}",
               f"para evitar rejeição, deixe o arquivo abaixo de {_int(adv)} bytes ({_num(adv / MIB)} MiB)")]


def _check_size(info: dict, block: dict) -> list[dict]:
    limit, n = block.get("max_bytes"), info["bytes"]
    if not limit:
        return _check_advisory(n, block, None)
    explorer = _num(math.ceil(limit / MIB * 100) / 100)
    pitfall = (f"'MB decimal vs MiB' derruba uploads: o limite é {_int(limit)} bytes ({_num(limit / MIB)} MiB) e o "
               f"explorer do Windows mostra MiB com o rótulo 'MB' — um arquivo de '{explorer} MB' lá já está no "
               "limite (por exemplo, '1,98 MB' no explorer pode passar de 2.000.000 bytes); compare sempre em bytes")
    if n > limit:
        cut = math.ceil((n - limit) / n * 100)
        return [_c("size.max_bytes", "error", f"arquivo com {_size(n)} excede o limite de {_size(limit)}",
                   f"reduza o arquivo em pelo menos {cut}% (mais compressão ou menor resolução). {pitfall}")]
    adv = _check_advisory(n, block, limit)
    if n > 0.9 * limit and not adv:
        return [_c("size.max_bytes", "warn",
                   f"arquivo com {_size(n)} usa {math.ceil(n / limit * 100)}% do limite de {_size(limit)}",
                   f"deixe margem de segurança. {pitfall}")]
    return [_c("size.max_bytes", "ok", f"tamanho de {_size(n)} dentro do limite de {_size(limit)}")] + adv


def _no_crop_note(specs: dict) -> str:
    """A faixa sem corte é convenção da skill; o item de kb só existe para o LinkedIn."""
    if str(specs.get("platform") or "").lower() == "linkedin":
        return "a faixa sem corte é convenção da skill, não oficial (kb: med.linkedin.image.nocrop)"
    return "a faixa sem corte é convenção da skill, não oficial"


def _check_dims(info: dict, block: dict, specs: dict) -> list[dict]:
    w, h, r = info["width"], info["height"], info["ratio_float"]
    if info["kind"] == "pdf" or not (w and h):
        return []
    out, mw = [], block.get("min_width")
    if mw:
        out.append(_flag(w < mw, "dims.min_width", "warn", f"largura de {w}px abaixo do mínimo de {mw}px",
                         f"exporte com pelo menos {mw}px de largura; abaixo disso a imagem é ampliada e fica borrada",
                         f"largura de {w}px atende ao mínimo de {mw}px"))
    ml = block.get("min_long_side")
    if ml:
        side, val = ("largura", w) if w >= h else ("altura", h)
        out.append(_flag(val < ml, "dims.min_long_side", "warn", f"lado maior ({side}) de {val}px abaixo do mínimo de {ml}px",
                         f"exporte com pelo menos {ml}px no lado maior; abaixo disso a imagem é ampliada e fica borrada",
                         f"lado maior ({side}) de {val}px atende ao mínimo de {ml}px"))
    mh = block.get("min_height")
    if mh:
        out.append(_flag(h < mh, "dims.min_height", "warn", f"altura de {h}px abaixo do mínimo de {mh}px",
                         f"exporte com pelo menos {mh}px de altura; abaixo disso a imagem é ampliada e fica borrada",
                         f"altura de {h}px atende ao mínimo de {mh}px"))
    caps = [(k, v, c) for k, v, c in (("largura", w, block.get("max_width")), ("altura", h, block.get("max_height")),
                                      ("total de pixels", w * h, block.get("max_pixels"))) if c]
    if caps:
        bad = [f"{name} {_int(val)} > máximo de {_int(cap)}" for name, val, cap in caps if val > cap]
        out.append(_flag(bool(bad), "dims.max", "error", "dimensões acima do máximo: " + "; ".join(bad),
                         "reduza a resolução da imagem", f"{w}×{h}px dentro dos limites máximos"))
    hard = block.get("ratio_range") or []
    hard_bounds = [_parse_ratio(x) for x in hard]
    if len(hard_bounds) == 2 and all(hard_bounds):  # faixa ACEITA pela plataforma (limite duro, não convenção)
        lo, hi = sorted(hard_bounds)
        out.append(_flag(not lo * 0.995 <= r <= hi * 1.005, "dims.ratio_range", "error",
                         f"proporção {info['ratio']} ({_num(r)}) fora da faixa aceita ({hard[0]} a {hard[1]})",
                         f"corte ou reexporte para uma proporção entre {hard[0]} e {hard[1]}",
                         f"proporção {info['ratio']} dentro da faixa aceita ({hard[0]} a {hard[1]})"))
    rng = block.get("no_crop_ratio_range") or []
    bounds = [_parse_ratio(x) for x in rng]
    if len(bounds) == 2 and all(bounds):
        lo, hi = sorted(bounds)
        out.append(_flag(not lo * 0.995 <= r <= hi * 1.005, "dims.ratio_no_crop", "warn",
                         f"proporção {info['ratio']} ({_num(r)}) fora da faixa sem corte ({rng[0]} a {rng[1]}): "
                         f"a plataforma cortará a imagem; {_no_crop_note(specs)}",
                         f"recorte ou redimensione para uma proporção entre {rng[0]} e {rng[1]}",
                         f"proporção {info['ratio']} dentro da faixa sem corte ({rng[0]} a {rng[1]})"))
    recs = [x for x in block.get("recommended") or [] if x.get("width") and x.get("height")]
    if recs:
        best = min(recs, key=lambda x: abs(r / (x["width"] / x["height"]) - 1))
        tag = f"{best.get('name', 'recomendada')} ({best['width']}×{best['height']}px)"
        out.append(_flag(abs(r / (best["width"] / best["height"]) - 1) > 0.02, "dims.recommended", "info",
                         f"nenhuma proporção recomendada bate com {info['ratio']}; a mais próxima é {tag}",
                         f"para ocupar o espaço ideal, exporte em {best['width']}×{best['height']}px",
                         f"proporção {info['ratio']} compatível com {tag}"))
    return out


def _check_document(info: dict, block: dict) -> list[dict]:
    if info["kind"] != "pdf":
        return []
    out, pages, max_p = [], info["pages"], block.get("max_pages")
    lo, hi = block.get("ideal_pages") or (0, math.inf)
    if max_p or block.get("ideal_pages"):
        if pages is None:
            why = "o PDF está protegido por senha" if info["encrypted"] else "não foi possível ler o PDF"
            out.append(_c("doc.pages", "info", f"{why}: número de páginas desconhecido", "confira as páginas manualmente"))
        elif max_p and pages > max_p:
            out.append(_c("doc.pages", "error", f"o PDF tem {pages} páginas, acima do máximo de {max_p}", "divida o documento"))
        else:
            out.append(_flag(not lo <= pages <= hi, "doc.pages", "warn",
                             f"o PDF tem {pages} páginas, fora da faixa ideal de {lo} a {hi}",
                             f"documentos entre {lo} e {hi} páginas mantêm a leitura até o fim",
                             f"{pages} páginas dentro do máximo e da faixa ideal"))
    rec = block.get("recommended_page") or {}
    pw, ph = info["page_width_pt"], info["page_height_pt"]
    target = _parse_ratio(rec.get("ratio")) or (rec["width"] / rec["height"] if rec.get("width") and rec.get("height") else None)
    if target and pw and ph:
        label = rec.get("ratio") or f"{rec['width']}:{rec['height']}"
        out.append(_flag(abs(pw / ph / target - 1) > 0.02, "doc.page_size", "warn",
                         f"páginas de {_num(pw, 0)}×{_num(ph, 0)} pt (proporção {info['ratio']}) diferem da recomendada {label}",
                         f"exporte as páginas em {label} (ex.: 1080×1350 px): no celular o formato 4:5 ocupa melhor a tela",
                         f"proporção das páginas ({info['ratio']}) compatível com {label}"))
    return out


def _check_video(info: dict, block: dict) -> list[dict]:
    if info["kind"] not in VIDEO_KINDS:
        return []
    out, dur, n = [], info["duration_s"], info["bytes"]
    max_s, min_s = block.get("max_seconds"), block.get("min_seconds")
    lo, hi = block.get("ideal_seconds") or (0, math.inf)
    if max_s or min_s or block.get("ideal_seconds"):
        if dur is None:
            out.append(_c("video.duration", "info", "não foi possível ler a duração do vídeo",
                          "confira a duração manualmente antes de publicar"))
        elif max_s and dur > max_s:
            out.append(_c("video.duration", "error", f"vídeo com {_num(dur, 1)} s acima do máximo de {max_s} s",
                          f"corte o vídeo para no máximo {max_s} s"))
        elif min_s and dur < min_s:
            out.append(_c("video.duration", "error", f"vídeo com {_num(dur, 1)} s abaixo do mínimo de {min_s} s",
                          f"grave pelo menos {min_s} s: abaixo disso a plataforma recusa o vídeo"))
        else:
            out.append(_flag(not lo <= dur <= hi, "video.duration", "info",
                             f"vídeo com {_num(dur, 1)} s fora da faixa ideal de {lo} a {hi} s",
                             "vídeos mais curtos costumam reter mais a audiência",
                             f"duração de {_num(dur, 1)} s dentro dos limites"))
    min_b = block.get("min_bytes")
    if min_b and n < min_b:
        out.append(_c("video.min_bytes", "error", f"vídeo com {_size(n)} abaixo do mínimo de {_size(min_b)}",
                      "grave um vídeo um pouco mais longo ou com mais qualidade: abaixo do mínimo a rede recusa o upload"))
    fps_range = block.get("fps_range")
    if fps_range:
        fps_lo, fps_hi, fps = fps_range[0], fps_range[1], info.get("fps")
        if fps is None:
            out.append(_c("video.fps", "info", f"não foi possível ler o fps do vídeo (a faixa aceita é {fps_lo} a {fps_hi} fps)",
                          "confira a taxa de quadros nas propriedades do arquivo antes de publicar"))
        else:
            out.append(_flag(not fps_lo <= fps <= fps_hi, "video.fps", "error",
                             f"vídeo a {_num(float(fps), 1)} fps fora da faixa de {fps_lo} a {fps_hi} fps",
                             f"reexporte o vídeo entre {fps_lo} e {fps_hi} fps",
                             f"{_num(float(fps), 1)} fps dentro da faixa de {fps_lo} a {fps_hi} fps"))
    limit = block.get("max_bytes")
    if dur and limit:
        hint = f"reduza o bitrate para no máximo {_num(limit * 8 / dur / 1e6, 1)} Mbps" if n > limit else None
        out.append(_c("video.bytes", "info", f"taxa média de {_num(n * 8 / dur / 1e6, 1)} Mbps ({_size(n)} em {_num(dur, 1)} s)", hint))
    return out


def _check_privacy(info: dict) -> list[dict]:
    if info["kind"] not in IMAGE_KINDS:
        return []
    m = info["metadata"]
    device = ", ".join(str(v) for v in (m["device"], m["software"]) if v)
    return [_flag(bool(m["exif_gps"]), "privacy.exif_gps", "error", "a foto contém localização GPS",
                  _strip_hint(info["kind"]),
                  "sem localização GPS nos metadados"),
            _flag(bool(device), "privacy.exif_device", "info", f"os metadados identificam aparelho/software: {device}",
                  "se não quiser expor o aparelho, reexporte a imagem sem os metadados EXIF",
                  "sem identificação de aparelho nos metadados")]


def _check_integrity(info: dict) -> list[dict]:
    """Integridade do contêiner: PNG (CRC/IDAT) e sobra de bytes depois do fim da imagem (aCropalypse)."""
    if info["kind"] not in ("png", "jpeg"):
        return []
    m, out = info["metadata"], []
    if info["kind"] == "png":
        out.append(_flag(bool(m["png_corrupt"]), "png.corrupt", "error", f"PNG corrompido: {m['png_corrupt']}",
                         "reexporte a imagem; o arquivo não é um PNG íntegro (CRC dos chunks ou stream IDAT)",
                         "PNG íntegro (CRC dos chunks e stream IDAT conferem)"))
    tail = int(m["trailing_bytes"] or 0)
    out.append(_flag(tail > 0, f"{info['kind']}.trailing_data", "warn",
                     f"há {tail} bytes depois do fim da imagem; podem conter o conteúdo original recortável "
                     "(aCropalypse)",
                     "reexporte recortando a imagem de novo: dados depois do fim não fazem parte da imagem",
                     f"sem bytes depois do fim do {info['kind'].upper()}"))
    return out


def _check_provenance(info: dict, specs: dict) -> list[dict]:
    m, kind = info["metadata"], info["kind"]
    out = [_flag(bool(m["c2pa"]), "provenance.c2pa", "warn",
                 f"metadados de procedência C2PA/Content Credentials: {_plat(specs)} pode exibir o selo CR",
                 "informativo: o selo mostra a origem e as edições da peça; mantenha se os metadados refletem "
                 "como ela foi feita", "sem metadados de procedência C2PA")]
    if kind in IMAGE_KINDS:
        ai = ", ".join(str(x) for x in m["xmp_ai"] or [])
        out.append(_flag(bool(ai), "provenance.ai_xmp", "warn", f"o XMP declara uso de IA: {ai}",
                         "confirme se a peça precisa de rótulo de conteúdo gerado/editado por IA nas regras da plataforma",
                         "sem marcas de IA no XMP"))
    if kind == "png":
        keys = ", ".join(str(k) for k in m["png_text_keys"] or [])
        out.append(_flag(bool(m["png_text_ai_hint"]), "provenance.png_text_prompt", "warn",
                         "o PNG traz prompt/parâmetros de gerador de IA embutidos" + (f" (blocos: {keys})" if keys else ""),
                         "esses textos ficam legíveis para quem baixar o arquivo; reexporte sem os blocos de texto "
                         "se não quiser expô-los", "PNG sem prompt de IA embutido"))
    return out


def check_alt_text(alt: str, specs: dict) -> list[dict]:
    """Avalia o texto alternativo; todos os ids começam com `alt.`."""
    cfg = (specs or {}).get("alt_text") or {}
    text = (alt or "").strip()
    if not text:
        sev = "error" if cfg.get("required_by_culture") else "warn"
        return [_c("alt.empty", sev, "texto alternativo (alt text) não informado",
                   "descreva o que a imagem mostra e por que importa, para leitores de tela e acessibilidade")]
    n, mx, rec = len(text), cfg.get("max_chars"), cfg.get("recommended_max_chars")
    rules = [
        (mx and n > mx, "alt.max_chars", "error", f"alt text com {n} caracteres excede o máximo de {mx}", "encurte o texto"),
        (rec and n > rec and not (mx and n > mx), "alt.long", "info", f"alt text com {n} caracteres (recomendado: até {rec})",
         "leitores de tela leem tudo em voz alta: priorize o essencial"),
        (FILLER_RE.match(text), "alt.filler_prefix", "warn", "o alt text começa com prefixo redundante ('imagem de')",
         "comece direto pelo conteúdo: o leitor de tela já anuncia a imagem"),
        (re.search(r"(?:^|\s)#\w+", text), "alt.hashtags", "warn", "o alt text contém hashtags", "mova as hashtags para a legenda"),
        (n < 20, "alt.too_short", "warn", f"alt text muito curto ({n} caracteres)", "descreva a cena e o contexto em uma frase"),
        (re.search(r"https?://|www\.", text, re.I), "alt.url", "info", "o alt text contém uma URL", "coloque o link na legenda"),
    ]
    return [_c(cid, sev, msg, hint) for cond, cid, sev, msg, hint in rules if cond] or [
        _c("alt.ok", "ok", f"alt text com {n} caracteres, sem problemas")]


def evaluate(info: dict, specs: dict | None, asset: str | None = None, alt: str | None = None) -> dict:
    """Aplica as specs ao dicionário de `inspect_*` e devolve o relatório com checks e veredito."""
    specs = specs or {}
    asset = asset or {"pdf": "document", "mp4": "video", "webm": "video", "gif": "gif"}.get(info["kind"], "image")
    if asset == "gif" and "gif" not in specs:
        asset = "image"
    block = dict(specs.get("image") or {}) if asset == "gif" else {}  # GIF herda as regras de imagem
    block.update(specs.get(asset) or {})
    checks = (_check_format(info, block, asset, specs) + _check_size(info, block) + _check_dims(info, block, specs)
              + _check_document(info, block) + _check_video(info, block) + _check_privacy(info)
              + _check_provenance(info, specs) + _check_integrity(info))
    if asset == "document" and info["kind"] == "pdf" and "document" not in specs:  # só o LinkedIn aceita documento
        checks.insert(0, _c("format.accepted", "error", f"PDF não é aceito {_em(specs)}",
                            "exporte as páginas como imagem (PNG/JPEG) e publique no post; entre as redes cobertas, "
                            "só o LinkedIn aceita documento"))
    if info.get("exif_rotated"):
        checks.append(_c("dims.exif_rotated", "info",
                         f"o EXIF pede rotação ({info['metadata'].get('exif_orientation')}); largura e altura foram "
                         f"consideradas como {info['width']}×{info['height']} ao calcular a proporção",
                         "a proporção já considera a orientação; exporte sem EXIF rotacional para evitar diferença "
                         "entre visualizadores"))
    if alt is not None:
        checks += check_alt_text(alt, specs)
    if info["kind"] == "gif" and info["bytes"] > MIB and "video" in specs:
        checks.append(_c("animated.gif_hint", "info", f"GIF de {_num(info['bytes'] / MIB)} MiB: GIFs pesados borram a "
                         "tipografia", "prefira MP4 ou WebM, que a plataforma aceita e preservam texto e cores"))
    counts = {sev: sum(c["severity"] == sev for c in checks) for sev in ("error", "warn", "info", "ok")}
    verdict = "reprovado" if counts["error"] else "ajustar" if counts["warn"] else "aprovado"
    return {**info, "checks": checks, "counts": counts, "verdict": verdict,
            "platform": specs.get("platform"), "asset": asset, "notice": NOTICE}


def check_file(path: str, specs: dict, asset: str | None = None, alt: str | None = None) -> dict:
    """Inspeciona `path` e o confronta com as `specs` da plataforma (ver `evaluate`); inclui a chave `notice`."""
    return evaluate(inspect_file(path), specs, asset, alt)
