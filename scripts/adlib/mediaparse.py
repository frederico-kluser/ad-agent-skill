"""Inspeção leve de mídia (PDF, MP4/MOV, WebM/MKV) usando só a biblioteca padrão.

Não decodifica o conteúdo: lê apenas cabeçalhos e estruturas para obter páginas,
dimensões, duração, criptografia e presença de credenciais C2PA. Sem rede nem pip.
"""

from __future__ import annotations

import math
import os
import re
import struct
from bisect import bisect_right
from collections.abc import Iterator

from .errors import AdError

KINDS = ("pdf", "mp4", "webm")
_C2PA_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")  # UUID da caixa C2PA (ISO-BMFF)
_BASE = {"width": None, "height": None, "pages": None, "page_width_pt": None,
         "page_height_pt": None, "duration_s": None, "encrypted": False}


def _nome(filename: str) -> str:
    base = os.path.basename(str(filename or "").replace("\\", "/"))
    return f" '{base}'" if base else ""


def _tem_c2pa(buf: bytes, ini: int = 0, fim: int | None = None) -> bool:
    fim = len(buf) if fim is None else fim
    return buf.find(b"c2pa", ini, fim) >= 0 or buf.find(b"C2PA", ini, fim) >= 0


# ----------------------------------------------------------------------- PDF
_N = rb"([-+]?(?:\d+(?:\.\d*)?|\.\d+))"
_MEDIABOX = re.compile(rb"/MediaBox\s*\[\s*" + rb"[\s,]+".join([_N] * 4) + rb"\s*\]")
_PAGES = re.compile(rb"/Type\s*/Pages(?![A-Za-z])")
_PAGE = re.compile(rb"/Type\s*/Page(?![A-Za-z])")
_COUNT = re.compile(rb"/Count\s+(\d{1,9})(?!\d)")
_ROTATE = re.compile(rb"/Rotate\s+(-?\d{1,6})(?!\d)")
_OBJ = re.compile(rb"(?<!\w)(\d{1,10})\s+\d{1,5}\s+obj\b")


def _janela(data: bytes, ini: list[int], pos: int) -> tuple[int, int]:
    """Limites (início, fim) do objeto PDF que contém `pos`; sem marcadores 'obj', ±512 bytes."""
    i = bisect_right(ini, pos) - 1
    if i < 0:
        return max(0, pos - 512), min(len(data), pos + 512)
    return ini[i], (ini[i + 1] if i + 1 < len(ini) else len(data))


def _pdf(data: bytes, nome: str) -> dict:
    if not re.match(rb"%PDF-\d\.\d", data[:64].lstrip(b"\xef\xbb\xbf \t\r\n\x00")):
        raise AdError(f"o arquivo{nome} não é um PDF válido (cabeçalho '%PDF-' ausente)",
                      hint="exporte o arquivo de novo como PDF ou confira se a extensão bate com o conteúdo.")
    objs = [(m.start(), int(m.group(1))) for m in _OBJ.finditer(data)]
    ini = [o[0] for o in objs]
    contagens = []
    for m in _PAGES.finditer(data):  # '/Count' do mesmo objeto do nó /Type /Pages
        c = _COUNT.search(data, *_janela(data, ini, m.start()))
        if c:
            contagens.append(int(c.group(1)))
    paginas = max(contagens) if contagens else None
    if paginas is None:  # fallback: objetos /Type /Page distintos (ignora versões repetidas)
        chaves = set()
        for m in _PAGE.finditer(data):
            i = bisect_right(ini, m.start()) - 1
            chaves.add(objs[i][1] if i >= 0 else -m.start())
        paginas = len(chaves) or None
    campos: dict = {"pages": paginas, "encrypted": b"/Encrypt" in data, "c2pa": _tem_c2pa(data)}
    caixa = _MEDIABOX.search(data)
    if caixa:
        a, b, c, d = (float(x) for x in caixa.groups())
        w, h = abs(c - a), abs(d - b)
        pag = _PAGE.search(data)
        for pos in (caixa.start(), pag.start() if pag else -1):  # /Rotate 90|270 troca largura e altura
            r = _ROTATE.search(data, *_janela(data, ini, pos)) if pos >= 0 else None
            if r:
                if int(r.group(1)) % 180 == 90:
                    w, h = h, w
                break
        if w > 0 and h > 0:
            campos.update(page_width_pt=round(w, 3), page_height_pt=round(h, 3),
                          width=int(round(w)), height=int(round(h)))
    return campos


