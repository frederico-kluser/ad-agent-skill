"""Testes dourados do linter: posts slop vs. humanos (PT-BR e EN), limites por plataforma, falsos positivos, segredos."""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import cli, lint  # noqa: E402
from adlib.errors import AdError  # noqa: E402

SLOP_PT = """No cenário atual de desenvolvimento, é fundamental notar que a jornada de um programador não é apenas sobre código, é sobre transformar ideias em soluções robustas e inovadoras.

Vamos mergulhar nisso. Aqui vai a verdade: alavancar o potencial da IA é crucial — e ninguém fala disso.

🚀 **Produtividade:** ganhe tempo com automação
✅ **Qualidade:** entregue mais com menos
💡 **Inovação:** transforme seu mindset

Não estou dizendo que é fácil, mas vale a pena. Deixe isso assentar.

O que você acha? Comente "QUERO" para receber o guia completo!

#IA #Tecnologia #Inovação #Programação #Carreira
"""

GOOD_PT = """Cortei a latência p99 da nossa API de 200ms para 84ms. Não usei cache.

O problema: toda requisição abria uma conexão nova com o Postgres. No pico, o pool estourava e o p99 ia a 1,4s. Perdi duas semanas culpando o ORM.

A causa estava num índice composto faltando em orders(customer_id, created_at). O EXPLAIN mostrava seq scan em 3 milhões de linhas.

Criei o índice (migration 0042), subi o pool de 10 para 40 e medi de novo por 48h. O p50 ficou igual. O p99 caiu 58%.

Limitação que ainda existe: o índice custa 600MB de disco e atrasa o INSERT em ~7%. Não sei se vale em tabelas que só recebem escrita.

Quem já resolveu isso com particionamento em vez de índice: qual foi o corte de tamanho que justificou a troca?
"""

SLOP_EN = """In today's fast-paced landscape, it's worth noting that our robust, scalable and seamless platform isn't just a tool — it's a game-changer.

Let's dive in. Here's the thing: leveraging AI unlocks the full potential of your team. Not just faster code, but better outcomes. Let that sink in.

Thoughts? #AI #Tech #Startup #Coding #Innovation"""

GOOD_EN = """We cut p99 latency from 200ms to 84ms without adding a cache.

Every request opened a new Postgres connection. At peak the pool saturated and p99 hit 1.4s. I lost two weeks blaming the ORM.

The real cause was a missing composite index on orders(customer_id, created_at). EXPLAIN showed a seq scan over 3 million rows.

I added the index (migration 0042), raised the pool from 10 to 40, and measured for 48h. p50 stayed flat. p99 dropped 58%.

Still open: the index costs 600MB of disk and slows INSERT by ~7%. I don't know if it pays off on write-only tables.

Anyone solved this with partitioning instead of an index: what table size justified switching?
"""


def ids(result, severity=None):
    return {f["id"] for f in result["findings"] if severity in (None, f["severity"])}


def flagged(result):
    """Achados que exigem ação (aviso ou erro)."""
    return {f["id"] for f in result["findings"] if f["severity"] in ("warn", "error")}


class GoldenPostTests(unittest.TestCase):
    def test_slop_pt_is_rejected_with_the_expected_rules(self):
        r = lint.lint_text(SLOP_PT, platform="linkedin")
        self.assertEqual(r["verdict"], "reprovado")
        # sinais fracos isolados viram ERRO só em conjunto (acúmulo) ou quando são resíduo objetivo
        self.assertIn("ai.accumulation", ids(r, "error"))
        self.assertIn("format.chatbot_residue", ids(r, "error"))
        for rule_id in ("ai.negative_parallelism", "ai.staged_opener", "ai.dramatic_closer", "cta.engagement_bait", "hashtags.count",
                        "hashtags.block_end", "lex.cluster", "close.generic_question", "format.emoji_bullets"):
            self.assertIn(rule_id, flagged(r), rule_id)

    def test_good_pt_passes(self):
        r = lint.lint_text(GOOD_PT, platform="linkedin")
        self.assertEqual(r["verdict"], "aprovado", [f["id"] for f in r["findings"] if f["severity"] != "info"])
        self.assertEqual(r["counts"]["error"], 0)

    def test_slop_en_is_rejected(self):
        r = lint.lint_text(SLOP_EN, platform="linkedin")
        self.assertEqual(r["verdict"], "reprovado")
        self.assertEqual(r["lang"], "en")
        self.assertIn("ai.accumulation", ids(r, "error"))
        for rule_id in ("ai.negative_parallelism", "ai.staged_opener", "ai.dramatic_closer", "lex.cluster", "hashtags.count"):
            self.assertIn(rule_id, flagged(r), rule_id)

    def test_good_en_passes(self):
        r = lint.lint_text(GOOD_EN, platform="linkedin")
        self.assertEqual(r["verdict"], "aprovado", [f["id"] for f in r["findings"] if f["severity"] != "info"])


