"""T71: saída em inglês (`--output-lang en`) sem reescrever o motor.

O português continua sendo a fonte: estes testes provam que (1) toda regra de `lint.RULE_META` tem tradução e
imprime mensagem/correção em inglês, (2) o texto em inglês não recebe léxico português (e vice-versa),
(3) a saída padrão em português não mudou e (4) sem tradução a linha cai para o português com o prefixo `[pt]`.
"""

import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from adlib import cli, lint  # noqa: E402

MESSAGES = json.loads((ROOT / "data" / "messages.en.json").read_text(encoding="utf-8"))
KEY = "sk-or-" + "v1-" + "0123456789abcdef" * 2

# Regras que existem em RULE_META mas não são emitidas por nenhum texto (placeholders de documentação/estrutura).
STRUCTURAL = {"alt.text", "blueprint.*", "blueprint.missing", "fold.preview"}
EXTRA_STRUCTURAL = {"alt.empty"}  # o motor recusa texto vazio antes de a regra rodar; a tradução existe para o catálogo

# Um texto por regra emitível, com a plataforma e o tipo que a disparam.
FIXTURES = {
    "ai.accumulation": ("linkedin", "post", "Cortamos o p99 de 200ms para 84ms. Vamos mergulhar nisso: o índice composto resolveu. Não é apenas um índice, é uma mudança de paradigma.\n\nDeixe isso assentar."),
    "ai.aphorism": ("linkedin", "post", "No final do dia, o que importa é o time. Medimos 84ms no p99 com o índice composto."),
    "ai.chatbot_artifact": ("linkedin", "post", "Claro! Aqui está o seu post:\n\nLançamos a v2 hoje."),
    "ai.dramatic_closer": ("linkedin", "post", "Medimos 84ms no p99 com um índice composto no Postgres 16.\n\nDeixe isso assentar."),
    "ai.negative_parallelism": ("linkedin", "post", "Não é apenas um índice, é uma mudança de paradigma."),
    "ai.staged_opener": ("linkedin", "post", "Vamos mergulhar nisso: medimos 84ms no p99."),
    "ai.strawman": ("linkedin", "post", "Não estou dizendo que é fácil, mas medimos 84ms no p99."),
    "close.generic_question": ("linkedin", "post", "Medimos 84ms no p99 com o índice composto.\n\nO que você acha?"),
    "close.question": ("linkedin", "post", "Medimos 84ms no p99 com o índice composto e o pool em 40.\n\nVale trocar particionamento por índice nesta tabela?"),
    "cta.engagement_bait": ("linkedin", "post", 'Medimos 84ms no p99.\n\nComente "QUERO" para receber o guia.'),
    "draft.placeholder": ("linkedin", "post", "[PREENCHER: número real] no p99."),
    "fold.blank_line": ("linkedin", "post", "Pensando nisso.\n\nHoje percebi algo sobre produtividade e equipes técnicas que vale a pena registrar aqui no feed."),
    "fold.hook_cut": ("linkedin", "post", "Esta é uma frase de abertura muito longa que não chega ao ponto " * 4 + "\n\nResto."),
    "format.broetry": ("linkedin", "post", "Primeira linha curta.\n\nSegunda linha curta.\n\nTerceira linha curta.\n\nQuarta linha curta.\n\nQuinta linha curta.\n\nSexta linha curta."),
    "format.chatbot_residue": ("linkedin", "post", "**Negrito** no meio do texto com 84ms de p99."),
    "format.curly_quotes": ("linkedin", "post", "Ele disse “ok” e depois “vamos” medir 84ms no p99."),
    "format.em_dash": ("linkedin", "post", "Medimos 84ms — antes eram 200ms — no p99."),
    "format.emoji_bullets": ("linkedin", "post", "🚀 Produtividade: ganhe tempo\n✅ Qualidade: entregue mais\n💡 Inovação: mude o mindset"),
    "format.markdown": ("linkedin", "post", "# Título do post\n\nMedimos 84ms no p99."),
    "format.paragraph_wall": ("linkedin", "post", "palavra " * 100),
    "format.title_case": ("linkedin", "post", "This Is A Title Case Line\n\nWe measured 84ms at p99."),
    "hashtags.block_end": ("linkedin", "post", "Medimos 84ms no p99 com índice composto.\n\n#Rust #Postgres #Benchmark"),
    "hashtags.count": ("linkedin", "post", "Medimos 84ms no p99. #Rust #Postgres #Benchmark"),
    "hashtags.format": ("threads", "post", "Lançamos o projeto #" + "a" * 60 + " e medimos 3x menos memória"),
    "hn.body": ("hn", "comment", "Check it out! 🚀 This thing is game-changing."),
    "hn.title": ("hn", "title", "SHOW HN: The BEST and FASTEST revolutionary database ever!!!"),
    "hook.number": ("linkedin", "post", "A latência da API caiu com um índice composto no Postgres; o time mediu antes e depois no mesmo ambiente, com acompanhamento em cada rodada de teste durante dois dias seguidos."),
    "hook.prescriptive": ("linkedin", "post", "Você deveria migrar para Postgres 16. Medimos 84ms no p99."),
    "hook.question": ("linkedin", "post", "Vale a pena trocar índice por particionamento?\n\nMedimos 84ms no p99."),
    "hook.unpopular_opinion": ("linkedin", "post", "Opinião impopular: índice composto resolve. Medimos 84ms no p99."),
    "lex.blacklist": ("linkedin", "post", "No cenário atual de desenvolvimento, é fundamental notar que a jornada é sobre alavancar o potencial da IA. Além disso, a sinergia do ecossistema é crucial."),
    "lex.cluster": ("linkedin", "post", "No cenário atual de desenvolvimento, é fundamental notar que a jornada é sobre alavancar o potencial da IA. Além disso, a sinergia do ecossistema é crucial."),
    "limit.bytes": ("bluesky", "post", "a" * 3001),
    "limit.text": ("linkedin", "post", "a" * 3100),
    "limit.title": ("hn", "title", "Show HN: " + "x" * 80),
    "links.body": ("linkedin", "post", "Cortamos o p99 de https://github.com/a/b para 84ms com um índice composto."),
    "links.count": ("threads", "post", " ".join(f"https://example.com/{i}" for i in range(6))),
    "links.first_comment": ("linkedin", "post", "Medimos 84ms no p99.\n\nLink nos comentários."),
    "links.utm_chatbot": ("linkedin", "post", "Veja https://exemplo.com/a?utm_source=chatgpt.com o resultado de 3x."),
    "privacy.pii": ("linkedin", "post", "Fale comigo: fulano@empresa.com.br ou (11) 91234-5678 sobre o projeto."),
    "proof.first_hand": ("linkedin", "post", "A latência da API caiu com um índice composto no Postgres; o time mediu antes e depois no mesmo ambiente, com acompanhamento em cada rodada de teste durante dois dias seguidos e depois comparou com a média do trimestre anterior num relatório interno revisado por três pessoas que acompanharam a migração inteira e validaram o resultado final."),
    "reddit.disclosure": ("reddit", "post", "I built a tool for Postgres indexes and measured 84ms at p99."),
    "reddit.title": ("reddit", "title", "x" * 101),
    "secrets.leak": ("linkedin", "post", f"Veja meu script: export OPENROUTER_API_KEY={KEY} e rode."),
    "style.burstiness": ("linkedin", "post", "O time mediu o p99 hoje. O índice ficou pronto ontem. A API respondeu muito bem. O pool foi para quarenta. O banco ficou bem estável. O gráfico mostrou a queda."),
    "style.long_sentence": ("linkedin", "post", "A implementação arquitetural da infraestrutura computacional contemporânea exige considerações metodológicas substanciais relativamente à otimização sistemática dos mecanismos de persistência distribuída e à coordenação consistente entre os componentes heterogêneos do sistema durante a fase de transição e também na operação contínua do ambiente produtivo."),
    "style.reading_level": ("linkedin", "post", "A implementação arquitetural da infraestrutura computacional contemporânea exige considerações metodológicas substanciais relativamente à otimização sistemática dos mecanismos de persistência distribuída e à coordenação consistente entre os componentes heterogêneos do sistema durante a fase de transição, especialmente quando a organização opera múltiplas plataformas heterogêneas e precisa conciliar requisitos regulatórios complexos com metas operacionais ambiciosas e prazos reduzidos."),
    "style.rule_of_three": ("linkedin", "post", "É rápido, seguro e escalável, com 84ms no p99."),
    "unicode.bold": ("linkedin", "post", "Resultado final: " + "".join(chr(0x1D5EF + i) for i in range(10)) + " e mais texto comum para o post ter corpo suficiente."),
    "voice.first_person": ("linkedin", "post", "A latência da API caiu com um índice composto no Postgres; o time mediu antes e depois no mesmo ambiente, com acompanhamento em cada rodada de teste durante dois dias seguidos e comparou os resultados."),
    "x.first_tweet_link": ("x", "thread", "Cortamos o p99 para 84ms: https://github.com/a/b\n\n---\n\nO índice composto resolveu o seq scan."),
    "x.thread": ("x", "thread", "a" * 300 + "\n\n---\n\nb"),
    "youtube.chapters": ("youtube", "post", "Demo do pgcrate: migrar 40 tabelas.\n\n00:05 Instalação\n01:10 Migração\n02:30 Resultado"),
}