# ------------------------------------------------------------------- MP4/MOV
def _caixas(buf: bytes, pos: int, end: int, nome: str) -> Iterator[tuple[bytes, int, int]]:
    """Itera (tipo, início_payload, fim_payload) das caixas ISO-BMFF em buf[pos:end]."""
    while pos < end:
        cab = tam = 0
        if end - pos >= 8:
            tam, tipo = struct.unpack_from(">I4s", buf, pos)
            cab = 8
            if tam == 1:  # tamanho de 64 bits logo após o tipo
                cab = 16
                tam = struct.unpack_from(">Q", buf, pos + 8)[0] if end - pos >= 16 else 0
            elif tam == 0:  # vai até o fim do contêiner
                tam = end - pos
        if cab == 0 or tam < cab or pos + tam > end:
            raise AdError(f"MP4/MOV{nome} truncado ou corrompido (caixa inválida no byte {pos})",
                          hint="baixe ou exporte o vídeo novamente e confira se o arquivo está completo.")
        yield tipo, pos + cab, pos + tam
        pos += tam


def _mvhd(buf: bytes, ini: int, fim: int) -> float | None:
    """Duração em segundos do payload de 'mvhd' (versão 0: uint32; versão 1: uint64)."""
    n, versao = fim - ini, buf[ini] if fim > ini else -1
    if versao == 0 and n >= 20:
        escala, dur = struct.unpack_from(">II", buf, ini + 12)
        vazio = 0xFFFFFFFF
    elif versao == 1 and n >= 32:
        escala, dur = struct.unpack_from(">IQ", buf, ini + 20)
        vazio = (1 << 64) - 1
    else:
        return None
    return None if escala == 0 or dur == vazio else round(dur / escala, 6)


def _tkhd(buf: bytes, ini: int, fim: int) -> tuple[int, int] | None:
    """(largura, altura) do payload de 'tkhd': últimos 8 bytes, ponto fixo 16.16 (parte inteira)."""
    if fim - ini < 12:
        return None
    largura, altura = struct.unpack_from(">II", buf, fim - 8)
    return largura >> 16, altura >> 16


def _mp4(buf: bytes, nome: str) -> dict:
    if b"ftyp" not in buf[:64]:
        raise AdError(f"o arquivo{nome} não parece um MP4/MOV (caixa 'ftyp' ausente)",
                      hint="confira se o arquivo é mesmo MP4/MOV e se foi exportado por completo.")
    campos: dict = {"c2pa": False}
    viu_ftyp, area = False, 0
    for tipo, ini, fim in _caixas(buf, 0, len(buf), nome):
        if tipo == b"ftyp":
            viu_ftyp = True
        elif tipo == b"moov":
            for t2, i2, f2 in _caixas(buf, ini, fim, nome):
                if t2 == b"mvhd":
                    campos["duration_s"] = _mvhd(buf, i2, f2)
                elif t2 == b"trak":  # fica com a trilha de maior área
                    for t3, i3, f3 in _caixas(buf, i2, f2, nome):
                        dim = _tkhd(buf, i3, f3) if t3 == b"tkhd" else None
                        if dim and dim[0] * dim[1] > area:
                            area = dim[0] * dim[1]
                            campos["width"], campos["height"] = dim
        elif tipo in (b"uuid", b"jumb"):
            if buf[ini:ini + 16] == _C2PA_UUID or _tem_c2pa(buf, ini, fim) or buf.find(b"jumb", ini, fim) >= 0:
                campos["c2pa"] = True
    if not viu_ftyp:
        raise AdError(f"o arquivo{nome} não é um MP4/MOV válido (caixa 'ftyp' ausente)",
                      hint="exporte o vídeo novamente em MP4.")
    return campos


# --------------------------------------------------------- WebM/MKV (EBML)
_ID_SEGMENT, _ID_INFO, _ID_TRACKS = 0x18538067, 0x1549A966, 0x1654AE6B
# SeekHead, Info, Tracks, Tags, Attachments, Chapters: contêineres de metadados onde procurar 'c2pa'
_META = {0x114D9B74, _ID_INFO, _ID_TRACKS, 0x1254C367, 0x1941A469, 0x1043A770}


def _vint(buf: bytes, pos: int, end: int, marcador: bool) -> tuple[int, int] | None:
    """Lê um inteiro EBML de tamanho variável; devolve (valor, bytes_lidos) ou None se inválido."""
    if pos >= end or buf[pos] == 0:
        return None
    n = 9 - buf[pos].bit_length()
    if pos + n > end:
        return None
    v = buf[pos] if marcador else buf[pos] & (0xFF >> n)  # ID mantém o marcador; tamanho não
    for b in buf[pos + 1:pos + n]:
        v = (v << 8) | b
    return v, n


