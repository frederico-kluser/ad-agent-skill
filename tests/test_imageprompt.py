"""`image-prompt`, `capture` e `generate`: prompts não fotorrealistas, trava, .tape do VHS e geração sem rede/sem gastar."""

import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, imageprompt, kb  # noqa: E402
from adlib import openrouter  # noqa: E402
from adlib.errors import AdError  # noqa: E402

FAKEKEY = "sk-or-" + "v1-" + "0123456789abcdef" * 2
TYPES = ("diagram", "code-card", "cover", "carousel-slide", "stat-card")
FAMILIES = ("generic", "gpt-image", "gemini", "flux", "recraft")


class PromptTests(unittest.TestCase):
    def test_every_type_and_family_builds(self):
        for t in TYPES:
            for f in FAMILIES:
                r = imageprompt.build_prompt(t, "linkedin", "Latência p99", ["p99 caiu 58%"], "#0B1220,#2F6BFF,#8AA4FF,#F5F7FA", "dark", f)
                self.assertIn('"p99 caiu 58%"', r["prompt"], (t, f))
                self.assertIn("4:5", r["prompt"], (t, f))
                self.assertIn("#2F6BFF", r["prompt"], (t, f))
                self.assertTrue(r["alt_text_draft"] and r["post_generation_checklist"], (t, f))
                self.assertNotIn("{", r["prompt"], f"placeholder não preenchido em {t}/{f}")

    def test_negative_mode_per_family(self):
        explicit = imageprompt.build_prompt("cover", "x", "t", ["a"], None, "dark", "gpt-image")
        positive = imageprompt.build_prompt("cover", "x", "t", ["a"], None, "dark", "gemini")
        self.assertIn("Exclude:", explicit["prompt"])
        self.assertNotIn("Exclude:", positive["prompt"])
        self.assertEqual(positive["negative_mode"], "positive-only")

    def test_platform_ratios(self):
        self.assertIn("16:9", imageprompt.build_prompt("cover", "x", "t", ["a"], None, "dark", "generic")["prompt"])
        self.assertIn("4:5", imageprompt.build_prompt("cover", "threads", "t", ["a"], None, "dark", "generic")["prompt"])
        with self.assertRaises(AdError):
            imageprompt.build_prompt("cover", "hn", "t", ["a"], None, "dark", "generic")

    def test_invalid_inputs(self):
        for args in (("nao-existe", "linkedin", "t", [], None, "dark", "generic"), ("cover", "linkedin", "t", [], "azul", "dark", "generic"),
                     ("cover", "linkedin", "t", [], None, "dark", "midjourney"), ("cover", "linkedin", "t", [], "#12345", "dark", "generic")):
            with self.assertRaises(AdError):
                imageprompt.build_prompt(*args)

    def test_too_much_text_warns(self):
        r = imageprompt.build_prompt("diagram", "linkedin", "t", [f"rótulo {i}" for i in range(8)] + ["uma frase muito longa que passa do limite de palavras permitido"], None, "dark", "generic")
        self.assertTrue(any("modelos erram" in w or "palavras" in w for w in r["warnings"]))

    def test_no_text_leaves_negative_space(self):
        r = imageprompt.build_prompt("cover", "linkedin", "t", [], None, "dark", "generic")
        self.assertIn("negative space", r["prompt"])

    def test_default_palette_has_hex_colors(self):
        r = imageprompt.build_prompt("cover", "linkedin", "t", ["a"], None, "light", "generic")
        self.assertRegex(r["prompt"], r"#[0-9A-Fa-f]{6}")


class PhotorealGuardTests(unittest.TestCase):
    def test_detects_photorealistic_requests(self):
        for text in ("photorealistic portrait of a developer at a desk", "uma foto realista do fundador", "stock photo of a team", "a programmer sitting at a futuristic office",
                     "hacker in a hoodie typing", "glowing AI brain", "product shot of the app"):
            self.assertTrue(imageprompt.photoreal_hits(text), text)

    def test_does_not_fire_on_flat_design_prompts(self):
        for text in ('flat vector card with the text "p99 caiu 58%" on a navy background', "diagrama de arquitetura com setas e caixas", "capa tipográfica com o título do post"):
            self.assertEqual(imageprompt.photoreal_hits(text), [], text)

    def test_warning_is_attached_to_the_prompt(self):
        r = imageprompt.build_prompt("cover", "x", "a programmer sitting at a futuristic office, photorealistic", ["p99"], None, "dark", "generic")
        self.assertTrue(any("fotorrealista" in w.lower() or "fotorrealistas" in w.lower() for w in r["warnings"]))


