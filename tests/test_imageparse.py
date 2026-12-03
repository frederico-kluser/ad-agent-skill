"""Testes de adlib.imageparse: todos os bytes são montados em código (sem arquivos binários)."""

import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib.errors import AdError  # noqa: E402
from adlib.imageparse import detect_kind, inspect_image, ratio_label  # noqa: E402

DSRC = b"http://cv.iptc.org/newscodes/digitalsourcetype/"
XMP_AI = b'<x:xmpmeta><rdf:Description Iptc4xmpExt:DigitalSourceType="' + DSRC + b'trainedAlgorithmicMedia"/></x:xmpmeta>'
FLAGS = ("exif_present", "exif_gps", "xmp_present", "c2pa", "png_text_ai_hint", "iptc_present")


def meta_of(data):
    return inspect_image(data)["metadata"]


def tiff(e="<", make=b"", model=b"", software=b"", orient=0, gps=None):
    """TIFF mínimo: IFD0 em 8; strings longas e o IFD GPS (gps = nº de entradas; None = sem ponteiro) depois."""
    gps_ifd = struct.pack(e + "H", gps or 0) + b"".join(struct.pack(e + "HHI", k, 1, 1) + b"\x00" * 4 for k in range(gps or 0)) + b"\x00" * 4
    items = [(t, 2, s + b"\x00") for t, s in ((0x010F, make), (0x0110, model), (0x0131, software)) if s]
    items += [(0x0112, 3, orient)] if orient else []
    items += [(0x8825, 4, gps_ifd)] if gps is not None else []
    base, table, blob = 8 + 2 + 12 * len(items) + 4, b"", b""
    for tag, typ, val in sorted(items):
        if typ == 3:
            table += struct.pack(e + "HHIHH", tag, 3, 1, val, 0)
        elif typ == 2 and len(val) <= 4:
            table += struct.pack(e + "HHI", tag, 2, len(val)) + val.ljust(4, b"\x00")
        else:  # string longa ou ponteiro GPS: o dado vai depois da tabela
            table += struct.pack(e + "HHII", tag, typ, len(val) if typ == 2 else 1, base + len(blob))
            blob += val + b"\x00" * (len(val) & 1)
    return (b"II" if e == "<" else b"MM") + struct.pack(e + "HIH", 42, 8, len(items)) + table + b"\x00" * 4 + blob


def chunk(typ, body=b""):
    return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", zlib.crc32(typ + body))


def png(*extra, color=2, w=1, h=1, idat=None):
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, color, 0, 0, 0))
    return (b"\x89PNG\r\n\x1a\n" + ihdr + b"".join(extra)
            + chunk(b"IDAT", zlib.compress(b"\x00" * 5) if idat is None else idat) + chunk(b"IEND"))


def seg(marker, body):
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body


def jpeg(*segs, w=1, h=1):
    sof = seg(0xC0, struct.pack(">BHHB", 8, h, w, 1) + b"\x01\x11\x00")
    return b"\xff\xd8" + b"".join(segs) + sof + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"\x12\x34\xff\xd9"


def gif(frames=2, w=3, h=2, transparent=False):
    out = b"GIF89a" + struct.pack("<HHBBB", w, h, 0x80, 0, 0) + b"\x00\x00\x00\xff\xff\xff"
    for _ in range(frames):
        out += b"\x21\xf9\x04" + bytes([int(transparent)]) + b"\x0a\x00\x00\x00"
        out += b"\x2c" + struct.pack("<HHHHB", 0, 0, w, h, 0) + b"\x02\x02\x44\x01\x00"
    return out + b"\x3b"


def wchunk(typ, body):
    return typ + struct.pack("<I", len(body)) + body + b"\x00" * (len(body) & 1)