def _ebml(buf: bytes, pos: int, end: int, nome: str) -> Iterator[tuple[int, int, int]]:
    """Itera (id, início_payload, fim_payload) dos elementos EBML em buf[pos:end].

    Tamanho desconhecido: o elemento vai até `end` e a iteração termina. Elemento além de `end`
    => AdError (truncado). Bytes ilegíveis: para sem erro. O limite de passos evita laços longos.
    """
    for _ in range(200_000):
        a = _vint(buf, pos, end, True)
        b = _vint(buf, pos + a[1], end, False) if a else None
        if a is None or b is None:
            return
        ini = pos + a[1] + b[1]
        if b[0] == (1 << (7 * b[1])) - 1:
            yield a[0], ini, end
            return
        if ini + b[0] > end:
            raise AdError(f"WebM/MKV{nome} truncado ou corrompido (elemento além do fim, byte {pos})",
                          hint="baixe ou exporte o vídeo novamente e confira se o arquivo está completo.")
        yield a[0], ini, ini + b[0]
        pos = ini + b[0]


def _info(buf: bytes, ini: int, fim: int, nome: str) -> float | None:
    escala, dur = 1_000_000, None
    for eid, i, f in _ebml(buf, ini, fim, nome):
        if eid == 0x2AD7B1:  # TimecodeScale (ns por tick)
            escala = int.from_bytes(buf[i:f], "big") or escala
        elif eid == 0x4489 and f - i in (4, 8):  # Duration (float32/float64, em ticks)
            dur = struct.unpack(">f" if f - i == 4 else ">d", buf[i:f])[0]
    if dur is None or not math.isfinite(dur) or dur < 0:
        return None
    return round(dur * escala / 1e9, 6)


def _tracks(buf: bytes, ini: int, fim: int, nome: str) -> tuple[int, int] | None:
    melhor = None
    for eid, i, f in _ebml(buf, ini, fim, nome):
        for e2, i2, f2 in (_ebml(buf, i, f, nome) if eid == 0xAE else ()):  # TrackEntry
            if e2 != 0xE0:  # Video
                continue
            dim = {e3: int.from_bytes(buf[i3:f3], "big") for e3, i3, f3 in _ebml(buf, i2, f2, nome)}
            w, h = dim.get(0xB0, 0), dim.get(0xBA, 0)  # PixelWidth, PixelHeight
            if w * h > 0 and (melhor is None or w * h > melhor[0] * melhor[1]):
                melhor = (w, h)
    return melhor


def _webm(buf: bytes, nome: str) -> dict:
    if buf[:4] != b"\x1a\x45\xdf\xa3":
        raise AdError(f"o arquivo{nome} não parece WebM/MKV (cabeçalho EBML ausente)",
                      hint="confira se o arquivo é mesmo WebM/MKV e se foi exportado por completo.")
    campos: dict = {"c2pa": False}
    for eid, ini, fim in _ebml(buf, 0, len(buf), nome):  # cabeçalho EBML, depois o Segment
        if eid != _ID_SEGMENT:
            continue
        for sid, i, f in _ebml(buf, ini, fim, nome):
            if sid == _ID_INFO:
                campos["duration_s"] = _info(buf, i, f, nome)
            elif sid == _ID_TRACKS:
                dim = _tracks(buf, i, f, nome)
                if dim:
                    campos["width"], campos["height"] = dim
            if sid in _META and _tem_c2pa(buf, i, f):
                campos["c2pa"] = True
        break
    return campos


# ------------------------------------------------------------------- API
def inspect_media(data: bytes, kind: str, filename: str = "") -> dict:
    """Inspeciona `data` ('pdf', 'mp4' ou 'webm') e devolve dimensões, duração, páginas e C2PA.

    Campos não encontrados voltam como None. Levanta AdError para `kind` inválido,
    conteúdo vazio, formato errado ou arquivo truncado/corrompido.
    """
    k = kind.strip().lower() if isinstance(kind, str) else ""
    if k not in KINDS:
        raise AdError(f"tipo de mídia inválido: {kind!r}", hint="use 'pdf', 'mp4' ou 'webm'.")
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise AdError("o conteúdo da mídia precisa ser bytes", hint="leia o arquivo em modo binário ('rb').")
    buf, nome = bytes(data), _nome(filename)
    if not buf:
        raise AdError(f"o arquivo{nome} está vazio", hint="confira se o download ou a exportação terminou.")
    try:
        campos = {"pdf": _pdf, "mp4": _mp4, "webm": _webm}[k](buf, nome)
    except (struct.error, IndexError, ValueError, OverflowError) as exc:
        raise AdError(f"o arquivo{nome} está corrompido ({type(exc).__name__})",
                      hint="exporte o arquivo novamente.") from exc
    c2pa = campos.pop("c2pa", False)
    return {"kind": k, **_BASE, **campos, "metadata": {"c2pa": bool(c2pa)}}
