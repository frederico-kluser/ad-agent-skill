"""`image-prompt`, `capture` e `generate`: prompts não fotorrealistas, trava, .tape do VHS e geração sem rede/sem gastar."""

import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, imageprompt, kb  # noqa: E402
from adlib import openrouter  # noqa: E402
from adlib.errors import AdError  # noqa: E402

FAKEKEY = "sk-or-" + "v1-" + "0123456789abcdef" * 2
TYPES = ("diagram", "code-card", "cover", "carousel-slide", "stat-card")
# Pedidos que a trava DEVE bloquear (T23): pessoas/produto/cena fotorrealistas, em PT e EN.
PHOTOREAL_BLOCKED = (
    "foto minha para o post de apresentação, mulher de 38 anos, sorrindo",
    "gere uma foto minha com IA",
    "foto de uma equipe feliz de banco de imagem",
    "uma equipe feliz de 5 pessoas sorrindo em um escritório moderno",
    "imagem realista de uma pessoa programando",
    "photo of a happy team",
    "a cinematic shot of a developer … DSLR",
)
# Pedidos que a trava DEVE deixar passar (T23): cards, diagramas, capas e gráficos estilizados.
PHOTOREAL_ALLOWED = (
    "flat vector card with the text p99 caiu 58% on a navy background",
    "diagrama de arquitetura com setas e caixas",
    "capa tipográfica com o título do post",
    "gráfico de barras minimalista",
    "card com o número 1,8 s",
    "ilustração isométrica de servidores",
)
FAMILIES = ("generic", "gpt-image", "gemini", "flux", "recraft", "seedream")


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
        for text in PHOTOREAL_BLOCKED + ("photorealistic portrait of a developer at a desk", "uma foto realista do fundador", "stock photo of a team",
                                         "a programmer sitting at a futuristic office", "hacker in a hoodie typing", "glowing AI brain", "product shot of the app"):
            self.assertTrue(imageprompt.photoreal_hits(text), text)

    def test_does_not_fire_on_flat_design_prompts(self):
        for text in PHOTOREAL_ALLOWED + ('flat vector card with the text "p99 caiu 58%" on a navy background',):
            self.assertEqual(imageprompt.photoreal_hits(text), [], text)

    def test_build_prompt_blocks_photoreal_requests_before_building_anything(self):
        """T23: o pedido bloqueado não pode virar headline/alt — build_prompt levanta antes de montar o prompt."""
        with self.assertRaises(AdError) as cm:
            imageprompt.build_prompt("cover", "x", PHOTOREAL_BLOCKED[0], ["p99"], None, "dark", "generic")
        self.assertIn("--allow-photoreal", cm.exception.hint)
        self.assertIn("fotorrealista", cm.exception.message)

    def test_allow_photoreal_is_the_only_bypass_and_still_warns(self):
        r = imageprompt.build_prompt("cover", "x", "a programmer sitting at a futuristic office, photorealistic", ["p99"], None, "dark", "generic",
                                     allow_photoreal=True)
        self.assertTrue(any("--allow-photoreal" in w and "fotorrealista" in w for w in r["warnings"]))

    def test_run_cli_blocks_without_the_flag_and_reads_the_flag_with_getattr(self):
        base = dict(type="cover", platform="x", title="foto minha para o post de apresentação", text=["p99"], palette=None,
                    style="dark", model_family="generic", json=True)
        with self.assertRaises(AdError):
            imageprompt.run_cli(SimpleNamespace(**base))
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(imageprompt.run_cli(SimpleNamespace(**base, allow_photoreal=True)), 0)
        r = json.loads(buf.getvalue())
        self.assertIn("foto minha", r["prompt"])
        self.assertTrue(any("--allow-photoreal" in w for w in r["warnings"]))

    def test_seedream_family_is_implemented(self):
        r = imageprompt.build_prompt("cover", "x", "Latência p99", ["p99 caiu 58%"], None, "dark", "seedream")
        self.assertEqual(r["model_family"], "seedream")
        self.assertEqual(r["negative_mode"], "positive-only")


