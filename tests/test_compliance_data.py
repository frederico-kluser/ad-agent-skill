"""T45: invariantes do backlog de conformidade em `data/kb.json` e `data/sources.json`.

Os itens `cmp.*` são o que `ad.py compliance` mostra ao usuário: cada um precisa de artigo/fonte,
status, trecho literal, data de acesso e a ressalva de que não é aconselhamento jurídico. Este
teste falha se um item novo perder qualquer uma dessas peças ou se um tema mínimo do T45 sumir.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# Temas mínimos do T45 → âncora que o item precisa citar na claim.
THEMES = {
    "cmp.lgpd.art9-acesso-transparencia": "art. 9º",
    "cmp.lgpd.art11-dados-sensiveis": "art. 11",
    "cmp.lgpd.art7-ix-legitimo-interesse": "art. 7º",
    "cmp.anpd.cookies-base-legal": "cookies",
    "cmp.anpd.banner-consentimento": "consentimento",
    "cmp.conar.publi-proprio-projeto": "#publi",
    "cmp.cdc.art29-b2b": "art. 29",
    "cmp.linkedin.promoted-rotulo": "promoted",
    "cmp.linkedin.automacao-comentario-dm": "bots",
    "cmp.x.automacao-termos": "interfaces publicadas",
    "cmp.reddit.automacao-termos": "automatizado",
    "cmp.ftc.endorsement-guides-16cfr255": "16 CFR Part 255",
    "cmp.gdpr.art6-base-legal": "art. 6",
    "cmp.gdpr.art7-consentimento": "art. 7",
    "cmp.autoral.foto-autorizacao": "art. 29",
}

DATE = "2026-12-03"
LIMITS = {"title": 80, "claim": 320, "caveat": 260}
REQUIRED = ("id", "topic", "platform", "title", "claim", "value", "type", "confidence", "caveat",
            "sources", "verified_on", "volatility", "tags", "manual_lines", "manual_verdict", "q",
            "rule_use", "verification_level", "supersedes", "superseded_by")


def data(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def kb_items():
    return data("kb")["items"]


def sources():
    return data("sources")["sources"]


def new_items():
    ids = set(THEMES)
    return [it for it in kb_items() if it["id"] in ids]


class ComplianceBacklogTests(unittest.TestCase):
    def test_minimum_themes_are_present_with_the_expected_anchor(self):
        items = {it["id"]: it for it in kb_items()}
        missing = sorted(set(THEMES) - set(items))
        self.assertEqual(missing, [], f"temas do T45 ausentes: {missing}")
        for item_id, anchor in THEMES.items():
            with self.subTest(item=item_id):
                self.assertIn(anchor, items[item_id]["claim"] + " " + items[item_id]["value"])

    def test_each_item_has_article_status_scope_and_legal_disclaimer(self):
        bad = []
        for it in new_items():
            for field in REQUIRED:
                if field not in it:
                    bad.append((it["id"], "campo ausente", field))
            if it.get("topic") != "compliance" or it.get("platform") != "all":
                bad.append((it["id"], "topic/platform", (it.get("topic"), it.get("platform"))))
            if it.get("rule_use") != "compliance.checklist":
                bad.append((it["id"], "rule_use", it.get("rule_use")))
            if it.get("manual_lines") != ["EXT"] or it.get("manual_verdict") != "extensao":
                bad.append((it["id"], "manual_lines/verdict", (it.get("manual_lines"), it.get("manual_verdict"))))
            if not re.fullmatch(r"Q00-[a-z0-9-]+", str(it.get("q"))):
                bad.append((it["id"], "q do T45", it.get("q")))
            if it.get("verified_on") != DATE:
                bad.append((it["id"], "verified_on", it.get("verified_on")))
            if "Não é aconselhamento jurídico" not in it.get("caveat", ""):
                bad.append((it["id"], "caveat sem ressalva jurídica", ""))
        self.assertFalse(bad, bad)

    def test_caveat_carries_a_literal_quote_with_access_date(self):
        bad = []
        for it in new_items():
            caveat = it.get("caveat", "")
            match = re.search(r"“([^”]+)”", caveat)
            if not match:
                bad.append((it["id"], "caveat sem trecho entre aspas"))
                continue
            if len(match.group(1)) > 200:
                bad.append((it["id"], "trecho > 200", len(match.group(1))))
            if "03/12/2026" not in caveat:
                bad.append((it["id"], "caveat sem a data de acesso"))
        self.assertFalse(bad, bad)

    def test_text_limits_and_enums_stay_valid(self):
        bad = []
        for it in new_items():
            for field, limit in LIMITS.items():
                if len(it.get(field) or "") > limit:
                    bad.append((it["id"], field, len(it[field]), limit))
            if it.get("type") not in {"oficial", "codigo-aberto", "estudo-controlado", "estudo-observacional",
                                      "estimativa-de-fornecedor", "opiniao", "pratica", "inferencia"}:
                bad.append((it["id"], "type", it.get("type")))
            if it.get("confidence") not in {"alta", "moderada", "baixa", "muito-baixa"}:
                bad.append((it["id"], "confidence", it.get("confidence")))
            if it.get("volatility") not in {"high", "medium", "low"}:
                bad.append((it["id"], "volatility", it.get("volatility")))
        self.assertFalse(bad, bad)

    def test_sources_are_official_read_today_and_match_the_declared_depth(self):
        srcs = sources()
        bad = []
        for it in new_items():
            if not it["sources"]:
                bad.append((it["id"], "sem fonte"))
            for slug in it["sources"]:
                src = srcs.get(slug)
                if not src:
                    bad.append((it["id"], "fonte inexistente", slug))
                    continue
                if src.get("tier") != "A":
                    bad.append((it["id"], "fonte não é nível A", slug))
                if src.get("read") not in {"trechos", "integral"}:
                    bad.append((it["id"], "read inválido", slug))
                if src.get("accessed") != DATE:
                    bad.append((it["id"], "accessed", slug))
            expected = "integral" if it["sources"] and all(
                srcs[s]["read"] == "integral" for s in it["sources"]) else "trechos"
            if it.get("verification_level") != expected:
                bad.append((it["id"], "verification_level", (it.get("verification_level"), expected)))
        self.assertFalse(bad, bad)

    def test_superseded_items_point_to_the_new_reading(self):
        items = {it["id"]: it for it in kb_items()}
        pairs = {
            "cmp.lgpd.cookies-utm-guia-anpd-nao-lido": "cmp.anpd.cookies-base-legal",
            "cmp.cdc.aplicabilidade-oss-b2b-nao-verificada": "cmp.cdc.art29-b2b",
        }
        bad = []
        for old, new in pairs.items():
            if old not in items or new not in items:
                bad.append((old, "par ausente"))
                continue
            if items[old].get("superseded_by") != new:
                bad.append((old, "superseded_by", items[old].get("superseded_by")))
            if items[new].get("supersedes") != [old]:
                bad.append((new, "sem o item antigo em supersedes"))
            if items[old].get("confidence") == "alta":
                bad.append((old, "item superado ainda com confiança alta"))
        self.assertFalse(bad, bad)

    def test_new_ext_items_are_listed_in_the_coverage_mirror(self):
        ext = set(data("coverage")["lines"]["EXT"]["items"])
        missing = sorted(set(THEMES) - ext)
        self.assertEqual(missing, [], f"itens EXT fora de data/coverage.json: {missing}")


if __name__ == "__main__":
    unittest.main()
