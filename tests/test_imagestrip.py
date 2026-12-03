"""Testes de adlib.imagestrip com JPEG/PNG sintéticos montados em código (sem binários no repositório)."""

import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import imagecheck  # noqa: E402
from adlib.errors import AdError  # noqa: E402
from adlib.imagestrip import has_gps_jpeg, strip_gps, strip_gps_jpeg, strip_gps_png  # noqa: E402

SOI = b"\xff\xd8"
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def seg(marker: int, payload: bytes) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload


def tiff(orient: int = 6, gps: "int | None" = 1, e: str = "<", ptr: "int | None" = None) -> bytes:
    """TIFF mínimo: IFD0 com Orientation e, se gps não for None, ponteiro 0x8825 → GPS IFD com `gps` entradas."""
    n = 1 if gps is None else 2
    ifd0 = struct.pack(e + "H", n) + struct.pack(e + "HHIHH", 0x0112, 3, 1, orient, 0)
    if gps is not None:
        ifd0 += struct.pack(e + "HHII", 0x8825, 4, 1, 8 + 2 + 12 * n + 4 if ptr is None else ptr)
    out = (b"II*\x00" if e == "<" else b"MM\x00*") + struct.pack(e + "I", 8) + ifd0 + struct.pack(e + "I", 0)
    if gps is not None:  # o GPS IFD vem logo depois do IFD0
        out += struct.pack(e + "H", gps) + struct.pack(e + "HHI4s", 1, 2, 2, b"S\x00\x00\x00") * gps + bytes(4)
    return out


def exif(orient: int = 6, gps: "int | None" = 1, e: str = "<", ptr: "int | None" = None) -> bytes:
    """APP1 Exif a partir de `tiff` (o mesmo bloco, com o cabeçalho 'Exif\\0\\0')."""
    return seg(0xE1, b"Exif\x00\x00" + tiff(orient, gps, e, ptr))


def pchunk(typ: bytes, body: bytes, crc: "int | None" = None) -> bytes:
    return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", zlib.crc32(typ + body) if crc is None else crc)


def png(*extra: bytes, w: int = 1080, h: int = 1350, tail: bytes = b"") -> bytes:
    ihdr = pchunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    return PNG_SIG + ihdr + b"".join(extra) + pchunk(b"IDAT", zlib.compress(b"\x00" * (1 + 4 * w))) + pchunk(b"IEND", b"") + tail


C2PA_APP11 = seg(0xEB, b"JP\x00\x01\x00\x00\x00\x20jumb\x00\x00\x00\x0ejumdc2pa" + b"\x00" * 8)
PNG_SPECS = {"platform": "linkedin", "image": {"formats": ["png"], "max_bytes": 5242880,
              "no_crop_ratio_range": ["4:5", "1.91:1"], "recommended": [{"name": "Retrato 4:5", "width": 1080, "height": 1350}]}}


def mini(o: int) -> bytes:  # APP1 EXIF mínimo esperado, escrito à mão (não reaproveita o código do módulo)
    return seg(0xE1, b"Exif\x00\x00II*\x00\x08\x00\x00\x00\x01\x00\x12\x01\x03\x00\x01\x00\x00\x00" + bytes([o, 0, 0, 0]) + bytes(4))


