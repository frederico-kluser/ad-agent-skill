"""Testes de adlib.mediaparse com mídia sintética (nenhum binário no repositório)."""

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib.errors import AdError  # noqa: E402
from adlib.mediaparse import inspect_media  # noqa: E402

C2PA_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
tam = lambda n: bytes([0x80 | n]) if n < 0x7F else struct.pack(">I", 0x10000000 | n)  # noqa: E731
uint = lambda n: n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")  # noqa: E731


def dims(r):
    return r["duration_s"], r["width"], r["height"]


class Base(unittest.TestCase):
    def erra(self, *args):  # inspect_media(*args) deve levantar AdError
        with self.assertRaises(AdError, msg=f"tamanho {len(args[0])}"):
            inspect_media(*args)


def pdf(raiz=b"/Type /Pages /Count 10 /MediaBox [0 0 1080 1350]", pagina=b"", cauda=b""):
    return (b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< " + raiz + b" /Kids [3 0 R] >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R " + pagina + b" >>\nendobj\n"
            b"trailer\n<< /Root 1 0 R " + cauda + b" >>\n%%EOF\n")


class PdfTests(Base):
    def test_minimo_com_tres_objetos(self):
        r = inspect_media(pdf(), "pdf", "anuncio.pdf")
        self.assertEqual(r, {"kind": "pdf", "width": 1080, "height": 1350, "pages": 10, "page_width_pt": 1080.0,
                             "page_height_pt": 1350.0, "duration_s": None, "encrypted": False,
                             "metadata": {"c2pa": False}})

    def test_rotate_90_e_270_trocam_largura_e_altura(self):
        casos = [pdf(pagina=b"/Rotate 90"), pdf(pagina=b"/Rotate 270"), pdf(pagina=b"/Rotate -90"),
                 pdf(raiz=b"/Type /Pages /Count 1 /MediaBox [0 0 1080 1350] /Rotate 90")]
        for dados in casos:
            r = inspect_media(dados, "pdf")
            self.assertEqual((r["page_width_pt"], r["page_height_pt"], r["width"], r["height"]),
                             (1350.0, 1080.0, 1350, 1080), dados)
        self.assertEqual(inspect_media(pdf(pagina=b"/Rotate 180"), "pdf")["width"], 1080)

    def test_sem_pages_devolve_none_e_fallback_conta_objetos_page_distintos(self):
        r = inspect_media(b"%PDF-1.5\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n", "pdf")
        self.assertEqual([r[c] for c in ("pages", "width", "height", "page_width_pt", "duration_s")], [None] * 5)
        base = b"%PDF-1.4\n4 0 obj\n<< /Type /Page >>\nendobj\n5 0 obj\n<< /Type/Page >>\nendobj\n"
        self.assertEqual(inspect_media(base, "pdf")["pages"], 2)
        incremental = base + b"4 0 obj\n<< /Type /Page /Rotate 0 >>\nendobj\n"  # versão repetida do objeto 4
        self.assertEqual(inspect_media(incremental, "pdf")["pages"], 2)

    def test_maior_count_entre_nos_pages_e_mediabox_decimal(self):
        dados = (b"%PDF-1.4\n5 0 obj\n<< /Type /Pages /Count 3 /Parent 2 0 R >>\nendobj\n"
                 b"2 0 obj\n<< /Type/Pages /Kids [5 0 R] /Count 10 /MediaBox [0, 0, 595.276, 841.89] >>\nendobj\n"
                 b"6 0 obj\n<< /Type /Outlines /Count 99 >>\nendobj\n")
        r = inspect_media(dados, "pdf")
        self.assertEqual((r["pages"], r["page_width_pt"], r["page_height_pt"], r["width"], r["height"]),
                         (10, 595.276, 841.89, 595, 842))

    def test_criptografado_e_c2pa(self):
        self.assertTrue(inspect_media(pdf(cauda=b"/Encrypt 9 0 R"), "pdf")["encrypted"])
        for marca in (b"/C2PA 7 0 R", b"/Subtype /c2pa.claim"):
            self.assertTrue(inspect_media(pdf(cauda=marca), "pdf")["metadata"]["c2pa"])
        r = inspect_media(pdf(), "pdf")
        self.assertEqual((r["encrypted"], r["metadata"]["c2pa"]), (False, False))


