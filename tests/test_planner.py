"""Planejador de canais (`where`) e moldes de post (`blueprint`): determinismo, regras de ranking e erros claros."""

import copy
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, kb, planner  # noqa: E402
from adlib.errors import AdError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def args(**kw):
    base = dict(profile=None, type=None, goal=None, geo=None, lang=None, hours=None, budget=None, has=None, followers=None, answer=None, json=False, top=None)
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
        glob_pt = by_id(rank(**{**self.OSS, "geo": "global", "lang": "pt-BR"}))["tabnews"]["score"]
        self.assertGreater(br, glob_pt)

    def test_brazil_only_portuguese_channels_leave_global_english_profiles(self):
        fora = rank(**{**self.OSS, "geo": "global", "lang": "en"})
        motivo = {e["id"]: e["reason"] for e in fora["excluded"]}
        for cid in ("tabnews", "reddit-brdev", "rocketseat-discord"):
            self.assertIn("canal brasileiro, em português", motivo[cid])
            self.assertNotIn(cid, by_id(fora))
        self.assertIn("hn-show", by_id(fora))
        self.assertIn("tabnews", by_id(rank(**{**self.OSS, "geo": "global", "lang": "pt-BR"})))  # texto em pt: continua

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


OSS = dict(type="oss-library", goal=["adoption", "feedback"], geo="BR", hours=4, budget=0,
           has="public_repo,demo_no_signup,benchmarks,screenshots,founder_photo", followers=["linkedin=800", "x=150", "bluesky=40"])