class PlatformRuleTests(unittest.TestCase):
    def test_linkedin_hashtag_policy(self):
        base = "Migramos 40 serviços de 12 para 7 minutos de CI e medimos antes e depois. O gargalo era o cache de dependências."
        self.assertNotIn("hashtags.count", ids(lint.lint_text(base, platform="linkedin")))
        one = ids(lint.lint_text(base + " #Rust", platform="linkedin"))
        self.assertIn("hashtags.count", one)
        self.assertNotIn("hashtags.count", ids(lint.lint_text(base + " #Rust", platform="linkedin"), "error"))
        self.assertIn("hashtags.count", ids(lint.lint_text(base + " #Rust #CI #DevOps", platform="linkedin"), "warn"))
        self.assertNotIn("hashtags.count", ids(lint.lint_text(base + " #Rust #CI", platform="linkedin"), "warn"))  # 1-2: sem efeito medido

    def test_hn_and_reddit_discourage_hashtags(self):
        for plat in ("hn", "reddit"):
            self.assertIn("hashtags.count", ids(lint.lint_text("Texto sobre um projeto #oss", platform=plat), "warn"))

    def test_x_hashtags_follow_the_official_recommendation(self):
        self.assertNotIn("hashtags.count", flagged(lint.lint_text("Medimos 3x menos memória. #rust #oss", platform="x")))
        self.assertIn("hashtags.count", ids(lint.lint_text("Medimos 3x menos memória. #rust #oss #dev", platform="x"), "warn"))

    def test_x_limit_weighted_and_premium(self):
        long = "palavra " * 40  # 320 caracteres
        self.assertIn("limit.text", ids(lint.lint_text(long, platform="x"), "error"))
        self.assertNotIn("limit.text", ids(lint.lint_text(long, platform="x", premium=True)))

    def test_x_link_in_body_is_informational_not_an_error(self):
        r = lint.lint_text("Cortamos o p99 de 200ms para 84ms. Detalhes: https://github.com/a/b", platform="x")
        self.assertIn("links.body", ids(r, "info"))
        self.assertEqual(r["counts"]["error"], 0)

    def test_linkedin_link_position(self):
        end = lint.lint_text("Cortamos o p99 de 200ms para 84ms com um índice composto.\n\nCódigo: https://github.com/a/b", platform="linkedin")
        mid = lint.lint_text("Cortamos o p99 de https://github.com/a/b 200ms para 84ms com um índice composto no Postgres.", platform="linkedin")
        self.assertIn("links.body", ids(end, "info"))
        self.assertIn("links.body", ids(mid, "warn"))

    def test_threads_counts_emoji_as_utf8_bytes(self):
        self.assertNotIn("limit.text", ids(lint.lint_text("a" * 500, platform="threads"), "error"))
        self.assertIn("limit.text", ids(lint.lint_text("a" * 480 + "\U0001f600" * 6, platform="threads"), "error"))  # 480 + 6*4 = 504

    def test_bluesky_grapheme_limit_boundary(self):
        self.assertNotIn("limit.text", ids(lint.lint_text("a" * 300, platform="bluesky"), "error"))
        self.assertIn("limit.text", ids(lint.lint_text("a" * 301, platform="bluesky"), "error"))
        flags = "\U0001f1e7\U0001f1f7" * 150  # 150 grafemas, 300 pontos de código
        self.assertNotIn("limit.text", ids(lint.lint_text(flags, platform="bluesky"), "error"))

    def test_threads_topic_tag_format(self):
        r = lint.lint_text("Lançamos o projeto #" + "a" * 60 + " e medimos 3x menos memória", platform="threads")
        self.assertTrue(any(f["id"] == "hashtags.format" for f in r["findings"]))
        two = lint.lint_text("Lançamos o projeto #OpenSource #DevTools e medimos 3x menos memória", platform="threads")
        self.assertIn("hashtags.count", ids(two, "warn"))

    def test_hn_title_rules(self):
        bad = lint.lint_text("SHOW HN: The BEST and FASTEST revolutionary database ever!!!", platform="hn", kind="title")
        self.assertGreaterEqual(sum(1 for f in bad["findings"] if f["id"] == "hn.title"), 3)
        good = lint.lint_text("Show HN: Pgcrate – Postgres migrations as plain SQL files (MIT, Rust)", platform="hn", kind="title")
        self.assertEqual(good["counts"]["error"] + good["counts"]["warn"], 0)
        too_long = lint.lint_text("Show HN: " + "x" * 80, platform="hn", kind="title")
        self.assertIn("limit.title", ids(too_long, "error"))

    def test_alt_text_rules(self):
        self.assertIn("alt.filler_prefix", ids(lint.lint_text("Imagem de um gráfico azul", platform="bluesky", kind="alt")))
        ok = lint.lint_text("Gráfico de barras: latência p99 caiu de 200 ms para 84 ms após cache local", platform="x", kind="alt")
        self.assertEqual(ok["verdict"], "aprovado")
        self.assertIn("alt.max_chars", ids(lint.lint_text("a " * 600, platform="x", kind="alt"), "error"))

    def test_linkedin_fold_flags_long_hook_but_not_complete_first_paragraph(self):
        long_hook = "Esta é uma frase de abertura muito longa que não chega ao ponto " * 4 + "\n\nResto."
        self.assertIn("fold.hook_cut", ids(lint.lint_text(long_hook, platform="linkedin")))
        self.assertNotIn("fold.blank_line", ids(lint.lint_text(GOOD_PT, platform="linkedin")))
        vague = "Pensando nisso.\n\nHoje percebi algo sobre produtividade e equipes técnicas que vale a pena registrar aqui no feed."
        self.assertIn("fold.blank_line", ids(lint.lint_text(vague, platform="linkedin")))


