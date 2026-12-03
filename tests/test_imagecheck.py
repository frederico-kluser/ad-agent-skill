"""Testes de adlib.imagecheck só com analisadores falsos (sem binários e sem depender de outros módulos)."""

import math
import os
import sys
import tempfile
import types
import unittest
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


if __name__ == "__main__":
    unittest.main()