def caixa(tipo, payload=b""):
    return struct.pack(">I4s", 8 + len(payload), tipo) + payload


def moov(dur=3500, versao=0, trilhas=((1280, 720),)):
    if versao == 0:
        mvhd, tk = b"\0\0\0\0" + struct.pack(">IIII", 0, 0, 1000, dur), b"\0\0\0\7" + bytes(72)
    else:
        mvhd, tk = b"\1\0\0\0" + struct.pack(">QQIQ", 0, 0, 1000, dur), b"\1\0\0\7" + bytes(84)
    traks = [caixa(b"trak", caixa(b"tkhd", tk + struct.pack(">II", w << 16, h << 16))) for w, h in trilhas]
    return caixa(b"moov", caixa(b"mvhd", mvhd + bytes(80)) + b"".join(traks))


FTYP = caixa(b"ftyp", b"isom\0\0\2\0isomiso2")


def mp4(*extras, **kw):
    return FTYP + moov(**kw) + caixa(b"mdat", bytes(32)) + b"".join(extras)


class Mp4Tests(Base):
    def test_basico_duracao_e_dimensoes(self):
        r = inspect_media(mp4(), "mp4", "video.mp4")
        self.assertEqual((r["kind"], *dims(r)), ("mp4", 3.5, 1280, 720))
        self.assertEqual((r["pages"], r["page_width_pt"], r["encrypted"], r["metadata"]),
                         (None, None, False, {"c2pa": False}))

    def test_versao_1_e_trilha_de_maior_area(self):
        r = inspect_media(mp4(dur=7500, versao=1, trilhas=((0, 0), (320, 180), (1920, 1080))), "mp4")
        self.assertEqual(dims(r), (7.5, 1920, 1080))
        self.assertEqual(dims(inspect_media(mp4(trilhas=((0, 0),)), "mp4")), (3.5, None, None))

    def test_caixa_com_size_64_bits_e_size_zero(self):
        interno = moov()[8:]
        moov64 = struct.pack(">I4sQ", 1, b"moov", 16 + len(interno)) + interno
        r = inspect_media(FTYP + moov64 + struct.pack(">I4s", 0, b"mdat") + bytes(40), "mp4")
        self.assertEqual(dims(r), (3.5, 1280, 720))

    def test_truncado_corrompido_ou_sem_ftyp_levanta_aderror(self):
        base = mp4()
        for corte in (len(base) - 5, 60, len(FTYP) + 12, 12, 4):
            self.erra(base[:corte], "mp4")
        self.erra(base + struct.pack(">I4s", 4, b"free"), "mp4")  # caixa com size < 8
        self.erra(FTYP + caixa(b"moov", struct.pack(">I4s", 999, b"mvhd")), "mp4")  # filho maior que o pai
        self.erra(moov(), "mp4")  # sem ftyp

    def test_c2pa_em_uuid_e_jumb(self):
        c2pa = lambda *extras: inspect_media(mp4(*extras), "mp4")["metadata"]["c2pa"]  # noqa: E731
        self.assertTrue(c2pa(caixa(b"uuid", C2PA_UUID + b"jumb\0\0c2pa manifest")))
        self.assertTrue(c2pa(caixa(b"jumb", b"..c2pa..")))
        self.assertFalse(c2pa(caixa(b"uuid", bytes(16) + b"xmp")))
        self.assertFalse(c2pa(caixa(b"xyzw", b"c2pa")))  # caixa desconhecida é ignorada


def el(eid, corpo=b""):
    return eid + tam(len(corpo)) + corpo


def info(dur=struct.pack(">f", 3500.0), escala=1_000_000):
    return el(b"\x15\x49\xa9\x66", (el(b"\x2a\xd7\xb1", uint(escala)) if escala else b"")
              + (el(b"\x44\x89", dur) if dur else b""))