class YouTubeTests(unittest.TestCase):
    """Descrição e título de vídeo do YouTube: limites, hashtags e capítulos da Ajuda do YouTube (lida em 05/12/2026)."""

    INTRO = "Demo do pgcrate 0.4: migrar 40 tabelas do Postgres 16, com o comando e o resultado na tela.\n\n"
    GOOD = INTRO + "00:00 Instalação\n00:45 Migração\n02:10 Resultado"

    def chapters(self, text):
        return [f["message"] for f in lint.lint_text(text, platform="youtube")["findings"] if f["id"] == "youtube.chapters"]

    def test_valid_chapters_pass(self):
        r = lint.lint_text(self.GOOD, platform="youtube")
        self.assertNotIn("youtube.chapters", ids(r))
        self.assertEqual(r["verdict"], "aprovado")

    def test_chapter_rules_first_count_order_and_length(self):
        first = self.chapters(self.INTRO + "00:05 Instalação\n00:45 Migração\n02:10 Resultado")
        self.assertEqual(len(first), 1)
        self.assertIn("o primeiro tempo é 00:05", first[0])
        count = self.chapters(self.INTRO + "00:00 Instalação\n00:45 Migração")
        self.assertEqual(len(count), 1)
        self.assertIn("2 marcação(ões)", count[0])
        order = self.chapters(self.INTRO + "00:00 Instalação\n02:10 Resultado\n00:45 Migração")
        self.assertEqual(len(order), 1)
        self.assertIn("00:45 vem depois de 02:10", order[0])
        short = self.chapters(self.INTRO + "00:00 Instalação\n00:05 Migração\n02:10 Resultado")
        self.assertEqual(len(short), 1)
        self.assertIn("Capítulo de 5 s entre 00:00 e 00:05", short[0])
        self.assertEqual(self.chapters(self.INTRO + "00:00 Instalação\n00:10 Migração\n02:10 Resultado"), [])  # 10 s é o mínimo
        self.assertEqual(self.chapters(self.INTRO + "0:00 Intro\n1:00:00 Parte longa\n1:20:00 Fim"), [])  # h:mm:ss
        self.assertEqual(self.chapters(self.INTRO + "(00:00) Intro\n[00:45] Migração\n02:10 Fim"), [])  # entre parênteses ou colchetes

    def test_chapters_are_warnings_and_only_on_youtube_descriptions(self):
        bad = self.INTRO + "00:05 Instalação\n00:45 Migração"
        r = lint.lint_text(bad, platform="youtube")
        self.assertEqual({f["severity"] for f in r["findings"] if f["id"] == "youtube.chapters"}, {"warn"})
        self.assertNotIn("youtube.chapters", ids(lint.lint_text(self.INTRO + "Sem capítulos.", platform="youtube")))
        for plat in ("linkedin", "x", "generic"):
            self.assertNotIn("youtube.chapters", ids(lint.lint_text(bad, platform=plat)), plat)
        self.assertNotIn("youtube.chapters", ids(lint.lint_text("00:05 Abertura", platform="youtube", kind="title")))

    def test_aliases_resolve_to_youtube(self):
        for alias in ("yt", "youtube-shorts", "shorts"):
            self.assertIn("youtube.chapters", ids(lint.lint_text(self.INTRO + "00:05 A\n00:45 B\n02:10 C", platform=alias)), alias)

    def test_hashtags_follow_the_official_rule(self):
        base = self.INTRO.strip()
        self.assertNotIn("hashtags.count", ids(lint.lint_text(base + " #postgres #rust #sql", platform="youtube")))
        self.assertIn("hashtags.count", ids(lint.lint_text(base + " #postgres #rust #sql #devops", platform="youtube"), "info"))
        many = " ".join(f"#tag{i}" for i in range(61))
        self.assertIn("hashtags.count", ids(lint.lint_text(base + " " + many, platform="youtube"), "error"))
        sixty = " ".join(f"#tag{i}" for i in range(60))
        self.assertNotIn("hashtags.count", ids(lint.lint_text(base + " " + sixty, platform="youtube"), "error"))

    def test_description_and_title_limits(self):
        self.assertNotIn("limit.text", ids(lint.lint_text("a" * 5000, platform="youtube"), "error"))
        self.assertIn("limit.text", ids(lint.lint_text("a" * 5001, platform="youtube"), "error"))
        self.assertNotIn("limit.title", ids(lint.lint_text("a" * 100, platform="youtube", kind="title")))
        self.assertIn("limit.title", ids(lint.lint_text("a" * 101, platform="youtube", kind="title"), "error"))

    def test_link_in_the_description_is_not_flagged(self):
        r = lint.lint_text(self.INTRO + "Repositório: https://github.com/exemplo/pgcrate", platform="youtube")
        self.assertNotIn("links.body", ids(r))

    def test_video_blueprint_checks(self):
        r = lint.lint_text("Demo do pgcrate 0.4 migrando 40 tabelas.", platform="youtube", blueprint="video-youtube")
        self.assertIn("blueprint.video-youtube.project_link", ids(r, "warn"))
        self.assertIn("blueprint.video-youtube.chapters", ids(r, "info"))
        ok = lint.lint_text(self.GOOD + "\n\nRepositório: https://github.com/exemplo/pgcrate", platform="youtube", blueprint="video-youtube")
        self.assertFalse({i for i in ids(ok) if i.startswith("blueprint.")})