# Ids emitidos que não estão em RULE_META (alt.* e privacy.revenue) também precisam de inglês.
EXTRA_FIXTURES = {
    "alt.max_chars": ("x", "alt", "a " * 600),
    "alt.filler_prefix": ("bluesky", "alt", "Imagem de um gráfico azul"),
    "alt.hashtags": ("x", "alt", "Gráfico de barras com a queda do p99 #benchmark"),
    "alt.too_short": ("x", "alt", "Gráfico do p99"),
    "privacy.revenue": ("linkedin", "post", "A receita passou de 12000 por mês e o time mediu 84ms no p99."),
}


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def cli_findings(text, platform, kind, output_lang):
    code, out, err = run_cli(["lint", "--text", text, "--platform", platform, "--kind", kind,
                              "--output-lang", output_lang, "--json"])
    if code not in (0, 1):
        raise AssertionError(f"lint falhou ({code}): {err}")
    return json.loads(out)["findings"]


def finding_for(findings, rule_id):
    return next((f for f in findings if f["id"] == rule_id), None)


def png(w, h):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class TranslationCatalogTests(unittest.TestCase):
    def test_every_rule_meta_id_has_message_and_fix_in_english(self):
        for rule_id in sorted(lint.RULE_META):
            with self.subTest(rule=rule_id):
                entry = MESSAGES.get(rule_id)
                self.assertIsInstance(entry, dict, f"{rule_id} sem entrada em data/messages.en.json")
                self.assertIsInstance(entry.get("message"), str)
                self.assertTrue(entry["message"].strip(), f"{rule_id} sem mensagem")
                self.assertIsInstance(entry.get("fix"), str)
                self.assertNotIn("[pt]", entry.get("message", ""))

    def test_ui_and_checklist_blocks_exist(self):
        for key in ("footer", "lint.header", "lint.fix", "severity.error", "verdict.reprovado"):
            self.assertIn(key, MESSAGES["_ui"], key)
        self.assertEqual(sorted(MESSAGES["_checklist"], key=int), [str(n) for n in range(1, 11)])
        self.assertIn("native.utf16", MESSAGES["_labels"])


