"""Ponta a ponta: executa `python scripts/ad.py ...` como processo real (UTF-8, códigos de saída, erros claros, sem segredos)."""

import argparse
import contextlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AD = str(ROOT / "scripts" / "ad.py")
sys.path.insert(0, str(ROOT / "scripts"))
FAKEKEY = "sk-or-" + "v1-" + "0123456789abcdef" * 4
GOOD = "Cortei a latência p99 da nossa API de 200ms para 84ms. Não usei cache.\n\nO problema: toda requisição abria uma conexão nova com o Postgres. Perdi duas semanas culpando o ORM.\n\nCriei o índice (migration 0042), subi o pool de 10 para 40 e medi por 48h. O p99 caiu 58%.\n\nLimitação: o índice custa 600MB de disco e atrasa o INSERT em ~7%."
BAD = "No cenário atual de desenvolvimento, é fundamental notar que a jornada não é apenas sobre código, é sobre soluções robustas.\n\nVamos mergulhar nisso. Aqui vai a verdade: alavancar o potencial é crucial.\n\nDeixe isso assentar.\n\nComente \"QUERO\"! #IA #Tech #Dev #Code"


def ad(*args, stdin=None, env_extra=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("OPENROUTER_API_KEY", None)
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, AD, *args], input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env, timeout=60)
    return r.returncode, r.stdout, r.stderr


def png(w, h):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def jpeg_without_gps():
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00"
    sos = b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x00"
    return b"\xff\xd8" + app0 + sof + sos + b"\xff\xd9"


class BasicTests(unittest.TestCase):
    def test_every_subcommand_help_runs(self):
        """Todo `--help` é formatado com %-formatting do argparse: um `%` solto estoura ValueError."""
        import argparse
        import contextlib
        import io

        from adlib import cli  # noqa: PLC0415

        parser = cli.build_parser()
        sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            for name in sorted(sub.choices):
                code = cli.main([name, "--help"])
                self.assertEqual(code, 0, f"ad.py {name} --help falhou")
        self.assertIn("usage:", out.getvalue())

    def test_version_and_help(self):
        code, out, _ = ad("--version")
        self.assertEqual(code, 0)
        self.assertIn("ad-agent-skill", out)
        code, out, _ = ad("--help")
        self.assertEqual(code, 0)
        for cmd in ("lint", "where", "expect", "image-check", "compliance", "checklist"):
            self.assertIn(cmd, out)

    def test_doctor_passes(self):
        code, out, err = ad("doctor")
        self.assertEqual(code, 0, out + err)
        self.assertIn("data/kb.json", out)
        self.assertNotIn("FALHOU", out)

    def test_unknown_platform_is_a_clean_error(self):
        code, out, err = ad("limits", "myspace")
        self.assertEqual(code, 2)
        self.assertRegex(err, r"^Erro: .+ — Solução: .+")
        self.assertNotIn("Traceback", err)

    def test_stdout_is_utf8(self):
        code, out, _ = ad("limits", "linkedin")
        self.assertEqual(code, 0)
        self.assertIn("Evidência", out)