class PlanTests(unittest.TestCase):
    """T40 · o plano é completo, agrupado por launch_order, e o que não cabe nas horas vai para "se sobrar tempo"."""

    def test_plan_lists_every_recommendable_channel_in_launch_order_steps(self):
        r = rank(**OSS)
        channels = kb.load("channels")["channels"]
        eligible = {x["id"] for x in r["ranked"] if x["tier"] in ("principal", "secundario", "opcional")}
        in_plan = [cid for step in r["plan"] for cid in step["channels"]]
        self.assertEqual(set(in_plan), eligible)
        self.assertEqual(len(in_plan), len(set(in_plan)))
        self.assertFalse(r["overflow"])
        self.assertGreater(len(in_plan), 5)  # o bug cortava em 5
        self.assertEqual([s["step"] for s in r["plan"]], list(range(1, len(r["plan"]) + 1)))
        orders = [s["launch_order"] for s in r["plan"]]
        self.assertEqual(orders, sorted(orders))
        ranked = by_id(r)
        for step in r["plan"]:
            self.assertEqual({channels[cid]["launch_order"] for cid in step["channels"]}, {step["launch_order"]})
            scores = [ranked[cid]["score"] for cid in step["channels"]]
            self.assertEqual(scores, sorted(scores, reverse=True))

    def test_channels_that_do_not_fit_the_weekly_hours_go_to_extra_time(self):
        scoring = kb.load("channels")["scoring"]
        channels = kb.load("channels")["channels"]
        r = rank(**{**OSS, "hours": 2})
        plan_ids = {cid for step in r["plan"] for cid in step["channels"]}
        overflow = {x["id"] for x in r["overflow"]}
        self.assertIn("hn-show", overflow)  # esforço alto = 4 h/semana
        self.assertNotIn("hn-show", plan_ids)
        self.assertIn("github-readme", plan_ids)  # esforço médio = 2 h/semana
        self.assertIn("bluesky", plan_ids)  # esforço baixo = 1 h/semana
        for cid in overflow:
            self.assertGreater(scoring["effort_hours"][channels[cid]["effort_level"]], 2, cid)
        for cid in plan_ids:
            self.assertLessEqual(scoring["effort_hours"][channels[cid]["effort_level"]], 2, cid)
        no_hours = rank(**{k: v for k, v in OSS.items() if k != "hours"})
        self.assertFalse(no_hours["overflow"])  # sem horas informadas não dá para dizer que sobra

    def test_docs_site_is_a_foundation_printed_only_before_launching(self):
        channels = kb.load("channels")
        self.assertNotIn("docs-site", channels["channels"])
        foundations = channels["foundations"]
        self.assertEqual([f["id"] for f in foundations], ["docs-site", "canal-youtube-base", "servicos-prova"])
        foundation = foundations[0]
        self.assertEqual(foundation["name"], "Documentação e teste grátis sem fricção")
        for f in foundations:
            self.assertTrue(f["why"].strip(), f["id"])
            self.assertTrue(f["kb"], f["id"])
        r = rank(**OSS)
        self.assertEqual(r["foundations"], [foundation])  # a base do canal do YouTube só vale para o tipo youtube-channel
        self.assertNotIn("docs-site", [x["id"] for x in r["ranked"]])
        out = planner.render(r)
        self.assertNotIn("docs-site", out)
        self.assertEqual(out.count(foundation["name"]), 1)
        head = out.index("ANTES DE DIVULGAR")
        self.assertNotIn(foundation["name"], out[:head])
        self.assertIn(foundation["name"], out[head:])

    def test_scoring_weights_live_in_the_data_file_and_are_used(self):
        channels = kb.load("channels")
        sc = channels["scoring"]
        self.assertEqual(channels["scoring_note"], "heurística da skill, sem fonte, confiança baixa")
        self.assertEqual(sc["effort_hours"], {"baixo": 1, "medio": 2, "alto": 4})
        self.assertEqual(sc["followers"], {"high": 5000, "high_bonus": 1.0, "mid": 1000, "mid_bonus": 0.5, "low": 200, "low_penalty": 0.8})
        self.assertEqual(sc["language_penalty"], 1.8)
        self.assertEqual(sc["fit_missing"], 2)
        self.assertEqual(sc["goal_none"], 3.0)
        self.assertEqual(sc["tiers"]["principal_min"], 55)
        self.assertEqual(sc["adequacy"], {"alta_min": 70, "media_min": 45})
        prof = planner.load_profile(args(**OSS))
        hn = channels["channels"]["hn-show"]
        base = planner.score_channel("hn-show", hn, prof, sc)["raw"]
        no_language_barrier = dict(sc)
        no_language_barrier["language_penalty"] = 0.0
        self.assertGreater(planner.score_channel("hn-show", hn, prof, no_language_barrier)["raw"], base)

    def test_paid_channels_below_the_official_minimum_are_excluded_with_the_reason(self):
        r20 = rank(type="b2b-saas", goal=["leads"], budget=20)
        excluded = {e["id"]: e["reason"] for e in r20["excluded"]}
        self.assertEqual(excluded["linkedin-ads"], "orçamento abaixo do mínimo oficial (US$ 300/mês)")
        self.assertEqual(excluded["reddit-ads"], "orçamento abaixo do mínimo oficial (US$ 3.000/mês)")
        self.assertNotIn("x-ads", excluded)  # sem mínimo numérico oficial
        self.assertNotIn("linkedin-ads", by_id(r20))
        r500 = rank(type="b2b-saas", goal=["leads"], budget=500)
        self.assertIn("linkedin-ads", by_id(r500))
        self.assertIn("reddit-ads", {e["id"] for e in r500["excluded"]})
        self.assertNotIn("x-ads", {e["id"] for e in r500["excluded"]})
        r3000 = rank(type="b2b-saas", goal=["leads"], budget=3000)
        self.assertIn("reddit-ads", by_id(r3000))

    def test_unknown_follower_network_is_an_error_listing_the_valid_ones(self):
        with self.assertRaises(AdError) as caught:
            planner.load_profile(args(followers=["linkdin=900"]))
        message = f"{caught.exception.message} {caught.exception.hint}"
        for network in ("bluesky", "hn", "linkedin", "reddit", "threads", "x"):
            self.assertIn(network, message)
        self.assertEqual(planner.load_profile(args(followers=["reddit=900"]))["followers"], {"reddit": 900})

    def test_profile_without_type_and_goals_returns_only_questions(self):
        result = planner.recommend(planner.normalize_profile({}))
        self.assertEqual(result["ranked"], [])
        self.assertEqual(result["plan"], [])
        self.assertTrue(result["needs_info"])
        self.assertTrue(all(q.strip() for q in result["questions"]))
        out = planner.render(result)
        self.assertIn("Preciso de mais informações", out)
        self.assertNotIn("PLANO EM ORDEM", out)
        self.assertNotIn("PRINCIPAL", out)
        self.assertNotIn("adequação", out)
        self.assertIn("?", out)

    def test_render_uses_adequacy_labels_and_declares_the_inference(self):
        out = planner.render(rank(**OSS))
        self.assertNotIn("/100", out)
        self.assertNotIn("pontuação", out)
        self.assertIn("adequação: alta", out)
        self.assertIn("inferência da skill (confiança baixa)", out)
        self.assertIn("não probabilidade de sucesso", out)
        self.assertIn("não é promessa de resultado", out)
        self.assertIn("regras verificadas", out)

    def test_plan_lines_name_each_channel_once(self):
        r = rank(**OSS)
        out = planner.render(r)
        lines = [line for line in out.splitlines() if re.match(r"  \d+\. ", line)]
        self.assertEqual(len(lines), len(r["plan"]))
        for step, line in zip(r["plan"], lines):
            for name in step["names"]:
                self.assertEqual(line.count(name), 1, (name, line))

    def test_linkedin_ai_risk_text_is_backed_by_kb(self):
        channel = kb.load("channels")["channels"]["linkedin-posts"]
        risks = " ".join(channel["risks"])
        self.assertIn("≈24% menos reações (Flypost, observacional)", risks)
        self.assertNotIn("−25%", risks)
        self.assertIn("ai.flypost-ai-posts-minus24-minus32", channel["kb"])
        item = next(i for i in kb.load("kb")["items"] if i["id"] == "ai.flypost-ai-posts-minus24-minus32")
        self.assertIn("24%", item["value"])