class PlatformScopeTests(unittest.TestCase):
    """T10: regras medidas no LinkedIn (Flypost/AuthoredUp) só valem onde foram medidas."""

    TWEET = "I'm after feedback, not applause. If you run agents on a large repo: what should memory keep?"
    NO_NUMBER = ("A latência da API caiu com um índice composto no Postgres; o time mediu antes e depois no mesmo ambiente, "
                 "com acompanhamento em cada rodada de teste durante dois dias seguidos.")

    def test_question_hook_only_considers_the_first_sentence(self):
        # a pergunta está na SEGUNDA frase: não é abertura em pergunta
        self.assertNotIn("hook.question", ids(lint.lint_text(self.TWEET, platform="x")))
        self.assertNotIn("hook.question", ids(lint.lint_text(self.TWEET, platform="linkedin")))

    def test_opening_question_still_flags_on_linkedin(self):
        pt = "Vale a pena trocar índice por particionamento?\n\n" + GOOD_PT
        en = "Should we partition this table instead?\n\n" + GOOD_EN
        self.assertIn("hook.question", ids(lint.lint_text(pt, platform="linkedin"), "warn"))
        self.assertIn("hook.question", ids(lint.lint_text(en, platform="linkedin"), "warn"))

    def test_first_person_ignores_adjectives_and_sees_short_verbs(self):
        # 'próximos'/'últimos' terminam em -imos sem serem 1ª pessoa; 'sou', 'tenho' e 'pudéssemos' são
        base = self.NO_NUMBER + " Os próximos passos e os últimos ajustes ficam para a revisão."
        self.assertIn("voice.first_person", ids(lint.lint_text(base, platform="linkedin")))
        for extra in ("Sou o mantenedor do projeto.", "Tenho dúvidas sobre o resultado.", "Talvez pudéssemos medir de novo.",
                      "Construímos o índice em uma tarde."):
            with self.subTest(extra=extra):
                self.assertNotIn("voice.first_person", ids(lint.lint_text(base + " " + extra, platform="linkedin")))

    def test_tag_bait_needs_a_person_not_a_git_tag(self):
        # regra por idioma: a frase em inglês vai num post em inglês, a em português num post em português
        for base, text in ((GOOD_EN, "Next step: tag your Docker images with git SHAs and tag a release from CI."),
                           (GOOD_PT, "Marque seu calendário: meetup de Rust em março, com transmissão aberta e gravação.")):
            with self.subTest(text=text):
                self.assertNotIn("cta.engagement_bait", ids(lint.lint_text(base + "\n\n" + text, platform="linkedin")))
        for base, text in ((GOOD_PT, "Marque um amigo que precisa disso."), (GOOD_EN, "Tag a friend who needs this."),
                           (GOOD_PT, "Marque alguém do seu time.")):
            with self.subTest(text=text):
                self.assertIn("cta.engagement_bait", ids(lint.lint_text(base + "\n\n" + text, platform="linkedin")))

    def test_common_tech_acronyms_are_not_shouting(self):
        r = lint.lint_text("Show HN: NGINX and OWASP checks for your README", platform="hn", kind="title")
        self.assertFalse([f for f in r["findings"] if f["id"] == "hn.title" and "MAIÚSCULAS" in f["message"]], r["findings"])

    def test_linkedin_only_rules_do_not_fire_on_other_platforms(self):
        for plat in ("bluesky", "threads", "hn", "reddit"):
            with self.subTest(platform=plat):
                r = lint.lint_text(self.NO_NUMBER, platform=plat)
                self.assertNotIn("voice.first_person", ids(r))
                self.assertNotIn("hook.number", ids(r))
        # o X continua no escopo de hook.number (Flypost + dados de fundadores no X), mas não no de 1ª pessoa
        r = lint.lint_text(self.NO_NUMBER, platform="x")
        self.assertIn("hook.number", ids(r))
        self.assertNotIn("voice.first_person", ids(r))
        self.assertIn("voice.first_person", ids(lint.lint_text(self.NO_NUMBER, platform="linkedin")))

    def test_checklist_fold_item_is_na_outside_linkedin(self):
        for text in (GOOD_PT, GOOD_EN):
            for plat in ("x", "bluesky", "threads", "hn", "reddit"):
                with self.subTest(platform=plat, lang=text[:12]):
                    item = next(c for c in lint.lint_text(text, platform=plat)["checklist"] if c["n"] == 1)
                    self.assertEqual(item["status"], "n/a")
                    self.assertEqual(item["rules"], [])
        item = next(c for c in lint.lint_text(GOOD_PT, platform="linkedin")["checklist"] if c["n"] == 1)
        self.assertEqual(item["status"], "ok")


