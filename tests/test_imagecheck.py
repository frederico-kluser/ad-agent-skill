"""Testes de adlib.imagecheck só com analisadores falsos (sem binários e sem depender de outros módulos)."""

import math
import os
import json
import struct
import sys
import tempfile
import types
import unittest
import zlib
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from adlib import imagecheck  # noqa: E402
from adlib.errors import AdError  # noqa: E402

MIB = 1024 * 1024
MAGIC = {"png": b"PNG0", "jpeg": b"JPEG", "gif": b"GIF8", "webp": b"WEBP", "pdf": b"%PDF", "mp4": b"MP4_", "webm": b"WEBM"}
SPECS = {
    "platform": "linkedin",
    "image": {"formats": ["jpeg", "png", "gif", "webp"], "max_bytes": 5242880, "min_width": 1080,
              "recommended": [{"name": "Retrato 4:5", "width": 1080, "height": 1350}],
              "no_crop_ratio_range": ["3:4", "2:1"], "max_pixels": 36000000, "max_width": 4000, "max_height": 4000},
    "gif": {"max_bytes": 15728640},
    "document": {"formats": ["pdf"], "max_bytes": 104857600, "max_pages": 300, "ideal_pages": [8, 12],
                 "recommended_page": {"width": 1080, "height": 1350, "ratio": "4:5"}},
    "video": {"formats": ["mp4", "webm"], "max_bytes": 536870912, "max_seconds": 600, "ideal_seconds": [0, 180],
              "min_width": 720},
    "alt_text": {"max_chars": 1000, "recommended_max_chars": 150, "required_by_culture": False},
}
img = lambda w=1080, h=1350, **meta: {"width": w, "height": h, "metadata": meta}  # noqa: E731
doc = lambda pages, w=1080, h=1350: {"pages": pages, "page_width_pt": w, "page_height_pt": h}  # noqa: E731
vid = lambda dur, w=1280, h=720: {"width": w, "height": h, "duration_s": dur}  # noqa: E731
chk = lambda r, cid: next((c for c in r["checks"] if c["id"] == cid), None)  # noqa: E731
sevs = lambda r: {c["id"]: c["severity"] for c in r["checks"]}  # noqa: E731


def fakes(get):
    """Módulos falsos de adlib.imageparse / adlib.mediaparse; `get()` devolve a resposta dos analisadores."""
    by_magic = {v: k for k, v in MAGIC.items()}
    ip, mp = types.ModuleType("adlib.imageparse"), types.ModuleType("adlib.mediaparse")
    ip.detect_kind = lambda data: by_magic.get(bytes(data[:4]))
    ip.ratio_label = lambda w, h: f"{w // math.gcd(w, h)}:{h // math.gcd(w, h)}"
    ip.inspect_image = lambda data, kind=None, filename="": dict(get(), kind=kind)
    mp.inspect_media = lambda data, kind, filename="": dict(get(), kind=kind)
    return {"adlib.imageparse": ip, "adlib.mediaparse": mp}


NOTICE = "Este comando não inspeciona os pixels (segredos, CPF, chave Pix, nomes): confira à mão."
SPECS_X = {"platform": "x", "image": {"formats": ["jpeg", "png"], "max_bytes": 5242880}}


def png_bytes(w=1080, h=1350, crc="ok", trailing=b""):
    """PNG sintético com CRC válido (ou zerado) e sobra opcional depois do IEND."""
    def chunk(typ, body):
        crc32 = zlib.crc32(typ + body) & 0xFFFFFFFF if crc == "ok" else 0
        return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", crc32)
    idat = chunk(b"IDAT", zlib.compress(b"\x00" * (1 + 3 * w)))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + idat + chunk(b"IEND", b"") + trailing


def jpeg_bytes(w=4032, h=3024, orientation=None, trailing=b""):
    """JPEG sintético (SOF + SOS + EOI) com APP1 EXIF opcional de Orientation."""
    def seg(marker, body):
        return bytes([0xFF, marker]) + struct.pack(">H", len(body) + 2) + body
    exif = b""
    if orientation:
        tiff = b"II*\x00" + struct.pack("<IH", 8, 1) + struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0) + bytes(4)
        exif = seg(0xE1, b"Exif\x00\x00" + tiff)
    sof = seg(0xC0, struct.pack(">BHHB", 8, h, w, 1) + b"\x01\x11\x00")
    return b"\xff\xd8" + exif + sof + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"\x12\x34\xff\xd9" + trailing