APP0 = seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
CORE = (  # sobrevive byte a byte: ICC (APP2), DQT, SOF0 1x1, SOS e dados (com FF00 e EOI)
    seg(0xE2, b"ICC_PROFILE\x00\x01\x01" + bytes(range(40))) + seg(0xDB, b"\x00" + bytes(range(1, 65)))
    + seg(0xC0, b"\x08\x00\x01\x00\x01\x01\x01\x11\x00") + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00")
    + b"\x12\xff\x00\x34\xab\xcd\xff\xd9"
)
XMP = seg(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta>exif:GPSLatitude=1</x:xmpmeta>")
IPTC = seg(0xED, b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x06Fulano")
COM = seg(0xFE, b"tirada em casa")


class ImageStripTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src, self.dst = str(self.dir / "in.jpg"), str(self.dir / "out.jpg")

    def strip(self, data: bytes, **kw):
        Path(self.src).write_bytes(data)
        r = strip_gps_jpeg(self.src, self.dst, **kw)
        return r, Path(self.dst).read_bytes()

    def refuse(self, regex: str, data: "bytes | None" = None, dst: "str | None" = None, **kw) -> None:
        if data is not None:
            Path(self.src).write_bytes(data)
        antes = sorted(os.listdir(self.dir))
        with self.assertRaises(AdError) as cm:
            strip_gps_jpeg(self.src, dst or self.dst, **kw)
        self.assertRegex(cm.exception.message, regex)
        self.assertTrue(cm.exception.hint)
        self.assertEqual(sorted(os.listdir(self.dir)), antes)  # nada criado e nenhum temporário sobrando

    def test_remove_exif_gps_xmp_iptc_com_e_preserva_o_resto(self):
        data = SOI + APP0 + exif(6) + XMP + IPTC + COM + CORE
        self.assertTrue(has_gps_jpeg(data))
        r, out = self.strip(data)
        self.assertEqual(out, SOI + APP0 + mini(6) + CORE)  # APP0 e miolo idênticos; Orientation 6 preservada
        self.assertFalse(has_gps_jpeg(out))
        for lixo in (b"GPS", b"xmpmeta", b"Photoshop", b"Fulano", b"tirada em casa", b"S\x00\x00\x00"):
            self.assertNotIn(lixo, out)
        self.assertEqual(r["removed"], ["EXIF (inclui GPS)", "XMP", "IPTC", "comentário"])
        self.assertEqual((r["src"], r["dst"]), (self.src, self.dst))
        self.assertEqual((r["had_gps"], r["kept_orientation"]), (True, 6))
        self.assertEqual((r["bytes_before"], r["bytes_after"]), (len(data), len(out)))
        self.assertEqual(sorted(os.listdir(self.dir)), ["in.jpg", "out.jpg"])  # nenhum temporário sobrando
        self.assertEqual(Path(self.src).read_bytes(), data)  # o original não é tocado

    def test_orientacao_1_nao_gera_app1(self):
        r, out = self.strip(SOI + APP0 + exif(1, gps=None) + CORE)
        self.assertEqual(out, SOI + APP0 + CORE)
        self.assertNotIn(b"\xff\xe1", out)
        self.assertEqual((r["removed"], r["had_gps"], r["kept_orientation"]), (["EXIF"], False, None))

    def test_exif_sem_gps_preserva_orientacao_3(self):
        data = SOI + APP0 + exif(3, gps=None) + CORE
        self.assertFalse(has_gps_jpeg(data))
        r, out = self.strip(data)
        self.assertEqual(out, SOI + APP0 + mini(3) + CORE)
        self.assertEqual((r["removed"], r["had_gps"], r["kept_orientation"]), (["EXIF"], False, 3))

    def test_exif_big_endian_vira_minimo_little_endian(self):
        data = SOI + APP0 + exif(8, gps=1, e=">") + CORE
        self.assertTrue(has_gps_jpeg(data))
        r, out = self.strip(data)
        self.assertEqual(out, SOI + APP0 + mini(8) + CORE)
        self.assertEqual((r["had_gps"], r["kept_orientation"]), (True, 8))

    def test_exif_antes_do_app0_e_sem_app0(self):
        _, out = self.strip(SOI + exif(6) + APP0 + CORE)  # EXIF primeiro: o mínimo entra após o APP0
        self.assertEqual(out, SOI + APP0 + mini(6) + CORE)
        _, out = self.strip(SOI + exif(5) + CORE, overwrite=True)  # sem APP0: logo após o SOI
        self.assertEqual(out, SOI + mini(5) + CORE)

    def test_sem_metadados_copia_identico_inclusive_apos_eoi(self):
        data = SOI + APP0 + CORE + b"TRAILER"
        r, out = self.strip(data)
        self.assertEqual(out, data)
        self.assertEqual((r["removed"], r["had_gps"], r["kept_orientation"]), ([], False, None))

    def test_has_gps_jpeg_protege_offsets_invalidos(self):
        self.assertTrue(has_gps_jpeg(SOI + APP0 + exif(6, gps=1) + CORE))
        for ptr in (0x7FFFFFF0, 3, 52):  # além do fim, antes do cabeçalho TIFF, entrada que não cabe (TIFF tem 56 B)
            self.assertFalse(has_gps_jpeg(SOI + APP0 + exif(6, gps=1, ptr=ptr) + CORE), ptr)
        self.assertFalse(has_gps_jpeg(SOI + APP0 + exif(6, gps=0) + CORE))  # GPS IFD sem entradas
        self.assertFalse(has_gps_jpeg(SOI + APP0 + exif(6, gps=None) + CORE))
        for lixo in (b"", b"GIF89a", SOI, SOI + APP0, SOI + exif(6)[:20], b"\x89PNG\r\n\x1a\n" + b"GPS" * 9):
            self.assertFalse(has_gps_jpeg(lixo))

    def test_recusa_sobrescrita_sem_overwrite_e_aceita_com_overwrite(self):
        Path(self.dst).write_bytes(b"antigo")
        self.refuse("já existe", SOI + APP0 + exif(6) + CORE)
        self.assertEqual(Path(self.dst).read_bytes(), b"antigo")
        r, out = self.strip(SOI + APP0 + exif(6) + CORE, overwrite=True)
        self.assertEqual(out, SOI + APP0 + mini(6) + CORE)
        self.assertEqual(sorted(os.listdir(self.dir)), ["in.jpg", "out.jpg"])

    def test_recusa_origem_igual_ao_destino(self):
        data = SOI + APP0 + exif(6) + CORE
        (self.dir / "sub").mkdir()
        for dst in (self.src, os.path.join(self.dir, "sub", "..", "in.jpg")):
            self.refuse("mesmo arquivo", data, dst=dst)
            self.refuse("mesmo arquivo", data, dst=dst, overwrite=True)
            self.assertEqual(Path(self.src).read_bytes(), data)
        self.refuse("é uma pasta", dst=str(self.dir / "sub"), overwrite=True)

    def test_recusa_origem_inexistente_e_nao_jpeg(self):
        self.refuse("não encontrado")
        for data in (b"\x89PNG\r\n\x1a\n" + bytes(64), b"GIF89a" + bytes(64), b"", b"\xff"):
            self.refuse("não é um JPEG", data)

    def test_recusa_jpeg_truncado_antes_do_sos(self):
        completo = SOI + APP0 + exif(6) + CORE
        sos = completo.index(b"\xff\xda")
        for corte in (2, 3, 10, len(SOI + APP0) + 6, sos - 1, sos + 1, sos + 4):  # até dentro do cabeçalho do SOS
            self.refuse("truncado", completo[:corte])
        self.refuse("truncado", SOI + APP0 + b"\xff\xd9")  # EOI sem imagem
        self.refuse("truncado", SOI + APP0 + b"\x00\x00lixo")  # sem marcador FF onde devia haver


class PngAndC2PATests(unittest.TestCase):
    """T22: PNG com eXIf/XMP, política C2PA e despachante por assinatura."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src, self.dst = str(self.dir / "in.png"), str(self.dir / "out.png")
        self.jpg_src, self.jpg_dst = str(self.dir / "in.jpg"), str(self.dir / "out.jpg")

    def strip_png(self, data: bytes, **kw):
        Path(self.src).write_bytes(data)
        r = strip_gps_png(self.src, self.dst, **kw)
        return r, Path(self.dst).read_bytes()

    def strip_jpeg(self, data: bytes, **kw):
        Path(self.jpg_src).write_bytes(data)
        r = strip_gps_jpeg(self.jpg_src, self.jpg_dst, **kw)
        return r, Path(self.jpg_dst).read_bytes()

    def test_png_remove_exif_texto_e_preserva_criticos_byte_a_byte(self):
        dupla = tiff(orient=6, gps=1)  # mesmo bloco TIFF do JPEG: ponteiro 0x8825 para o IFD GPS
        gps = pchunk(b"eXIf", dupla)
        xmp = pchunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<x:xmpmeta>GPSLatitude=1</x:xmpmeta>")
        texto = pchunk(b"tEXt", b"Software\x00GIMP 2.10")
        densidade = pchunk(b"pHYs", struct.pack(">IIB", 2835, 2835, 1))  # não é metadado identificador: fica
        c2pa = pchunk(b"caBX", b"jumb....c2pa")
        data = png(gps, xmp, texto, densidade, c2pa, tail=b"TRAILER")  # sobra depois do IEND não é copiada
        r, out = self.strip_png(data)
        ihdr = pchunk(b"IHDR", struct.pack(">IIBBBBB", 1080, 1350, 8, 6, 0, 0, 0))
        esperado = PNG_SIG + ihdr + densidade + c2pa + pchunk(b"IDAT", zlib.compress(b"\x00" * (1 + 4 * 1080))) + pchunk(b"IEND", b"")
        self.assertEqual(out, esperado)  # caBX preservado por padrão; CRC dos chunks mantidos não muda
        meta = imagecheck.inspect_bytes(out, "out.png")["metadata"]
        self.assertEqual((meta["exif_present"], meta["exif_gps"], meta["png_text_keys"]), (False, False, []))
        self.assertEqual(r["removed"], ["EXIF (inclui GPS)", "XMP", "texto (tEXt/iTXt/zTXt)"])
        self.assertEqual((r["had_gps"], r["kept_orientation"]), (True, None))
        self.assertEqual((r["bytes_before"], r["bytes_after"]), (len(data), len(out)))
        self.assertEqual(r["c2pa"], {"present": True, "action": "preservado"})

    def test_png_drop_c2pa_remove_o_cabx(self):
        c2pa = pchunk(b"caBX", b"jumb....c2pa")
        r, out = self.strip_png(png(c2pa), drop_c2pa=True)
        self.assertNotIn(b"caBX", out)
        self.assertEqual(r["c2pa"], {"present": True, "action": "removido"})
        self.assertIn("C2PA", r["removed"])
        r, _ = self.strip_png(png(), overwrite=True)  # sem manifesto
        self.assertEqual(r["c2pa"], {"present": False, "action": "ausente"})

    def test_jpeg_drop_c2pa_preserva_por_padrao(self):
        data = SOI + APP0 + C2PA_APP11 + exif(6) + CORE
        r, out = self.strip_jpeg(data)  # APP11/JUMBF intacto sem a flag
        self.assertIn(C2PA_APP11, out)
        self.assertEqual(r["c2pa"], {"present": True, "action": "preservado"})
        r, out = self.strip_jpeg(data, drop_c2pa=True, overwrite=True)
        self.assertNotIn(C2PA_APP11, out)
        self.assertNotIn(b"jumb", out)
        self.assertEqual((r["c2pa"], r["removed"]), ({"present": True, "action": "removido"}, ["EXIF (inclui GPS)", "C2PA"]))
        r, _ = self.strip_jpeg(SOI + APP0 + CORE, overwrite=True)
        self.assertEqual(r["c2pa"], {"present": False, "action": "ausente"})

    def test_png_com_gps_reprova_e_reaprova_depois_do_strip(self):
        Path(self.src).write_bytes(png(pchunk(b"eXIf", tiff(orient=6, gps=1))))
        antes = imagecheck.check_file(self.src, PNG_SPECS)
        self.assertEqual((antes["verdict"], [c["id"] for c in antes["checks"] if c["severity"] == "error"]),
                         ("reprovado", ["privacy.exif_gps"]))
        strip_gps_png(self.src, self.dst)
        depois = imagecheck.check_file(self.dst, PNG_SPECS)
        self.assertEqual((depois["verdict"], depois["metadata"]["exif_present"]), ("aprovado", False))

    def test_despachante_escolhe_pelo_conteudo(self):
        jpeg = SOI + APP0 + exif(6) + CORE
        Path(self.src).write_bytes(jpeg)
        self.assertEqual(strip_gps(self.src, self.dst)["kept_orientation"], 6)
        self.assertEqual(Path(self.dst).read_bytes(), SOI + APP0 + mini(6) + CORE)
        png_com_gps = png(pchunk(b"eXIf", tiff(gps=1)))
        Path(self.src).write_bytes(png_com_gps)
        r = strip_gps(self.src, self.dst, overwrite=True)
        self.assertTrue(r["had_gps"])
        self.assertNotIn(b"eXIf", Path(self.dst).read_bytes())

    def test_recusa_heic_avif_webp_com_a_mesma_instrucao(self):
        casos = ((b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + bytes(16), "HEIC"),
                 (b"\x00\x00\x00\x18ftypavif\x00\x00\x00\x00mif1avif" + bytes(16), "AVIF"),
                 (b"RIFF\x24\x00\x00\x00WEBPVP8 " + bytes(20), "WebP"))
        for data, nome in casos:
            with self.subTest(formato=nome):
                Path(self.src).write_bytes(data)
                antes = sorted(os.listdir(self.dir))
                with self.assertRaises(AdError) as cm:
                    strip_gps(self.src, self.dst)
                self.assertIn(nome, cm.exception.message)
                self.assertIn("exporte como JPEG ou PNG e rode de novo", cm.exception.hint)
                self.assertEqual(sorted(os.listdir(self.dir)), antes)
        self.assertEqual(imagecheck._strip_hint("webp").count("exporte como JPEG ou PNG"), 1)
        self.assertIn("strip-gps", imagecheck._strip_hint("png"))

    def test_recusa_png_truncado_ou_corrompido(self):
        bom = png()
        Path(self.src).write_bytes(bom[:-12])  # sem IEND
        with self.assertRaisesRegex(AdError, "truncado"):
            strip_gps_png(self.src, self.dst)
        ruim = bytearray(png())
        ruim[-1] ^= 0xFF  # CRC do IEND errado
        Path(self.src).write_bytes(bytes(ruim))
        with self.assertRaisesRegex(AdError, "corrompido"):
            strip_gps_png(self.src, self.dst)
        self.assertFalse(Path(self.dst).exists())


if __name__ == "__main__":
    unittest.main()