class NativeCountTests(unittest.TestCase):
    """T11: a saída expõe a contagem nativa da rede, por post e por thread."""

    def test_post_native_uses_the_platform_unit_and_limit(self):
        li = lint.lint_text(GOOD_PT, platform="linkedin")
        self.assertEqual(li["native"], {"count": lint.tu.utf16_len(GOOD_PT), "limit": 3000, "label": "unidades UTF-16"})
        x = lint.lint_text("a" * 280, platform="x")
        self.assertEqual(x["native"], {"count": 280, "limit": 280, "label": "peso do X (URL = 23, emoji/CJK = 2)"})
        premium = lint.lint_text("a" * 280, platform="x", premium=True)
        self.assertEqual(premium["native"]["limit"], 25000)
        self.assertEqual(lint.lint_text("a" * 300, platform="bluesky")["native"]["limit"], 300)
        self.assertEqual(lint.lint_text("a" * 500, platform="threads")["native"]["limit"], 500)

    def test_thread_native_lists_each_post(self):
        bodies = ["x" * 100, "y" * 140, "z" * 193, "w" * 209, "v" * 50]
        text = "\n\n---\n\n".join(bodies)
        for plat, limit, counter in (("x", 280, lint.tu.x_weighted_len), ("threads", 500, lint.tu.threads_len),
                                     ("bluesky", 300, lint.tu.grapheme_len)):
            with self.subTest(platform=plat):
                native = lint.lint_text(text, platform=plat, kind="thread")["native"]
                self.assertTrue(native["label"])
                self.assertEqual([p["post"] for p in native["posts"]], [1, 2, 3, 4, 5])
                self.assertEqual([p["count"] for p in native["posts"]], [counter(b) for b in bodies])
                self.assertEqual([p["limit"] for p in native["posts"]], [limit] * 5)

    def test_thread_accepts_numbered_posts_too(self):
        text = "\n\n".join(f"{i}/ post número {i} com um número real: {i}." for i in range(1, 6))
        native = lint.lint_text(text, platform="x", kind="thread")["native"]
        self.assertEqual(len(native["posts"]), 5)
        self.assertEqual(native["posts"][0]["post"], 1)