def heif_bytes(brand=b"heic"):
    return b"\x00\x00\x00\x18ftyp" + brand + b"\x00\x00\x00\x00mif1" + brand + bytes(16)


def mp4_bytes(w=4200, h=400, duration_s=2.0, size=150_000):
    """MP4 sintético (ftyp + moov/mvhd + trak/tkhd + free) que o mediaparse lê sem decodificar pixels."""
    def box(typ, payload):
        return struct.pack(">I4s", len(payload) + 8, typ) + payload
    mvhd = box(b"mvhd", bytes(12) + struct.pack(">II", 1000, int(duration_s * 1000)) + bytes(80))
    tkhd = box(b"tkhd", bytes(76) + struct.pack(">II", w << 16, h << 16))
    ftyp = box(b"ftyp", b"mp42\x00\x00\x00\x00isommp42")
    moov = box(b"moov", mvhd + box(b"trak", tkhd))
    return ftyp + moov + box(b"free", bytes(max(0, size - len(ftyp) - len(moov) - 8)))


def linkedin_platform(path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "platforms.json")):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["platforms"]["linkedin"]


class ImageCheckTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp, self.info = td.name, {}
        patcher = mock.patch.dict(sys.modules, fakes(lambda: self.info))  # falsos valem só durante o teste
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, name, data):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def run_check(self, kind, info, specs=SPECS, size=2048, **kw):
        self.info = info
        return imagecheck.check_file(self.write(f"peca.{kind}", MAGIC[kind] + b"\0" * (size - 4)), specs, **kw)

    def test_gps_reprova(self):
        r = self.run_check("jpeg", img(exif_present=True, exif_gps=True))
        c = chk(r, "privacy.exif_gps")
        self.assertEqual((r["verdict"], c["severity"], r["counts"]["error"]), ("reprovado", "error", 1))
        self.assertIn("a foto contém localização GPS", c["message"])
        self.assertIn("ad.py strip-gps", c["hint"])

    def test_bytes_acima_de_2mb_decimal_cita_mb_e_mib(self):
        specs = {"platform": "linkedin", "image": {"max_bytes": 2_000_000}}
        r = self.run_check("jpeg", img(), specs, size=2_076_180)  # o explorer do Windows mostra '1,98 MB'
        c = chk(r, "size.max_bytes")
        self.assertEqual((r["verdict"], c["severity"]), ("reprovado", "error"))
        for trecho in ("2,08 MB decimais", "1,98 MiB", "2.076.180 bytes", "2,00 MB decimais = 1,91 MiB (2.000.000 bytes)"):
            self.assertIn(trecho, c["message"])
        self.assertIn("MB decimal vs MiB", c["hint"])
        r = self.run_check("jpeg", img(), specs, size=1_900_000)  # 95% do limite
        self.assertEqual((sevs(r)["size.max_bytes"], r["verdict"]), ("warn", "ajustar"))
        self.assertEqual(sevs(self.run_check("jpeg", img(), specs, size=1_000_000))["size.max_bytes"], "ok")

    def test_proporcao_fora_da_faixa_pede_ajuste(self):
        r = self.run_check("png", img(2400, 800))  # 3:1, acima do limite de 2:1
        c = chk(r, "dims.ratio_no_crop")
        self.assertEqual((c["severity"], r["verdict"]), ("warn", "ajustar"))
        self.assertIn("cortará", c["message"])
        for w, h, esperado in ((800, 1600, "warn"), (1920, 1080, "ok")):
            self.assertEqual(sevs(self.run_check("png", img(w, h)))["dims.ratio_no_crop"], esperado)

    def test_aprovado_limpo(self):
        r = self.run_check("jpeg", img())
        self.assertEqual((r["verdict"], r["platform"], r["asset"], r["ratio"], r["bytes"]),
                         ("aprovado", "linkedin", "image", "4:5", 2048))
        self.assertEqual(set(sevs(r).values()), {"ok"})
        self.assertTrue({"format.accepted", "size.max_bytes", "dims.min_width", "dims.max", "dims.ratio_no_crop",
                         "dims.recommended", "privacy.exif_gps", "provenance.c2pa", "provenance.ai_xmp"} <= set(sevs(r)))

    def test_dimensoes(self):
        r = self.run_check("jpeg", img(6000, 7500))  # 45 MP
        self.assertEqual((sevs(r)["dims.max"], r["verdict"]), ("error", "reprovado"))
        self.assertEqual(sevs(self.run_check("jpeg", img(800, 1000)))["dims.min_width"], "warn")
        r = self.run_check("jpeg", img(1080, 1080))
        self.assertEqual((sevs(r)["dims.recommended"], r["verdict"]), ("info", "aprovado"))
        self.assertIn("Retrato 4:5", chk(r, "dims.recommended")["message"])

    def test_pdf_com_15_e_400_paginas(self):
        r = self.run_check("pdf", doc(15))
        self.assertEqual((sevs(r)["doc.pages"], r["asset"], r["verdict"]), ("warn", "document", "ajustar"))
        r = self.run_check("pdf", doc(400))
        self.assertEqual((sevs(r)["doc.pages"], r["verdict"]), ("error", "reprovado"))
        r = self.run_check("pdf", doc(10))
        self.assertEqual((sevs(r)["doc.pages"], sevs(r)["doc.page_size"], r["verdict"]), ("ok", "ok", "aprovado"))
        self.assertEqual(sevs(self.run_check("pdf", doc(None)))["doc.pages"], "info")
        r = self.run_check("pdf", doc(10, 612, 792))  # carta: 0,77 contra 0,80 do 4:5
        self.assertEqual((sevs(r)["doc.page_size"], r["verdict"]), ("warn", "ajustar"))
        self.assertIn("4:5", chk(r, "doc.page_size")["hint"])

    def test_video_acima_da_duracao(self):
        r = self.run_check("mp4", vid(700.0))
        self.assertEqual((sevs(r)["video.duration"], r["verdict"], r["asset"]), ("error", "reprovado", "video"))
        for kind, dur, esperado in (("webm", 200.0, "info"), ("mp4", None, "info"), ("mp4", 60.0, "ok")):
            self.assertEqual(sevs(self.run_check(kind, vid(dur)))["video.duration"], esperado)
        self.assertEqual(sevs(self.run_check("mp4", vid(60.0, 640, 360)))["dims.min_width"], "warn")

    def test_formato_fora_da_lista(self):
        specs = {"platform": "linkedin", "image": {"formats": ["jpeg", "png"]}}
        r = self.run_check("webp", img(), specs)
        c = chk(r, "format.accepted")
        self.assertEqual((c["severity"], r["verdict"]), ("error", "reprovado"))
        self.assertIn("WEBP", c["message"])
        self.assertIn("JPEG, PNG", c["hint"])
        self.assertEqual(sevs(self.run_check("png", img(), specs))["format.accepted"], "ok")

    def test_mensagem_usa_contracao_no_rede_e_nome_correto(self):
        casos = {"linkedin": "no LinkedIn", "x": "no X", "bluesky": "no Bluesky", "threads": "no Threads",
                 "hn": "no Hacker News", "reddit": "no Reddit"}
        for plataforma, esperado in casos.items():
            with self.subTest(plataforma=plataforma):
                self.assertEqual(imagecheck._em({"platform": plataforma}), esperado)
        self.assertEqual(imagecheck._em({}), "na plataforma")
        self.assertEqual(imagecheck._em({"platform": ""}), "na plataforma")
        specs = {"platform": "bluesky", "image": {"formats": ["jpeg", "png"]}}
        c = chk(self.run_check("webp", img(), specs), "format.accepted")
        self.assertIn("não é aceito para image no Bluesky", c["message"])  # sem o "em o bsky" de antes
        self.assertNotIn("em o ", c["message"])

    def test_c2pa_xmp_ai_e_prompt_de_png_geram_warn(self):
        r = self.run_check("png", img(c2pa=True, xmp_ai=["Midjourney"], png_text_ai_hint=True, png_text_keys=["parameters"]))
        for cid in ("provenance.c2pa", "provenance.ai_xmp", "provenance.png_text_prompt"):
            self.assertEqual(sevs(r)[cid], "warn", cid)
        self.assertEqual(r["verdict"], "ajustar")
        c2pa = chk(r, "provenance.c2pa")
        self.assertIn("C2PA/Content Credentials: o LinkedIn pode exibir o selo CR", c2pa["message"])
        self.assertNotIn("remov", c2pa["hint"].lower())
        self.assertIn("Midjourney", chk(r, "provenance.ai_xmp")["message"])
        r = self.run_check("jpeg", img(device="Pixel 8"))  # aparelho no EXIF: só informativo
        self.assertEqual((sevs(r)["privacy.exif_device"], r["verdict"]), ("info", "aprovado"))

    def test_alt_text_cada_id(self):
        ids = lambda t, s=SPECS: {c["id"]: c["severity"] for c in imagecheck.check_alt_text(t, s)}  # noqa: E731
        self.assertEqual(ids(""), {"alt.empty": "warn"})
        self.assertEqual(ids("   ", {"alt_text": {"required_by_culture": True}}), {"alt.empty": "error"})
        self.assertEqual(ids("a" * 1001), {"alt.max_chars": "error"})
        self.assertEqual(ids("a" * 151), {"alt.long": "info"})
        for filler in ("Foto de uma equipe comemorando o lançamento", "Screenshot of the sales dashboard in March"):
            self.assertEqual(ids(filler), {"alt.filler_prefix": "warn"})
        self.assertEqual(ids("Equipe comemorando o lançamento #produto"), {"alt.hashtags": "warn"})
        self.assertEqual(ids("Gato preto"), {"alt.too_short": "warn"})
        self.assertEqual(ids("Painel de métricas em https://exemplo.com/painel"), {"alt.url": "info"})
        self.assertEqual(ids("Imagem desfocada de uma equipe comemorando o lançamento"), {"alt.ok": "ok"})
        r = self.run_check("jpeg", img(), alt="Foto de gato")  # check_file anexa os checks de alt
        self.assertEqual(sorted(i for i in sevs(r) if i.startswith("alt.")), ["alt.filler_prefix", "alt.too_short"])
        self.assertEqual(r["verdict"], "ajustar")
        self.assertFalse([i for i in sevs(self.run_check("jpeg", img())) if i.startswith("alt.")])

    def test_asset_inferido(self):
        sem_gif = {"image": SPECS["image"]}
        casos = [("pdf", doc(10), SPECS, "document"), ("mp4", vid(30.0), SPECS, "video"),
                 ("webm", vid(30.0), SPECS, "video"), ("gif", img(), SPECS, "gif"), ("gif", img(), sem_gif, "image"),
                 ("png", img(), SPECS, "image"), ("webp", img(), SPECS, "image")]
        for kind, info, specs, esperado in casos:
            with self.subTest(kind=kind, esperado=esperado):
                self.assertEqual(self.run_check(kind, info, specs)["asset"], esperado)
        self.assertEqual(self.run_check("png", img(), asset="video")["asset"], "video")

    def test_gif_tem_limite_proprio_e_sugere_video(self):
        r = self.run_check("gif", img(), size=6 * MIB)  # acima dos 5 MiB de imagem, abaixo dos 15 MiB de GIF
        self.assertEqual((sevs(r)["size.max_bytes"], sevs(r)["format.accepted"], sevs(r)["animated.gif_hint"]),
                         ("ok", "ok", "info"))
        self.assertNotIn("animated.gif_hint", sevs(self.run_check("gif", img(), size=500_000)))
        self.assertEqual(sevs(self.run_check("gif", img(), size=16 * MIB))["size.max_bytes"], "error")

    def test_inspect_file_com_problemas_gera_aderror(self):
        vazio, grande = self.write("vazio.png", b""), self.write("grande.bin", b"x")
        for caminho, trecho in ((os.path.join(self.tmp, "nao-existe.png"), "não encontrado"), ("", "não encontrado"),
                                (vazio, "vazio")):
            with self.assertRaises(AdError) as cm:
                imagecheck.check_file(caminho, SPECS)
            self.assertIn(trecho, cm.exception.message)
            self.assertTrue(cm.exception.hint)
        with mock.patch.object(imagecheck.os.path, "getsize", return_value=2 * 1024**3 + 1):
            with self.assertRaisesRegex(AdError, "2 GiB"):
                imagecheck.inspect_file(grande)

    def test_formato_desconhecido(self):
        with self.assertRaises(AdError) as cm:
            imagecheck.inspect_bytes(b"????lixo")
        self.assertEqual(cm.exception.message, "formato de arquivo não reconhecido")
        self.assertEqual(cm.exception.hint, "use PNG, JPEG, GIF, WebP, PDF, MP4 ou WebM")
        with self.assertRaises(AdError):
            imagecheck.check_file(self.write("x.bin", b"????lixo"), SPECS)

    def test_inspect_bytes_devolve_todas_as_chaves(self):
        self.info = img(1080, 1350, exif_gps=True)
        r = imagecheck.inspect_bytes(b"JPEG" + b"\0" * 96, "foto.jpg")
        self.assertEqual([r[k] for k in ("file", "kind", "bytes", "width", "height", "ratio", "ratio_float")],
                         ["foto.jpg", "jpeg", 100, 1080, 1350, "4:5", 0.8])
        for chave in ("pages", "page_width_pt", "page_height_pt", "duration_s", "frames", "animated", "has_alpha", "encrypted"):
            self.assertIn(chave, r)
        self.assertTrue(set(imagecheck.META_DEFAULTS) <= set(r["metadata"]))
        self.assertEqual((r["metadata"]["exif_gps"], r["metadata"]["c2pa"], r["metadata"]["xmp_ai"]), (True, False, []))
        self.info = doc(3, 595.28, 841.89)  # PDF: largura/altura vêm da página, em pontos
        p = imagecheck.inspect_bytes(b"%PDF" + b"\0" * 10)
        self.assertEqual((p["kind"], p["width"], p["height"], p["pages"], p["ratio"]), ("pdf", 595.28, 841.89, 3, "595:842"))


