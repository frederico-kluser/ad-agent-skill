"""Remove metadados identificadores de JPEG (EXIF/GPS, XMP, IPTC/Photoshop, comentário) — só stdlib.

Mantém APP0/JFIF, APP2 (ICC), DQT/DHT/DRI, SOF e SOS; tudo a partir do SOS (dados de imagem, EOI e o que
vier depois) é copiado byte a byte. Só a Orientation (EXIF 0x0112, valores 2–8) sobrevive, num APP1 EXIF
mínimo, para a imagem não girar. A escrita é atômica (temporário na mesma pasta + os.replace).
"""

from __future__ import annotations

import contextlib
import os
import secrets
import struct
from pathlib import Path

from .errors import AdError

__all__ = ["has_gps_jpeg", "strip_gps_jpeg"]

_SOI, _EXIF = b"\xff\xd8", b"Exif\x00\x00"
_XMP = (b"http://ns.adobe.com/xap/1.0/\x00", b"http://ns.adobe.com/xmp/extension/\x00")
_APP0, _APP1, _APP13, _COM, _SOS, _EOI = 0xE0, 0xE1, 0xED, 0xFE, 0xDA, 0xD9
_SEM_TAMANHO = frozenset({0x01, *range(0xD0, 0xD9)})  # TEM, RST0–7 e SOI: marcadores sem campo de comprimento
_Seg = tuple[int, int, int, int]  # (marcador, início do segmento, início do payload, fim do segmento)


def _truncado() -> AdError:
    return AdError(
        "JPEG truncado ou corrompido antes dos dados da imagem (SOS)",
        "baixe ou exporte o arquivo novamente (cópia completa) e tente outra vez",
    )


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
    """Lê o payload de um APP1: (Orientation 2–8 ou None, tem ponteiro 0x8825, GPS IFD com ≥ 1 entrada).

    Qualquer offset ou tamanho inválido é ignorado (nunca levanta exceção)."""
    t = p[6:] if p.startswith(_EXIF) else b""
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


def strip_gps_jpeg(src: str, dst: str, overwrite: bool = False) -> dict:
    """Grava em `dst` uma cópia de `src` sem EXIF/GPS, XMP, IPTC e comentários (preserva só a Orientation 2–8).

    O arquivo temporário é relido e conferido (`_verificar`) antes de ser publicado com os.replace; se ainda
    houver GPS, `dst` não é criado nem alterado e o temporário é apagado.
    """
    sp, dp = Path(src), Path(dst)
    if not sp.is_file():
        raise AdError(f"arquivo de origem não encontrado: {src}", "confira o caminho da imagem JPEG")
    if sp.resolve() == dp.resolve() or (dp.exists() and os.path.samefile(sp, dp)):
        raise AdError("origem e destino são o mesmo arquivo", "escolha outro destino; o original nunca é sobrescrito")
    if dp.is_dir():
        raise AdError(f"o destino é uma pasta: {dst}", "informe o caminho do arquivo de saída, ex.: foto-limpa.jpg")
    if dp.exists() and not overwrite:
        raise AdError(f"o destino já existe: {dst}", "use --overwrite (na CLI) ou overwrite=True (na API) para substituí-lo, ou escolha outro nome")
    try:
        data = sp.read_bytes()
    except OSError as exc:
        raise AdError(f"não foi possível ler {src}: {exc.strerror or exc}", "verifique as permissões do arquivo") from exc
    segs, sos = _walk(data)
    found: set[str] = set()
    orient, gps, ins_at, out = None, False, None, [_SOI]
    for m, s, p, e in segs:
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
    tmp = dp.with_name(f".{dp.name}.{secrets.token_hex(4)}.tmp")
    try:
        dp.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "wb") as fh:
            fh.write(buf)
            fh.flush()
            os.fsync(fh.fileno())
        _verificar(tmp.read_bytes())
        os.replace(tmp, dp)
    except OSError as exc:
        raise AdError(
            f"não foi possível gravar {dst}: {exc.strerror or exc}",
            "verifique permissões, espaço em disco e se o destino não está aberto em outro programa",
        ) from exc
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
    rotulos = (
        ("exif", "EXIF (inclui GPS)" if gps else "EXIF"),
        ("xmp", "XMP"),
        ("iptc", "IPTC"),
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
    }
