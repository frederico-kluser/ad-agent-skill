"""`expect`: faixas honestas com base, escopo e confiança; orçamento como aritmética; funil com uma linha de resultado."""

import argparse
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


def _ns(**kw):
    """Namespace com os campos que `expect.run_cli` lê (as flags do cli.py são do integrador)."""
    base = dict(channel=None, list=False, followers=None, impressions=None, ctr=None, signup_rate=None,
                paid_rate=None, budget=None, principles=False, json=False)
    base.update(kw)
    return argparse.Namespace(**base)


class CampaignDataTests(unittest.TestCase):
    def test_every_campaign_is_complete_and_honest(self):
        kb_ids = {i["id"] for i in kb.load("kb")["items"]}
        for cid, c in expect.campaigns().items():
            d = expect.describe(cid)
            self.assertTrue(d["label"] and d["metrics"] and d["caveats"] and d["measure"] and d["do_not_promise"], cid)
            for m in d["metrics"]:
                self.assertIn(m["confidence"], CONF, cid)
                self.assertTrue(m["basis"], f"{cid}: métrica sem base")
                self.assertIn(m["basis_scope"], expect.BASIS_SCOPES, f"{cid}: métrica sem escopo honesto")
                for k in m["kb"]:
                    self.assertIn(k, kb_ids, cid)

    def test_every_metric_and_follower_band_carries_a_basis_scope(self):
        """T42: cada faixa leva `basis_scope` (escopo global ou 'sem base verificada')."""
        for cid, c in expect.campaigns().items():
            for m in c["metrics"]:
                self.assertIn(m.get("basis_scope"), expect.BASIS_SCOPES, cid)
            for b in c.get("by_followers", []):
                self.assertIn(b.get("basis_scope"), expect.BASIS_SCOPES, cid)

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
        bands = expect.campaigns()["linkedin-posts"]["by_followers"]
        for a, b in zip(bands, bands[1:]):
            self.assertEqual(a["max"] + 1, b["min"])
        self.assertEqual(bands[0]["min"], 0)

    def test_the_small_linkedin_band_has_no_verified_basis(self):
        """T42: 'LinkedIn pequeno' é estimativa de fornecedor nível D — o escopo diz isso."""
        band = expect.describe("linkedin-posts", 300)["band"]
        self.assertEqual(band["basis_scope"], expect.NO_BASIS)

    def test_band_lookup_by_followers(self):
        self.assertIn("148", expect.describe("linkedin-posts", 300)["band"]["text"])
        self.assertIn("1.216", expect.describe("linkedin-posts", 12000)["band"]["text"])
        self.assertTrue(expect.describe("linkedin-posts")["followers_needed"])

    def test_linkedin_cpl_cites_the_median_of_376_and_flags_the_weak_range(self):
        """T42/TD-EXP-01: a métrica não pode continuar vendendo US$ 75–300 como se fosse a base."""
        text = json.dumps(expect.describe("linkedin-ads"), ensure_ascii=False)
        self.assertIn("376", text)
        self.assertIn("fonte mais fraca", text)
        self.assertIn("paid.linkedin.cpl-benchmarks-q31c", text)

    def test_scenario_values_come_from_the_calc_block(self):
        """Cenário só com 3 valores distintos — e os valores têm de existir no bloco de cálculo do kb."""
        calc = expect.campaigns()["linkedin-ads"]["calc"]
        for m in expect.describe("linkedin-ads")["metrics"]:
            scen = m.get("scenarios")
            if not scen:
                continue
            vals = [scen["pessimista"], scen["base"], scen["otimista"]]
            self.assertEqual(len(set(vals)), 3, m["label"])
            allowed = set(calc["cpc"]) | set(calc["cpl"].values())
            for v in vals:
                self.assertIn(v, allowed, m["label"])

    def test_unknown_campaign(self):
        with self.assertRaises(AdError) as cm:
            expect.describe("nao-existe")
        self.assertIn("--list", cm.exception.hint)


