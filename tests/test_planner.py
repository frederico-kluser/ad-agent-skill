"""Planejador de canais (`where`) e moldes de post (`blueprint`): determinismo, regras de ranking e erros claros."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, kb, planner  # noqa: E402
from adlib.errors import AdError  # noqa: E402


def args(**kw):
    base = dict(profile=None, type=None, goal=None, geo=None, lang=None, hours=None, budget=None, has=None, followers=None, json=False, top=None)
    base.update(kw)
    return SimpleNamespace(**base)


def rank(**kw):
    return planner.recommend(planner.load_profile(args(**kw)))


def by_id(result):
    return {r["id"]: r for r in result["ranked"]}


class ProfileTests(unittest.TestCase):
    def test_flags_build_the_profile(self):
        p = planner.load_profile(args(type="oss-library", goal=["adoption", "feedback"], geo="br", hours=4, budget=0, has="public_repo,demo_no_signup", followers=["linkedin=800"]))
        self.assertEqual(p["type"], "oss-library")
        self.assertEqual(p["geo"], "BR")
        self.assertEqual(p["lang"], "pt-BR")
        self.assertEqual(p["followers"], {"linkedin": 800})
        self.assertTrue(p["assets"]["public_repo"])
        self.assertEqual(p["budget_usd_month"], 0.0)

    def test_profile_file_and_flags_precedence(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "p.json")
            f.write_text(json.dumps({"type": "b2b-saas", "goals": ["leads"], "geo": "global", "lang": "en"}), encoding="utf-8")
            p = planner.load_profile(args(profile=str(f), type="oss-library"))
            self.assertEqual(p["type"], "oss-library")  # flag vence o arquivo
            self.assertEqual(p["goals"], ["leads"])

    def test_invalid_inputs_have_clear_errors(self):
        for kw in ({"type": "unicorn"}, {"goal": ["world-domination"]}, {"followers": ["linkedin"]}, {"followers": ["linkedin=muito"]}, {"profile": "nao-existe.json"}):
            with self.assertRaises(AdError) as cm:
                planner.load_profile(args(**kw))
            self.assertTrue(cm.exception.hint, kw)

    def test_invalid_profile_json(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "p.json")
            f.write_text("{nao é json", encoding="utf-8")
            with self.assertRaises(AdError):
                planner.load_profile(args(profile=str(f)))

    def test_example_profile_is_valid(self):
        p = planner.load_profile(args(profile=str(Path(__file__).resolve().parents[1] / "assets" / "profile.example.json")))
        self.assertEqual(p["type"], "oss-library")


class RankingTests(unittest.TestCase):
    OSS = dict(type="oss-library", goal=["adoption", "feedback"], geo="BR", hours=4, budget=0, has="public_repo,demo_no_signup", followers=["linkedin=800"])

    def test_is_deterministic(self):
        a = json.dumps(rank(**self.OSS), sort_keys=True, ensure_ascii=False)
        b = json.dumps(rank(**self.OSS), sort_keys=True, ensure_ascii=False)
        self.assertEqual(a, b)

    def test_paid_channels_excluded_with_zero_budget(self):
        r = rank(**self.OSS)
        ranked = by_id(r)
        for cid in ("linkedin-ads", "reddit-ads", "x-ads"):
            self.assertNotIn(cid, ranked)
        self.assertTrue(any(e["id"] == "linkedin-ads" for e in r["excluded"]))
        paid = rank(**{**self.OSS, "budget": 500})
        self.assertIn("linkedin-ads", by_id(paid))

    def test_no_english_constraint_excludes_english_only_channels(self):
        prof = planner.load_profile(args(**self.OSS))
        prof["constraints"] = ["no_english"]
        r = planner.recommend(prof)
        ranked = by_id(r)
        self.assertNotIn("hn-show", ranked)
        self.assertIn("tabnews", ranked)

    def test_missing_prerequisite_lowers_the_channel(self):
        with_repo = by_id(rank(**self.OSS))["hn-show"]
        without = by_id(rank(**{**self.OSS, "has": "screenshots"}))["hn-show"]
        self.assertLess(without["score"], with_repo["score"])
        self.assertTrue(without["missing"])
        self.assertIn(without["tier"], ("ainda-nao", "opcional", "evitar"))

    def test_language_barrier_penalizes_english_channels_for_portuguese(self):
        pt = by_id(rank(**self.OSS))["hn-show"]
        en = by_id(rank(**{**self.OSS, "lang": "en", "geo": "global"}))["hn-show"]
        self.assertGreater(en["score"], pt["score"])
        self.assertTrue(any("idioma" in w for w in pt["why"]))

    def test_brazilian_audience_favors_tabnews(self):
        br = by_id(rank(**self.OSS))["tabnews"]["score"]
        glob = by_id(rank(**{**self.OSS, "geo": "global", "lang": "en"}))["tabnews"]["score"]
        self.assertGreater(br, glob)

    def test_small_audience_penalizes_social_channels(self):
        small = by_id(rank(**{**self.OSS, "followers": ["x=50"]}))["x-posts"]["score"]
        big = by_id(rank(**{**self.OSS, "followers": ["x=20000"]}))["x-posts"]["score"]
        self.assertGreater(big, small)

    def test_oss_library_prefers_github_and_show_hn_over_ads(self):
        r = rank(**{**self.OSS, "budget": 1000})
        ranked = by_id(r)
        self.assertGreater(ranked["github-readme"]["score"], ranked["linkedin-ads"]["score"])
        self.assertGreater(ranked["hn-show"]["score"], ranked["product-hunt"]["score"])
        top = [x["id"] for x in r["ranked"][:3]]
        self.assertIn("github-readme", top)

    def test_questions_ask_for_missing_fields(self):
        r = planner.recommend(planner.normalize_profile({}))
        text = " ".join(r["questions"])
        for word in ("tipo", "objetivo", "horas", "orçamento", "seguidores"):
            self.assertIn(word, text)
        complete = rank(**self.OSS)
        self.assertFalse(any("tipo de projeto" in q for q in complete["questions"]))

    def test_plan_is_ordered_by_launch_order(self):
        plan = rank(**self.OSS)["plan"]
        self.assertTrue(plan)
        self.assertEqual([s["step"] for s in plan], list(range(1, len(plan) + 1)))

    def test_every_channel_has_facts_with_kb_backing(self):
        for cid, c in kb.load("channels")["channels"].items():
            self.assertTrue(c["name"] and c["effort"] and c["kb"] is not None, cid)
            self.assertTrue(c["risks"] or c.get("pros") or c["paid"], cid)

    def test_disclaimer_is_always_present(self):
        self.assertIn("não é promessa", rank(**self.OSS)["disclaimer"])


class ProfileValidationRegressionTests(unittest.TestCase):
    """Bugs reportados pelo agente de testes: JSON válido com tipos errados virava traceback ou era ignorado em silêncio."""

    def test_wrong_json_types_are_clean_errors(self):
        for bad in ([], "texto", {"followers": {"linkedin": "abc"}}, {"followers": {"linkedin": -5}}, {"followers": ["linkedin"]}, {"hours_per_week": "muitas"},
                    {"hours_per_week": float("nan")}, {"budget_usd_month": -1}, {"assets": 5}, {"assets": ["banana"]}, {"goals": 7}, {"constraints": ["flying"]}, {"type": 3}):
            with self.assertRaises(AdError, msg=repr(bad)):
                planner.normalize_profile(bad)

    def test_lenient_but_meaningful_shapes_are_accepted(self):
        self.assertEqual(planner.normalize_profile({"followers": None})["followers"], {})
        self.assertEqual(planner.normalize_profile({"assets": "public_repo"})["assets"], {"public_repo": True})
        self.assertEqual(planner.normalize_profile({"constraints": "no_english"})["constraints"], ["no_english"])
        self.assertEqual(planner.normalize_profile({"goals": "adoption,feedback"})["goals"], ["adoption", "feedback"])

    def test_constraint_given_as_a_string_still_excludes_channels(self):
        r = planner.recommend(planner.normalize_profile({"type": "oss-library", "geo": "BR", "constraints": "no_english", "assets": ["public_repo"]}))
        self.assertNotIn("hn-show", by_id(r))

    def test_unknown_asset_and_bad_followers_flags_are_errors(self):
        with self.assertRaises(AdError):
            planner.load_profile(args(has="public_repo,banana"))
        for bad in ("=5", "linkedin=", "linkedin=-3", "1nvalid=5"):
            with self.assertRaises(AdError, msg=bad):
                planner.load_profile(args(followers=[bad]))

    def test_unknown_followers_are_not_treated_as_zero(self):
        unknown = by_id(rank(type="b2b-saas", goal=["leads"], geo="BR"))["linkedin-posts"]
        self.assertFalse(any("pequena" in w for w in unknown["why"]))
        self.assertTrue(any("não informados" in w for w in unknown["why"]))
        zero = by_id(rank(type="b2b-saas", goal=["leads"], geo="BR", followers=["linkedin=0"]))["linkedin-posts"]
        self.assertTrue(any("pequena" in w for w in zero["why"]))
        self.assertLess(zero["score"], unknown["score"])

    def test_missing_budget_is_not_reported_as_zero(self):
        r = rank(type="b2b-saas", goal=["leads"])
        reasons = " ".join(e["reason"] for e in r["excluded"])
        self.assertIn("não informado", reasons)
        self.assertNotIn("informado é zero", reasons)
        r0 = rank(type="b2b-saas", goal=["leads"], budget=0)
        self.assertIn("é zero", " ".join(e["reason"] for e in r0["excluded"]))

    def test_missing_prerequisite_never_becomes_principal_or_enters_the_plan(self):
        r = rank(type="oss-library", goal=["feedback"], geo="global", lang="en", hours=10, budget=0, has="landing_page")
        hn = by_id(r)["hn-show"]
        self.assertEqual(hn["tier"], "ainda-nao")
        self.assertNotIn("hn-show", [c for step in r["plan"] for c in step["channels"]])
        self.assertTrue(any("public_repo" in q["asset"] for q in r["prerequisites"]))

    def test_github_channel_does_not_require_an_existing_repo(self):
        r = rank(type="oss-library", goal=["adoption"], geo="BR")
        self.assertNotEqual(by_id(r)["github-readme"]["tier"], "ainda-nao")
        self.assertIn("github-readme", [c for step in r["plan"] for c in step["channels"]])


class BlueprintCliTests(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_listing_and_each_blueprint(self):
        code, out = self.run_cli(["blueprint", "--json"])
        self.assertEqual(code, 0)
        names = [r["id"] for r in json.loads(out)]
        self.assertEqual(sorted(names), ["benchmark", "humor", "post-mortem", "saveable", "show-hn", "workflow-in-public"])
        for n in names:
            code, out = self.run_cli(["blueprint", n, "--json"])
            bp = json.loads(out)
            self.assertEqual(code, 0)
            self.assertTrue(bp["structure"] and bp["do"] and bp["dont"] and bp["caveats"], n)

    def test_unknown_blueprint_is_an_error(self):
        code, _ = self.run_cli(["blueprint", "nao-existe"])
        self.assertEqual(code, 2)

    def test_show_hn_blueprint_does_not_repeat_the_unverified_titles(self):
        code, out = self.run_cli(["blueprint", "show-hn"])
        self.assertIn("NÃO era um 'Show HN'", out)
        self.assertIn("não conferem", out)


if __name__ == "__main__":
    unittest.main()
