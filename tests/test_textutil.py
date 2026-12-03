"""Testes dos utilitários de texto (contagens, sentenças, links, hashtags, idioma, legibilidade)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import textutil as tu  # noqa: E402


class CountingTests(unittest.TestCase):
    def test_utf16_counts_styled_letters_twice(self):
        self.assertEqual(tu.utf16_len("Hello"), 5)
        self.assertEqual(tu.utf16_len("\U0001d5ef\U0001d5f2\U0001d5f9\U0001d5f9\U0001d5fc"), 10)

    def test_grapheme_clusters(self):
        family = "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466"
        flag = "\U0001f1e7\U0001f1f7"
        thumbs = "\U0001f44d\U0001f3fd"
        self.assertEqual(tu.grapheme_len("a" + family + "b" + flag + "c" + thumbs + "\u00e9"), 7)
        self.assertEqual(tu.grapheme_len("e\u0301"), 1)
        self.assertEqual(tu.grapheme_len("\r\n"), 1)

    def test_x_weighted_length(self):
        self.assertEqual(tu.x_weighted_len("abc"), 3)
        self.assertEqual(tu.x_weighted_len("ol\u00e1 \U0001f600"), 6)  # emoji = 2
        url = "https://example.com/" + "a" * 80
        self.assertEqual(tu.x_weighted_len("x " + url), 2 + 23)
        self.assertEqual(tu.x_weighted_len("\u65e5\u672c"), 4)  # CJK = 2 cada


class StructureTests(unittest.TestCase):
    def test_sentences_protect_urls_decimals_abbreviations(self):
        s = "Veja https://github.com/a/b. A v1.2.3 saiu! Dr. Silva disse 3.5x mais rápido.\nOutra linha sem ponto\nFim."
        got = tu.split_sentences(s)
        self.assertEqual(len(got), 5)
        self.assertTrue(got[0].endswith("a/b."))
        self.assertTrue(got[2].startswith("Dr. Silva"))

    def test_links_and_hashtags(self):
        text = "veja github.com/a/b e https://x.com/y, também node.js e README.md #OpenSource #1 C# https://a.com/#frag"
        urls = [l["url"] for l in tu.find_links(text)]
        self.assertIn("github.com/a/b", urls)
        self.assertIn("https://x.com/y", urls)
        self.assertFalse(any("node.js" in u or "README.md" in u for u in urls))
        self.assertEqual([h["tag"] for h in tu.find_hashtags(text)], ["OpenSource"])

    def test_fold_preview(self):
        pv = tu.fold_preview("Linha 1\n\nLinha 3 " + "x" * 300)
        self.assertTrue(pv["blank_in_visible_lines"])
        self.assertEqual(len(pv["mobile_text"]), 140)
        self.assertFalse(pv["first_sentence_fits_mobile"] and False)
        self.assertTrue(pv["cut_by_chars_mobile"])

    def test_mask_secret_hides_value(self):
        m = tu.mask_secret(("sk-or-" + "v1-" + "0123456789abcdef" * 2))
        self.assertNotIn("0123456789abcdef", m)


class LanguageTests(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(tu.detect_lang("Cortei a latência de 200ms para 84ms e não precisei de cache"), "pt")
        self.assertEqual(tu.detect_lang("We cut the latency from 200ms to 84ms and did not need a cache"), "en")
        self.assertEqual(tu.detect_lang("ok"), "und")

    def test_readability_returns_band(self):
        r = tu.readability("Cortei a latência. Não usei cache. Só mudei o índice.", "pt")
        self.assertIn("flesch_pt", r)
        self.assertFalse(r["too_hard"])
        hard = ("A implementação concomitante de mecanismos transacionais heterogêneos, interdependentes e "
                "parametrizáveis acarreta consideráveis dificuldades operacionais intrínsecas ao ecossistema distribuído.")
        self.assertTrue(tu.readability(hard, "pt")["too_hard"])

    def test_sentence_stats(self):
        st = tu.sentence_stats(["a b c d", "a b c d e f g h i j k l m n o p q r s t u v w x y"])
        self.assertEqual(st["count"], 2)
        self.assertGreater(st["cv"], 0.5)


if __name__ == "__main__":
    unittest.main()
