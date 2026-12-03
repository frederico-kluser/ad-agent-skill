"""Todo comando `python scripts/ad.py ...` documentado no README.md, no SKILL.md e em docs/ deve rodar (exit 0 ou 1) em um diretório com os arquivos de exemplo.

Pega a deriva entre a documentação e o código (ex.: um exemplo que exige um parâmetro que a doc não menciona).
Confere também o fluxo de instalação descrito no README (cópia para uma raiz temporária, sem sobrescrever)."""

import json
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AD = str(ROOT / "scripts" / "ad.py")
DOCS = ("README.md", "SKILL.md", "docs/ARQUITETURA.md", "docs/COMO-VERIFICAR.md")
NETWORK = ("generate", "install.py")  # exigem rede/chave ou instalam fora do repositório
GOOD = "Cortei a latência p99 da nossa API de 200ms para 84ms. Não usei cache.\n\nO problema: cada requisição abria uma conexão nova com o Postgres. Perdi duas semanas culpando o ORM.\n\nCriei o índice (migration 0042), subi o pool de 10 para 40 e medi por 48h. O p99 caiu 58%.\n\nLimitação: o índice custa 600MB de disco e atrasa o INSERT em ~7%."


def png(w, h):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def jpeg():
    return b"\xff\xd8" + b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00" + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x00" + b"\xff\xd9"


def documented_commands() -> list[tuple[str, str]]:
    """(arquivo, linha de comando) para cada `python scripts/ad.py ...` em blocos de código ou trechos inline, sem placeholders."""
    found = []
    for doc in DOCS:
        text = (ROOT / doc).read_text(encoding="utf-8")
        candidates = _code_lines(text)
        candidates += re.findall(r"`(python3? scripts/ad\.py[^`\n]+)`", text)
        for line in candidates:
            line = line.strip()
            if not re.match(r"python3? scripts/ad\.py ", line):
                continue
            if any(tok in line for tok in ("<", "[", "…", "...", "|")) or any(f" {n} " in line + " " for n in NETWORK):
                continue
            found.append((doc, line))
    return sorted(set(found))


def _code_lines(text: str) -> list[str]:
    """Linhas dentro de cercas ```, emparelhadas em ordem (linguagem da cerca não importa).

    Um regex de bloco com linguagem opcional desalinha as cercas quando um bloco ```python precede um ```bash:
    a cerca de abertura de um vira o "fim" do outro e as linhas do meio somem do teste."""
    inside, lines = False, []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            inside = not inside
            continue
        if inside:
            lines.append(line)
    return lines


class DocumentedCommandsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "rascunho.txt").write_text(GOOD, encoding="utf-8")
        (d / "perfil.json").write_text((ROOT / "assets" / "profile.example.json").read_text(encoding="utf-8"), encoding="utf-8")
        (d / "capa.png").write_bytes(png(4, 5))
        (d / "foto.jpg").write_bytes(jpeg())
        (d / "p.txt").write_text("flat card", encoding="utf-8")
        cls.dir = str(d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_enough_commands_are_documented(self):
        self.assertGreaterEqual(len(documented_commands()), 15)

    def test_every_documented_command_runs(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("OPENROUTER_API_KEY", None)
        failures = []
        for doc, line in documented_commands():
            argv = shlex.split(line, comments=True)
            argv = [sys.executable, AD] + argv[2:]
            r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", cwd=self.dir, env=env, timeout=60)
            if r.returncode not in (0, 1):
                failures.append((doc, line, r.returncode, (r.stderr or r.stdout)[:200]))
            self.assertNotIn("Traceback", r.stderr, line)
        self.assertEqual(failures, [], json.dumps(failures, ensure_ascii=False, indent=1))


def _install(root: Path, *extra: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("OPENROUTER_API_KEY", None)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "install.py"), "--root", str(root), *extra],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)


class InstallFlowTests(unittest.TestCase):
    """T83: a instalação por cópia do README funciona numa raiz temporária e nunca sobrescreve o que existe."""

    def test_dry_run_then_copy_install_and_doctor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            destination = root / "ad-agent-skill"

            dry = _install(root, "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stderr)
            estado = json.loads(dry.stdout)
            self.assertEqual(estado["state"], "would_install")
            self.assertEqual(estado["destination"], str(destination))
            self.assertEqual(estado["file_count"], len(estado["files"]))
            self.assertIn("SKILL.md", estado["files"])
            self.assertFalse(destination.exists(), "o --dry-run não pode gravar")

            real = _install(root)
            self.assertEqual(real.returncode, 0, real.stderr)
            self.assertEqual(json.loads(real.stdout)["state"], "installed")
            self.assertTrue((destination / "SKILL.md").is_file())
            self.assertTrue((destination / "scripts" / "ad.py").is_file())
            self.assertFalse((destination / "docs").exists(), "docs/ é documentação de desenvolvimento, não vai na cópia")
            self.assertFalse((destination / "tests").exists(), "tests/ não vai na cópia")

            again = _install(root)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertEqual(json.loads(again.stdout)["state"], "unchanged")

            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            env.pop("OPENROUTER_API_KEY", None)
            doctor = subprocess.run([sys.executable, str(destination / "scripts" / "ad.py"), "doctor"],
                                    capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
            self.assertEqual(doctor.returncode, 0, doctor.stderr)
            self.assertNotIn("FALHOU", doctor.stdout)


if __name__ == "__main__":
    unittest.main()