class BlueprintTests(unittest.TestCase):
    """T12: molde `case-cliente`, regexes ancoradas e benchmark com amostra pequena."""

    CASE_OK = (
        "Reduzimos o tempo de fechamento de 14 dias para 3 dias no cliente X. "
        "Medimos pelo dashboard financeiro na janela de janeiro a março. "
        "O cliente autorizou a publicação do número. "
        "No mesmo período também mudamos o ERP. "
        "Limitação: outro time pode ter outro resultado."
    )

    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_case_cliente_is_listed(self):
        code, out = self.run_cli(["blueprint", "case-cliente"])
        self.assertEqual(code, 0)
        self.assertIn("Case de cliente", out)
        self.assertIn("antes/depois", out)

    def test_case_cliente_flags_every_missing_element(self):
        r = lint.lint_text("Melhoramos o processo e o time comemorou.", platform="linkedin", blueprint="case-cliente")
        found = {f["id"] for f in r["findings"] if f["id"].startswith("blueprint.case-cliente.")}
        self.assertEqual(found, {
            "blueprint.case-cliente.before_after",
            "blueprint.case-cliente.methodology",
            "blueprint.case-cliente.client_auth",
            "blueprint.case-cliente.other_changes",
            "blueprint.case-cliente.limits",
        })

    def test_case_cliente_accepts_a_complete_case(self):
        r = lint.lint_text(self.CASE_OK, platform="linkedin", blueprint="case-cliente")
        self.assertEqual([f["id"] for f in r["findings"] if f["id"].startswith("blueprint.case-cliente.")], [])

    def test_saveable_decision_rule_needs_a_word_boundary(self):
        bad = lint.lint_text("Fase 5 da base de classe.", platform="linkedin", blueprint="saveable")
        self.assertIn("blueprint.saveable.decision_rule", {f["id"] for f in bad["findings"] if f["severity"] == "warn"})
        good = lint.lint_text("Se o time cresce, escolha o plano B; medimos 3 projetos.", platform="linkedin", blueprint="saveable")
        self.assertNotIn("blueprint.saveable.decision_rule", {f["id"] for f in good["findings"]})

    def test_benchmark_accepts_min_median_max_for_a_small_sample(self):
        small = ("Mediana de 3 execuções no M1, versão 2.1 do banco: 84ms. Reprodução em github.com/a/b. "
                 "Ponto de partida, não vale para produção.")
        r = lint.lint_text(small, platform="hn", blueprint="benchmark")
        self.assertNotIn("blueprint.benchmark.percentiles", {f["id"] for f in r["findings"]})
        big = ("Mediana de 40 execuções no M1, versão 2.1 do banco: 84ms. Script em github.com/a/b. "
               "Em produção pode variar.")
        r2 = lint.lint_text(big, platform="hn", blueprint="benchmark")
        self.assertIn("blueprint.benchmark.percentiles", {f["id"] for f in r2["findings"]})

    def test_benchmark_limits_accept_scope_caveats(self):
        for phrase in ("ponto de partida", "não vale para", "só nesta máquina"):
            with self.subTest(phrase=phrase):
                text = f"Medimos 84ms em 3 rodadas no M1, versão 2.1. {phrase}."
                r = lint.lint_text(text, platform="hn", blueprint="benchmark")
                self.assertNotIn("blueprint.benchmark.limits", {f["id"] for f in r["findings"]})


class AccumulationTests(unittest.TestCase):
    ONE = "Cortamos o p99 de 200ms para 84ms. Vamos mergulhar nisso: o índice composto em orders(customer_id, created_at) resolveu o seq scan de 3 milhões de linhas."

    def test_single_weak_signal_does_not_fail(self):
        r = lint.lint_text(self.ONE, platform="linkedin")
        self.assertIn("ai.staged_opener", flagged(r))
        self.assertNotIn("ai.accumulation", ids(r))
        self.assertEqual(r["counts"]["error"], 0)

    def test_two_families_warn_and_three_fail(self):
        two = self.ONE + " Não é apenas um índice, é uma mudança de paradigma."
        r2 = lint.lint_text(two, platform="linkedin")
        self.assertIn("ai.accumulation", ids(r2, "warn"))
        three = two + "\n\nDeixe isso assentar."
        r3 = lint.lint_text(three, platform="linkedin")
        self.assertIn("ai.accumulation", ids(r3, "error"))
        self.assertEqual(r3["verdict"], "reprovado")

    def test_em_dash_alone_is_only_informational(self):
        r = lint.lint_text("Medimos 84ms — antes eram 200ms — no p99 — com o índice novo no Postgres 16.", platform="linkedin")
        self.assertIn("format.em_dash", ids(r, "info"))
        self.assertNotIn("format.em_dash", flagged(r))

    def test_findings_carry_an_evidence_grade(self):
        r = lint.lint_text("a" * 3100, platform="linkedin")
        f = next(x for x in r["findings"] if x["id"] == "limit.text")
        self.assertEqual(f["grade"], "oficial")