class LintCliTests(unittest.TestCase):
    def test_exit_codes_and_json(self):
        code, out, _ = ad("lint", "--text", GOOD, "--platform", "linkedin", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "aprovado")
        self.assertEqual(len(data["checklist"]), 10)
        code, out, _ = ad("lint", "--text", BAD, "--platform", "linkedin")
        self.assertEqual(code, 1)
        self.assertIn("REPROVADO", out)

    def test_reads_stdin_and_files(self):
        code, out, _ = ad("lint", "-", "--platform", "linkedin", "--min-severity", "warn", stdin=GOOD)
        self.assertEqual(code, 0)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "post.txt")
            f.write_text(GOOD, encoding="utf-8")
            code, out, _ = ad("lint", str(f), "--platform", "x")
            self.assertIn("LINT · x", out)

    def test_missing_file_and_empty_input(self):
        code, _, err = ad("lint", "nao-existe.txt")
        self.assertNotEqual(code, 0)
        self.assertIn("Erro:", err)
        self.assertIn("Solução:", err)
        code, _, err = ad("lint", "--text", "   ")
        self.assertNotEqual(code, 0)
        self.assertIn("Erro:", err)

    def test_secrets_are_not_echoed(self):
        code, out, err = ad("lint", "--text", f"Meu script: export OPENROUTER_API_KEY={FAKEKEY} e rode.", "--platform", "linkedin", "--json")
        self.assertEqual(code, 1)
        self.assertNotIn(FAKEKEY, out + err)
        self.assertNotIn("0123456789abcdef0123456789abcdef", out + err)

    def test_blueprint_flag(self):
        code, out, _ = ad("lint", "--text", GOOD, "--platform", "linkedin", "--blueprint", "benchmark", "--min-severity", "warn")
        self.assertIn("blueprint.benchmark", out)

    def test_fold_and_checklist(self):
        code, out, _ = ad("fold", "--text", GOOD, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["mobile_text"]), 140)
        code, out, _ = ad("checklist", "7")
        self.assertEqual(code, 0)
        self.assertIn("Higiene de hashtags e links", out)
        code, out, _ = ad("checklist", "--json")
        self.assertEqual(len(json.loads(out)), 10)


class KnowledgeCliTests(unittest.TestCase):
    def test_limits_for_every_platform(self):
        for plat in ("linkedin", "x", "threads", "bluesky", "hn", "reddit", "all"):
            code, out, _ = ad("limits", plat)
            self.assertEqual(code, 0, plat)
            self.assertIn("Evidência", out)

    def test_limits_values_are_the_verified_ones(self):
        _, out, _ = ad("limits", "bluesky")
        self.assertIn("2000000", out)
        _, out, _ = ad("limits", "threads")
        self.assertIn("500", out)
        _, out, _ = ad("limits", "linkedin")
        self.assertIn("3000", out)

    def test_kb_commands(self):
        code, out, _ = ad("kb", "search", "hashtags linkedin")
        self.assertEqual(code, 0)
        self.assertIn("Valor:", out)
        _, out, _ = ad("kb", "search", "x", "--json")  # consulta curta ainda funciona
        code, out, _ = ad("kb", "show", "li.limit.post-3000")
        self.assertEqual(code, 0)
        self.assertIn("3.000", out)
        code, out, _ = ad("kb", "show", "id.que.nao.existe")
        self.assertNotEqual(code, 0)
        code, out, _ = ad("kb", "corrections")
        self.assertEqual(code, 0)
        self.assertIn("CORRIGIDA", out)
        code, out, _ = ad("kb", "list", "--topic", "limits", "--limit", "5")
        self.assertEqual(code, 0)
        code, out, _ = ad("kb", "topics")
        self.assertEqual(code, 0)

    def test_stale_detection(self):
        code, out, _ = ad("kb", "stale", "--today", "2026-12-03")
        self.assertEqual(code, 0)
        self.assertIn("Nenhum item vencido", out)
        code, out, _ = ad("kb", "stale", "--today", "2030-01-01")
        self.assertIn("Itens a reverificar", out)

    def test_compliance_carries_the_legal_disclaimer(self):
        code, out, _ = ad("compliance")
        self.assertEqual(code, 0)
        self.assertIn("NÃO é aconselhamento jurídico", out)
        for area in ("publicidade", "lgpd", "imagem", "ia", "plataformas"):
            code, out, _ = ad("compliance", "--area", area)
            self.assertEqual(code, 0, area)
        code, _, err = ad("compliance", "--area", "xyz")
        self.assertEqual(code, 2)

    def test_rules_listing(self):
        code, out, _ = ad("rules")
        self.assertEqual(code, 0)
        for rid in ("ai.accumulation", "lex.blacklist", "hashtags.count", "secrets.leak"):
            self.assertIn(rid, out)


