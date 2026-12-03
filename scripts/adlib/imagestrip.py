"""Remove metadados identificadores de JPEG e PNG (EXIF/GPS, XMP, IPTC, comentário e texto PNG) — só stdlib.

JPEG: mantém APP0/JFIF, APP2 (ICC), DQT/DHT/DRI, SOF e SOS; tudo a partir do SOS (dados de imagem, EOI e o
que vier depois) é copiado byte a byte. Só a Orientation (EXIF 0x0112, valores 2–8) sobrevive, num APP1 EXIF
mínimo, para a imagem não girar.
PNG: remove o chunk eXIf e os blocos de texto (tEXt/zTXt/iTXt, onde mora o XMP) e copia os demais byte a byte,
com o CRC original, inclusive os críticos IHDR/PLTE/IDAT/IEND. O que vier depois do IEND não é copiado.
C2PA (manifesto JUMBF no APP11 do JPEG, chunk caBX no PNG): **preservado por padrão**; `--drop-c2pa` remove.
A decisão segue a ajuda oficial do LinkedIn (Content Credentials/C2PA em imagens e vídeos, ícone "CR":
https://www.linkedin.com/help/linkedin/answer/a6282984) e a orientação da skill em references/imagens.md:
não remova metadados para esconder a origem de uma imagem.
HEIC/AVIF/WebP: `strip_gps` recusa e manda exportar como JPEG ou PNG (o comando não reescreve esses contêineres).
A escrita é atômica (temporário na mesma pasta + os.replace) e o resultado é reconferido antes de publicar.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import struct
import zlib
from pathlib import Path

from .errors import AdError
from .imageparse import detect_kind

__all__ = ["has_gps_jpeg", "strip_gps", "strip_gps_jpeg", "strip_gps_png"]

_SOI, _EXIF = b"\xff\xd8", b"Exif\x00\x00"
_XMP = (b"http://ns.adobe.com/xap/1.0/\x00", b"http://ns.adobe.com/xmp/extension/\x00")
_APP0, _APP1, _APP13, _COM, _SOS, _EOI = 0xE0, 0xE1, 0xED, 0xFE, 0xDA, 0xD9
_SEM_TAMANHO = frozenset({0x01, *range(0xD0, 0xD9)})  # TEM, RST0–7 e SOI: marcadores sem campo de comprimento
_Seg = tuple[int, int, int, int]  # (marcador, início do segmento, início do payload, fim do segmento)
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_PNG_TEXT = (b"tEXt", b"zTXt", b"iTXt")


def _truncado() -> AdError:
    return AdError(
        "JPEG truncado ou corrompido antes dos dados da imagem (SOS)",
        "baixe ou exporte o arquivo novamente (cópia completa) e tente outra vez",
    )


def _preparar(src: str, dst: str, overwrite: bool) -> tuple[Path, Path, bytes]:
    """Valida origem/destino e lê o arquivo; o destino nunca é tocado antes de tudo dar certo."""
    sp, dp = Path(src), Path(dst)
    if not sp.is_file():
        raise AdError(f"arquivo de origem não encontrado: {src}", "confira o caminho da imagem")
    if sp.resolve() == dp.resolve() or (dp.exists() and os.path.samefile(sp, dp)):
        raise AdError("origem e destino são o mesmo arquivo", "escolha outro destino; o original nunca é sobrescrito")
    if dp.is_dir():
        raise AdError(f"o destino é uma pasta: {dst}", "informe o caminho do arquivo de saída, ex.: foto-limpa.jpg")
    if dp.exists() and not overwrite:
        raise AdError(f"o destino já existe: {dst}", "use --overwrite (na CLI) ou overwrite=True (na API) para substituí-lo, ou escolha outro nome")
    try:
        return sp, dp, sp.read_bytes()
    except OSError as exc:
        raise AdError(f"não foi possível ler {src}: {exc.strerror or exc}", "verifique as permissões do arquivo") from exc


def _gravar(dp: Path, buf: bytes, verificar) -> None:
    """Grava em temporário, relê e confere; só então publica com os.replace (o destino antigo fica intacto se falhar)."""
    tmp = dp.with_name(f".{dp.name}.{secrets.token_hex(4)}.tmp")
    try:
        dp.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "wb") as fh:
            fh.write(buf)
            fh.flush()
            os.fsync(fh.fileno())
        verificar(tmp.read_bytes())
        os.replace(tmp, dp)
    except OSError as exc:
        raise AdError(
            f"não foi possível gravar {dp}: {exc.strerror or exc}",
            "verifique permissões, espaço em disco e se o destino não está aberto em outro programa",
        ) from exc
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)


def _walk(data: bytes) -> tuple[list[_Seg], int]:
    """Percorre os segmentos até o SOS; devolve (segmentos antes do SOS, offset do SOS)."""
    if data[:2] != _SOI:
        raise AdError(
            "o arquivo não é um JPEG (assinatura FFD8 ausente)",
            "forneça uma imagem .jpg/.jpeg; outros formatos não são tratados por este comando",
        )
    segs: list[_Seg] = []
    i, n = 2, len(data)
    while True:
        s = i
        while i < n and data[i] == 0xFF:  # FFs repetidos (preenchimento) pertencem ao segmento
            i += 1
        if i >= n or i == s or data[i] in (0x00, _EOI):  # fim do arquivo, lixo entre segmentos ou EOI sem SOS
            raise _truncado()
        m = data[i]
        p = end = i = i + 1
        if m not in _SEM_TAMANHO:
            end, p = i + int.from_bytes(data[i : i + 2], "big"), i + 2
            if p > n or end < p or end > n:
                raise _truncado()
        if m == _SOS:
            return segs, s
        segs.append((m, s, p, end))
        i = end


def _exif(p: bytes) -> tuple[int | None, bool, bool]:
    """Lê um APP1 Exif ou o payload de um eXIf PNG: (Orientation 2–8, ponteiro 0x8825, GPS IFD com ≥ 1 entrada).

    Qualquer offset ou tamanho inválido é ignorado (nunca levanta exceção)."""
    t = p[6:] if p.startswith(_EXIF) else p
    bo = {b"II": "<", b"MM": ">"}.get(t[:2])
    if bo is None or len(t) < 8 or struct.unpack_from(bo + "H", t, 2)[0] != 42:
        return None, False, False

    def ifd(off: int) -> list[tuple[int, int, int, bytes]]:  # só entradas que cabem inteiras no TIFF
        if off < 8 or off + 2 > len(t):
            return []
        k = min(struct.unpack_from(bo + "H", t, off)[0], (len(t) - off - 2) // 12)
        return [struct.unpack_from(bo + "HHI4s", t, off + 2 + 12 * j) for j in range(k)]

    orient, ptr, gps = None, False, False
    for tag, typ, cnt, val in ifd(struct.unpack_from(bo + "I", t, 4)[0]):
        fmt = {1: "B", 3: "H", 4: "I"}.get(typ)
        if tag == 0x0112 and cnt == 1 and fmt:
            orient = struct.unpack_from(bo + fmt, val)[0]
        elif tag == 0x8825:
            ptr, gps = True, bool(ifd(struct.unpack_from(bo + "I", val)[0]))
    return (orient if orient in range(2, 9) else None), ptr, gps


def has_gps_jpeg(data: bytes) -> bool:
    """True se algum APP1 Exif tem o ponteiro 0x8825 apontando para um IFD GPS com ≥ 1 entrada."""
    try:
        segs, _ = _walk(data)
    except AdError:
        return False
    return any(m == _APP1 and _exif(data[p:e])[2] for m, _, p, e in segs)


def _tipo(data: bytes, m: int, p: int) -> str | None:
    """Classifica um segmento a remover (None = manter intacto)."""
    if m == _APP13:
        return "iptc"
    if m == _COM:
        return "com"
    if m != _APP1:
        return None
    return "exif" if data.startswith(_EXIF, p) else "xmp" if data.startswith(_XMP, p) else "outro"


def _is_c2pa(payload: bytes) -> bool:
    """APP11 de JPEG com manifesto C2PA: assinatura 'JP' + 0x0001 e o superbox JUMBF."""
    return payload.startswith(b"JP\x00\x01") and b"jumb" in payload


def _c2pa_result(present: bool, removed: bool) -> dict:
    """Formato fixo da chave `c2pa`: presente? e o que o comando fez com o manifesto."""
    return {"present": present, "action": "removido" if removed else ("preservado" if present else "ausente")}


def _mini_exif(orient: int) -> bytes:
    """APP1 EXIF mínimo (little-endian) com uma só entrada: Orientation (SHORT, count 1)."""
    tiff = b"II*\x00" + struct.pack("<IH", 8, 1) + struct.pack("<HHIHH", 0x0112, 3, 1, orient, 0) + bytes(4)
    return b"\xff\xe1" + struct.pack(">H", 2 + len(_EXIF) + len(tiff)) + _EXIF + tiff


def _verificar(buf: bytes) -> None:
    """Percurso próprio sobre o resultado: não pode sobrar APP1 com 'GPS' nem o ponteiro 0x8825."""
    segs, _ = _walk(buf)
    for m, _, p, e in segs:
        if m == _APP1 and (b"GPS" in buf[p:e] or _exif(buf[p:e])[1]):
            raise AdError(
                "o arquivo gerado ainda contém dados de GPS; nada foi gravado",
                "confira a imagem de origem com outra ferramenta (ex.: exiftool) e reporte o caso",
            )


def strip_gps_jpeg(src: str, dst: str, overwrite: bool = False, drop_c2pa: bool = False) -> dict:
    """Grava em `dst` uma cópia de `src` sem EXIF/GPS, XMP, IPTC e comentários (preserva só a Orientation 2–8).

    O manifesto C2PA (APP11/JUMBF) é preservado por padrão; `drop_c2pa=True` o remove. O arquivo temporário é
    relido e conferido (`_verificar`) antes de ser publicado com os.replace; se ainda houver GPS, `dst` não é
    criado nem alterado e o temporário é apagado.
    """
    _sp, dp, data = _preparar(src, dst, overwrite)
    segs, sos = _walk(data)
    found: set[str] = set()
    orient, gps, c2pa, ins_at, out = None, False, False, None, [_SOI]
    for m, s, p, e in segs:
        if m == 0xEB and _is_c2pa(data[p:e]):
            c2pa = True
            if drop_c2pa:
                found.add("c2pa")
                continue
        kind = _tipo(data, m, p)
        if kind is None:  # APP0, APP2 (ICC), DQT, DHT, DRI, SOF…: intactos
            out.append(data[s:e])
            if m == _APP0 and ins_at is None:
                ins_at = len(out)  # o EXIF mínimo entra logo após o primeiro APP0
            continue
        found.add(kind)
        if kind == "exif":
            o, _, g = _exif(data[p:e])
            orient, gps = orient or o, gps or g
    if orient:
        out.insert(1 if ins_at is None else ins_at, _mini_exif(orient))  # sem APP0: logo após o SOI
    out.append(data[sos:])
    buf = b"".join(out)
    _gravar(dp, buf, _verificar)
    rotulos = (
        ("exif", "EXIF (inclui GPS)" if gps else "EXIF"),
        ("xmp", "XMP"),
        ("iptc", "IPTC"),
        ("c2pa", "C2PA"),
        ("com", "comentário"),
        ("outro", "outros metadados (APP1)"),
    )
    return {
        "src": str(src),
        "dst": str(dst),
        "removed": [rotulo for k, rotulo in rotulos if k in found],
        "had_gps": gps,
        "kept_orientation": orient or None,
        "bytes_before": len(data),
        "bytes_after": len(buf),
        "c2pa": _c2pa_result(c2pa, drop_c2pa and c2pa),
    }


# --------------------------------------------------------------------------- PNG


def _png_truncado() -> AdError:
    return AdError(
        "PNG truncado ou corrompido (sem o chunk IEND)",
        "baixe ou exporte a imagem novamente (cópia completa) e tente outra vez",
    )


def _png_chunks(data: bytes) -> list[tuple[bytes, int, int]]:
    """Percorre os chunks até o IEND validando tamanho e CRC; devolve (tipo, início, fim) de cada um."""
    n = len(data)
    if not data.startswith(_PNG_SIG) or n < 33:
        raise AdError(
            "o arquivo não é um PNG (assinatura ausente)",
            "forneça uma imagem .png; o mesmo comando também trata JPEG",
        )
    chunks, i = [], 8
    while True:
        if i + 12 > n:
            raise _png_truncado()
        ln = struct.unpack_from(">I", data, i)[0]
        typ = data[i + 4:i + 8]
        end = i + 12 + ln
        if end > n:
            raise _png_truncado()
        if struct.unpack_from(">I", data, i + 8 + ln)[0] != zlib.crc32(typ + data[i + 8:i + 8 + ln]) & 0xFFFFFFFF:
            raise AdError(
                f"PNG corrompido (CRC inválido no chunk {typ.decode('latin-1')!r})",
                "reexporte a imagem e rode de novo; o comando não grava cópia de arquivo corrompido",
            )
        chunks.append((typ, i, end))
        if typ == b"IEND":
            return chunks
        i = end


def _verificar_png(buf: bytes, drop_c2pa: bool) -> None:
    """Percurso próprio sobre o resultado: nenhum eXIf, bloco de texto ou caBX (se pedido) pode sobrar."""
    for typ, _, _ in _png_chunks(buf):
        if typ == b"eXIf" or typ in _PNG_TEXT or (drop_c2pa and typ == b"caBX"):
            raise AdError(
                "o arquivo gerado ainda contém metadados; nada foi gravado",
                "confira a imagem de origem com outra ferramenta e reporte o caso",
            )


def strip_gps_png(src: str, dst: str, overwrite: bool = False, drop_c2pa: bool = False) -> dict:
    """Grava em `dst` uma cópia de `src` sem eXIf nem blocos de texto; os demais chunks ficam byte a byte.

    O manifesto C2PA (chunk caBX) é preservado por padrão; `drop_c2pa=True` o remove. O resultado é relido
    (`_verificar_png`) antes do os.replace; o que vier depois do IEND não é copiado (evita sobra recortável).
    """
    _sp, dp, data = _preparar(src, dst, overwrite)
    found: set[str] = set()
    c2pa, had_gps = False, False
    out = [data[:len(_PNG_SIG)]]
    for typ, start, end in _png_chunks(data):
        body = data[start + 8:end - 4]
        if typ == b"eXIf":
            had_gps = _exif(body)[2] or had_gps
            found.add("exif")
            continue
        if typ in _PNG_TEXT:  # tEXt/zTXt/iTXt: é onde mora o XMP (e o Software/autor)
            found.add("xmp" if b"XML:com.adobe.xmp" in body else "texto")
            continue
        if typ == b"caBX":
            c2pa = True
            if drop_c2pa:
                found.add("c2pa")
                continue
        out.append(data[start:end])
    buf = b"".join(out)
    _gravar(dp, buf, lambda b: _verificar_png(b, drop_c2pa))
    rotulos = (
        ("exif", "EXIF (inclui GPS)" if had_gps else "EXIF"),
        ("xmp", "XMP"),
        ("texto", "texto (tEXt/iTXt/zTXt)"),
        ("c2pa", "C2PA"),
    )
    return {
        "src": str(src),
        "dst": str(dst),
        "removed": [rotulo for k, rotulo in rotulos if k in found],
        "had_gps": had_gps,
        "kept_orientation": None,
        "bytes_before": len(data),
        "bytes_after": len(buf),
        "c2pa": _c2pa_result(c2pa, drop_c2pa and c2pa),
    }


# --------------------------------------------------------------------- despachante


def strip_gps(src: str, dst: str, overwrite: bool = False, drop_c2pa: bool = False) -> dict:
    """Despacha pelo conteúdo: JPEG → `strip_gps_jpeg`, PNG → `strip_gps_png`; HEIC/AVIF/WebP → AdError."""
    sp = Path(src)
    if not sp.is_file():
        raise AdError(f"arquivo de origem não encontrado: {src}", "confira o caminho da imagem")
    try:
        with open(sp, "rb") as fh:
            kind = detect_kind(fh.read(64))
    except OSError as exc:
        raise AdError(f"não foi possível ler {src}: {exc.strerror or exc}", "verifique as permissões do arquivo") from exc
    if kind == "jpeg":
        return strip_gps_jpeg(src, dst, overwrite=overwrite, drop_c2pa=drop_c2pa)
    if kind == "png":
        return strip_gps_png(src, dst, overwrite=overwrite, drop_c2pa=drop_c2pa)
    if kind == "webp":
        raise AdError(
            "o arquivo é WebP e este comando não reescreve esse formato",
            "exporte como JPEG ou PNG e rode de novo",
        )
    if kind in ("heic", "avif"):
        raise AdError(
            f"o arquivo é {kind.upper()} e este comando não reescreve esse formato",
            "exporte como JPEG ou PNG e rode de novo",
        )
    raise AdError(
        "formato de imagem não reconhecido (este comando trata JPEG e PNG)",
        "exporte como JPEG ou PNG e rode de novo",
    )