class FormattingAndSafetyTests(unittest.TestCase):
    def test_unicode_bold_detected(self):
        bold = "".join(chr(0x1D5EF + i) for i in range(10))  # letras matemáticas em negrito
        r = lint.lint_text(f"Resultado final: {bold} e mais texto comum para o post ter corpo suficiente.", platform="linkedin")
        self.assertIn("unicode.bold", ids(r))

    def test_secrets_are_flagged_and_masked(self):
        key = ("sk-or-" + "v1-" + "0123456789abcdef" * 2)
        r = lint.lint_text(f"Veja meu script: export OPENROUTER_API_KEY={key} e rode.", platform="linkedin")
        self.assertIn("secrets.leak", ids(r, "error"))
        self.assertNotIn(key, json.dumps(r))
        self.assertNotIn("0123456789abcdef0123456789abcdef", json.dumps(r))

    def test_pii_warns(self):
        r = lint.lint_text("Fale comigo: fulano@empresa.com.br ou (11) 91234-5678 sobre o projeto.", platform="linkedin")
        self.assertIn("privacy.pii", ids(r, "warn"))

    def test_chatbot_artifacts(self):
        r = lint.lint_text("Claro! Aqui está o seu post para o LinkedIn:\n\nLançamos a v2 hoje. Espero que isso ajude!", platform="linkedin")
        self.assertIn("ai.chatbot_artifact", ids(r, "error"))
        r2 = lint.lint_text("Veja https://exemplo.com/a?utm_source=chatgpt.com o resultado de 3x.", platform="linkedin")
        self.assertIn("links.utm_chatbot", ids(r2, "error"))

    def test_em_dash_policy(self):
        three = "Rápido — seguro — escalável. Medimos 84ms — e só. Sem mais conversa — ponto."
        self.assertIn("format.em_dash", ids(lint.lint_text(three, platform="linkedin"), "info"))

    def test_no_false_positives_on_technical_text(self):
        tech = ("Abri o milestone v1.4 no GitHub e fechei 12 issues. O cenário de teste usa Playwright com viewport em landscape mode. "
                "O build passou de 9 para 4 minutos. Falta migrar o parser (PR 218).")
        r = lint.lint_text(tech, platform="linkedin")
        self.assertEqual(r["counts"]["error"], 0)
        self.assertNotIn("lex.blacklist", ids(r, "warn"))

    def test_empty_text_is_an_error(self):
        with self.assertRaises(AdError):
            lint.lint_text("   ", platform="linkedin")
        with self.assertRaises(AdError):
            lint.lint_text("texto", platform="myspace")

    def test_checklist_has_ten_items(self):
        r = lint.lint_text(GOOD_PT, platform="linkedin")
        self.assertEqual([c["n"] for c in r["checklist"]], list(range(1, 11)))
        self.assertEqual(r["checklist"][1]["status"], "manual")


