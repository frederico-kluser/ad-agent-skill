"""`expect`: faixas honestas com base e confiança, funil com aritmética exata e erros claros."""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, expect, kb  # noqa: E402
from adlib.errors import AdError  # noqa: E402

CONF = {"alta", "moderada", "baixa", "muito-baixa"}


class CampaignDataTests(unittest.TestCase):
    def test_every_campaign_is_complete_and_honest(self):
        kb_ids = {i["id"] for i in kb.load("kb")["items"]}
        for cid, c in expect.campaigns().items():
            d = expect.describe(cid)
            self.assertTrue(d["label"] and d["metrics"] and d["caveats"] and d["measure"] and d["do_not_promise"], cid)
            for m in d["metrics"]:
                self.assertIn(m["confidence"], CONF, cid)
                self.assertTrue(m["basis"], f"{cid}: métrica sem base")
                for k in m["kb"]:
                    self.assertIn(k, kb_ids, cid)

    def test_organic_campaigns_never_promise_results(self):
        for cid in ("show-hn", "product-hunt", "linkedin-posts", "x-posts"):
            promised = " ".join(expect.describe(cid)["do_not_promise"]).lower()
            self.assertTrue(promised, cid)

    def test_show_hn_numbers_match_the_verified_kb(self):
        text = json.dumps(expect.describe("show-hn"), ensure_ascii=False)
        for needle in ("mediana 2 pontos", "121 em 24 h", "189 em 48 h", "289 em 7 dias", "509 estrelas"):
            self.assertIn(needle, text)
        self.assertNotIn("milhares de estrelas garantidas", text)

    def test_vendor_ranges_are_labelled_low_confidence(self):
        for m in expect.describe("x-ads")["metrics"]:
            if "CPM" in m["label"]:
                self.assertEqual(m["confidence"], "muito-baixa")

    def test_principles_state_the_core_rules(self):
        text = " ".join(p["text"] for p in expect.principles()).lower()
        self.assertIn("alcance não é cliente", text)
        self.assertIn("estrela não é usuário", text)

    def test_by_followers_bands_are_contiguous(self):
        bands = expect.describe("linkedin-posts")["bands"] if False else expect.campaigns()["linkedin-posts"]["by_followers"]
        for a, b in zip(bands, bands[1:]):
            self.assertEqual(a["max"] + 1, b["min"])
        self.assertEqual(bands[0]["min"], 0)

    def test_band_lookup_by_followers(self):
        self.assertIn("148", expect.describe("linkedin-posts", 300)["band"]["text"])
        self.assertIn("1.216", expect.describe("linkedin-posts", 12000)["band"]["text"])
        self.assertTrue(expect.describe("linkedin-posts")["followers_needed"])

    def test_unknown_campaign(self):
        with self.assertRaises(AdError) as cm:
            expect.describe("nao-existe")
        self.assertIn("--list", cm.exception.hint)


class FunnelTests(unittest.TestCase):
    def test_exact_arithmetic_from_user_rates(self):
        f = expect.funnel(20000, 0.01, 0.05, 0.02)
        for row in f["rows"]:
            self.assertEqual(row["clicks"], 200.0)
            self.assertEqual(row["signups"], 10.0)
            self.assertEqual(row["paying"], 0.2)
        self.assertEqual(f["used_defaults"], [])

    def test_default_signup_range_only_for_signup_rate(self):
        f = expect.funnel(10000, 0.02, None, 0.1)
        self.assertEqual(f["used_defaults"], ["signup_rate"])
        low, base, high = f["rows"]
        self.assertLess(low["signups"], base["signups"])
        self.assertLess(base["signups"], high["signups"])
        self.assertAlmostEqual(base["signups"], 10000 * 0.02 * 0.02, places=2)
        self.assertIn("ilustrativas", f["note"])

    def test_missing_ctr_asks_the_user(self):
        with self.assertRaises(AdError) as cm:
            expect.funnel(10000, None, 0.05, 0.02)
        self.assertIn("--ctr", cm.exception.message)
        self.assertIn("--", cm.exception.hint)

    def test_paid_rate_is_optional_and_stops_at_signups(self):
        f = expect.funnel(20000, 0.01, 0.05, None)
        for row in f["rows"]:
            self.assertEqual(row["signups"], 10.0)
            self.assertIsNone(row["paying"])
            self.assertIsNone(row["paid_rate"])

    def test_invalid_impressions_are_rejected(self):
        for bad in (float("inf"), float("nan"), -1000, True, "muitas"):
            with self.assertRaises(AdError):
                expect.funnel(bad, 0.01, 0.05, 0.02)

    def test_out_of_range_rate_is_rejected(self):
        for bad in (1.5, -0.1):
            with self.assertRaises(AdError):
                expect.funnel(1000, bad, 0.05, 0.02)


class ExpectCliTests(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_list_includes_principles(self):
        code, out = self.run_cli(["expect", "--list"])
        self.assertEqual(code, 0)
        self.assertIn("show-hn", out)
        self.assertIn("Alcance não é cliente", out)

    def test_channel_output_has_base_and_do_not_promise(self):
        code, out = self.run_cli(["expect", "--channel", "show-hn"])
        self.assertEqual(code, 0)
        self.assertIn("Base:", out)
        self.assertIn("NÃO prometa", out)
        self.assertIn("Como medir", out)

    def test_funnel_json(self):
        code, out = self.run_cli(["expect", "--impressions", "20000", "--ctr", "0.01", "--signup-rate", "0.05", "--paid-rate", "0.02", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["funnel"]["rows"]), 3)

    def test_followers_flag_selects_a_band(self):
        code, out = self.run_cli(["expect", "--channel", "linkedin-posts", "--followers", "3000"])
        self.assertEqual(code, 0)
        self.assertIn("Com 3000 seguidores", out)


if __name__ == "__main__":
    unittest.main()