def riff(*chunks):
    body = b"WEBP" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def vp8x(w, h, flags):
    return wchunk(b"VP8X", bytes([flags]) + b"\x00" * 3 + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little"))
def vp8l(w, h, alpha=False):
    return wchunk(b"VP8L", b"\x2f" + struct.pack("<I", (w - 1) | (h - 1) << 14 | int(alpha) << 28) + b"\x00" * 4)
def vp8(w, h):
    return wchunk(b"VP8 ", b"\x10\x02\x00\x9d\x01\x2a" + struct.pack("<HH", w, h) + b"\x00" * 6)


class PngTests(unittest.TestCase):
    def test_basico_e_alpha(self):
        info = inspect_image(png())
        self.assertEqual((info["kind"], info["width"], info["height"], info["has_alpha"]), ("png", 1, 1, False))
        self.assertEqual((info["frames"], info["animated"]), (1, False))
        self.assertFalse(any(info["metadata"][k] for k in FLAGS))
        self.assertEqual((info["metadata"]["png_text_keys"], info["metadata"]["xmp_ai"]), ([], []))
        self.assertTrue(inspect_image(png(color=6, w=4, h=3))["has_alpha"])
        self.assertTrue(inspect_image(png(chunk(b"tRNS", b"\x00" * 6)))["has_alpha"])

    def test_text_c2pa_apng_exif_e_xmp(self):
        meta = meta_of(png(chunk(b"tEXt", b"parameters\x00a cat, Steps: 20, Sampler: Euler a")))
        self.assertEqual((meta["png_text_keys"], meta["png_text_ai_hint"]), (["parameters"], True))
        meta = meta_of(png(chunk(b"tEXt", b"Software\x00GIMP 2.10"), chunk(b"iTXt", b"Title\x00\x00\x00\x00\x00Foto")))
        self.assertEqual((meta["png_text_keys"], meta["png_text_ai_hint"]), (["Software", "Title"], False))
        self.assertTrue(meta_of(png(chunk(b"caBX", b"jumb....c2pa")))["c2pa"])
        apng = inspect_image(png(chunk(b"acTL", struct.pack(">II", 3, 0))))
        self.assertEqual((apng["frames"], apng["animated"]), (3, True))
        meta = meta_of(png(chunk(b"eXIf", tiff(make=b"Canon", gps=1))))
        self.assertEqual((meta["exif_present"], meta["exif_gps"], meta["device"]), (True, True, "Canon"))
        meta = meta_of(png(chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + XMP_AI)))
        self.assertEqual((meta["xmp_present"], meta["xmp_ai"]), (True, ["trainedAlgorithmicMedia"]))

    def test_crc_idat_e_sobra_depois_do_iend(self):
        ok = meta_of(png())
        self.assertEqual((ok["png_corrupt"], ok["trailing_bytes"]), (None, 0))
        sem_crc = bytearray(png())  # o CRC do IEND é o último campo do arquivo
        sem_crc[-1] ^= 0xFF
        self.assertIn("CRC", meta_of(bytes(sem_crc))["png_corrupt"] or "")
        self.assertIn("IDAT", meta_of(png(idat=b"isto nao e um stream zlib"))["png_corrupt"] or "")
        cortado = zlib.compress(b"\x00" * 100)[:-4]  # stream sem o final
        self.assertIn("antes do fim do stream", meta_of(png(idat=cortado))["png_corrupt"] or "")
        self.assertEqual(meta_of(png() + b"x" * 1024)["trailing_bytes"], 1024)
        self.assertEqual(meta_of(jpeg() + b"TRAILER")["trailing_bytes"], 7)
        self.assertEqual(meta_of(jpeg())["trailing_bytes"], 0)


