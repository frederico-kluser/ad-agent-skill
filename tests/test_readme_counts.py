"""T02: os números do README vêm dos dados, não da memória de quem escreveu.

Se um número digitado no README divergir de `ad.py kb stats --json`, este teste falha — e o README
precisa ser corrigido (ou os dados, se a contagem estiver errada)."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AD = str(ROOT / "scripts" / "ad.py")
README = ROOT / "README.md"


def pt_int(text: str) -> int:
    """'1.242' → 1242 (ponto é milhar no texto brasileiro do README)."""
    return int(text.replace(".", ""))


def stats() -> dict:
    r = subprocess.run([sys.executable, AD, "kb", "stats", "--json"], capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"ad.py kb stats falhou: {r.stderr}")
    return json.loads(r.stdout)


class ReadmeCountsTests(unittest.TestCase):
    """Cada número do README aponta para um campo de `kb stats --json`."""

    @classmethod
    def setUpClass(cls):
        cls.readme = README.read_text(encoding="utf-8")
        cls.stats = stats()

    def assert_readme_number(self, pattern: str, expected: int, what: str) -> None:
        m = re.search(pattern, self.readme)
        self.assertIsNotNone(m, f"README não cita mais {what} (padrão: {pattern!r}); atualize o texto e este teste")
        got = pt_int(m.group(1))
        self.assertEqual(got, expected, f"{what}: README diz {got}, os dados dizem {expected} (rode: ad.py kb stats)")

    def test_item_and_source_totals(self):
        self.assert_readme_number(r"(\d[\d.]*) itens\*\* verificados", self.stats["items"], "o total de itens")
        self.assert_readme_number(r"(\d[\d.]*) fontes\*\*", self.stats["sources"]["total"], "o total de fontes")

    def test_sources_by_tier_and_reading_depth(self):
        self.assert_readme_number(r"(\d[\d.]*) de nível A", self.stats["sources"]["by_tier"]["A"], "as fontes de nível A")
        self.assert_readme_number(r"(\d[\d.]*) foram lidas por trechos", self.stats["sources"]["read"]["trechos"], "as fontes lidas por trechos")
        self.assert_readme_number(r"(\d[\d.]*) na íntegra", self.stats["sources"]["read"]["integral"], "as fontes lidas na íntegra")

    def test_manual_verdicts(self):
        verdicts = self.stats["items_by_manual_verdict"]
        self.assert_readme_number(r"(\d[\d.]*) afirmações corrigidas", verdicts["corrigida"], "as afirmações corrigidas")
        self.assert_readme_number(r"(\d[\d.]*) refutadas", verdicts["refutada"], "as afirmações refutadas")
        self.assert_readme_number(r"(\d[\d.]*) parcialmente confirmadas", verdicts["parcial"], "as parcialmente confirmadas")
        self.assert_readme_number(r"(\d[\d.]*) que \*\*não", verdicts["nao-verificavel"], "as não verificáveis")

    def test_manual_coverage(self):
        self.assert_readme_number(r"(\d[\d.]*) unidades substantivas", self.stats["coverage"]["expected_lines"], "as unidades do manual de origem")

    def test_kb_stats_documents_itself(self):
        self.assertIn("kb stats", self.readme, "README deve listar o comando que gera estes números")
        for field in ("items", "items_by_type", "items_by_confidence", "items_by_manual_verdict", "sources", "coverage"):
            self.assertIn(field, self.stats)


if __name__ == "__main__":
    unittest.main()