class EnglishOutputRuleTests(unittest.TestCase):
    def test_the_fixture_table_covers_every_rule_id(self):
        covered = set(FIXTURES) | STRUCTURAL
        self.assertEqual(sorted(set(lint.RULE_META) - covered), [])
        self.assertEqual(sorted(covered - set(lint.RULE_META)), [])

    def test_every_rule_id_emits_english_with_output_lang_en(self):
        for rule_id, (platform, kind, text) in sorted(FIXTURES.items()):
            with self.subTest(rule=rule_id):
                en = finding_for(cli_findings(text, platform, kind, "en"), rule_id)
                self.assertIsNotNone(en, f"{rule_id} não disparou com o texto do teste")
                pt = finding_for(lint.lint_text(text, platform=platform, kind=kind)["findings"], rule_id)
                self.assertIsNotNone(pt, f"{rule_id} não disparou em português")
                self.assertFalse(en["message"].startswith("[pt]"), en["message"])
                self.assertNotIn("{", en["message"])
                self.assertNotIn("}", en["message"])
                self.assertNotEqual(en["message"], pt["message"], f"{rule_id} ainda imprime a mensagem em português")
                if pt["fix"]:
                    self.assertFalse(en["fix"].startswith("[pt]"), en["fix"])
                    self.assertNotEqual(en["fix"], pt["fix"], f"{rule_id} ainda imprime a correção em português")

    def test_extra_emitted_ids_are_also_translated(self):
        for rule_id, (platform, kind, text) in sorted(EXTRA_FIXTURES.items()):
            with self.subTest(rule=rule_id):
                en = finding_for(cli_findings(text, platform, kind, "en"), rule_id)
                self.assertIsNotNone(en, f"{rule_id} não disparou")
                self.assertFalse(en["message"].startswith("[pt]"), en["message"])
                self.assertNotIn("{", en["message"])
        for rule_id in sorted(EXTRA_STRUCTURAL):
            with self.subTest(rule=rule_id):
                entry = MESSAGES[rule_id]
                self.assertTrue(entry["message"].strip())
                self.assertIsInstance(entry["fix"], str)

    def test_missing_translation_falls_back_to_portuguese_with_prefix(self):
        f = lint.Finding("regra.que.nao.existe", "warn", "Mensagem em português.", "Corrija em português.")
        lint._localize([f])
        self.assertTrue(f.message.startswith("[pt] "), f.message)
        self.assertTrue(f.fix.startswith("[pt] "), f.fix)