class PlanningCliTests(unittest.TestCase):
    def test_where_and_expect(self):
        code, out, _ = ad("where", "--type", "oss-library", "--goal", "adoption", "--geo", "BR", "--has", "public_repo,demo_no_signup", "--hours", "4", "--budget", "0")
        self.assertEqual(code, 0)
        self.assertIn("ONDE PUBLICAR", out)
        self.assertIn("não é promessa de resultado", out)
        code, out, _ = ad("where", "--type", "oss-library", "--json")
        self.assertTrue(json.loads(out)["ranked"])
        code, out, _ = ad("expect", "--list")
        self.assertEqual(code, 0)
        code, out, _ = ad("expect", "--channel", "show-hn")
        self.assertIn("NÃO prometa", out)
        code, out, _ = ad("blueprint", "show-hn")
        self.assertIn("Exemplos reais verificados", out)

    def test_invalid_profile_values(self):
        code, _, err = ad("where", "--type", "unicorn")
        self.assertEqual(code, 2)
        self.assertIn("Solução:", err)


class ImageCliTests(unittest.TestCase):
    def test_image_prompt_and_capture(self):
        code, out, _ = ad("image-prompt", "--type", "cover", "--platform", "x", "--title", "t", "--text", "p99 caiu 58%")
        self.assertEqual(code, 0)
        self.assertIn("PROMPT", out)
        code, out, _ = ad("capture")
        self.assertIn("person-photo", out)
        code, out, _ = ad("capture", "product-screenshot")
        self.assertIn("opaco", out.lower())

    def test_capture_writes_tape(self):
        with tempfile.TemporaryDirectory() as d:
            out_path = str(Path(d, "demo.tape"))
            code, out, _ = ad("capture", "terminal-demo", "--commands", "git clone x; ./run", "--out", out_path)
            self.assertEqual(code, 0)
            self.assertIn("Output demo.gif", Path(out_path).read_text(encoding="utf-8"))

    def test_image_check_png(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "capa.png")
            f.write_bytes(png(4, 5))
            code, out, _ = ad("image-check", str(f), "--platform", "linkedin", "--json", "--alt", "Gráfico de barras: latência p99 caiu de 200 ms para 84 ms")
            data = json.loads(out)
            self.assertEqual(data["kind"], "png")
            self.assertEqual(data["ratio"], "4:5")
            self.assertIn(data["verdict"], ("aprovado", "ajustar"))
            self.assertEqual(code, 0)

    def test_image_check_errors(self):
        code, _, err = ad("image-check", "nao-existe.png")
        self.assertNotEqual(code, 0)
        self.assertRegex(err, r"Erro: .+ — Solução: .+")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "lixo.png")
            f.write_bytes(b"isto nao e uma imagem de verdade")
            code, _, err = ad("image-check", str(f))
            self.assertNotEqual(code, 0)
            self.assertIn("Erro:", err)

    def test_bluesky_byte_limit_is_decimal(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "grande.png")
            raw = png(2, 2)
            f.write_bytes(raw + b"\x00" * (2_100_000 - len(raw)))  # >2.000.000 bytes decimais, <2 MiB
            code, out, _ = ad("image-check", str(f), "--platform", "bluesky", "--json")
            data = json.loads(out)
            sizes = [c for c in data["checks"] if c["id"] == "size.max_bytes"]
            self.assertTrue(sizes)
            self.assertEqual(sizes[0]["severity"], "error")

    def test_strip_gps_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "a.jpg"), Path(d, "b.jpg")
            src.write_bytes(jpeg_without_gps())
            code, out, _ = ad("strip-gps", str(src), str(dst))
            self.assertEqual(code, 0, out)
            code, _, err = ad("strip-gps", str(src), str(dst))
            self.assertNotEqual(code, 0)
            self.assertIn("Erro:", err)
            code, _, _ = ad("strip-gps", str(src), str(dst), "--overwrite")
            self.assertEqual(code, 0)

    def test_generate_dry_run_never_leaks_the_key(self):
        code, out, err = ad("generate", "--prompt", "flat card", "--platform", "linkedin", "--dry-run", env_extra={"OPENROUTER_API_KEY": FAKEKEY})
        self.assertEqual(code, 0)
        self.assertIn("DRY-RUN", out)
        self.assertNotIn(FAKEKEY, out + err)

    def test_generate_blocks_photorealistic_prompts(self):
        code, _, err = ad("generate", "--prompt", "photorealistic portrait of a developer", "--dry-run")
        self.assertNotEqual(code, 0)
        self.assertIn("--allow-photoreal", err)