class RealFilesTests(unittest.TestCase):
    """imageparse/mediaparse reais sobre arquivos sintéticos montados em código (sem binários no repositório)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def run_check(self, name, data, specs=SPECS, **kw):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as fh:
            fh.write(data)
        return imagecheck.check_file(path, specs, **kw)

    def test_heic_e_avif_reprovados_com_instrucao_de_exportar(self):
        for marca, cid in ((b"heic", "format.heic"), (b"avif", "format.avif")):
            with self.subTest(marca=marca):
                r = self.run_check("foto." + marca.decode(), heif_bytes(marca))
                c = chk(r, cid)
                self.assertEqual((r["kind"], c["severity"], r["verdict"]), (marca.decode(), "error", "reprovado"))
                self.assertIn("não é aceito para image no LinkedIn", c["message"])
                self.assertIn("exporte como JPEG", c["hint"])
        self.assertIn("Mais compatível", chk(self.run_check("a.heic", heif_bytes()), "format.heic")["hint"])

    def test_orientacao_exif_5_a_8_troca_largura_e_altura(self):
        r = self.run_check("girada.jpg", jpeg_bytes(4032, 3024, orientation=6))  # 6 = girar 90° na exibição
        self.assertEqual((r["width"], r["height"], r["ratio"]), (3024, 4032, "3:4"))
        self.assertEqual(sevs(r)["dims.exif_rotated"], "info")
        for orientation in (5, 7, 8):
            self.assertEqual(self.run_check("g.jpg", jpeg_bytes(4032, 3024, orientation))["ratio"], "3:4", orientation)
        for orientation in (None, 1, 2, 3, 4):
            r = self.run_check("normal.jpg", jpeg_bytes(4032, 3024, orientation))
            self.assertEqual((r["width"], r["height"], r["ratio"]), (4032, 3024, "4:3"), orientation)
            self.assertNotIn("dims.exif_rotated", sevs(r))

    def test_pdf_em_rede_sem_spec_de_documento(self):
        pdf = b"%PDF-1.7\n1 0 obj\n<< /Type /Pages /Count 3 >>\nendobj\ntrailer\n%%EOF\n"
        for plataforma, nome in (("x", "X"), ("bluesky", "Bluesky"), ("threads", "Threads")):
            with self.subTest(plataforma=plataforma):
                specs = {"platform": plataforma, "image": {"formats": ["jpeg", "png"]}}
                r = self.run_check("doc.pdf", pdf, specs)
                c = chk(r, "format.accepted")
                self.assertEqual((c["severity"], r["verdict"]), ("error", "reprovado"))
                self.assertEqual(c["message"], f"PDF não é aceito no {nome}")
                self.assertTrue(c["hint"])
        r = self.run_check("doc.pdf", pdf)  # LinkedIn tem bloco 'document': segue aceito
        self.assertEqual((chk(r, "format.accepted")["severity"], r["asset"]), ("ok", "document"))

    def test_png_corrompido_e_sobra_sao_checks(self):
        r = self.run_check("ruim.png", png_bytes(crc=0))
        c = chk(r, "png.corrupt")
        self.assertEqual((c["severity"], r["verdict"]), ("error", "reprovado"))
        self.assertIn("CRC", c["message"])
        r = self.run_check("sobra.png", png_bytes(trailing=b"x" * 6144))
        c = chk(r, "png.trailing_data")
        self.assertEqual((c["severity"], r["verdict"]), ("warn", "ajustar"))
        self.assertIn("6144 bytes", c["message"])
        self.assertIn("aCropalypse", c["message"])
        r = self.run_check("sobra.jpg", jpeg_bytes(trailing=b"x" * 100))
        self.assertEqual(sevs(r)["jpeg.trailing_data"], "warn")
        for nome, dados in (("bom.png", png_bytes()), ("bom.jpg", jpeg_bytes())):
            with self.subTest(nome=nome):
                sev = sevs(self.run_check(nome, dados))
                self.assertEqual([k for k, v in sev.items() if ("corrupt" in k or "trailing" in k) and v != "ok"], [])

    def test_notice_do_rodape(self):
        r = self.run_check("ok.jpg", jpeg_bytes())
        self.assertEqual(r["notice"], NOTICE)
        self.assertEqual(imagecheck.NOTICE, NOTICE)

    def test_faixa_sem_corte_cita_a_convencao_so_quando_e_do_linkedin(self):
        r = self.run_check("ruim.png", png_bytes(2400, 800))  # 3:1, fora da faixa sem corte
        c = chk(r, "dims.ratio_no_crop")
        self.assertEqual((c["severity"], r["verdict"]), ("warn", "ajustar"))
        self.assertIn("convenção da skill, não oficial", c["message"])
        self.assertIn("kb: med.linkedin.image.nocrop", c["message"])
        specs = {"platform": "x", "image": {"formats": ["png"], "no_crop_ratio_range": ["3:4", "2:1"]}}
        c = chk(self.run_check("x.png", png_bytes(2400, 800), specs), "dims.ratio_no_crop")
        self.assertIn("convenção da skill, não oficial", c["message"])
        self.assertNotIn("med.linkedin", c["message"])


class LinkedInVideoTests(unittest.TestCase):
    """T21: specs oficiais de vídeo do LinkedIn (data/platforms.json) aplicadas por image-check."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.platform = linkedin_platform()
        self.media = self.platform["media"]
        self.specs = dict(self.media, platform="linkedin")

    def check(self, data, **kw):
        path = os.path.join(self.dir, "video.mp4")
        with open(path, "wb") as fh:
            fh.write(data)
        return imagecheck.check_file(path, self.specs, **kw)

    def test_plataformas_json_traz_a_spec_oficial(self):
        v = self.media["video"]
        self.assertEqual((v["formats"], v["min_seconds"], v["max_seconds"], v["ideal_seconds"]), (["mp4"], 3, 600, [0, 180]))
        self.assertEqual((v["min_bytes"], v["max_bytes"]), (75000, 5368709120))
        self.assertEqual((v["min_width"], v["min_height"], v["max_width"], v["max_height"]), (256, 144, 4096, 2304))
        self.assertEqual(v["ratio_range"], ["1:2.4", "2.4:1"])
        self.assertEqual(v["fps_range"], [10, 60])
        self.assertEqual({e["kb"] for e in v["evidence"]}, {"med.linkedin.video"})
        plat_ev = [e for e in self.platform["evidence"] if e["field"] == "media.video"]
        self.assertEqual([e["kb"] for e in plat_ev], ["med.linkedin.video"])
        self.assertIn("4096×2304", plat_ev[0]["value"])  # a evidência mostra resolução e faixa, não só a duração
        self.assertIn("1:2,4", plat_ev[0]["value"])
        self.assertIn("convenção da skill", self.media["image"]["recommended_note"])

    def test_video_4200x400_5fps_2s_reprova_com_tres_erros(self):
        r = self.check(mp4_bytes(4200, 400, 2.0), asset="video")
        self.assertEqual((r["width"], r["height"], r["duration_s"]), (4200, 400, 2.0))
        erros = [c["id"] for c in r["checks"] if c["severity"] == "error"]
        self.assertGreaterEqual(len(erros), 3, erros)
        for cid in ("dims.max", "video.duration", "dims.ratio_range"):
            self.assertIn(cid, erros)
        self.assertIn("abaixo do mínimo de 3 s", chk(r, "video.duration")["message"])
        self.assertIn("10,50", chk(r, "dims.ratio_range")["message"])
        self.assertEqual(chk(r, "video.fps")["severity"], "info")
        self.assertIn("não foi possível ler o fps", chk(r, "video.fps")["message"])
        self.assertEqual(r["verdict"], "reprovado")
        # o fps não vem do mediaparse (só header): se um analisador futuro preencher "fps", a faixa é aplicada
        info = imagecheck.inspect_file(os.path.join(self.dir, "video.mp4"))
        info["fps"] = 5
        self.assertEqual(sevs(imagecheck.evaluate(info, self.specs, "video"))["video.fps"], "error")
        info["fps"] = 30
        self.assertEqual(sevs(imagecheck.evaluate(info, self.specs, "video"))["video.fps"], "ok")

    def test_video_dentro_das_specs_e_aprovado(self):
        r = self.check(mp4_bytes(1920, 1080, 60.0, 5_000_000), asset="video")
        self.assertEqual((r["verdict"], sevs(r)["video.duration"]), ("aprovado", "ok"))
        self.assertEqual([c["id"] for c in r["checks"] if c["severity"] in ("error", "warn")], [])

    def test_min_bytes_e_min_seconds(self):
        r = self.check(mp4_bytes(1920, 1080, 60.0, 50_000), asset="video")
        self.assertEqual((sevs(r)["video.min_bytes"], r["verdict"]), ("error", "reprovado"))
        self.assertIn("abaixo do mínimo", chk(r, "video.min_bytes")["message"])
        r = self.check(mp4_bytes(1920, 1080, 1.0, 5_000_000), asset="video")
        self.assertEqual((sevs(r)["video.duration"], r["verdict"]), ("error", "reprovado"))