class BudgetTests(unittest.TestCase):
    def test_budget_clicks_and_leads_match_the_cited_values(self):
        b = expect.budget_plan("linkedin-ads", 500)
        self.assertTrue(b["available"])
        self.assertEqual(b["budget_usd"], 500.0)
        clicks = {row["cpc"]: row["clicks"] for row in b["clicks"]}
        self.assertEqual(clicks, {5.59: 89.4, 9.39: 53.2, 13.23: 37.8, 21.68: 23.1})
        leads = {row["key"]: row["leads"] for row in b["leads"]}
        self.assertEqual(leads["p50"], 1.33)
        self.assertEqual(leads["p75"], 0.76)
        self.assertEqual(leads["p90"], 0.37)
        self.assertEqual(leads["demo"], 1.46)
        self.assertTrue(any("paid.linkedin.cpc-benchmarks-2026" in s for s in b["sources"]))
        self.assertTrue(any("paid.linkedin.cpl-benchmarks-q31c" in s for s in b["sources"]))
        self.assertEqual(b["basis_scope"], expect.DEFAULT_BASIS_SCOPE)

    def test_budget_calc_values_are_the_ones_in_the_kb(self):
        """Golden: os valores do calc são os dos itens `paid.linkedin.cpc-benchmarks-2026` e `...q31c`."""
        calc = expect.campaigns()["linkedin-ads"]["calc"]
        self.assertEqual(calc["cpc"], [5.59, 9.39, 13.23, 21.68])
        self.assertEqual(calc["cpl"]["p50"], 376)
        self.assertEqual(calc["cpl"]["p75"], 658)
        self.assertEqual(calc["cpl"]["p90"], 1340)
        self.assertEqual(calc["cpl"]["demo"], 343)
        self.assertEqual(calc["cpc_source"], "paid.linkedin.cpc-benchmarks-2026")
        self.assertEqual(calc["cpl_source"], "paid.linkedin.cpl-benchmarks-q31c")

    def test_paid_campaign_without_calc_is_honest(self):
        for cid in ("reddit-ads", "x-ads"):
            b = expect.budget_plan(cid, 500)
            self.assertFalse(b["available"], cid)
            self.assertIn("sem base verificada", b["reason"])

    def test_organic_campaign_budget_does_not_apply(self):
        b = expect.budget_plan("show-hn", 500)
        self.assertFalse(b["available"])
        self.assertIn("orgânica", b["reason"])
        self.assertIn("sem base verificada", b["note"])

    def test_budget_rejects_zero_negative_and_non_finite(self):
        for bad in (0, -1, float("nan"), float("inf"), True, "muito"):
            with self.assertRaises(AdError):
                expect.budget_plan("linkedin-ads", bad)

    def test_brazilian_budget_format(self):
        self.assertEqual(expect.parse_budget("5.000,50"), 5000.5)
        self.assertEqual(expect.parse_budget("500"), 500)

    def test_below_the_official_minimum_warns(self):
        self.assertIn("mínimo", expect.budget_plan("linkedin-ads", 50)["minimum_note"])
        self.assertNotIn("minimum_note", expect.budget_plan("linkedin-ads", 500))

    def test_budget_requires_a_campaign(self):
        with self.assertRaises(AdError):
            expect.budget_plan("nao-existe", 500)

    def test_cli_budget_output_shows_clicks_leads_sources_and_scope(self):
        code, out = run_expect(_ns(channel=["linkedin-ads"], budget="500"))
        self.assertEqual(code, 0)
        self.assertIn("ORÇAMENTO — US$ 500/mês", out)
        self.assertIn("89,4 cliques", out)
        self.assertIn("1,33 leads", out)
        self.assertIn("US$ 376", out)
        self.assertIn("paid.linkedin.cpl-benchmarks-q31c", out)
        self.assertIn("Escopo:", out)
        self.assertIn("NÃO é previsão de resultado", out)

    def test_cli_budget_json_carries_the_plan(self):
        code, out = run_expect(_ns(channel=["linkedin-ads"], budget=500, json=True))
        self.assertEqual(code, 0)
        plan = json.loads(out)["campaigns"][0]["budget"]
        self.assertTrue(plan["available"])
        self.assertEqual(len(plan["clicks"]), 4)
        self.assertEqual(len(plan["leads"]), 6)

    def test_cli_budget_without_channel_is_an_error(self):
        with self.assertRaises(AdError) as cm:
            run_expect(_ns(budget=500))
        self.assertIn("--channel", cm.exception.hint)


class FollowersTests(unittest.TestCase):
    def test_parse_per_network_and_brazilian_numbers(self):
        per, default = expect.parse_followers_arg(["linkedin=3.200", "x=900"])
        self.assertEqual(per, {"linkedin": 3200, "x": 900})
        self.assertIsNone(default)

    def test_parse_global_number_still_works(self):
        self.assertEqual(expect.parse_followers_arg(3000), ({}, 3000))
        self.assertEqual(expect.parse_followers_arg(["3000"]), ({}, 3000))

    def test_invalid_followers_explain_the_format(self):
        for bad in ("nada", ["nada"], ["linkedin=muitos"], [-1], [True]):
            with self.assertRaises(AdError) as cm:
                expect.parse_followers_arg(bad)
            self.assertIn("linkedin", cm.exception.hint)

    def test_describe_uses_the_network_of_the_campaign(self):
        d = expect.describe("linkedin-posts", {"linkedin": 900})
        self.assertEqual(d["followers"], 900)
        self.assertIn("148", d["band"]["text"])

    def test_followers_of_another_network_do_not_select_a_band(self):
        d = expect.describe("linkedin-posts", {"x": 900})
        self.assertTrue(d["followers_needed"])
        self.assertEqual(d["followers_network"], "linkedin")

    def test_cli_followers_per_network(self):
        code, out = run_expect(_ns(channel=["linkedin-posts"], followers=["linkedin=900"]))
        self.assertEqual(code, 0)
        self.assertIn("Com 900 seguidores", out)
        self.assertIn("148–200", out)

    def test_cli_followers_brazilian_number(self):
        code, out = run_expect(_ns(channel=["linkedin-posts"], followers=["linkedin=3.200"]))
        self.assertEqual(code, 0)
        self.assertIn("Com 3200 seguidores", out)