class RegressionCliTests(unittest.TestCase):
    """Entradas inválidas devem virar 'Erro: ... — Solução: ...' com exit 2, nunca traceback."""

    def assert_clean_error(self, *argv, code=2):
        rc, out, err = ad(*argv)
        self.assertEqual(rc, code, (argv, out, err))
        self.assertRegex(err, r"^Erro: .+ — Solução: .+", argv)
        self.assertNotIn("Traceback", err)

    def test_invalid_inputs_are_clean_errors(self):
        self.assert_clean_error("kb", "stale", "--today", "banana")
        self.assert_clean_error("checklist", "0")
        self.assert_clean_error("checklist", "11")
        self.assert_clean_error("image-prompt", "--type", "cover", "--platform", "x", "--title", "t", "--text", "a", "--palette", ",")
        self.assert_clean_error("expect", "--impressions", "inf", "--ctr", "0.01", "--signup-rate", "0.05")
        self.assert_clean_error("expect", "--impressions", "nan", "--ctr", "0.01", "--signup-rate", "0.05")
        self.assert_clean_error("expect", "--impressions", "-1000", "--ctr", "0.01", "--signup-rate", "0.05")
        self.assert_clean_error("capture", "terminal-demo", "--commands", ";;", "--out", os.path.join(tempfile.gettempdir(), "ad-vazio.tape"))
        self.assert_clean_error("capture", "product-screenshot", "--platform", "banana")
        self.assert_clean_error("where", "--has", "banana")
        self.assert_clean_error("where", "--followers", "=5")

    def test_where_with_wrongly_typed_json_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            for i, body in enumerate(("[]", '{"followers": {"linkedin": "abc"}}', '{"hours_per_week": "muitas"}', '{"assets": 5}', '{"constraints": ["flying"]}')):
                f = Path(d, f"p{i}.json")
                f.write_text(body, encoding="utf-8")
                self.assert_clean_error("where", "--profile", str(f))

    def test_skill_md_funnel_example_runs_without_paid_rate(self):
        rc, out, _ = ad("expect", "--impressions", "20000", "--ctr", "0.01", "--signup-rate", "0.05")
        self.assertEqual(rc, 0)
        self.assertIn("FUNIL", out)

    def test_strip_gps_hint_names_the_cli_flag(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "a.jpg"), Path(d, "b.jpg")
            src.write_bytes(jpeg_without_gps())
            self.assertEqual(ad("strip-gps", str(src), str(dst))[0], 0)
            _, _, err = ad("strip-gps", str(src), str(dst))
            self.assertIn("--overwrite", err)

    def test_bluesky_accepts_gif_as_video_upload(self):
        gif = b"GIF89a" + struct.pack("<HH", 4, 5) + b"\x80\x00\x00" + b"\x00\x00\x00\xff\xff\xff" + b"\x2c\x00\x00\x00\x00\x04\x00\x05\x00\x00\x02\x02\x44\x01\x00\x3b"
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "a.gif")
            f.write_bytes(gif)
            rc, out, err = ad("image-check", str(f), "--platform", "bluesky", "--json")
            data = json.loads(out)
            self.assertFalse([c for c in data["checks"] if c["id"] == "format.accepted" and c["severity"] == "error"], out)