class JpegTests(unittest.TestCase):
    def test_basico_e_preenchimento_ff(self):
        info = inspect_image(jpeg(seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"), w=7, h=3))
        self.assertEqual((info["kind"], info["width"], info["height"], info["has_alpha"]), ("jpeg", 7, 3, False))
        self.assertEqual((info["frames"], info["animated"]), (1, False))
        self.assertFalse(any(info["metadata"][k] for k in FLAGS))
        data = jpeg(w=5, h=4)
        self.assertEqual(inspect_image(data[:2] + b"\xff\xff\xff" + data[2:])["width"], 5)
        self.assertEqual(inspect_image(jpeg(), kind="jpg")["kind"], "jpeg")

    def test_exif_gps_dispositivo_orientacao(self):
        for e in ("<", ">"):
            meta = meta_of(jpeg(seg(0xE1, b"Exif\x00\x00" + tiff(e, make=b"Apple", model=b"iPhone 13", software=b"17.1", orient=6, gps=2))))
            self.assertTrue(meta["exif_present"] and meta["exif_gps"])
            self.assertEqual((meta["exif_orientation"], meta["device"], meta["software"]), (6, "Apple iPhone 13", "17.1"))
        for gps in (0, None):  # ponteiro GPS sem entradas, ou ausente, não conta
            meta = meta_of(jpeg(seg(0xE1, b"Exif\x00\x00" + tiff(make=b"Nikon", gps=gps))))
            self.assertEqual((meta["exif_present"], meta["exif_gps"], meta["device"]), (True, False, "Nikon"))

    def test_exif_com_offsets_invalidos_e_ciclos(self):
        t = tiff(make=b"Canon EOS 5D", gps=1)
        loop = bytearray(t)  # ponteiro GPS aponta de volta para o próprio IFD0
        pos = t.find(struct.pack("<HHI", 0x8825, 4, 1)) + 8
        loop[pos:pos + 4] = struct.pack("<I", 8)
        far = bytearray(t)  # offset da string Make fora do bloco
        far[18:22] = struct.pack("<I", 0xFFFF)
        for blob in (b"II" + struct.pack("<HI", 42, 0xFFFFFF), t[:20], t[:9], b"II*\x00", b"MM\x00\x2a\xff\xff\xff\xff"):
            meta = meta_of(jpeg(seg(0xE1, b"Exif\x00\x00" + blob)))
            self.assertEqual((meta["exif_present"], meta["exif_gps"], meta["device"]), (True, False, None))
        meta = meta_of(jpeg(seg(0xE1, b"Exif\x00\x00" + bytes(loop))))
        self.assertEqual((meta["exif_gps"], meta["device"]), (False, "Canon EOS 5D"))
        self.assertIsNone(meta_of(jpeg(seg(0xE1, b"Exif\x00\x00" + bytes(far))))["device"])

    def test_xmp_c2pa_e_iptc(self):
        elem = b"<Iptc4xmpExt:DigitalSourceType>" + DSRC
        casos = ((XMP_AI, ["trainedAlgorithmicMedia"]), (elem + b"compositeSynthetic</x>", ["compositeSynthetic"]),
                 (elem + b"algorithmicMedia</x>", ["algorithmicMedia"]), (b"<x:xmpmeta><dc:title>Foto</dc:title></x:xmpmeta>", []))
        for xmp, esperado in casos:
            meta = meta_of(jpeg(seg(0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + xmp)))
            self.assertEqual((meta["xmp_present"], meta["xmp_ai"]), (True, esperado))
        jumb = b"JP\x00\x01\x00\x00\x00\x01\x00\x00\x00\x20jumb\x00\x00\x00\x0ejumdc2pa"
        meta = meta_of(jpeg(seg(0xEB, jumb), seg(0xED, b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x00")))
        self.assertTrue(meta["c2pa"] and meta["iptc_present"])
        self.assertFalse(meta_of(jpeg(seg(0xEB, b"JP\x00\x01jumb sem selo")))["c2pa"])


class GifWebpTests(unittest.TestCase):
    def test_gif_dois_quadros_e_estatico(self):
        info = inspect_image(gif(2))
        self.assertEqual((info["kind"], info["width"], info["height"], info["frames"], info["animated"]), ("gif", 3, 2, 2, True))
        one = inspect_image(gif(1, transparent=True))
        self.assertEqual((info["has_alpha"], one["frames"], one["animated"], one["has_alpha"]), (False, 1, False, True))

    def test_webp_vp8_e_vp8l(self):
        lossy = inspect_image(riff(vp8(640, 480)))
        self.assertEqual((lossy["kind"], lossy["width"], lossy["height"], lossy["has_alpha"]), ("webp", 640, 480, False))
        lossless = inspect_image(riff(vp8l(3, 5, alpha=True)))
        self.assertEqual((lossless["width"], lossless["height"], lossless["has_alpha"]), (3, 5, True))
        self.assertFalse(inspect_image(riff(vp8l(3, 5)))["has_alpha"])

    def test_webp_vp8x_flags_metadados_e_animacao(self):
        exif = wchunk(b"EXIF", tiff(make=b"Sony", model=b"A7", gps=1))
        info = inspect_image(riff(vp8x(800, 600, 0x1C), vp8l(800, 600), exif, wchunk(b"XMP ", XMP_AI), wchunk(b"C2PA", b"jumb c2pa")))
        meta = info["metadata"]
        self.assertEqual((info["width"], info["height"], info["has_alpha"], info["animated"]), (800, 600, True, False))
        self.assertEqual((meta["exif_present"], meta["exif_gps"], meta["device"]), (True, True, "Sony A7"))
        self.assertEqual((meta["xmp_present"], meta["xmp_ai"], meta["c2pa"]), (True, ["trainedAlgorithmicMedia"], True))
        flags_only = meta_of(riff(vp8x(2, 2, 0x0C), vp8l(2, 2)))  # flags EXIF/XMP sem os chunks
        self.assertEqual((flags_only["exif_present"], flags_only["xmp_present"], flags_only["exif_gps"]), (True, True, False))
        anmf = wchunk(b"ANMF", b"\x00" * 16 + vp8l(4, 4))
        anim = inspect_image(riff(vp8x(10, 20, 0x02), wchunk(b"ANIM", b"\x00" * 6), anmf, anmf, anmf))
        self.assertEqual((anim["width"], anim["height"], anim["frames"], anim["animated"]), (10, 20, 3, True))


class DetectRatioErrorTests(unittest.TestCase):
    def test_detect_kind(self):
        casos = {"png": png(), "jpeg": jpeg(), "gif": gif(), "webp": riff(vp8(1, 1)), "pdf": b"%PDF-1.7\n%\xe2\xe3",
                 "mp4": b"\x00\x00\x00\x18ftypmp42\x00\x00", "webm": b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01"}
        for kind, data in casos.items():
            self.assertEqual(detect_kind(data), kind)
        self.assertEqual(detect_kind(b"\x00\x00\x00\x14ftypqt  "), "mp4")
        self.assertEqual([detect_kind(u) for u in (b"", b"abc", b"\x00" * 16, b"RIFF\x00\x00\x00\x00WAVEfmt ")], [None] * 4)

    def test_detect_kind_heic_e_avif_pela_marca_ftyp(self):
        def ftyp(marca):
            return b"\x00\x00\x00\x18ftyp" + marca + b"\x00\x00\x00\x00mif1" + marca
        for marca in (b"heic", b"heix", b"mif1", b"msf1", b"heim"):
            self.assertEqual(detect_kind(ftyp(marca)), "heic", marca)
        for marca in (b"avif", b"avis"):
            self.assertEqual(detect_kind(ftyp(marca)), "avif", marca)
        for marca in (b"mp42", b"qt  ", b"isom", b"M4V ", b"3gp4"):
            self.assertEqual(detect_kind(ftyp(marca)), "mp4", marca)

    def test_ratio_label(self):
        casos = {(1080, 1080): "1:1", (1080, 1350): "4:5", (1350, 1080): "5:4", (1080, 1440): "3:4", (1440, 1080): "4:3",
                 (1920, 1080): "16:9", (1080, 1920): "9:16", (1000, 1500): "2:3", (1500, 1000): "3:2", (1200, 600): "2:1",
                 (600, 1200): "1:2", (2520, 1080): "21:9", (1200, 627): "1.91:1", (1200, 628): "1.91:1", (1085, 1080): "1:1"}
        for (w, h), label in casos.items():
            self.assertEqual(ratio_label(w, h), label, (w, h))
        self.assertEqual((ratio_label(1000, 777), ratio_label(1000, 700)), ("1000:777", "10:7"))
        with self.assertRaises(AdError):
            ratio_label(0, 10)

    def test_erros_nao_imagem_truncado_ou_corrompido(self):
        for args in ((b"%PDF-1.7 conteudo",), (png(), "pdf"), (b"nada de imagem aqui",), (jpeg(), "png"), (b"", "gif")):
            with self.assertRaises(AdError) as ctx:
                inspect_image(*args)
            self.assertTrue(ctx.exception.hint)
        p, j, g, w = png(), jpeg(seg(0xE1, b"Exif\x00\x00" + tiff(make=b"Apple"))), gif(), riff(vp8(8, 8))
        casos = [p[:20], p[:40], p[:-12], p[:-5], p[:8], p[:8] + b"\xff" * 30, p[:33] + struct.pack(">I", 10 ** 6) + b"IDAT" + b"\x00" * 20,
                 j[:2], j[:10], j[:-20], j[:-2], b"\xff\xd8\xff\xe1\xff\xff" + b"x" * 8, b"\xff\xd8\xffabc",
                 g[:8], g[:20], g[:-1], g[:-6], b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00\x99",
                 w[:14], w[:-4], riff(b"VP8 " + struct.pack("<I", 10 ** 6) + b"\x00" * 8), riff(wchunk(b"JUNK", b"xxxx")),
                 riff(wchunk(b"VP8L", b"\x00" * 8))]
        for bad in casos:
            with self.assertRaises(AdError) as ctx:
                inspect_image(bad, filename="x.bin")
            self.assertIn("arquivo x.bin truncado ou corrompido", ctx.exception.message)
            self.assertTrue(ctx.exception.hint)
