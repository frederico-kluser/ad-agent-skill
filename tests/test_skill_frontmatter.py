"""O frontmatter do SKILL.md precisa ser YAML válido — senão o cliente ignora a skill em silêncio.

O caso real (03/12/2026): a `description` tinha `imagem: prompt…` (dois-pontos + espaço) e Claude Code, Codex,
DSH e OpenCode não carregavam a skill. Um valor plano só pode ter `: ` se estiver entre aspas.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_skill  # noqa: E402


def frontmatter_errors(text: str) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / check_skill.NAME
        root.mkdir()
        (root / "SKILL.md").write_text(text, encoding="utf-8")
        errors: list[str] = []
        check_skill.check_frontmatter(root, errors)
        return errors


class FrontmatterYamlTests(unittest.TestCase):
    def test_unquoted_colon_space_is_rejected(self):
        text = "---\nname: ad-agent-skill\ndescription: Faz X e coordena a imagem: prompt não realista. Use para Y.\n---\n\n# Corpo\n"
        errors = frontmatter_errors(text)
        self.assertTrue(any("quebra YAML" in e for e in errors), errors)

    def test_quoted_value_is_accepted(self):
        text = "---\nname: ad-agent-skill\ndescription: 'Faz X e coordena a imagem: prompt não realista. Use para Y.'\n---\n\n# Corpo\n"
        errors = frontmatter_errors(text)
        self.assertFalse(any("quebra YAML" in e for e in errors), errors)

    def test_real_skill_frontmatter_is_yaml_safe(self):
        errors = []
        check_skill.check_frontmatter(ROOT, errors)
        self.assertFalse(any("quebra YAML" in e for e in errors), errors)
        # e o restante da validação do frontmatter também passa
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