if __name__ == "__main__":
    unittest.main()


class YouTubeThumbnailTests(unittest.TestCase):
    """Miniatura do YouTube pela spec de data/platforms.json (Ajuda do YouTube lida em 05/12/2026)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "platforms.json")
        with open(path, encoding="utf-8") as fh:
            self.specs = dict(json.load(fh)["platforms"]["youtube"]["media"], platform="youtube")

    def check(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as fh:
            fh.write(data)
        return imagecheck.check_file(path, self.specs)

    def test_video_and_short_thumbnails_pass(self):
        for name, data in (("video.png", png_bytes(1280, 720)), ("video4k.jpg", jpeg_bytes(3840, 2160)),
                           ("short.jpg", jpeg_bytes(1080, 1920)), ("short-min.png", png_bytes(360, 640))):
            r = self.check(name, data)
            self.assertEqual(r["verdict"], "aprovado", name)
            self.assertEqual(sevs(r)["dims.min_long_side"], "ok", name)

    def test_the_640_minimum_is_on_the_long_side(self):
        small = self.check("small.png", png_bytes(600, 338))
        c = chk(small, "dims.min_long_side")
        self.assertEqual((c["severity"], small["verdict"]), ("warn", "ajustar"))
        self.assertIn("lado maior (largura) de 600px", c["message"])
        tall = self.check("tall.png", png_bytes(338, 600))
        self.assertIn("lado maior (altura) de 600px", chk(tall, "dims.min_long_side")["message"])
        self.assertNotIn("dims.min_width", sevs(small))  # a spec do YouTube não usa min_width (Shorts: o mínimo é de altura)

    def test_format_list_is_open_so_format_is_not_judged(self):
        r = self.check("video.png", png_bytes(1280, 720))
        self.assertNotIn("format.accepted", sevs(r))
        self.assertIn("such as JPG or PNG", self.specs["image"]["formats_note"])