class SimulationFixesTests(unittest.TestCase):
    """Achados das simulações de usuário: placeholders, senha em URL e o fluxo image-prompt → generate."""

    def test_unfilled_placeholders_fail_the_lint(self):
        rc, out, _ = ad("lint", "--text", "[PREENCHER: número real] em [PREENCHER: unidade]. Cortei o p99 de 200ms para 84ms.", "--platform", "linkedin", "--json")
        data = json.loads(out)
        self.assertEqual(rc, 1)
        self.assertIn("draft.placeholder", {f["id"] for f in data["findings"]})

    def test_connection_url_with_password_is_a_secret_and_is_masked(self):
        rc, out, err = ad("lint", "--text", "Rode: pgcrate apply --url postgres://marina:fakepass123@db.interno:5432/app e veja o p99 cair.", "--platform", "linkedin", "--json")
        self.assertEqual(rc, 1)
        self.assertIn("secrets.leak", {f["id"] for f in json.loads(out)["findings"]})
        self.assertNotIn("fakepass123", out + err)

    def test_image_prompt_output_is_accepted_by_generate(self):
        for fam in ("generic", "gpt-image", "gemini"):
            rc, out, _ = ad("image-prompt", "--type", "stat-card", "--platform", "linkedin", "--title", "Latência", "--text", "-58%", "--model-family", fam, "--json")
            self.assertEqual(rc, 0)
            with tempfile.TemporaryDirectory() as d:
                f = Path(d, "p.txt")
                f.write_text(json.loads(out)["prompt"], encoding="utf-8")
                rc, gout, gerr = ad("generate", "--prompt-file", str(f), "--platform", "linkedin", "--dry-run")
                self.assertEqual(rc, 0, (fam, gout, gerr))


class NoSecretsAnywhereTests(unittest.TestCase):
    def test_no_command_prints_a_key_even_with_one_in_the_environment(self):
        for argv in (("doctor",), ("limits", "all"), ("kb", "corrections"), ("compliance",), ("checklist",)):
            code, out, err = ad(*argv, env_extra={"OPENROUTER_API_KEY": FAKEKEY})
            self.assertIsNone(re.search(r"sk-or-v1-[0-9a-f]{16,}", out + err), argv)

    def test_secret_matrix_every_subcommand_and_text_option(self):
        """T31: matriz comando × argumento — nenhum subcomando ecoa uma chave passada em texto."""
        from adlib import cli  # noqa: PLC0415

        value = "ab12" * 12  # 48 caracteres, montados em tempo de execução
        key = "sk-or-" + "v1-" + value
        parser = cli.build_parser()
        subs = {name: sp for name, sp in next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices.items()}
        sentinel = object()
        old_key = os.environ.pop("OPENROUTER_API_KEY", sentinel)
        job = tempfile.TemporaryDirectory()
        combos = 0
        leaks = []
        written = []

        def run(argv):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    cli.main(argv)
                except SystemExit:  # argparse pode encerrar antes de o comando rodar
                    pass
            return out.getvalue() + err.getvalue()

        try:
            for name, sub in sorted(subs.items()):
                positionals = [a.dest for a in sub._actions if not a.option_strings and a.nargs in (None, "?")]
                base = [os.path.join(job.name, "nao-existe-" + key) if d in ("file", "src", "dst") else "x" for d in positionals]
                options = [a.option_strings[0] for a in sub._actions if a.option_strings and isinstance(a, argparse._StoreAction)]
                for opt in options:
                    val = os.path.join(job.name, key + ".txt") if opt in ("--out", "--profile", "--prompt-file") else key
                    text = run([name, *base, opt, val])
                    combos += 1
                    if key in text or value in text or "ab12ab12ab12" in text:
                        leaks.append((name, opt, text[:120]))
                for i, dest in enumerate(positionals):
                    argv = [name, *base]
                    argv[1 + i] = os.path.join(job.name, "nao-existe-" + key) if dest in ("file", "src", "dst") else key
                    text = run(argv)
                    combos += 1
                    if key in text or value in text or "ab12ab12ab12" in text:
                        leaks.append((name, dest, text[:120]))
            # `kb` tem um segundo nível de subcomandos (search/show/stale/...): cada um é uma combinação
            kb_subs = {n: p for n, p in next(a for a in subs["kb"]._actions if isinstance(a, argparse._SubParsersAction)).choices.items()}
            for kb_name, kb_sub in sorted(kb_subs.items()):
                kb_pos = [a.dest for a in kb_sub._actions if not a.option_strings and a.nargs in (None, "?")]
                for opt in [a.option_strings[0] for a in kb_sub._actions if a.option_strings and isinstance(a, argparse._StoreAction)]:
                    text = run(["kb", kb_name, *kb_pos, opt, key])
                    combos += 1
                    if key in text or value in text or "ab12ab12ab12" in text:
                        leaks.append(("kb " + kb_name, opt, text[:120]))
                for i, dest in enumerate(kb_pos):
                    argv = ["kb", kb_name, *kb_pos]
                    argv[2 + i] = key
                    text = run(argv)
                    combos += 1
                    if key in text or value in text or "ab12ab12ab12" in text:
                        leaks.append(("kb " + kb_name, dest, text[:120]))
            # o segredo também pode vir no meio de um texto maior
            for name, opt in (("lint", "--text"), ("lint", "--alt"), ("image-prompt", "--title"), ("image-prompt", "--palette"), ("capture", "--commands"),
                              ("capture", "--setup"), ("where", "--has"), ("image-check", "--alt"), ("strip-gps", "--dst"), ("generate", "--model")):
                text = run([name, opt, "prefixo " + key + " sufixo"])
                combos += 1
                if key in text or value in text or "ab12ab12ab12" in text:
                    leaks.append((name, opt + " (embutido)", text[:120]))
            for path in Path(job.name).rglob("*"):
                if path.is_file():
                    body = path.read_text(encoding="utf-8", errors="replace")
                    if key in body or value in body:
                        written.append(path.name)
        finally:
            job.cleanup()
            if old_key is not sentinel:
                os.environ["OPENROUTER_API_KEY"] = old_key  # type: ignore[assignment]
        self.assertGreaterEqual(combos, 80, f"a matriz precisa de ≥80 combinações (tem {combos})")
        self.assertEqual(leaks, [], json.dumps(leaks, ensure_ascii=False, indent=1))
        self.assertEqual(written, [], "segredo vazou para arquivo gerado")