def tracks(*dims_):  # (0, 0) = trilha de áudio, sem Video
    def entrada(w, h):
        video = el(b"\xe0", el(b"\xb0", uint(w)) + el(b"\xba", uint(h))) if w else el(b"\xe1", el(b"\x9f", b"\2"))
        return el(b"\xae", el(b"\xd7", b"\1") + video)
    return el(b"\x16\x54\xae\x6b", b"".join(entrada(w, h) for w, h in dims_))


EBML = el(b"\x1a\x45\xdf\xa3", el(b"\x42\x82", b"webm"))


def webm(corpo=None, desconhecido=False):
    corpo = info() + tracks((1280, 720)) if corpo is None else corpo
    cab = b"\x18\x53\x80\x67" + (b"\x01\xff\xff\xff\xff\xff\xff\xff" if desconhecido else tam(len(corpo)))
    return EBML + cab + corpo


class WebmTests(Base):
    def test_basico_duracao_e_dimensoes(self):
        r = inspect_media(webm(), "webm", "clip.webm")
        self.assertEqual((r["kind"], *dims(r)), ("webm", 3.5, 1280, 720))
        self.assertEqual((r["pages"], r["encrypted"], r["metadata"]), (None, False, {"c2pa": False}))

    def test_float64_e_timecode_scale_customizado_ou_padrao(self):
        r = inspect_media(webm(info(struct.pack(">d", 7000.0), 500_000) + tracks((640, 360))), "webm")
        self.assertEqual(dims(r), (3.5, 640, 360))
        r = inspect_media(webm(info(struct.pack(">d", 3500.0), 0) + tracks((640, 360))), "webm")  # sem TimecodeScale
        self.assertEqual(r["duration_s"], 3.5)

    def test_sem_campos_devolve_none_sem_erro(self):
        for corpo in (b"", el(b"\xec", bytes(4)), info(dur=None), tracks((0, 0))):
            self.assertEqual(dims(inspect_media(webm(corpo), "webm")), (None, None, None))
        self.assertEqual(dims(inspect_media(EBML, "webm")), (None, None, None))  # só o cabeçalho

    def test_truncado_ou_sem_cabecalho_ebml_levanta_aderror(self):
        base = webm()
        for dados in (base[:len(base) - 7], base[:len(EBML) + 6], base[:10], bytes(32), mp4(), b"\x1a\x45"):
            self.erra(dados, "webm")

    def test_segment_de_tamanho_desconhecido(self):
        self.assertEqual(dims(inspect_media(webm(desconhecido=True), "webm")), (3.5, 1280, 720))
        inspect_media(webm(bytes([0xFF, 0x00, 0x80, 0x01]) * 500, desconhecido=True), "webm")  # lixo: não trava

    def test_maior_trilha_de_video_e_c2pa_em_tags(self):
        corpo = info() + tracks((0, 0), (640, 360), (1920, 1080))
        r = inspect_media(webm(corpo + el(b"\x12\x54\xc3\x67", b"..c2pa..")), "webm")
        self.assertEqual((r["width"], r["height"], r["metadata"]["c2pa"]), (1920, 1080, True))
        self.assertFalse(inspect_media(webm(corpo), "webm")["metadata"]["c2pa"])


class ApiTests(Base):
    def test_nao_pdf_kind_invalido_vazio_tipo_errado_e_retorno(self):
        for dados in (b"GIF89a\x01\x00\x01\x00", b"<html>%PDF-1.4</html>", b"%PDF-"):
            self.erra(dados, "pdf", "foto.pdf")
        for dados, kind in ((pdf(), "gif"), (pdf(), ""), (pdf(), None), (b"", "pdf"), ("texto", "pdf")):
            self.erra(dados, kind)
        self.assertEqual(list(inspect_media(pdf(), "PDF")), ["kind", "width", "height", "pages", "page_width_pt",
                                                             "page_height_pt", "duration_s", "encrypted", "metadata"])
        with self.assertRaises(AdError) as ctx:  # mensagem em português, só com o nome do arquivo
            inspect_media(b"GIF89a", "pdf", "C:\\tmp\\foto.pdf")
        self.assertIn("foto.pdf", ctx.exception.message)
        self.assertTrue(ctx.exception.hint and "tmp" not in ctx.exception.message)