class CliLanguageTests(unittest.TestCase):
    SLOP = ("No cenário atual de desenvolvimento, é fundamental notar que a jornada não é apenas sobre código, é sobre soluções robustas.\n\n"
            "Vamos mergulhar nisso. Aqui vai a verdade: alavancar o potencial é crucial.\n\nDeixe isso assentar.\n\n"
            'O que você acha? Comente "QUERO"! #IA #Tech #Dev')

    def test_lint_text_mode_is_english(self):
        code, out, err = run_cli(["lint", "--text", self.SLOP, "--platform", "linkedin", "--output-lang", "en"])
        self.assertEqual(code, 1, err)
        for expected in ("VERDICT: FAILED", "Pre-publication checklist", "        Fix:", "        Evidence:", "Sources for the triggered rules"):
            self.assertIn(expected, out)
        for portuguese in ("VEREDITO", "REPROVADO", "Como corrigir:", "Evidência:", "Fontes das regras acionadas", "Checklist pré-publicação"):
            self.assertNotIn(portuguese, out)

    def test_json_carries_english_findings_and_footer(self):
        code, out, _ = run_cli(["lint", "--text", self.SLOP, "--platform", "linkedin", "--output-lang", "en", "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertTrue(data["footer"].startswith("Measures form"))
        acc = next(f for f in data["findings"] if f["id"] == "ai.accumulation")
        self.assertTrue(acc["message"].startswith("Accumulation of AI-text signals"))
        self.assertEqual(data["checklist"][0]["title"], "Fold test (140 characters / 3 lines)")

    def test_auto_follows_the_detected_language(self):
        english = "We cut p99 latency from 200ms to 84ms without adding a cache. Every request opened a new Postgres connection."
        code, out, _ = run_cli(["lint", "--text", english, "--platform", "linkedin", "--output-lang", "auto"])
        self.assertEqual(code, 0)
        self.assertIn("language en", out)
        code, out, _ = run_cli(["lint", "--text", "Cortei a latência p99 da API de 200ms para 84ms sem cache.", "--platform", "linkedin", "--output-lang", "auto"])
        self.assertIn("idioma pt", out)

    def test_default_output_is_identical_to_explicit_pt(self):
        for argv in (["lint", "--text", self.SLOP, "--platform", "linkedin"],
                     ["lint", "--text", self.SLOP, "--platform", "linkedin", "--json"],
                     ["limits", "linkedin"],
                     ["limits", "all"]):
            with self.subTest(argv=argv[:2]):
                _, default, _ = run_cli(argv)
                _, explicit, _ = run_cli(argv + ["--output-lang", "pt"])
                self.assertEqual(default, explicit)


class LexiconLanguageTests(unittest.TestCase):
    def test_short_portuguese_text_keeps_the_portuguese_lexicon(self):
        text = "Ademais outrossim adicionalmente nesse sentido em suma em conclusão."
        auto = lint.lint_text(text, platform="linkedin", lang="auto")
        # texto curto em PT cai em `und`; o fallback preserva o comportamento histórico
        self.assertEqual(auto["lang"], "und")
        self.assertIn("lex.cluster", {f["id"] for f in auto["findings"]})

    def test_und_english_text_does_not_receive_the_portuguese_lexicon(self):
        text = "Adicionalmente, ecossistema vibrante, cenário intrincado and meticuloso."
        auto = lint.lint_text(text, platform="linkedin", lang="auto")
        self.assertEqual(auto["lang"], "und")
        self.assertNotIn("lex.blacklist", {f["id"] for f in auto["findings"]})
        self.assertNotIn("lex.cluster", {f["id"] for f in auto["findings"]})
        # a mesma frase declarada em português continua disparando o léxico PT (a regex não mudou)
        pt = lint.lint_text(text, platform="linkedin", lang="pt")
        self.assertIn("lex.blacklist", {f["id"] for f in pt["findings"]})

    def test_english_text_does_not_use_the_portuguese_lexicon(self):
        text = "We use robusta synergies across the platform and it is seamless and scalable."
        r = lint.lint_text(text, platform="linkedin", lang="auto")
        self.assertEqual(r["lang"], "en")
        evidence = " ".join(e for f in r["findings"] if f["id"].startswith("lex.") for e in f["evidence"]).lower()
        self.assertNotIn("robusta", evidence)

    def test_portuguese_text_does_not_use_the_english_lexicon(self):
        text = "Medimos 84ms no p99 com o índice composto e o time validou no mesmo ambiente."
        r = lint.lint_text(text + " Seamless.", platform="linkedin", lang="pt")
        evidence = " ".join(e for f in r["findings"] if f["id"].startswith("lex.") for e in f["evidence"]).lower()
        self.assertNotIn("seamless", evidence)

    def test_language_gate_is_explicit(self):
        self.assertTrue(lint._lang_ok("both", "en"))
        self.assertTrue(lint._lang_ok("en", "en"))
        self.assertFalse(lint._lang_ok("pt", "en"))
        self.assertFalse(lint._lang_ok("pt", "und"))
        self.assertEqual(lint._fallback_lang("Vamos mergulhar nisso"), "pt")
        self.assertEqual(lint._fallback_lang("Check it out, this thing is game-changing"), "en")

    def test_english_lexicon_message_drops_the_portuguese_corpus_caveat(self):
        text = "No cenário atual de desenvolvimento, é fundamental notar que a jornada é sobre alavancar o potencial da IA. Além disso, a sinergia do ecossistema é crucial."
        r = lint.lint_text(text, platform="linkedin", output_lang="en")
        lex = next(f for f in r["findings"] if f["id"] == "lex.blacklist")
        self.assertNotIn("português", lex["message"].lower())
        self.assertNotIn("Portuguese", lex["message"])
        self.assertIn("indication, not proof", lex["message"])


class OtherCommandsTests(unittest.TestCase):
    def test_limits_renders_english_labels(self):
        code, out, _ = run_cli(["limits", "linkedin", "--output-lang", "en"])
        self.assertEqual(code, 0)
        self.assertIn("limits and policies", out)
        self.assertIn("Text: up to 3000", out)
        self.assertNotIn("limites e políticas", out)

    def test_image_check_renders_english_header_and_fix_label(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "capa.png")
            path.write_bytes(png(4, 5))
            code, out, _ = run_cli(["image-check", str(path), "--platform", "linkedin", "--output-lang", "en"])
            self.assertEqual(code, 0, out)
            self.assertIn("platform linkedin", out)
            self.assertIn("IMAGE-CHECK", out)

    def test_where_and_expect_accept_the_flag(self):
        code, _, err = run_cli(["where", "--type", "oss-library", "--output-lang", "en"])
        self.assertEqual(code, 0, err)
        code, _, err = run_cli(["expect", "--list", "--output-lang", "en"])
        self.assertEqual(code, 0, err)

    def test_errors_use_the_english_format(self):
        code, _, err = run_cli(["limits", "myspace", "--output-lang", "en"])
        self.assertEqual(code, 2)
        self.assertRegex(err, r"^Error: .+ — Fix: .+")
        self.assertNotIn("Erro:", err)
        self.assertNotIn("Solução:", err)

    def test_invalid_output_language_is_a_clean_error(self):
        code, _, err = run_cli(["lint", "--text", "texto", "--output-lang", "fr"])
        self.assertEqual(code, 2)
        self.assertIn("output-lang inválido", err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