class VerdictAndLanguageTests(unittest.TestCase):
    """T13: o veredito é de FORMA, o item 3 não promete 'anti-IA' e o português declara a tradução."""

    FOOTER = "Mede forma (limites, padrões, resíduos, segredos). Não verifica fatos, autoria nem detectores de IA."
    PT_CAVEAT = ("padrão catalogado em inglês e traduzido; frequência em português não validada; "
                 "kb: ai.wikipedia.pt-translation-not-frequency")

    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_footer_is_in_the_result_and_in_json(self):
        self.assertEqual(lint.lint_text(GOOD_PT, platform="linkedin")["footer"], self.FOOTER)
        code, out = self.run_cli(["lint", "--text", GOOD_PT, "--platform", "linkedin", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["footer"], self.FOOTER)

    def test_checklist_item_three_no_longer_promises_an_anti_ai_filter(self):
        item = next(c for c in lint.lint_text(GOOD_PT, platform="linkedin")["checklist"] if c["n"] == 3)
        self.assertEqual(item["title"], "Padrões de texto genérico (sinais fracos)")

    def test_portuguese_rhetorical_patterns_carry_the_translation_caveat(self):
        pt = "Não é apenas um índice, é uma mudança de paradigma.\n\nDeixe isso assentar."
        found = {f["id"]: f for f in lint.lint_text(pt, platform="linkedin")["findings"]}
        for rule_id in ("ai.negative_parallelism", "ai.dramatic_closer"):
            with self.subTest(rule=rule_id):
                self.assertIn(self.PT_CAVEAT, found[rule_id]["message"])
        en = "It's not just a tool, it's a game changer."
        for f in lint.lint_text(en, platform="linkedin")["findings"]:
            if f["id"] in ("ai.negative_parallelism", "ai.dramatic_closer"):
                self.assertNotIn("padrão catalogado em inglês e traduzido", f["message"])

    def test_accumulation_declares_english_studies_and_the_flypost_number(self):
        text = (AccumulationTests.ONE + " Não é apenas um índice, é uma mudança de paradigma."
                "\n\nDeixe isso assentar.")
        acc = next(f for f in lint.lint_text(text, platform="linkedin")["findings"] if f["id"] == "ai.accumulation")
        self.assertIn("estudos em inglês; leitores não especialistas ficaram perto do acaso", acc["message"])
        self.assertIn("≈24% menos reações (Flypost, observacional)", acc["message"])

    def test_hn_comment_flags_emoji_and_hype(self):
        r = lint.lint_text("Check it out! 🚀 This thing is game-changing.", platform="hn", kind="comment")
        hn = [f["message"] for f in r["findings"] if f["id"] == "hn.body" and f["severity"] == "warn"]
        self.assertTrue(any("emoji" in m for m in hn), hn)
        self.assertTrue(any("Check it out" in m for m in hn), hn)


class SecretDetectionV3Tests(unittest.TestCase):
    """T30: segredos escondidos (linha quebrada, zero-width, %2D, prefixo colado, hex) e placeholders."""

    KEY = "sk-or-" + "v1-" + "0123456789abcdef" * 2

    def assert_secret_is_masked(self, text, value):
        r = lint.lint_text(text, platform="linkedin")
        self.assertIn("secrets.leak", ids(r, "error"))
        dump = json.dumps(r, ensure_ascii=False)
        self.assertNotIn(value[4:], dump)
        self.assertTrue(all("secrets.leak" != f["id"] or value[4:] not in " ".join(f["evidence"]) for f in r["findings"]))
        return r

    def test_secret_broken_across_two_lines(self):
        broken = self.KEY[:20] + "\n" + self.KEY[20:]
        self.assert_secret_is_masked(f"Meu script:\n{broken}\nfim.", self.KEY)
        masked = lint.redact_text(f"Meu script:\n{broken}\nfim.")
        self.assertIn("[segredo mascarado]", masked)
        self.assertNotIn(self.KEY[4:], masked)

    def test_zero_width_inside_the_value(self):
        hidden = self.KEY[:8] + "\u200b" + self.KEY[8:]
        self.assert_secret_is_masked(f"Use {hidden} no teste.", self.KEY)

    def test_percent_encoded_separator(self):
        encoded = "sk-or%2Dv1-" + "0123456789abcdef" * 2
        self.assert_secret_is_masked(f"Use {encoded} no teste.", encoded)

    def test_glued_prefix_is_still_detected(self):
        glued = "abc" + self.KEY
        self.assert_secret_is_masked(f"Script {glued} pronto.", self.KEY)
        self.assertIn("secrets.leak", ids(lint.lint_text(f"script:{glued}", platform="linkedin"), "error"))

    def test_long_hex_after_api_key(self):
        hex_value = "ab12" * 12  # 48 caracteres hexadecimais
        r = lint.lint_text(f"OPENROUTER_API_KEY={hex_value} e rode o script.", platform="linkedin")
        self.assertIn("secrets.leak", ids(r, "error"))
        dump = json.dumps(r, ensure_ascii=False)
        self.assertNotIn(hex_value, dump)
        self.assertNotIn(hex_value[4:], dump)

    def test_placeholders_are_not_secrets(self):
        for text in ("sk-or-v1-" + "x" * 24, "<sua-chave>", "token=***"):
            with self.subTest(text=text):
                self.assertEqual(lint.find_secret_names("Use " + text + " no exemplo."), [])
                self.assertNotIn("secrets.leak", ids(lint.lint_text("Use " + text + " no exemplo.", platform="linkedin")))
        self.assertEqual(lint.redact_text("sk-or-v1-" + "x" * 24), "sk-or-v1-" + "x" * 24)

    def test_exact_secret_never_shows_more_than_four_characters(self):
        masked = lint.redact_text(f"chave {self.KEY} fim")
        self.assertNotIn(self.KEY[4:], masked)
        self.assertTrue(masked.startswith("chave sk-o…("), masked)
        self.assertEqual(lint.find_secret_names("x " + self.KEY + " y"), ["OpenAI/OpenRouter key"])


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_lint_json_and_exit_codes(self):
        code, out = self.run_cli(["lint", "--text", GOOD_PT, "--platform", "linkedin", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"], "aprovado")
        code, out = self.run_cli(["lint", "--text", SLOP_PT, "--platform", "linkedin"])
        self.assertEqual(code, 1)
        self.assertIn("REPROVADO", out)

    def test_strict_turns_warnings_into_failure(self):
        text = "Pensando nisso.\n\nHoje percebi algo sobre produtividade e equipes técnicas que vale a pena registrar aqui no feed."
        self.assertEqual(self.run_cli(["lint", "--text", text, "--platform", "linkedin"])[0], 0)
        self.assertEqual(self.run_cli(["lint", "--text", text, "--platform", "linkedin", "--strict"])[0], 1)

    def test_fold_and_limits_commands(self):
        code, out = self.run_cli(["fold", "--text", GOOD_PT, "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["mobile_text"]), 140)
        code, out = self.run_cli(["limits", "linkedin"])
        self.assertEqual(code, 0)
        self.assertIn("3000", out)

    def test_rules_listing(self):
        code, out = self.run_cli(["rules"])
        self.assertEqual(code, 0)
        self.assertIn("ai.negative_parallelism", out)


if __name__ == "__main__":
    unittest.main()