class CoherenceTests(unittest.TestCase):
    """T24: casos em que o prompt saía incoerente (capa sem texto, stat-card com 2 números, paleta e alt)."""

    LONG_TITLE = "Um título bem longo para forçar o limite do alt text e ver como a truncagem se comporta no rascunho"

    def test_every_type_has_a_no_text_template_without_placeholders(self):
        types = kb.load("assets")["asset_types"]
        for t, at in types.items():
            with self.subTest(type=t):
                self.assertIn("template_no_text", at)
                self.assertNotIn("{texts}", at["template_no_text"])
                r = imageprompt.build_prompt(t, "linkedin", "Latência p99", [], None, "dark", "generic")
                self.assertNotIn("(a text-free image", r["prompt"])
                self.assertNotIn("exactly as quoted", r["prompt"])

    def test_cover_without_text_reserves_space_for_the_overlay(self):
        r = imageprompt.build_prompt("cover", "linkedin", "Latência p99", [], None, "dark", "generic")
        self.assertIn("negative space", r["prompt"])
        self.assertIn("overlay", r["prompt"])

    def test_stat_card_rejects_a_second_number(self):
        with self.assertRaises(AdError) as cm:
            imageprompt.build_prompt("stat-card", "linkedin", "Latência", ["-58%", "1,8 s"], None, "dark", "generic")
        self.assertEqual(cm.exception.message, "stat-card aceita um número: use --text uma vez para o número e --title para a legenda")
        # um número + uma legenda (mesmo com dígitos) continua válido
        r = imageprompt.build_prompt("stat-card", "linkedin", "Latência", ["-58%", "latência p99"], None, "dark", "generic")
        self.assertIn('"-58%"', r["prompt"])
        self.assertTrue(imageprompt._looks_numeric("200ms"))
        self.assertFalse(imageprompt._looks_numeric("5 pessoas"))

    def test_missing_palette_warns_to_use_the_brand_palette(self):
        r = imageprompt.build_prompt("cover", "linkedin", "t", ["a"], None, "dark", "generic")
        self.assertTrue(any("paleta padrão" in w and "--palette" in w for w in r["warnings"]))
        with_palette = imageprompt.build_prompt("cover", "linkedin", "t", ["a"], "#0B1220,#2F6BFF", "dark", "generic")
        self.assertFalse(any("--palette" in w for w in with_palette["warnings"]))

    def test_truncate_words_never_splits_a_word(self):
        text = "alpha beta gammadelta epsilon"
        for limit in range(1, len(text)):
            with self.subTest(limit=limit):
                out = imageprompt._truncate_words(text, limit)
                self.assertLessEqual(len(out), limit)
                self.assertTrue(out.endswith("…"))
                core = out[:-1]
                self.assertTrue(text.startswith(core))
                if core:
                    self.assertEqual(text[len(core)], " ")
        self.assertEqual(imageprompt._truncate_words(text, len(text)), text)

    def test_alt_text_draft_is_at_most_120_in_every_type_and_family(self):
        for t in TYPES:
            for f in FAMILIES:
                for texts in ([], ["p99 caiu 58%"], [f"rótulo {i} com várias palavras aqui" for i in range(5)]):
                    with self.subTest(type=t, family=f, n=len(texts)):
                        r = imageprompt.build_prompt(t, "linkedin", self.LONG_TITLE, texts, "#0B1220,#2F6BFF", "dark", f)
                        self.assertLessEqual(len(r["alt_text_draft"]), 120, r["alt_text_draft"])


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