def run_expect(args) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = expect.run_cli(args)
    return code, buf.getvalue()


class FunnelTests(unittest.TestCase):
    def test_exact_arithmetic_from_user_rates(self):
        f = expect.funnel(20000, 0.01, 0.05, 0.02)
        for row in f["rows"]:
            self.assertEqual(row["clicks"], 200.0)
            self.assertEqual(row["signups"], 10.0)
            self.assertEqual(row["paying"], 0.2)
        self.assertEqual(f["used_defaults"], [])

    def test_three_user_rates_collapse_into_one_result_row(self):
        """T42: com as três taxas do usuário as linhas seriam idênticas — UMA linha 'resultado'."""
        f = expect.funnel(20000, 0.01, 0.05, 0.02)
        self.assertEqual(len(f["rows"]), 1)
        self.assertEqual(f["rows"][0]["scenario"], "resultado")
        self.assertIsNone(f["basis_scope"])

    def test_default_signup_range_only_for_signup_rate(self):
        f = expect.funnel(10000, 0.02, None, 0.1)
        self.assertEqual(f["used_defaults"], ["signup_rate"])
        low, base, high = f["rows"]
        self.assertLess(low["signups"], base["signups"])
        self.assertLess(base["signups"], high["signups"])
        self.assertAlmostEqual(base["signups"], 10000 * 0.02 * 0.02, places=2)
        self.assertIn("ilustrativas", f["note"])

    def test_default_range_carries_the_scope_label(self):
        f = expect.funnel(10000, 0.02, None, 0.1)
        self.assertEqual(f["basis_scope"], expect.DEFAULT_BASIS_SCOPE)
        self.assertIn("Escopo", expect.render_funnel(f))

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


class ScenarioRenderingTests(unittest.TestCase):
    def campaign(self, metrics):
        return {"label": "Teste", "paid": False, "metrics": metrics, "timeline": "", "caveats": [],
                "measure": [], "do_not_promise": []}

    def test_scenarios_print_only_with_three_distinct_values(self):
        metric = {"label": "Métrica", "text": "x", "confidence": "baixa", "basis": "b",
                  "basis_scope": expect.DEFAULT_BASIS_SCOPE,
                  "scenarios": {"pessimista": 3, "base": 2, "otimista": 1, "unit": "US$"}}
        out = expect.render_campaign(self.campaign([metric]))
        self.assertIn("Cenários (US$): pessimista 3 · base 2 · otimista 1", out)

    def test_equal_scenario_values_are_not_sold_as_scenarios(self):
        metric = {"label": "Métrica", "text": "x", "confidence": "baixa", "basis": "b",
                  "basis_scope": expect.DEFAULT_BASIS_SCOPE,
                  "scenarios": {"pessimista": 3, "base": 3, "otimista": 1, "unit": "US$"}}
        out = expect.render_campaign(self.campaign([metric]))
        self.assertNotIn("Cenários (US$)", out)
        self.assertIn("sem base verificada para cenários", out)

    def test_campaign_without_three_values_says_there_is_no_basis(self):
        out = expect.render_campaign(expect.describe("show-hn"))
        self.assertIn("sem base verificada para cenários", out)
        self.assertNotIn("Cenários (", out)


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

    def test_channel_output_has_base_scope_and_do_not_promise(self):
        code, out = self.run_cli(["expect", "--channel", "show-hn"])
        self.assertEqual(code, 0)
        self.assertIn("Base:", out)
        self.assertIn("Escopo:", out)
        self.assertIn("NÃO prometa", out)
        self.assertIn("Como medir", out)

    def test_principles_are_not_repeated_for_a_channel(self):
        """T42: princípios só em `--list` (ou `--principles`)."""
        code, out = self.run_cli(["expect", "--channel", "show-hn"])
        self.assertEqual(code, 0)
        self.assertNotIn("PRINCÍPIOS:", out)

    def test_principles_flag_prints_them(self):
        code, out = run_expect(_ns(channel=["show-hn"], principles=True))
        self.assertEqual(code, 0)
        self.assertIn("PRINCÍPIOS:", out)

    def test_funnel_json_has_one_result_row_with_user_rates(self):
        code, out = self.run_cli(["expect", "--impressions", "20000", "--ctr", "0.01", "--signup-rate", "0.05", "--paid-rate", "0.02", "--json"])
        self.assertEqual(code, 0)
        rows = json.loads(out)["funnel"]["rows"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["scenario"], "resultado")

    def test_funnel_cli_prints_one_result_line(self):
        code, out = self.run_cli(["expect", "--impressions", "20000", "--ctr", "0.01", "--signup-rate", "0.05", "--paid-rate", "0.02"])
        self.assertEqual(code, 0)
        self.assertEqual(out.count("\n  resultado"), 1)
        self.assertNotIn("pessimista", out)

    def test_followers_flag_selects_a_band(self):
        code, out = self.run_cli(["expect", "--channel", "linkedin-posts", "--followers", "3000"])
        self.assertEqual(code, 0)
        self.assertIn("Com 3000 seguidores", out)


if __name__ == "__main__":
    unittest.main()