class CaptureTests(unittest.TestCase):
    def test_every_capture_guide_is_complete(self):
        guides = kb.load("assets")["capture"]
        self.assertEqual(set(guides), {"product-screenshot", "ui-recording", "terminal-demo", "code-screenshot", "diagram", "person-photo", "whiteboard-photo", "chart", "carousel"})
        for name, g in guides.items():
            self.assertTrue(g["steps"] and g["checks"] and g["label"], name)

    def test_person_photo_covers_consent_and_gps(self):
        g = kb.load("assets")["capture"]["person-photo"]
        blob = json.dumps(g, ensure_ascii=False).lower()
        for word in ("consentimento", "lgpd", "gps", "strip-gps", "não é aconselhamento jurídico"):
            self.assertIn(word, blob)

    def test_redaction_uses_opaque_rectangles(self):
        blob = json.dumps(kb.load("assets")["capture"]["product-screenshot"], ensure_ascii=False).lower()
        self.assertIn("opaco", blob)
        self.assertIn("blur", blob)

    def test_tape_generation(self):
        tape = imageprompt._tape("demo", ["git clone https://github.com/a/b", 'echo "oi"'], "linkedin", "Bench")
        for token in ("Output demo.mp4", "Output demo.gif", "Set FontSize", "Set Width 1080", "Set Height 1350", "Hide", "Show", "Type ", "Enter", "Sleep "):
            self.assertIn(token, tape)
        self.assertIn('Type "echo \\"oi\\""', tape)
        self.assertLess(tape.index("Output demo.gif"), tape.index("Set FontSize"))  # Set/Output no topo
        self.assertLess(tape.index("Hide"), tape.index("Show"))

    def test_capture_cli_writes_tape_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "sub", "demo.tape")
            ns = SimpleNamespace(kind="terminal-demo", platform="linkedin", commands="a; b", title="t", out=out, json=True)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(imageprompt.run_capture_cli(ns), 0)
            body = Path(out).read_text(encoding="utf-8")
            self.assertTrue(body.startswith("# t"))
            self.assertEqual(body.count('Type "'), 3)  # prep (clear) + 2 comandos

    def test_unknown_capture_kind(self):
        with self.assertRaises(AdError):
            imageprompt.run_capture_cli(SimpleNamespace(kind="holograma", platform="linkedin", commands=None, title=None, out=None, json=False))