class AskTests(unittest.TestCase):
    """T47 · evitar por resposta, comprador B2B, linha orgânica, pros/riscos e texto por país."""

    BASE = dict(type="oss-library", goals=["adoption", "feedback"], geo="BR", lang="pt-BR", hours_per_week=4,
                budget_usd_month=0, assets={"public_repo": True, "demo_no_signup": True},
                followers={"linkedin": 800, "x": 150, "bluesky": 40})

    def test_avoid_question_appears_until_answered_and_the_answer_can_avoid_the_channel(self):
        base = planner.normalize_profile(dict(self.BASE))
        r = planner.recommend(base)
        questions = " ".join(r["questions"])
        self.assertIn("O projeto é auto-hospedável?", questions)
        self.assertIn("Dá para experimentar sem cadastro?", questions)
        self.assertNotEqual(by_id(r)["reddit-selfhosted"]["tier"], "evitar")
        answered = planner.recommend({**base, "answers": {"self_hostable": False}})
        self.assertEqual(by_id(answered)["reddit-selfhosted"]["tier"], "evitar")
        self.assertIn("reddit-selfhosted", [a["id"] for a in answered["avoid"]])
        self.assertTrue(any("auto-hospedável" in w for w in by_id(answered)["reddit-selfhosted"]["why"]))
        self.assertNotIn("reddit-selfhosted", [c for step in answered["plan"] for c in step["channels"]])
        no_signup = planner.recommend({**base, "answers": {"testable_no_signup": False}})
        self.assertEqual(by_id(no_signup)["hn-show"]["tier"], "evitar")
        yes = planner.recommend({**base, "answers": {"self_hostable": True}})
        self.assertNotEqual(by_id(yes)["reddit-selfhosted"]["tier"], "evitar")
        self.assertNotIn("O projeto é auto-hospedável?", " ".join(yes["questions"]))

    def test_answers_come_from_the_profile_json_and_flags_win(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "p.json")
            path.write_text(json.dumps({"type": "oss-library", "goals": ["adoption"], "geo": "BR", "answers": {"self_hostable": False}}), encoding="utf-8")
            p = planner.load_profile(args(profile=str(path)))
            self.assertEqual(p["answers"], {"self_hostable": False})
            p2 = planner.load_profile(args(profile=str(path), answer=["self_hostable=sim"]))
            self.assertEqual(p2["answers"], {"self_hostable": True})
            p3 = planner.load_profile(args(answer=["testable_no_signup=nao"]))
            self.assertEqual(p3["answers"], {"testable_no_signup": False})

    def test_run_cli_already_reads_the_answer_flag_when_the_cli_provides_it(self):
        """A flag --answer é criada no cli.py do integrador; o planner já a lê com getattr e converte em 'answers'."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            planner.run_cli(args(type="oss-library", goal=["adoption"], has="public_repo,demo_no_signup", answer=["self_hostable=nao"], json=True))
        result = json.loads(buf.getvalue())
        self.assertEqual(by_id(result)["reddit-selfhosted"]["tier"], "evitar")
        self.assertTrue(any(a["id"] == "reddit-selfhosted" for a in result["avoid"]))

    def test_answers_are_validated(self):
        for bad in ({"answers": {"nao_existe": True}}, {"answers": {"self_hostable": "talvez"}}, {"answers": {"self_hostable": 1}}):
            with self.assertRaises(AdError, msg=repr(bad)):
                planner.normalize_profile(bad)
        for bad_flag in ("self_hostable", "self_hostable=?", "=sim"):
            with self.assertRaises(AdError, msg=bad_flag):
                planner.load_profile(args(answer=[bad_flag]))

    def test_buyer_and_organic_baseline_are_validated(self):
        for bad in ({"buyer": 5}, {"organic_baseline": "sim"}, {"organic_baseline": 1}):
            with self.assertRaises(AdError, msg=repr(bad)):
                planner.normalize_profile(bad)
        profile = planner.normalize_profile({"buyer": "CFO e time financeiro", "organic_baseline": True})
        self.assertEqual(profile["buyer"], "CFO e time financeiro")
        self.assertIs(profile["organic_baseline"], True)
        self.assertEqual(planner.normalize_profile({"answers": ["self_hostable=sim"]})["answers"], {"self_hostable": True})

    def test_b2b_without_buyer_asks_who_buys(self):
        r = rank(type="b2b-saas", goal=["leads"], budget=500)
        self.assertTrue(any("Quem compra (cargo/área)?" == q for q in r["questions"]))
        complete = planner.recommend(planner.normalize_profile({"type": "b2b-saas", "goals": ["leads"], "budget_usd_month": 500, "buyer": "CFO e time financeiro"}))
        self.assertFalse(any("Quem compra" in q for q in complete["questions"]))
        agency = rank(type="agency-consultancy", goal=["leads"], budget=500)
        self.assertTrue(any("Quem compra" in q for q in agency["questions"]))
        self.assertFalse(any("Quem compra" in q for q in rank(**OSS)["questions"]))

    def test_paid_channels_wait_for_the_organic_baseline(self):
        r = rank(type="b2b-saas", goal=["leads"], budget=500)
        linkedin = by_id(r)["linkedin-ads"]
        self.assertEqual(linkedin["tier"], "ainda-nao")
        self.assertTrue(any("meça o orgânico antes" in m for m in linkedin["missing"]))
        self.assertEqual(by_id(r)["x-ads"]["tier"], "ainda-nao")
        prof = planner.normalize_profile({"type": "b2b-saas", "goals": ["leads"], "budget_usd_month": 500, "organic_baseline": True})
        measured = planner.recommend(prof)
        self.assertNotEqual(by_id(measured)["linkedin-ads"]["tier"], "ainda-nao")
        self.assertNotEqual(by_id(measured)["x-ads"]["tier"], "ainda-nao")
        agency = rank(type="agency-consultancy", goal=["leads"], budget=500)
        self.assertEqual(by_id(agency)["linkedin-ads"]["tier"], "ainda-nao")
        oss = rank(**{**OSS, "budget": 1000})  # tipo não-B2B: não espera linha orgânica
        self.assertNotEqual(by_id(oss)["linkedin-ads"]["tier"], "ainda-nao")

    def test_render_prints_pros_avoid_when_and_all_risks_up_to_five(self):
        r = rank(**OSS)
        out = planner.render(r)
        self.assertIn("Prós:", out)
        self.assertIn("Evite quando:", out)
        for risk in by_id(r)["hn-show"]["risks"]:  # 5 riscos: todos aparecem
            self.assertIn(risk, out)
        many = copy.deepcopy(r)
        target = next(x for x in many["ranked"] if x["id"] == "hn-show")
        target["risks"] = [f"risco {i}" for i in range(7)]
        target["kb"] = ["hn.show.definition"]
        text = planner.render(many)
        self.assertIn("risco 0; risco 1; risco 2 (+4 riscos: ad.py kb show hn.show.definition)", text)
        self.assertNotIn("risco 6", text)

    def test_brazilian_notes_are_kept_out_of_pros_risks_and_global_output(self):
        br = rank(**OSS)
        linkedin = by_id(br)["linkedin-posts"]
        self.assertTrue(linkedin["br_notes"])
        self.assertFalse(any("No Brasil" in p for p in linkedin["pros"]))
        self.assertIn("No Brasil: alcance potencial", planner.render(br))
        global_result = rank(**{**OSS, "geo": "global", "lang": "en"})
        global_text = planner.render({**global_result, "top": 99})
        self.assertNotIn("No Brasil", global_text)
        self.assertNotIn("alcance potencial de anúncios", global_text)
        for cid, channel in kb.load("channels")["channels"].items():
            for field in ("pros", "risks"):
                self.assertFalse(any("No Brasil" in text for text in channel.get(field, [])), (cid, field))


NEW_CHANNELS = (
    "this-week-in-rust", "postgres-weekly", "google-ads", "stackoverflow", "mcp-community", "mcp-registry",
    "openai-dev-community", "google-ai-forum", "hashnode", "cursor-forum", "rocketseat-discord",
    "devopsdays-brasil", "pgconf-brasil", "pythonbrasil",
)


class ChannelsV2Tests(unittest.TestCase):
    """T44: canal novo só entra com fonte primária de nível A/B sobre regra ou audiência."""

    def test_new_channels_have_a_primary_source(self):
        fontes = kb.load("sources")["sources"]
        itens = {i["id"]: i for i in kb.load("kb")["items"]}
        canais = kb.load("channels")["channels"]
        for cid in NEW_CHANNELS:
            self.assertIn(cid, canais)
            self.assertTrue(canais[cid]["kb"], cid)
            tiers = {fontes[s]["tier"] for kid in canais[cid]["kb"] for s in itens[kid]["sources"]}
            self.assertTrue(tiers & {"A", "B"}, f"{cid}: nenhuma fonte A/B em {sorted(tiers)}")

    def test_new_channels_carry_ai_text_with_an_existing_kb_item(self):
        ids = {i["id"] for i in kb.load("kb")["items"]}
        canais = kb.load("channels")["channels"]
        for cid in NEW_CHANNELS:
            ai = canais[cid]["ai_text"]
            self.assertIn(ai["status"], ("proibida", "tolerada", "nao-verificada"), cid)
            self.assertRegex(ai["checked"], r"^\d{4}-\d{2}-\d{2}$", cid)
            self.assertGreaterEqual(ai["checked"], "2026-12-03", cid)  # reverificações posteriores avançam a data
            if ai["status"] != "nao-verificada":
                self.assertIn(ai["kb"], ids, cid)

    def test_ecosystem_channels_appear_for_the_example_personas(self):
        casos = {
            "profile-oss-br.json": {"this-week-in-rust", "postgres-weekly", "pgconf-brasil"},
            "profile-b2b-saas.json": {"google-ads", "postgres-weekly"},
            "profile-solo-dev-en.json": {"hashnode", "stackoverflow", "cursor-forum"},
        }
        for nome, esperados in casos.items():
            perfil = planner.load_profile(args(profile=str(ROOT / "examples" / nome)))
            r = planner.recommend(perfil)
            visiveis = {x["id"] for x in r["ranked"]} | {x["id"] for x in r["excluded"]}
            self.assertTrue(esperados <= visiveis, f"{nome}: faltam {sorted(esperados - visiveis)}")

    def test_google_ads_is_paid_and_has_a_campaign_without_an_official_minimum(self):
        from adlib import expect

        canal = kb.load("channels")["channels"]["google-ads"]
        self.assertTrue(canal["paid"])
        self.assertEqual(canal["kind"], "paid")
        self.assertEqual(canal["expect_campaign"], "google-ads")
        self.assertIsNone(canal["min_budget_usd_month"])
        self.assertTrue(expect.describe("google-ads")["paid"])
        calc = expect.campaigns()["google-ads"]["calc"]
        self.assertTrue(calc["cpc"] and calc["cpl"])
        orcamento = expect.budget_plan("google-ads", 500)
        self.assertTrue(orcamento["available"])
        self.assertTrue(orcamento["clicks"] and orcamento["leads"])


class AiPolicyTextTests(unittest.TestCase):
    """A orientação de IA do `where` segue o SKILL.md (passo 5): proibida = roteiro; não verificada = rascunho marcado."""

    def test_where_text_matches_the_ai_policy_semantics(self):
        r = rank(type="oss-library", goal=["adoption"], geo="global", lang="en", hours=4, budget=0, has="public_repo,demo_no_signup")
        r["top"] = 40  # recommend() não lê --top; quem põe o 'top' no resultado é o run_cli
        out = planner.render(r)
        self.assertIn("IA no texto: proibida", out)
        self.assertIn("IA no texto: não verificada", out)
        self.assertIn("roteiro e revisão, não o texto pronto", out)
        self.assertIn("rascunho marcado como rascunho", out)
        blocks = out.split("\n\n")
        for b in blocks:
            if "IA no texto: não verificada" in b:
                self.assertNotIn("roteiro e revisão", b)


class PaidSponsorshipTests(unittest.TestCase):
    def test_sponsorships_are_paid_and_leave_zero_budget_plans(self):
        ch = kb.load("channels")["channels"]
        for cid in ("newsletter-sponsorship", "devpost-hackathons"):
            with self.subTest(canal=cid):
                self.assertTrue(ch[cid]["paid"])
                self.assertEqual(ch[cid]["kind"], "paid")
        r = rank(type="devtool-saas", goal=["adoption"], geo="global", lang="en", hours=4, budget=0,
                 has="public_repo,demo_no_signup,published_package")
        ranked = {x["id"] for x in r["ranked"]}
        self.assertNotIn("newsletter-sponsorship", ranked)
        self.assertNotIn("devpost-hackathons", ranked)
        self.assertIn("dev-newsletters-submit", ranked, "envio gratuito de pauta continua no plano")


class GateTests(unittest.TestCase):
    """Canal de nicho (extensão de editor, Rust, MCP…) só entra no ranking quando o perfil responde à pergunta-portão."""

    BASE = dict(type="devtool-saas", goal=["adoption"], geo="global", lang="en", hours=4, budget=0, has="public_repo,demo_no_signup")

    def test_unanswered_gate_keeps_the_channel_out_with_the_question(self):
        r = rank(**self.BASE)
        gated = {e["id"]: e for e in r["excluded"] if e.get("gate")}
        self.assertIn("vscode-marketplace", gated)
        self.assertNotIn("vscode-marketplace", by_id(r))
        self.assertEqual(gated["vscode-marketplace"]["gate"]["key"], "editor_extension")
        self.assertIn("--answer editor_extension=sim", gated["vscode-marketplace"]["reason"])
        self.assertTrue(0 <= gated["vscode-marketplace"]["score_if_yes"] <= 100)

    def test_answer_yes_ranks_the_channel_and_answer_no_avoids_it(self):
        sim = rank(**{**self.BASE, "answer": ["editor_extension=sim"]})
        self.assertIn("vscode-marketplace", by_id(sim))
        self.assertNotEqual(by_id(sim)["vscode-marketplace"]["tier"], "evitar")
        nao = rank(**{**self.BASE, "answer": ["editor_extension=nao"]})
        self.assertEqual(by_id(nao)["vscode-marketplace"]["tier"], "evitar")

    def test_text_shows_at_most_five_niche_questions_and_points_to_the_json(self):
        r = rank(**self.BASE)
        text = planner.render(r)
        bloco = text.split("DEPENDEM DE UMA RESPOSTA", 1)[1].split("\n\n", 1)[0]
        perguntas = [linha for linha in bloco.splitlines() if linha.startswith("  ? ")]
        self.assertLessEqual(len(perguntas), planner.GATED_SHOWN)
        chaves = {e["gate"]["key"] for e in r["excluded"] if e.get("gate")}
        if len(chaves) > planner.GATED_SHOWN:
            self.assertIn("excluded[].gate", bloco)

    def test_same_gate_key_always_asks_the_same_question(self):
        perguntas: dict[str, set[str]] = {}
        for cid, c in kb.load("channels")["channels"].items():
            for ask in c.get("ask", []):
                perguntas.setdefault(ask["key"], set()).add(ask["question"])
                if ask.get("gate"):
                    self.assertFalse(ask.get("avoid_if", False), cid)  # portão pede 'sim' para entrar
        self.assertEqual({k: v for k, v in perguntas.items() if len(v) > 1}, {})


class YouTubeAndBrandTests(unittest.TestCase):
    """Canal do YouTube técnico (tipo youtube-channel, objetivo audience) e marca de empresa tech."""

    YT = dict(type="youtube-channel", goal=["audience"], geo="BR", hours=6, budget=0, has="video_demo,screenshots")

    def test_youtube_channel_profile_puts_long_videos_and_shorts_on_top(self):
        r = rank(**self.YT)
        self.assertEqual({x["id"] for x in r["ranked"][:2]}, {"youtube", "youtube-shorts"})
        self.assertEqual([x["tier"] for x in r["ranked"][:2]], ["principal", "principal"])
        # a base de docs/teste grátis é de produto; a do canal é só do tipo youtube-channel
        self.assertEqual([f["id"] for f in r["foundations"]], ["canal-youtube-base"])
        self.assertIn("ANTES DE DIVULGAR", planner.render(r))

    def test_youtube_channels_cite_youtube_rules_and_use_the_youtube_linter(self):
        channels = kb.load("channels")["channels"]
        for cid in ("youtube", "youtube-shorts", "youtube-colaboracoes", "youtube-promote"):
            self.assertEqual(channels[cid]["platform"], "youtube", cid)
            self.assertTrue(any(k.startswith("yt.") for k in channels[cid]["kb"]), cid)
        self.assertEqual(channels["youtube"]["blueprints"], ["video-youtube"])

    def test_collaborations_wait_for_a_partner(self):
        r = rank(**self.YT)
        excluded = {e["id"]: e for e in r["excluded"]}
        self.assertEqual(excluded["youtube-colaboracoes"]["gate"]["key"], "collab_partner")
        self.assertNotIn("youtube-colaboracoes", by_id(r))
        yes = rank(**self.YT, answer=["collab_partner=sim"])
        self.assertIn("youtube-colaboracoes", by_id(yes))
        no = rank(**self.YT, answer=["collab_partner=nao"])
        self.assertEqual(by_id(no)["youtube-colaboracoes"]["tier"], "evitar")

    def test_youtube_promote_is_a_paid_channel(self):
        r = rank(**self.YT)
        excluded = {e["id"]: e for e in r["excluded"]}
        self.assertIn("orçamento informado é zero", excluded["youtube-promote"]["reason"])
        paid = rank(**{**self.YT, "budget": 100})
        self.assertIn("youtube-promote", by_id(paid))

    def test_audience_goal_favors_owned_audience_channels(self):
        r = by_id(rank(type="personal-brand", goal=["audience"], geo="BR", hours=6, budget=0, has="video_demo,screenshots"))
        self.assertGreater(r["youtube"]["score"], r["awesome-lists"]["score"])
        self.assertGreater(r["linkedin-posts"]["score"], r["package-registries"]["score"])

    def test_company_brand_profile_gets_the_company_page_first_and_ads_after_organic(self):
        kw = dict(type="b2b-saas", goal=["awareness"], geo="BR", hours=6, budget=1000, has="case_studies")
        r = by_id(rank(**kw))
        self.assertEqual(r["linkedin-pagina-empresa"]["tier"], "principal")
        self.assertIn("brand.linkedin.advocacy-discontinued", r["linkedin-pagina-empresa"]["kb"])
        tla = r["linkedin-thought-leader-ads"]
        self.assertEqual(tla["tier"], "ainda-nao")
        self.assertTrue(any("orgânico" in m for m in tla["missing"]))
        prof = planner.load_profile(args(**kw))
        prof["organic_baseline"] = True
        self.assertNotEqual(by_id(planner.recommend(prof))["linkedin-thought-leader-ads"]["tier"], "ainda-nao")

    def test_services_firms_get_proof_instead_of_a_free_trial(self):
        r = rank(type="agency-consultancy", goal=["awareness", "leads"], geo="BR", hours=5, budget=0, has="case_studies,portfolio")
        self.assertEqual([f["id"] for f in r["foundations"]], ["servicos-prova"])
        out = planner.render(r)
        self.assertIn("casos de cliente autorizados", out)
        self.assertNotIn("teste grátis sem cartão", out)

    def test_youtube_followers_are_accepted(self):
        p = planner.load_profile(args(**self.YT, followers=["youtube=1200"]))
        self.assertEqual(p["followers"], {"youtube": 1200})


class WhereCliTests(unittest.TestCase):
    """CLI do `where`: perguntas sem perfil, erro claro de rede e orçamento abaixo do mínimo."""

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_where_without_arguments_only_asks_questions(self):
        code, out, _ = self.run_cli(["where"])
        self.assertEqual(code, 0)
        self.assertIn("Preciso de mais informações", out)
        self.assertNotIn("PLANO EM ORDEM", out)
        self.assertNotIn("PRINCIPAL", out)

    def test_followers_typo_is_a_clear_cli_error(self):
        code, out, err = self.run_cli(["where", "--followers", "linkdin=900"])
        self.assertEqual(code, 2)
        self.assertIn("Erro:", err)
        self.assertIn("Solução:", err)
        self.assertIn("linkedin", err)
        self.assertEqual(out, "")

    def test_json_has_the_full_plan_and_the_foundations(self):
        code, out, err = self.run_cli(["where", "--profile", str(ROOT / "examples" / "profile-oss-br.json"), "--json"])
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        eligible = {x["id"] for x in r["ranked"] if x["tier"] in ("principal", "secundario", "opcional")}
        self.assertEqual({cid for step in r["plan"] for cid in step["channels"]}, eligible)
        self.assertEqual([f["id"] for f in r["foundations"]], ["docs-site"])
        self.assertIn("inferência da skill (confiança baixa)", r["disclaimer"])
        self.assertNotIn("/100", out)

    def test_budget_below_the_minimum_excludes_the_paid_channel_with_the_reason(self):
        code, out, _ = self.run_cli(["where", "--type", "b2b-saas", "--goal", "leads", "--budget", "20", "--json"])
        self.assertEqual(code, 0)
        reasons = {e["id"]: e["reason"] for e in json.loads(out)["excluded"]}
        self.assertEqual(reasons["linkedin-ads"], "orçamento abaixo do mínimo oficial (US$ 300/mês)")
        code, out, _ = self.run_cli(["where", "--type", "b2b-saas", "--goal", "leads", "--budget", "500", "--json"])
        self.assertEqual(code, 0)
        self.assertIn("linkedin-ads", {x["id"] for x in json.loads(out)["ranked"]})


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
        self.assertEqual(sorted(names), ["benchmark", "case-cliente", "humor", "post-mortem", "saveable", "show-hn", "video-youtube", "workflow-in-public"])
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