class BrazilianNumberArgsTests(unittest.TestCase):
    """T04: os argumentos numéricos aceitam o formato brasileiro que a documentação usa."""

    def test_where_followers_with_thousands_separator(self):
        rc, out, _ = ad("where", "--type", "oss-library", "--goal", "adoption", "--followers", "linkedin=3.200", "--json")
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(out)["profile"]["followers"]["linkedin"], 3200)

    def test_where_budget_with_thousands_separator(self):
        rc, out, _ = ad("where", "--type", "b2b-saas", "--goal", "leads", "--budget", "1.500", "--json")
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(out)["profile"]["budget_usd_month"], 1500)

    def test_expect_ctr_percent_comma_and_dot_agree(self):
        rows = []
        for ctr in ("1%", "0,01", "0.01"):
            rc, out, _ = ad("expect", "--channel", "linkedin-posts", "--followers", "900", "--impressions", "20.000", "--ctr", ctr, "--json")
            self.assertEqual(rc, 0, out)
            rows.append(json.loads(out)["funnel"]["rows"][0]["ctr"])
        self.assertEqual(rows, [0.01, 0.01, 0.01])

    def test_ambiguous_int_is_a_clean_error(self):
        # em taxa o ponto é decimal (1.5 é válido, ainda que fora de 0–1); em inteiro/moeda é ambíguo
        for argv in (("where", "--followers", "linkedin=1.5"), ("where", "--budget", "1.5"), ("expect", "--impressions", "1.5")):
            rc, out, err = ad(*argv)
            self.assertEqual(rc, 2, (argv, out, err))
            self.assertRegex(err, r"^Erro: .+ — Solução: .+", argv)
            self.assertNotIn("Traceback", err)


