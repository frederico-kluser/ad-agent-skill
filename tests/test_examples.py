"""Os arquivos de examples/ são exemplos fictícios: os bons aprovam, o ruim reprova, os perfis rodam e o instalador copia tudo."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AD = str(ROOT / "scripts" / "ad.py")
EX = ROOT / "examples"


def ad(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("OPENROUTER_API_KEY", None)
    r = subprocess.run([sys.executable, AD, *args], capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env, timeout=60)
    return r.returncode, r.stdout, r.stderr


class ExampleFilesTests(unittest.TestCase):
    def test_good_posts_pass_and_slop_fails(self):
        for name in ("post-good-pt.txt", "post-good-en.txt"):
            code, out, _ = ad("lint", str(EX / name), "--platform", "linkedin", "--json")
            data = json.loads(out)
            self.assertEqual(code, 0, name)
            self.assertEqual(data["verdict"], "aprovado", name)
            self.assertEqual(data["counts"]["error"] + data["counts"]["warn"], 0, name)
        code, out, _ = ad("lint", str(EX / "post-slop-pt.txt"), "--platform", "linkedin", "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        ids = {f["id"] for f in data["findings"]}
        for rid in ("ai.accumulation", "format.chatbot_residue", "cta.engagement_bait", "hashtags.count"):
            self.assertIn(rid, ids)

    def test_show_hn_format_example_has_no_ready_title(self):
        """T70: o exemplo é o FORMATO (a skill não escreve título de HN); nada de título pronto."""
        text = (EX / "show-hn-format.txt").read_text(encoding="utf-8")
        self.assertIn("Show HN: <Nome>", text)
        self.assertIn("FORMATO", text)
        self.assertFalse((EX / "show-hn-title.txt").exists(), "o título pronto saiu dos exemplos")

    def test_every_profile_runs_and_gets_a_sensible_plan(self):
        for name, must_top, must_not in (("profile-oss-br.json", "hn-show", "linkedin-ads"), ("profile-b2b-saas.json", "linkedin-posts", "reddit-brdev"),
                                          ("profile-consultancy.json", "linkedin-posts", "linkedin-ads"),
                                          ("profile-solo-dev-en.json", "x-posts", "reddit-brdev"),
                                          ("profile-data-consultancy.json", "linkedin-posts", "linkedin-ads"),
                                          ("profile-b2c-app.json", "product-hunt", "reddit-brdev"),
                                          ("profile-youtube-channel.json", "youtube", "linkedin-ads"),
                                          ("profile-company-brand.json", "linkedin-pagina-empresa", "reddit-brdev")):
            code, out, err = ad("where", "--profile", str(EX / name), "--json")
            self.assertEqual(code, 0, (name, err))
            r = json.loads(out)
            ranked = {x["id"]: x for x in r["ranked"]}
            self.assertIn(ranked[must_top]["tier"], ("principal", "secundario"), name)
            self.assertNotIn(must_not, [x["id"] for x in r["ranked"] if x["tier"] in ("principal", "secundario")], name)

    def test_examples_are_labelled_fictional(self):
        text = (EX / "README.md").read_text(encoding="utf-8")
        self.assertIn("fictícios", text)
        self.assertIn("show-hn-format.txt", text)
        self.assertNotIn("show-hn-title.txt", text)

    def test_consultancy_profile_excludes_paid_channels(self):
        _, out, _ = ad("where", "--profile", str(EX / "profile-consultancy.json"), "--json")
        self.assertNotIn("linkedin-ads", {x["id"] for x in json.loads(out)["ranked"]})

    def test_installer_copies_everything_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as root:
            for expected_ok in (True, True):
                r = subprocess.run([sys.executable, str(ROOT / "scripts" / "install.py"), "--root", root], capture_output=True, text=True, encoding="utf-8", timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(json.loads(r.stdout)["ok"])
            dst = Path(root, "ad-agent-skill")
            for rel in ("SKILL.md", "scripts/ad.py", "data/kb.json", "references/escrita.md", "examples/README.md", "assets/profile.example.json", "LICENSE"):
                self.assertTrue((dst / rel).exists(), rel)
            self.assertFalse((dst / "tests").exists())
            r = subprocess.run([sys.executable, str(dst / "scripts" / "ad.py"), "doctor"], capture_output=True, text=True, encoding="utf-8", timeout=60,
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