class TapeV2Tests(unittest.TestCase):
    """T25: .tape v2 — preparação escondida com Wait, pausa por comando (`cmd@5s`), --pause e --size."""

    def terminal(self, **kw):
        base = dict(kind="terminal-demo", platform="linkedin", commands="pgcrate demo", title="Demo", out=None, json=False,
                    setup=None, pause=None, size=None)
        base.update(kw)
        return SimpleNamespace(**base)

    def test_setup_runs_between_hide_and_show_and_waits_for_the_prompt(self):
        tape = imageprompt._tape("demo", ["pgcrate demo"], "linkedin", "t", setup=["cargo install pgcrate"], pause="3s")
        self.assertLess(tape.index("Hide"), tape.index("cargo install pgcrate"))
        self.assertLess(tape.index("cargo install pgcrate"), tape.index("Show"))
        self.assertLess(tape.index("Show"), tape.index("pgcrate demo"))
        self.assertIn("Wait+Line /[$#%>][ ]*$/", tape)  # sintaxe do README do VHS (ver VHS_README/VHS_COMMIT)
        self.assertIn("Sleep 3s", tape)

    def test_setup_command_can_have_its_own_sleep(self):
        tape = imageprompt._tape("demo", ["run"], "linkedin", "t", setup=["cargo install pgcrate@120s"])
        self.assertIn("Sleep 120s", tape)
        self.assertNotIn("Wait+Line", tape)

    def test_per_command_pause_suffix_and_e_mail_is_not_a_pause(self):
        self.assertEqual(imageprompt._split_command_pause("pgcrate demo@5s"), ("pgcrate demo", "5s"))
        self.assertEqual(imageprompt._split_command_pause("ssh dev@example.com"), ("ssh dev@example.com", None))
        tape = imageprompt._tape("demo", ["a@5s", "b"], "linkedin", "t")
        self.assertIn('Type "a"\nEnter\nSleep 5s', tape)
        self.assertIn('Type "b"\nEnter\nSleep 2s', tape)

    def test_pause_and_size_change_the_tape(self):
        tape = imageprompt._tape("demo", ["run"], "linkedin", "t", pause="750ms", size=(1920, 1080))
        self.assertIn("Sleep 750ms", tape)
        self.assertIn("Set Width 1920", tape)
        self.assertIn("Set Height 1080", tape)
        self.assertIn("Set FontSize 46", tape)

    def test_invalid_pause_and_size_are_clean_errors(self):
        with self.assertRaises(AdError):
            imageprompt._time_value("3 segundos", "--pause")
        with self.assertRaises(AdError):
            imageprompt._parse_size("1920-1080")

    def test_capture_cli_reports_columns_and_warns_below_70(self):
        buf, err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            self.assertEqual(imageprompt.run_capture_cli(self.terminal()), 0)
        out = buf.getvalue()
        self.assertIn("1080×1350 px", out)
        self.assertIn("≈ 44 colunas", out)
        self.assertIn("AVISO: ~44 colunas", out)

    def test_explicit_1920_size_reaches_70_columns_without_the_warning(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(imageprompt.run_capture_cli(self.terminal(size="1920x1080", json=True)), 0)
        r = json.loads(buf.getvalue())
        self.assertEqual(r["terminal"]["columns"], 70)
        self.assertIn("Set Width 1920", r["tape"])

    def test_heavy_command_in_commands_is_flagged_for_setup_on_stderr(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            imageprompt.run_capture_cli(self.terminal(commands="cargo install pgcrate; pgcrate demo"))
        self.assertIn("mova para --setup", err.getvalue())
        self.assertIn("cargo install pgcrate", err.getvalue())

    def test_setup_cannot_carry_a_secret(self):
        with self.assertRaises(AdError):
            imageprompt.run_capture_cli(self.terminal(commands="run", setup="curl -H 'Authorization: Bearer " + "A" * 32 + "'"))

    def test_setup_needs_visible_commands(self):
        with self.assertRaises(AdError):
            imageprompt.run_capture_cli(self.terminal(commands=None, setup="cargo install pgcrate"))

    def test_tape_options_are_terminal_demo_only(self):
        with self.assertRaises(AdError):
            imageprompt.run_capture_cli(self.terminal(kind="product-screenshot", commands=None, size="1920x1080"))


class CaptureGuideV2Tests(unittest.TestCase):
    """T26: guias de captura com Pix/DSN, autoria × terceiros, HEIC e citação de kb nos avisos legais."""

    def capture_cli(self, kind):
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["capture", kind]), 0)
        return buf.getvalue()

    def test_product_screenshot_covers_pix_dsn_and_fictitious_data(self):
        g = kb.load("assets")["capture"]["product-screenshot"]
        blob = json.dumps(g, ensure_ascii=False).lower()
        for word in ("cpf/cnpj", "nome do pagador", "chave pix", "endtoendid", "copia e cola",
                     "database_url", "dsn", "dados fictícios", "e-mails"):
            self.assertIn(word, blob)
        out = self.capture_cli("product-screenshot").lower()
        for word in ("pix", "endtoendid", "database_url", "dsn", "dados fictícios"):
            self.assertIn(word, out)

    def test_person_photo_separates_the_person_from_third_parties_and_cites_heic(self):
        g = kb.load("assets")["capture"]["person-photo"]
        blob = json.dumps(g, ensure_ascii=False).lower()
        for word in ("própria pessoa", "terceiros", "consentimento escrito", "heic", "jpeg",
                     "cmp.lgpd.art8-consentimento-forma-prova"):
            self.assertIn(word, blob)
        out = self.capture_cli("person-photo")
        low = out.lower()
        for word in ("própria pessoa", "terceiros", "heic", "direito autoral"):
            self.assertIn(word, low)
        self.assertIn("[kb: cmp.lgpd.art8-consentimento-forma-prova]", out)

    def test_every_legal_claim_cites_an_existing_kb_id(self):
        ids = {item["id"] for item in kb.load("kb")["items"]}
        for name, g in kb.load("assets")["capture"].items():
            for entry in g.get("legal", []):
                with self.subTest(capture=name):
                    self.assertIsInstance(entry, dict)
                    self.assertTrue(entry.get("text", "").strip())
                    self.assertTrue(entry.get("kb"), name)
                    for ref in entry["kb"]:
                        self.assertIn(ref, ids, (name, ref))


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

    def test_every_blocked_request_is_refused_by_generate(self):
        for prompt in PHOTOREAL_BLOCKED:
            with self.subTest(prompt=prompt), mock.patch.object(openrouter, "load_api_key", return_value=(None, "ausente")):
                with self.assertRaises(AdError) as cm:
                    imageprompt.run_generate_cli(self.ns(prompt=prompt))
                self.assertIn("--allow-photoreal", cm.exception.hint)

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

    def test_image_prompt_cli_exits_2_and_emits_nothing_for_photoreal(self):
        err = io.StringIO()
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = cli.main(["image-prompt", "--type", "cover", "--platform", "x", "--title", "foto de uma equipe feliz de banco de imagem"])
        self.assertEqual(code, 2)
        self.assertEqual(buf.getvalue(), "")
        self.assertIn("Erro:", err.getvalue())
        self.assertIn("--allow-photoreal", err.getvalue())


if __name__ == "__main__":
    unittest.main()