class GenerateTests(unittest.TestCase):
    def ns(self, **kw):
        base = dict(prompt="flat card", prompt_file=None, model=None, platform="linkedin", aspect_ratio=None, resolution=None, quality=None, n=1, out="out/x.png",
                    dry_run=True, allow_photoreal=False, overwrite=False, list_models=False, account=False, json=False)
        base.update(kw)
        return SimpleNamespace(**base)

    def test_dry_run_needs_no_network_and_hides_the_key(self):
        with mock.patch.object(openrouter, "load_api_key", return_value=(FAKEKEY, "env")), mock.patch.object(openrouter, "list_image_models", side_effect=AssertionError("rede!")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(imageprompt.run_generate_cli(self.ns()), 0)
        out = buf.getvalue()
        self.assertIn("DRY-RUN", out)
        self.assertIn("aspect_ratio", out)
        self.assertNotIn(FAKEKEY, out)
        self.assertNotIn("0123456789abcdef", out)

    def test_photorealistic_prompt_is_blocked_unless_allowed(self):
        with self.assertRaises(AdError) as cm:
            imageprompt.run_generate_cli(self.ns(prompt="photorealistic portrait of a developer at a desk"))
        self.assertIn("--allow-photoreal", cm.exception.hint)
        with mock.patch.object(openrouter, "load_api_key", return_value=(None, "ausente")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(imageprompt.run_generate_cli(self.ns(prompt="photorealistic portrait of a developer at a desk", allow_photoreal=True)), 0)

    def test_empty_prompt(self):
        with self.assertRaises(AdError):
            imageprompt.run_generate_cli(self.ns(prompt="  "))

    def test_unsupported_parameter_is_caught_before_posting(self):
        models = [{"id": "google/gemini-3.1-flash-image", "name": "g", "supported_parameters": ["aspect_ratio", "n", "resolution"]}]
        with mock.patch.object(openrouter, "load_api_key", return_value=(FAKEKEY, "env")), mock.patch.object(openrouter, "list_image_models", return_value=models), \
                mock.patch.object(openrouter, "generate_image", side_effect=AssertionError("não deveria gerar")):
            with self.assertRaises(AdError) as cm:
                imageprompt.run_generate_cli(self.ns(dry_run=False, quality="high"))
        self.assertIn("quality", cm.exception.message)

    def test_unknown_model_is_caught_before_posting(self):
        with mock.patch.object(openrouter, "load_api_key", return_value=(FAKEKEY, "env")), mock.patch.object(openrouter, "list_image_models", return_value=[]):
            with self.assertRaises(AdError):
                imageprompt.run_generate_cli(self.ns(dry_run=False, model="x/nao-existe"))

    def test_successful_generation_is_checked_against_the_platform(self):
        models = [{"id": "google/gemini-3.1-flash-image", "name": "g", "supported_parameters": ["aspect_ratio", "n", "resolution"]}]
        with tempfile.TemporaryDirectory() as d:
            png = Path(d, "x.png")
            import struct
            import zlib

            def chunk(t, data):
                c = struct.pack(">I", len(data)) + t + data
                return c + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)

            png.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1080, 1350, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\x00" + b"\x00\x00\x00" * 1080) * 1) + chunk(b"IEND", b""))
            fake = {"ok": True, "model": "google/gemini-3.1-flash-image", "files": [{"path": str(png), "bytes": png.stat().st_size, "media_type": "image/png", "width": 1080, "height": 1350}],
                    "cost": 0.0672, "usage": {}, "created": 1, "notes": [], "attempts": 1}
            with mock.patch.object(openrouter, "load_api_key", return_value=(FAKEKEY, "env")), mock.patch.object(openrouter, "list_image_models", return_value=models), \
                    mock.patch.object(openrouter, "generate_image", return_value=fake) as gen:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    code = imageprompt.run_generate_cli(self.ns(dry_run=False, json=True))
            self.assertEqual(code, 0)
            self.assertEqual(gen.call_args.kwargs["aspect_ratio"], "4:5")
            out = json.loads(buf.getvalue())
            self.assertEqual(out["cost"], 0.0672)
            self.assertIn("image_check", out)


class RegressionTests(unittest.TestCase):
    NEGATION = re.compile(r"\b(no|not|without|never|avoid|don't|exclude)\b", re.IGNORECASE)

    def test_positive_only_families_have_no_negations_in_the_prompt(self):
        for fam in ("gemini", "flux", "recraft"):
            for t in TYPES:
                for texts in (["p99 caiu 58%"], []):
                    r = imageprompt.build_prompt(t, "linkedin", "Latência p99", texts, None, "dark", fam)
                    self.assertIsNone(self.NEGATION.search(r["prompt"]), f"{fam}/{t}: {self.NEGATION.search(r['prompt'])}")

    def test_explicit_families_still_declare_exclusions(self):
        r = imageprompt.build_prompt("cover", "linkedin", "t", ["a"], None, "dark", "gpt-image")
        self.assertIn("Exclude:", r["prompt"])
        self.assertIn("no gradients", r["prompt"])

    def test_carousel_slide_follows_the_selected_platform(self):
        for plat, ratio in (("x", "16:9"), ("threads", "4:5"), ("reddit", "4:3")):
            r = imageprompt.build_prompt("carousel-slide", plat, "Passo 1", ["Meça antes"], None, "dark", "generic")
            self.assertIn(ratio, r["prompt"])
            self.assertNotIn("LinkedIn", r["prompt"] if plat != "linkedin" else "")
            self.assertNotIn("vertical", r["prompt"])

    def test_empty_palette_is_a_clean_error(self):
        for bad in (",", " , ,"):
            with self.assertRaises(AdError):
                imageprompt.build_prompt("cover", "linkedin", "t", ["a"], bad, "dark", "generic")

    def test_capture_rejects_bad_platform_and_empty_commands(self):
        with self.assertRaises(AdError):
            imageprompt.run_capture_cli(SimpleNamespace(kind="product-screenshot", platform="banana", commands=None, title=None, out=None, json=False))
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "x.tape")
            with self.assertRaises(AdError):
                imageprompt.run_capture_cli(SimpleNamespace(kind="terminal-demo", platform="linkedin", commands=";;", title=None, out=out, json=False))
            self.assertFalse(os.path.exists(out))

    def test_generate_without_a_key_fails_with_code_4_before_any_network_call(self):
        ns = SimpleNamespace(prompt="flat card", prompt_file=None, model=None, platform="linkedin", aspect_ratio=None, resolution=None, quality=None, n=1, out="out/x.png",
                             dry_run=False, allow_photoreal=False, overwrite=False, list_models=False, account=False, json=False)
        with mock.patch.object(openrouter, "load_api_key", return_value=(None, "ausente")), mock.patch.object(openrouter, "list_image_models", side_effect=AssertionError("rede!")):
            with self.assertRaises(AdError) as cm:
                imageprompt.run_generate_cli(ns)
        self.assertEqual(cm.exception.code, 4)
        self.assertIn("--dry-run", cm.exception.hint)
        ns.account, ns.dry_run = True, False
        with mock.patch.object(openrouter, "load_api_key", return_value=(None, "ausente")):
            with self.assertRaises(AdError) as cm:
                imageprompt.run_generate_cli(ns)
        self.assertEqual(cm.exception.code, 4)


class CliSurfaceTests(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_image_prompt_command_accepts_values_starting_with_a_dash(self):
        code, out = self.run_cli(["image-prompt", "--type", "stat-card", "--platform", "x", "--title", "Latência p99", "--text", "-58%"])
        self.assertEqual(code, 0)
        self.assertIn('"-58%"', out)

    def test_no_secret_shaped_text_in_output(self):
        code, out = self.run_cli(["image-prompt", "--type", "cover", "--platform", "linkedin", "--title", "t", "--text", "a", "--json"])
        self.assertEqual(code, 0)
        self.assertIsNone(re.search(r"sk-or-v1-[0-9a-f]{16,}", out))


if __name__ == "__main__":
    unittest.main()
