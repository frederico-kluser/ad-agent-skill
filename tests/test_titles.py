"""Títulos e ganchos (data/titles.json + scripts/adlib/titles.py): evidência rastreável, pesos derivados, iscas reprovadas."""

import io
import json
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from adlib import cli, kb, titles  # noqa: E402
from adlib.errors import AdError  # noqa: E402

CONF = {"muito-baixa": 0, "baixa": 1, "moderada": 2, "alta": 3}


def kb_items() -> dict:
    return {i["id"]: i for i in kb.load("kb")["items"]}


def kb_refs(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "kb":
                for ref in v if isinstance(v, list) else [v]:
                    yield path, ref
            else:
                yield from kb_refs(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from kb_refs(v, path + (i,))


def ids(findings):
    return [f["id"] for f in findings]


class TitlesDataTests(unittest.TestCase):
    def setUp(self):
        self.d = kb.load("titles")
        self.items = kb_items()

    def test_every_kb_reference_resolves_to_a_live_item(self):
        refs = list(kb_refs(self.d))
        self.assertGreater(len(refs), 30)
        missing = [(p, r) for p, r in refs if r not in self.items]
        self.assertEqual(missing, [])
        superseded = [(p, r) for p, r in refs if self.items[r].get("superseded_by")]
        self.assertEqual(superseded, [], "cite o item que substituiu o antigo")

    def test_signal_confidence_never_exceeds_its_evidence(self):
        for s in self.d["signals"]:
            with self.subTest(sinal=s["id"]):
                self.assertTrue(s["kb"])
                best = max(CONF[self.items[k]["confidence"]] for k in s["kb"])
                self.assertLessEqual(CONF[s["confidence"]], best)

    def test_weights_come_from_the_scoring_tables(self):
        sc = self.d["scoring"]
        for s in self.d["signals"]:
            with self.subTest(sinal=s["id"]):
                self.assertRegex(s["effect"], r"^(0|[+-](forte|medio|fraco))$")
                expected = 0 if s["effect"] == "0" else (1 if s["effect"][0] == "+" else -1) * round(
                    sc["effect_points"][s["effect"][1:]] * sc["confidence_factor"][s["confidence"]])
                self.assertEqual(titles.weight(s), expected)

    def test_patterns_compile_and_platforms_are_consistent(self):
        plats = set(self.d["platforms"])
        lint_plats = set(kb.load("platforms")["platforms"])
        for key, p in self.d["platforms"].items():
            with self.subTest(rede=key):
                self.assertIn(p["lint_platform"], lint_plats)
                self.assertTrue(p["rules"] and p["formulas"])
                for f in p["formulas"]:
                    self.assertTrue(f["id"] and f["template"] and f["example"] and f["kb"], f)
                for lim in p["limits"]:
                    self.assertIn(lim["unit"], titles.UNITS)
                    self.assertIn(lim["severity"], ("error", "warn"))
        for alias, target in self.d["aliases"].items():
            self.assertIn(target, plats, alias)
        for entry in self.d["signals"] + self.d["bait"]:
            for plat in entry.get("platforms", []):
                self.assertTrue(plat == "all" or plat in plats, (entry["id"], plat))
            det_rx = entry.get("detect", {}).get("regex")
            det_rx = list(det_rx.values()) if isinstance(det_rx, dict) else [det_rx]
            for rx in [entry.get("regex")] + det_rx + [p for ps in entry.get("patterns", {}).values() for p in ps]:
                if rx:
                    re.compile(rx)
                    self.assertIsNone(re.fullmatch(rx, ""), (entry["id"], rx))
            self.assertTrue(entry["kb"], entry["id"])

    def test_formula_examples_pass_their_own_checks(self):
        """Os exemplos das fórmulas são o que a skill mostra como bom: nenhum pode ser reprovado."""
        for key, p in self.d["platforms"].items():
            for f in p["formulas"]:
                with self.subTest(rede=key, formula=f["id"]):
                    r = titles.score_one(f["example"], key)
                    self.assertNotEqual(r["verdict"], "reprovado", r["findings"])


class TitlesScoringTests(unittest.TestCase):
    def test_first_person_and_number_raise_a_linkedin_hook(self):
        r = titles.score_one("Cortei o p99 da nossa API de 200 ms para 84 ms sem cache.", "linkedin")
        self.assertEqual(r["verdict"], "aprovado")
        self.assertEqual({s["id"] for s in r["signals"]}, {"hook.first-person", "hook.number"})
        self.assertGreater(r["score"], kb.load("titles")["scoring"]["base"])

    def test_opening_question_and_you_lower_a_linkedin_hook(self):
        q = titles.score_one("Por que seu deploy demora tanto?", "linkedin")
        self.assertIn("hook.question", [s["id"] for s in q["signals"]])
        self.assertLess(q["score"], kb.load("titles")["scoring"]["base"])
        you = titles.score_one("Você precisa parar de usar cache em tudo", "linkedin")
        self.assertIn("hook.you", [s["id"] for s in you["signals"]])

    def test_curiosity_gap_fails_in_portuguese_and_english(self):
        for text, lang in (("Você não vai acreditar no que aconteceu com nosso build", "pt"), ("You won't believe what our build did", "en")):
            with self.subTest(lang=lang):
                r = titles.score_one(text, "linkedin")
                self.assertEqual(r["verdict"], "reprovado")
                self.assertIn("bait.curiosity-gap", ids(r["findings"]))

    def test_engagement_bait_fails_once_without_the_lint_duplicate(self):
        r = titles.score_one("Comente QUERO que eu te mando o guia completo", "linkedin")
        self.assertEqual(r["verdict"], "reprovado")
        self.assertIn("bait.engagement", ids(r["findings"]))
        self.assertNotIn("cta.engagement_bait", ids(r["findings"]))

    def test_promises_to_the_reader_fail(self):
        for text in ("Como dobrar suas vendas com Postgres", "Resultado garantido em 30 dias", "You'll double your signups with this"):
            with self.subTest(text=text):
                self.assertIn("bait.promise", ids(titles.score_one(text, "blog")["findings"]))

    def test_hacker_news_rules(self):
        bad = titles.score_one("Show HN: 10 ways to write BETTER SQL!!", "hn")
        self.assertEqual(bad["verdict"], "ajustar")
        self.assertIn("hn.gratuitous-number", ids(bad["findings"]))
        self.assertGreaterEqual(ids(bad["findings"]).count("hn.title"), 2)  # MAIÚSCULAS e exclamação (linter)
        good = titles.score_one("Show HN: pgcrate – Postgres migrations as plain SQL files", "hn")
        self.assertEqual(good["verdict"], "aprovado")
        self.assertIn("hn.category-anchor", [s["id"] for s in good["signals"]])
        hype = titles.score_one("Show HN: The best SQL tool ever", "hn")
        self.assertEqual(ids(hype["findings"]).count("hype.superlative") + sum(
            1 for f in hype["findings"] if f["id"] == "hn.title" and f["message"].startswith("Superlativo")), 1)

    def test_channel_limits(self):
        ph = titles.score_one("Migrações de Postgres em SQL puro para times pequenos que odeiam ORM", "product-hunt")
        self.assertIn("title.limit", ids(ph["findings"]))
        self.assertEqual(ph["verdict"], "reprovado")
        x = titles.score_one("a" * 281, "x")
        self.assertIn("title.limit", ids(x["findings"]))
        li = titles.score_one("Eu " + "palavra " * 30, "linkedin")
        self.assertIn("title.limit", ids(li["findings"]))
        self.assertEqual(li["verdict"], "ajustar")  # dobra do LinkedIn é aviso, não erro

    def test_youtube_title_limit_comes_from_the_linter(self):
        ok = titles.score_one("pgcrate: migrar um schema de 40 tabelas em 3 minutos (demo)", "youtube")
        self.assertEqual(ok["verdict"], "aprovado")
        self.assertEqual(ok["length"]["max"], 100)
        self.assertEqual(titles.score_one("a" * 100, "youtube")["verdict"], "aprovado")
        long = titles.score_one("a" * 101, "youtube")
        self.assertIn("limit.title", ids(long["findings"]))
        self.assertEqual(long["verdict"], "reprovado")
        for alias in ("yt", "youtube-shorts", "shorts", "youtube-promote"):
            self.assertEqual(titles.resolve_platform(alias), "youtube", alias)
        self.assertEqual(titles.resolve_platform("linkedin-thought-leader-ads"), "linkedin")

    def test_numbers_outside_the_fact_sheet_fail(self):
        ficha = "| F1 | p99 antes | 200 ms | README.md:42 |\n| F2 | p99 depois | 84 ms | bench.txt:7 |\n"
        ok = titles.score_one("Cortei o p99 de 200 ms para 84 ms", "linkedin", facts=ficha)
        self.assertEqual(ok["numbers_missing"], [])
        bad = titles.score_one("Reduzi o build de 9 min para 2 min em 42 dias", "linkedin", facts=ficha)
        self.assertEqual(bad["numbers_missing"], ["9", "2", "42"])  # F2 e README.md:42 não contam como fato
        self.assertIn("title.number_not_in_facts", ids(bad["findings"]))
        self.assertNotIn("99", titles.numbers_in("p99 e IPv6 no S3"))

    def test_ranking_puts_approved_first_then_by_score(self):
        r = titles.score_many(["Você não vai acreditar", "Cortei o p99 de 200 ms para 84 ms", "Nosso build ficou mais rápido"], "linkedin")
        self.assertEqual([x["verdict"] for x in r["results"]], ["aprovado", "aprovado", "reprovado"])
        self.assertGreaterEqual(r["results"][0]["score"], r["results"][1]["score"])
        self.assertEqual(r["results"][0]["input_line"], 2)

    def test_platform_resolution(self):
        self.assertEqual(titles.resolve_platform("twitter"), "x")
        self.assertEqual(titles.resolve_platform("Show-HN"), "hn")
        with self.assertRaises(AdError):
            titles.resolve_platform("orkut")
        with self.assertRaises(AdError):
            titles.resolve_platform(None)

    def test_is_deterministic(self):
        a = json.dumps(titles.score_many(["Cortei o p99 de 200 ms para 84 ms", "Por que?"], "linkedin"), sort_keys=True, ensure_ascii=False)
        b = json.dumps(titles.score_many(["Cortei o p99 de 200 ms para 84 ms", "Por que?"], "linkedin"), sort_keys=True, ensure_ascii=False)
        self.assertEqual(a, b)


class HeadlineEvidenceTests(unittest.TestCase):
    """Pesquisa de 05/12/2026: testes A/B de manchetes (Upworthy, Chartbeat, Washington Post) e experimentos de clickbait."""

    def sig(self, text, platform="blog"):
        return {s["id"]: s["weight"] for s in titles.score_one(text, platform)["signals"]}

    def test_i_beats_we_in_headlines(self):
        self.assertIn("title.first-person-singular", self.sig("Cortei o build de 9 min para 2 min trocando o cache"))
        self.assertIn("title.first-person-plural", self.sig("Lançamos a v2 do pgcrate com migrações reversíveis"))
        self.assertIn("title.first-person-singular", self.sig("I built a Postgres migration tool in Rust", "reddit"))
        self.assertIn("title.first-person-plural", self.sig("We built a Postgres migration tool in Rust", "reddit"))
        self.assertGreater(self.sig("Fiz o pgcrate")["title.first-person-singular"], 0)
        self.assertLess(self.sig("Fizemos o pgcrate")["title.first-person-plural"], 0)

    def test_pronoun_detection_ignores_lookalikes(self):
        for text in ("EU AI Act: o que muda para quem publica modelos", "Os próximos passos do pgcrate e os últimos bugs",
                     "Casos extremos de migração em Postgres", "Acrônimos e sinônimos em nomes de tabela"):
            with self.subTest(text=text):
                got = self.sig(text)
                self.assertNotIn("title.first-person-singular", got)
                self.assertNotIn("title.first-person-plural", got)

    def test_question_and_modal_are_weak_headline_signals(self):
        q = self.sig("Por que seu ORM é lento?")
        m = self.sig("Você deveria parar de usar ORM")
        self.assertEqual(q.get("title.question"), -3)
        self.assertEqual(m.get("title.modal"), -3)
        li = self.sig("Você precisa parar de usar cache em tudo", "linkedin")
        self.assertIn("hook.you", li)
        self.assertNotIn("title.modal", li, "no LinkedIn o 'você precisa' já pesa por hook.you; não conte duas vezes")

    def test_first_person_lexicon_skips_proparoxytone_adjectives(self):
        rx = kb.load("lexicon")["first_person"]["pt"]
        for word in ("próximos", "últimos", "anônimos", "mínimos", "extremos", "supremos", "baratíssimos", "legítimos", "primos", "demos"):
            self.assertIsNone(re.search(rx, f"os {word} passos"), word)
        for word in ("reduzimos", "lançamos", "cortei", "fazíamos", "escrevemos", "construímos", "saímos",
                     "fizéssemos", "tivéssemos", "usássemos", "fôssemos", "éramos", "sou", "tenho", "vamos"):
            self.assertIsNotNone(re.search(rx, f"{word} tudo de novo"), word)

    def test_general_rules_cite_the_headline_research(self):
        d = titles.formulas("linkedin")
        refs = {k for r in d["general_rules"] for k in r["kb"]}
        self.assertTrue({"title.ab.weakly-predictable", "title.clickbait.credibility-penalty", "title.ab.pronoun-i-beats-we"} <= refs)
        self.assertIn("Valem em qualquer rede", titles.render_formulas(d))
        self.assertIn("title.ab.weakly-predictable", titles.DISCLAIMER)

    def test_superseded_numbers_never_feed_a_weight(self):
        items = kb_items()
        self.assertEqual(items["title.refuted.banerjee-urminsky-draft"]["confidence"], "muito-baixa")
        for s in kb.load("titles")["signals"]:
            self.assertNotIn("title.refuted.banerjee-urminsky-draft", s["kb"], s["id"])


class TitlesCliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_formulas(self):
        code, out, _ = self.run_cli(["titles", "formulas", "--platform", "hn"])
        self.assertEqual(code, 0)
        self.assertIn("Show HN", out)
        self.assertIn("hn.title.gratuitous-number", out)

    def test_score_json_and_exit_codes(self):
        code, out, _ = self.run_cli(["titles", "score", "--text", "Cortei o p99 de 200 ms para 84 ms", "--platform", "linkedin", "--json"])
        self.assertEqual(code, 0)
        r = json.loads(out)
        self.assertEqual(r["results"][0]["verdict"], "aprovado")
        code, _, _ = self.run_cli(["titles", "score", "--text", "Você não vai acreditar", "--text", "Cortei o p99", "--platform", "linkedin", "--top", "1"])
        self.assertEqual(code, 1)  # há candidato reprovado, mesmo fora do --top

    def test_errors_are_clear(self):
        for argv in (["titles", "score", "--text", "x"], ["titles", "rank", "--platform", "hn"], ["titles", "formulas", "--platform", "orkut"],
                     ["titles", "score", "nao-existe.txt", "--platform", "hn"], ["titles", "score", "--text", "x", "--platform", "hn", "--lang", "fr"],
                     ["titles", "score", "--text", "x", "--platform", "hn", "--top", "0"],
                     ["titles", "score", "--text", "x", "--platform", "hn", "--top", "-1"]):
            with self.subTest(argv=argv):
                code, out, err = self.run_cli(argv)
                self.assertEqual(code, 2)
                self.assertIn("Erro:", err)
                self.assertIn("Solução:", err)
                self.assertNotIn("Traceback", err)

    def test_top_header_says_how_many_were_scored(self):
        code, out, _ = self.run_cli(["titles", "score", "--text", "Show HN: a", "--text", "Show HN: b", "--text", "Show HN: c",
                                     "--platform", "hn", "--top", "1"])
        self.assertIn("1 de 3 candidato(s)", out)
        code, out, _ = self.run_cli(["titles", "score", "--text", "Show HN: a", "--platform", "hn", "--top", "1", "--json"])
        self.assertEqual(json.loads(out)["total"], 1)


FACTS = "| id | fato | valor | origem |\n|---|---|---|---|\n"


def score(text, platform="linkedin", facts=None):
    return titles.score_one(text, platform, "auto", facts)


def signal_ids(r):
    return [s["id"] for s in r["signals"]]


class ReviewRegressionTests(unittest.TestCase):
    """Bugs achados pela revisão independente de 05/12/2026; cada teste falha sem a correção."""

    def test_facts_compare_values_not_digits(self):
        self.assertEqual(score("Cortei o build para 15 s", facts=FACTS + "| F1 | build | 1,5 s | ci.log:3 |")["numbers_missing"], ["15"])
        self.assertEqual(score("Plano de R$ 200 por mês", facts=FACTS + "| F1 | preço | R$ 2,00 | site |")["verdict"], "reprovado")
        self.assertEqual(score("De 2.000 para 20,00", facts=FACTS + "| F1 | a | 20,00 | x |")["numbers_missing"], ["2.000"])
        for written in ("1200", "1.200", "1,200", "1 200"):
            with self.subTest(sheet=written):
                self.assertEqual(score("1.200 usuários no primeiro mês", facts=FACTS + f"| F1 | usuários | {written} | analytics |")["numbers_missing"], [])
        self.assertEqual(score("1 200 usuários", facts=FACTS + "| F1 | usuários | 1200 | analytics |")["numbers_missing"], [])

    def test_names_with_digits_are_not_measured_numbers(self):
        for text in ("Lançamos a v1.0 do pgcrate", "Python3.12, p99.9 e v2.3.1", "Migrei para o K8s", "UTF-8 e GPT-4 no mesmo título", "H.264 no navegador"):
            with self.subTest(text=text):
                self.assertEqual(titles.numbers_in(text), [])
        self.assertEqual(titles.numbers_in("Cortei o p99 de 200 ms para 84 ms (-58%)"), ["200", "84", "58"])

    def test_facts_sheet_keeps_ports_and_ratios_but_not_ids_lines_or_urls(self):
        self.assertEqual(score("O painel roda na porta 8080", facts=FACTS + "| F1 | porta | localhost:8080 | README.md:12 |")["numbers_missing"], [])
        self.assertEqual(score("Demo em 16:9", facts=FACTS + "| F1 | proporção | 16:9 | brief |")["numbers_missing"], [])
        self.assertEqual(score("Cortei 12 segundos", facts=FACTS + "| F1 | build | rápido | bench.md:12 |")["numbers_missing"], ["12"])
        self.assertEqual(score("Corrigimos 3 bugs", facts=FACTS + "| F1 | bugs | vários | https://github.com/o/r/issues/3 |")["numbers_missing"], ["3"])
        self.assertEqual(score("Lançamos a 1.0", facts=FACTS + "| F1 | versão | v1.0 | CHANGELOG.md:1 |")["numbers_missing"], [])

    def test_bait_errors_do_not_hit_ordinary_dev_titles(self):
        for text, plat in (("How to tag your Docker images with git SHAs", "blog"), ("Tag a release automatically from CI", "blog"),
                           ("Marque seu calendário: meetup de Rust em março", "linkedin"), ("Python looks like if-else hell", "blog"),
                           ("Show HN: Kafka alternative with guaranteed ordering", "hn"), ("Tipos garantidos em tempo de compilação", "blog")):
            with self.subTest(text=text):
                self.assertNotEqual(score(text, plat)["verdict"], "reprovado")
        for text, plat in (("Resultado garantido em 7 dias", "linkedin"), ("Tag a friend who needs this", "x"),
                           ("Guaranteed results for your SaaS", "blog"), ("Like if you agree", "x"), ("Marque um amigo que precisa disso", "linkedin")):
            with self.subTest(text=text):
                self.assertEqual(score(text, plat)["verdict"], "reprovado")

    def test_input_form_does_not_bypass_bait(self):
        import unicodedata
        self.assertEqual(score("You won’t believe what our build did", "blog")["verdict"], "reprovado")
        self.assertEqual(score(unicodedata.normalize("NFD", "Você não vai acreditar no que o build fez"), "blog")["verdict"], "reprovado")
        self.assertEqual(score("﻿Show HN: 10 ways to cache", "hn")["verdict"], score("Show HN: 10 ways to cache", "hn")["verdict"])
        self.assertEqual(score("You won’t believe what our build did", "blog")["text"], "You won’t believe what our build did")

    def test_acronyms_are_not_pronouns(self):
        for text in ("EU AI Act: o que muda para quem publica modelos", "US market: o que mudou", "I/O no Postgres: o gargalo"):
            with self.subTest(text=text):
                self.assertNotIn("hook.first-person", signal_ids(score(text, "linkedin")))
        self.assertNotIn("title.first-person-singular", signal_ids(score("I/O tuning that cut the p99", "blog")))
        self.assertIn("hook.first-person", signal_ids(score("Eu cortei o p99 de 200 ms para 84 ms", "linkedin")))

    def test_question_detection_survives_dots_inside_words(self):
        for text in ("Por que o Next.js é lento?", "Vale migrar para o Postgres 17.2?"):
            with self.subTest(text=text):
                self.assertIn("hook.question", signal_ids(score(text, "linkedin")))
        self.assertNotIn("hook.question", signal_ids(score("Cortei o build. Vale a pena?", "linkedin")))

    def test_number_hook_needs_a_measured_number(self):
        for text in ("Migrei para o K8s", "Cortei o p99"):
            with self.subTest(text=text):
                self.assertNotIn("hook.number", signal_ids(score(text, "linkedin")))
        self.assertIn("hook.number", signal_ids(score("Cortei o p99 de 200 ms para 84 ms", "linkedin")))

    def test_mastodon_is_not_scored_with_bluesky_limits(self):
        r = score("a" * 377, "mastodon-foss")
        self.assertEqual(r["platform"], "generic")
        self.assertNotIn("title.limit", ids(r["findings"]))

    def test_input_line_counts_blank_lines_and_list_markers_are_dropped(self):
        r = titles.score_many(["Show HN: pgcrate", "", "  ", "Show HN: outro", "", "1. Vale a pena?"], "linkedin")
        self.assertEqual(sorted(x["input_line"] for x in r["results"]), [1, 4, 6])
        self.assertIn("Vale a pena?", [x["text"] for x in r["results"]])

    def test_modal_needs_an_infinitive(self):
        for text in ("Cada serviço tem de 3 a 5 réplicas", "Uma medição precisa em produção"):
            with self.subTest(text=text):
                self.assertNotIn("title.modal", signal_ids(score(text, "blog")))
        for text in ("Todo dev deveria conhecer o EXPLAIN", "Você precisa parar de usar ORM", "Why you should stop using ORMs"):
            with self.subTest(text=text):
                self.assertIn("title.modal", signal_ids(score(text, "blog")))

    def test_hn_shows_the_linter_title_limit(self):
        r = score("Show HN: pgcrate – Postgres migrations as plain SQL files that run anywhere, even in CI pipelines", "hn")
        self.assertEqual(r["length"]["max"], 80)
        self.assertEqual(r["verdict"], "reprovado")

    def test_first_person_lexicon_is_linear(self):
        import time
        rx = re.compile(kb.load("lexicon")["first_person"]["pt"], re.IGNORECASE)
        for ch in ("á", "a"):
            t0 = time.perf_counter()
            rx.search(ch * 80000)
            self.assertLess(time.perf_counter() - t0, 1.0, ch)


if __name__ == "__main__":
    unittest.main()