class CliCosmeticsTests(unittest.TestCase):
    """T03: oito defeitos de texto/saída, um teste de regressão por item (aqui os que vivem no cli.py)."""

    def test_checklist_marks_are_words_not_brackets_x(self):
        rc, out, _ = ad("lint", "--text", BAD, "--platform", "linkedin")
        self.assertEqual(rc, 1)
        self.assertIn("[falhou]", out)
        self.assertNotIn("[x] ", out)

    def test_checklist_is_not_printed_for_comment_title_and_alt(self):
        for kind, text in (("comment", "Comentário curto sobre o índice composto no Postgres 16."), ("title", "Migrei o feed sem downtime"),
                           ("alt", "Gráfico de barras: p99 caiu de 200 ms para 84 ms")):
            rc, out, _ = ad("lint", "--text", text, "--platform", "linkedin", "--kind", kind)
            self.assertEqual(rc, 0, (kind, out))
            self.assertIn(f"Checklist de post não se aplica a {kind}", out, kind)
            self.assertNotIn("Checklist pré-publicação (10 pontos)", out, kind)

    def test_min_severity_reports_what_it_hid(self):
        rc, out, _ = ad("lint", "--text", BAD, "--platform", "linkedin", "--min-severity", "error")
        self.assertEqual(rc, 1)
        self.assertRegex(out, r"\(\d+ achado\(s\) de severidade menor oculto\(s\)")
        rc, out, _ = ad("lint", "--text", "Cortei a latência p99 de 200ms para 84ms com um índice composto no Postgres 16.", "--platform", "linkedin", "--min-severity", "error")
        self.assertEqual(rc, 0)
        self.assertIn("Nenhum achado nesta severidade.", out)
        self.assertNotIn("Nenhum achado.", out)

    def test_invalid_choice_is_a_portuguese_error(self):
        for argv, expected in ((("lint", "--text", "x y z", "--kind", "banana"), "kind inválido: banana"),
                               (("lint", "--text", "x y z", "--lang", "klingon"), "lang inválido: klingon"),
                               (("lint", "--text", "x y z", "--min-severity", "fatal"), "min-severity inválido: fatal")):
            rc, out, err = ad(*argv)
            self.assertEqual(rc, 2, (argv, out, err))
            self.assertIn(expected, err)
            self.assertNotIn("invalid choice", err)
            self.assertRegex(err, r"^Erro: .+ — Solução: .+")

    def test_strip_gps_does_not_print_none_orientation(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "a.jpg"), Path(d, "b.jpg")
            src.write_bytes(jpeg_without_gps())
            rc, out, err = ad("strip-gps", str(src), str(dst))
            self.assertEqual(rc, 0, out + err)
            self.assertNotIn("None", out)
            self.assertNotIn("orientação mantida", out)

    def test_limits_has_no_empty_media_block(self):
        for plat in ("linkedin", "reddit", "x", "threads", "bluesky"):
            rc, out, _ = ad("limits", plat)
            self.assertEqual(rc, 0)
            self.assertNotRegex(out, r"(?m)^\s+(image|gif|document|video|alt_text):\s*$", plat)


class InputEncodingTests(unittest.TestCase):
    """T05: UTF-16/BOM lido, cp1252 com aviso, binário recusado (antes viravam lixo aprovado)."""

    def test_utf16_file_is_linted_normally(self):
        text = "Cortei a latência p99 de 200ms para 84ms com um índice composto no Postgres 16."
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "post.txt")
            f.write_bytes(text.encode("utf-16"))
            rc, out, err = ad("lint", str(f), "--platform", "linkedin")
            self.assertEqual(rc, 0, out + err)
            self.assertNotIn("\x00", out)
            self.assertIn("LINT", out)
            self.assertIn("VEREDITO: APROVADO", out)

    def test_cp1252_is_read_with_a_warning(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "post.txt")
            f.write_bytes("Cobranças em atraso revisadas pelo financeiro.".encode("cp1252"))
            rc, out, err = ad("lint", str(f))
            self.assertEqual(rc, 0, out + err)
            self.assertIn("cp1252", err)
            self.assertIn("Cobranças", out)

    def test_binary_file_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "capa.png")
            f.write_bytes(png(4, 4))
            rc, out, err = ad("lint", str(f))
            self.assertEqual(rc, 2, out + err)
            self.assertRegex(err, r"^Erro: .+ — Solução: .+")
            self.assertIn("image-check", err)

    def test_utf16_profile_json_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "perfil.json")
            f.write_bytes(json.dumps({"type": "oss-library", "goals": ["adoption"]}).encode("utf-16"))
            rc, out, err = ad("where", "--profile", str(f), "--json")
            self.assertEqual(rc, 0, out + err)


if __name__ == "__main__":
    unittest.main()
