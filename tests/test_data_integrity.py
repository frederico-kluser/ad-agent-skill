"""Integridade dos dados (data/*.json) e do repositório: referências cruzadas, enums, limites de tamanho, regexes e segredos.

Cada teste cobre UMA invariante e a mensagem de falha lista as primeiras violações (id + o que está errado).

Todas as invariantes são estritas: qualquer violação derruba a suíte."""

from __future__ import annotations

import ast
import datetime as dt
import functools
import json
import os
import re
import sys
import unittest
from collections import Counter, defaultdict
from math import gcd
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_skill  # noqa: E402
from adlib import imagecheck, kb, lint, openrouter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATA_FILES = sorted(p.stem for p in DATA.glob("*.json"))

KB_TYPES = {"oficial", "codigo-aberto", "estudo-controlado", "estudo-observacional", "estimativa-de-fornecedor", "pratica", "inferencia", "opiniao"}
CONFIDENCE = ("muito-baixa", "baixa", "moderada", "alta")
VERDICTS = {"confirmada", "parcial", "extensao", "corrigida", "refutada", "contexto", "nao-verificavel"}
VOLATILITY = {"high", "medium", "low"}
KB_REQUIRED = ("id", "title", "claim", "type", "confidence", "sources", "verified_on", "topic", "platform", "manual_lines", "manual_verdict", "q",
               "verification_level", "supersedes", "superseded_by")
ASSET_KINDS = ("public_repo", "demo_no_signup", "landing_page", "video_demo", "benchmarks", "case_studies", "founder_photo", "screenshots", "newsletter",
               "published_package", "portfolio", "client_reviews")
ALT = "Gráfico de latência p99 antes e depois do índice, de 200 ms para 84 ms"



@functools.lru_cache(maxsize=None)
def data(name: str):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def kb_items() -> list[dict]:
    return data("kb")["items"]


def kb_ids() -> set[str]:
    return {i["id"] for i in kb_items()}


def source_slugs() -> set[str]:
    return set(data("sources")["sources"])


def platforms() -> dict:
    return data("platforms")["platforms"]


def summary(violations, limit: int = 8) -> str:
    rows = "\n  ".join(str(v) for v in list(violations)[:limit])
    more = f"\n  … e mais {len(violations) - limit}" if len(violations) > limit else ""
    return f"{len(violations)} violação(ões):\n  {rows}{more}"


def walk(obj, path=()):
    """(caminho, chave, valor) de todo par chave/valor de dicts aninhados em dicts e listas."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path, k, v
            yield from walk(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, path + (i,))


# --------------------------------------------------------------------------- arquivos


class DataFilesTests(unittest.TestCase):
    def test_all_documented_files_exist(self):
        esperados = {"agents", "assets", "benchmarks", "blueprints", "channels", "checklist", "coverage", "kb", "lexicon", "lint_config", "platforms", "sources", "titles"}
        self.assertEqual(sorted(esperados - set(DATA_FILES)), [])

    def test_every_file_is_utf8_json_without_bom(self):
        for name in DATA_FILES:
            with self.subTest(arquivo=name):
                raw = (DATA / f"{name}.json").read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "BOM UTF-8 não é permitido")
                obj = json.loads(raw.decode("utf-8"))
                self.assertIsInstance(obj, dict)
                self.assertIsInstance(obj.get("version"), int)
                if "verified_on" in obj:
                    dt.date.fromisoformat(obj["verified_on"])

    def test_loader_returns_what_is_on_disk(self):
        kb.reload()
        for name in DATA_FILES:
            with self.subTest(arquivo=name):
                self.assertEqual(kb.load(name), data(name))

    def test_loader_reports_missing_file_with_hint(self):
        from adlib.errors import AdError

        with self.assertRaises(AdError) as cm:
            kb.load("nao-existe-xyz")
        self.assertIn("nao-existe-xyz", cm.exception.message)
        self.assertTrue(cm.exception.hint)


# --------------------------------------------------------------------------- fontes


class SourcesTests(unittest.TestCase):
    def test_every_source_is_well_formed(self):
        bad = []
        for key, s in data("sources")["sources"].items():
            if s.get("slug") != key:
                bad.append((key, "slug diferente da chave", s.get("slug")))
            if not re.fullmatch(r"https?://\S+", s.get("url", "")):
                bad.append((key, "url inválida", s.get("url")))
            for field in ("title", "type", "year", "venue"):
                if not str(s.get(field, "")).strip():
                    bad.append((key, f"{field} vazio"))
            if s.get("tier") not in {"A", "B", "C", "D"}:
                bad.append((key, "tier", s.get("tier")))
            if s.get("read") not in {"trechos", "integral"}:
                bad.append((key, "read", s.get("read")))
            try:
                dt.date.fromisoformat(s.get("accessed", ""))
            except ValueError:
                bad.append((key, "accessed", s.get("accessed")))
        self.assertFalse(bad, summary(bad))

    def test_aliases_point_to_another_existing_source(self):
        srcs = data("sources")["sources"]
        bad = [(k, s["alias_of"]) for k, s in srcs.items() if s.get("alias_of") and (s["alias_of"] not in srcs or s["alias_of"] == k)]
        self.assertFalse(bad, summary(bad))

    def test_lint_py_cites_only_existing_sources(self):
        """Todo slug passado como `src=[...]` em scripts/adlib/lint.py existe em sources.json (AST: pega slugs curtos também)."""
        tree = ast.parse((ROOT / "scripts" / "adlib" / "lint.py").read_text(encoding="utf-8"))
        slugs: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "src" and isinstance(kw.value, ast.List):
                        slugs |= {e.value for e in kw.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
        self.assertGreaterEqual(len(slugs), 5, "o AST não encontrou os src=[...] do linter: o formato do código mudou?")
        self.assertEqual(sorted(slugs - source_slugs()), [])


# --------------------------------------------------------------------------- base de conhecimento


class KbItemTests(unittest.TestCase):
    def test_ids_are_unique_and_well_formed(self):
        ids = [i["id"] for i in kb_items()]
        dup = sorted(k for k, n in Counter(ids).items() if n > 1)
        self.assertEqual(dup, [], "ids duplicados")
        bad = [i for i in ids if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", i)]
        self.assertFalse(bad, summary(bad))

    def test_required_fields_are_present_and_typed(self):
        bad = []
        for it in kb_items():
            for field in KB_REQUIRED:
                if field not in it:
                    bad.append((it.get("id"), "campo ausente", field))
            for field in ("id", "title", "claim", "type", "confidence", "verified_on", "topic", "platform", "manual_verdict", "q"):
                if not isinstance(it.get(field), str) or not it.get(field, "").strip():
                    bad.append((it.get("id"), f"{field} deve ser texto não vazio"))
            for field in ("sources", "manual_lines", "tags"):
                v = it.get(field)
                if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
                    bad.append((it.get("id"), f"{field} deve ser lista de textos"))
            if not it.get("manual_lines"):
                bad.append((it.get("id"), "manual_lines vazio: todo item vem de alguma linha do manual (ou EXT/GRAFICO)"))
        self.assertFalse(bad, summary(bad))

    def test_enum_values_are_valid(self):
        plataformas = (set(platforms()) - {"generic"}) | {"all", "other"}
        bad = []
        for it in kb_items():
            for field, allowed in (("type", KB_TYPES), ("confidence", set(CONFIDENCE)), ("manual_verdict", VERDICTS), ("platform", plataformas),
                                   ("volatility", VOLATILITY)):
                if it.get(field) not in allowed:
                    bad.append((it["id"], field, it.get(field)))
            if not re.fullmatch(r"[a-z][a-z-]*", it.get("topic", "")):
                bad.append((it["id"], "topic fora do padrão kebab-case", it.get("topic")))
        self.assertFalse(bad, summary(bad))

    def test_dates_are_iso_and_not_ancient(self):
        bad = []
        for it in kb_items():
            try:
                d = dt.date.fromisoformat(it["verified_on"])
            except ValueError:
                bad.append((it["id"], "verified_on", it["verified_on"]))
                continue
            if d < dt.date(2024, 1, 1):
                bad.append((it["id"], "verified_on anterior a 2024", it["verified_on"]))
        self.assertFalse(bad, summary(bad))

    def test_sources_are_a_subset_of_sources_json(self):
        slugs = source_slugs()
        bad = [(it["id"], s) for it in kb_items() for s in it["sources"] if s not in slugs]
        self.assertFalse(bad, summary(bad))

    def test_verification_level_reflects_the_read_depth_of_every_source(self):
        """T50: `integral` somente quando o item tem fonte e TODAS foram lidas por inteiro; sem fonte, `trechos`."""
        srcs = data("sources")["sources"]
        bad, levels = [], Counter()
        for it in kb_items():
            levels[it.get("verification_level")] += 1
            integral = bool(it["sources"]) and all(srcs.get(s, {}).get("read") == "integral" for s in it["sources"])
            expected = "integral" if integral else "trechos"
            if it.get("verification_level") != expected:
                bad.append((it["id"], it.get("verification_level"), expected))
        self.assertFalse(bad, summary(bad))
        self.assertEqual(sorted(levels), ["integral", "trechos"], f"o campo deve assumir os dois valores na base: {dict(levels)}")

    def test_supersession_fields_are_well_formed_and_acyclic(self):
        """T50: `superseded_by` existe, não aponta para si, não forma ciclo e item substituído não mantém confiança alta."""
        items = {it["id"]: it for it in kb_items()}
        bad = []
        graph = {item_id: set() for item_id in items}
        for it in items.values():
            supersedes = it.get("supersedes")
            if not isinstance(supersedes, list) or not all(isinstance(old, str) and old for old in supersedes):
                bad.append((it["id"], "supersedes deve ser lista de ids", supersedes))
                supersedes = []
            for old in supersedes:
                if old not in items:
                    bad.append((it["id"], "supersedes com id inexistente", old))
                elif old == it["id"]:
                    bad.append((it["id"], "supersedes aponta para o próprio item"))
                else:
                    graph[old].add(it["id"])
            nxt = it.get("superseded_by")
            if nxt is None:
                continue
            if not isinstance(nxt, str) or nxt not in items:
                bad.append((it["id"], "superseded_by com id inexistente", nxt))
            elif nxt == it["id"]:
                bad.append((it["id"], "superseded_by aponta para o próprio item"))
            else:
                graph[it["id"]].add(nxt)
                if it["confidence"] == "alta":
                    bad.append((it["id"], "item substituído com confiança alta", it["confidence"]))
        # Kahn: nó que sobra com grau de entrada > 0 está num ciclo (ou preso a um).
        indegree = {item_id: 0 for item_id in graph}
        for targets in graph.values():
            for target in targets:
                indegree[target] += 1
        queue = [item_id for item_id, degree in indegree.items() if degree == 0]
        visited = 0
        while queue:
            node = queue.pop()
            visited += 1
            for target in graph[node]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if visited != len(graph):
            bad.append(("grafo", "ciclo em supersedes/superseded_by", sorted(n for n, degree in indegree.items() if degree > 0)))
        self.assertFalse(bad, summary(bad))

    def test_manual_lines_exist_in_coverage(self):
        lines = set(data("coverage")["lines"])
        bad = [(it["id"], ln) for it in kb_items() for ln in it["manual_lines"] if not re.fullmatch(r"L\d{3}|EXT|GRAFICO\d+", ln) or ln not in lines]
        self.assertFalse(bad, summary(bad))

    def test_text_lengths_stay_within_limits(self):
        """claim <= 320, caveat <= 260, title <= 80 caracteres ."""
        over = [(it["id"], field, len(it.get(field) or ""), limit) for it in kb_items() for field, limit in (("claim", 320), ("caveat", 260), ("title", 80))
                if len(it.get(field) or "") > limit]
        new = over
        self.assertFalse(new, summary(new))


    def test_items_not_verified_never_claim_high_confidence(self):
        """AGENTS.md: o que não foi verificado entra como `nao-verificavel`, nunca como fato: confiança baixa ou muito-baixa."""
        bad = [(it["id"], it["confidence"]) for it in kb_items() if it["manual_verdict"] == "nao-verificavel" and it["confidence"] in ("alta", "moderada")]
        self.assertFalse(bad, summary(bad))

    def _all_tier_d_violations(self) -> list[str]:
        srcs = data("sources")["sources"]
        return [it["id"] for it in kb_items()
                if it["sources"] and all(srcs.get(s, {}).get("tier") == "D" for s in it["sources"])
                and it["confidence"] in ("alta", "moderada")]

    def test_all_tier_d_sources_mean_low_confidence(self):
        """AGENTS.md: qualquer conjunto de fontes só de nível D = `baixa` ou `muito-baixa`."""
        new = sorted(self._all_tier_d_violations())
        self.assertFalse(new, summary(new))


    def test_corrections_carry_the_caveat_that_names_what_the_manual_said(self):
        """`ad.py kb corrections` imprime 'O manual dizia/ressalva: <caveat>': corrigida/refutada sem caveat esvazia a correção."""
        bad = [it["id"] for it in kb_items() if it["manual_verdict"] in ("corrigida", "refutada") and not (it.get("caveat") or "").strip()]
        self.assertFalse(bad, summary(bad))

    def test_search_finds_an_item_by_its_own_distinctive_title_words(self):
        """Fumaça do índice de busca: pelo título de itens amostrados, o próprio item aparece nos 20 primeiros resultados."""
        itens = kb_items()
        for it in itens[:: max(1, len(itens) // 12)]:
            with self.subTest(item=it["id"]):
                achados = [r["id"] for r in kb.search(it["title"], limit=20)]
                self.assertIn(it["id"], achados)


class EvidenceInvariantTests(unittest.TestCase):
    """T51: cada invariante de evidência com um item sintético que falha sem a validação do check_skill."""

    BASE = {"id": "sintetico", "type": "opiniao", "confidence": "moderada", "manual_verdict": "parcial"}

    def errors(self, *, tiers, **item):
        sources = {f"fonte-{i}": {"tier": tier} for i, tier in enumerate(tiers)}
        base = dict(self.BASE, sources=list(sources), **item)
        return check_skill.evidence_errors([base], sources)

    def test_all_tier_d_sources_require_low_confidence(self):
        errors = self.errors(tiers=["D", "D"])
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("todas as fontes são de nível D", errors[0])
        self.assertEqual(self.errors(tiers=["D", "D"], confidence="baixa"), [])

    def test_official_or_open_source_type_requires_tier_a_source(self):
        for kind in ("oficial", "codigo-aberto"):
            with self.subTest(type=kind):
                errors = self.errors(tiers=["B", "C"], type=kind)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("exige ao menos uma fonte de nível A", errors[0])
                self.assertEqual(self.errors(tiers=["B", "A"], type=kind), [])

    def test_high_confidence_requires_a_or_b_tier_source(self):
        errors = self.errors(tiers=["C", "D"], confidence="alta")
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("confiança alta exige", errors[0])
        self.assertEqual(self.errors(tiers=["C", "B"], confidence="alta"), [])

    def test_item_without_sources_requires_nao_verificavel_and_low_confidence(self):
        errors = self.errors(tiers=[], manual_verdict="parcial", confidence="moderada")
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("item sem fonte", errors[0])
        self.assertEqual(self.errors(tiers=[], manual_verdict="nao-verificavel", confidence="baixa"), [])

    def test_the_real_data_has_no_evidence_violations(self):
        errors = check_skill.evidence_errors(kb_items(), data("sources")["sources"])
        self.assertEqual(errors, [])


class KbSearchSupersessionTests(unittest.TestCase):
    def test_superseded_items_go_last_with_a_readable_label(self):
        """T50: item substituído aparece no fim da busca e leva o rótulo 'substituído por <id>' que o CLI renderiza."""
        base = {"topic": "ranking", "platform": "all", "title": "hashtags linkedin alcance",
                "claim": "hashtags linkedin alcance orgânico", "value": "", "sources": [], "supersedes": []}
        antigo = dict(base, id="antigo", superseded_by="vigente")
        vigente = dict(base, id="vigente", superseded_by=None)
        outro = dict(base, id="outro", superseded_by=None)

        def fake_load(name):
            self.assertEqual(name, "kb")
            return {"items": [antigo, vigente, outro]}

        with mock.patch.object(kb, "load", side_effect=fake_load):
            found = kb.search("hashtags linkedin", limit=3)
        self.assertEqual([r["id"] for r in found], ["outro", "vigente", "antigo"])
        self.assertEqual(found[-1]["superseded_by"], "vigente")
        self.assertEqual(found[-1]["_label"], "substituído por vigente")
        self.assertNotIn("_label", found[0])

    def test_superseded_item_survives_a_full_page_of_matches(self):
        """T50: com muitos resultados, o substituído não pode sumir do ``limit`` — ele fecha a lista."""
        base = {"topic": "ranking", "platform": "all", "title": "hashtags linkedin alcance",
                "claim": "hashtags linkedin alcance orgânico", "value": "", "sources": [], "supersedes": []}
        items = [dict(base, id=f"ativo{i:02d}", superseded_by=None) for i in range(20)]
        items.append(dict(base, id="antigo", superseded_by="ativo00"))

        def fake_load(name):
            self.assertEqual(name, "kb")
            return {"items": items}

        with mock.patch.object(kb, "load", side_effect=fake_load):
            found = kb.search("hashtags linkedin", limit=8)
        self.assertEqual(len(found), 8)
        self.assertEqual(found[-1]["id"], "antigo")
        self.assertEqual(found[-1]["_label"], "substituído por ativo00")


# --------------------------------------------------------------------------- referências cruzadas


class CrossReferenceTests(unittest.TestCase):
    FILES = ("channels", "benchmarks", "blueprints", "platforms", "lexicon", "assets", "checklist", "agents", "titles")

    def test_every_kb_reference_resolves(self):
        ids = kb_ids()
        bad = []
        for name in self.FILES:
            for path, key, value in walk(data(name)):
                if key == "kb":
                    for ref in value if isinstance(value, list) else [value]:
                        if ref not in ids:
                            bad.append((name, "/".join(map(str, path)), ref))
        self.assertFalse(bad, summary(bad))

    def test_every_source_reference_resolves(self):
        slugs = source_slugs()
        bad = []
        for name in self.FILES:
            for path, key, value in walk(data(name)):
                if key in ("sources", "src") and isinstance(value, list):
                    for ref in value:
                        if isinstance(ref, str) and ref not in slugs:
                            bad.append((name, "/".join(map(str, path)), ref))
        self.assertFalse(bad, summary(bad))

    def test_the_references_checked_are_not_vacuous(self):
        """Guarda contra o teste passar sem checar nada (ex.: renomearam as chaves `kb`/`sources`)."""
        kb_refs = sum(len(v) if isinstance(v, list) else 1 for n in self.FILES for _p, k, v in walk(data(n)) if k == "kb")
        src_refs = sum(len(v) for n in self.FILES for _p, k, v in walk(data(n)) if k in ("sources", "src") and isinstance(v, list))
        self.assertGreater(kb_refs, 50)
        self.assertGreater(src_refs, 10)

    def test_kb_json_header_and_items_dates_are_consistent_with_other_files(self):
        """Todos os arquivos de dados declaram a mesma data de verificação principal (a skill promete 'verificado em <data>')."""
        datas = {n: data(n).get("verified_on") for n in DATA_FILES if "verified_on" in data(n)}
        self.assertEqual(len(set(datas.values())), 1, datas)


# --------------------------------------------------------------------------- plataformas


class PlatformsTests(unittest.TestCase):
    def test_aliases_point_to_existing_platforms(self):
        aliases = data("platforms")["aliases"]
        bad = [(a, t) for a, t in aliases.items() if t not in platforms() or a in platforms()]
        self.assertFalse(bad, summary(bad))

    def test_evidence_entries_are_well_formed(self):
        ids = kb_ids()
        bad = []
        for name, p in platforms().items():
            for e in p.get("evidence", []):
                for field in ("field", "value", "kb"):
                    if e.get(field) in (None, ""):
                        bad.append((name, e.get("field"), f"{field} ausente"))
                if e.get("confidence") not in CONFIDENCE:
                    bad.append((name, e.get("field"), "confidence", e.get("confidence")))
                if e.get("type") not in KB_TYPES:
                    bad.append((name, e.get("field"), "type", e.get("type")))
                if e.get("kb") not in ids:
                    bad.append((name, e.get("field"), "kb inexistente", e.get("kb")))
        self.assertFalse(bad, summary(bad))

    def test_text_limits_are_sane(self):
        methods = {"utf16", "x_weighted", "chars", "threads", "graphemes"}
        bad = []
        for name, p in platforms().items():
            t = p.get("text", {})
            if not (isinstance(t.get("max_chars"), int) and t["max_chars"] > 0):
                bad.append((name, "text.max_chars", t.get("max_chars")))
            if t.get("premium_max_chars") and t["premium_max_chars"] < t["max_chars"]:
                bad.append((name, "premium_max_chars menor que max_chars"))
            if t.get("count_method") not in methods:
                bad.append((name, "count_method", t.get("count_method")))
        self.assertFalse(bad, summary(bad))

    def test_media_blocks_are_internally_coherent(self):
        bad = []
        for name, p in platforms().items():
            media = p.get("media") or {}
            desconhecidas = set(media) - {"image", "gif", "document", "video", "alt_text", "text_attachment"}
            if desconhecidas:
                bad.append((name, "tipo de mídia desconhecido", sorted(desconhecidas)))
            for kind, block in media.items():
                if block.get("advisory_max_bytes") and block.get("max_bytes") and block["advisory_max_bytes"] > block["max_bytes"]:
                    bad.append((name, kind, "advisory_max_bytes maior que max_bytes (o aviso nunca dispararia)"))
                if block.get("ideal_pages"):
                    lo, hi = block["ideal_pages"]
                    if not 0 < lo <= hi <= block.get("max_pages", hi):
                        bad.append((name, kind, "ideal_pages", block["ideal_pages"]))
                if block.get("ideal_seconds"):
                    lo, hi = block["ideal_seconds"]
                    if not 0 <= lo < hi <= block.get("max_seconds", hi):
                        bad.append((name, kind, "ideal_seconds", block["ideal_seconds"]))
                rng = block.get("no_crop_ratio_range")
                if rng:
                    lo, hi = (imagecheck._parse_ratio(x) for x in rng)
                    if not (lo and hi and lo < hi):
                        bad.append((name, kind, "no_crop_ratio_range inválido", rng))
                for rec in block.get("recommended", []) if isinstance(block.get("recommended"), list) else []:
                    if not (isinstance(rec.get("width"), int) and isinstance(rec.get("height"), int) and rec["width"] > 0 and rec["height"] > 0):
                        bad.append((name, kind, "recommended sem width/height", rec))
        self.assertFalse(bad, summary(bad))

    def test_skill_md_key_numbers_match_platforms_json(self):
        """O quadro 'Números-chave' do SKILL.md repete números de platforms.json: se um mudar, o outro precisa mudar."""
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        trecho = skill.split("## Números-chave", 1)[1].split("\n## ", 1)[0]
        linhas = {l.split("|")[1].strip(): l for l in trecho.splitlines() if l.startswith("| ") and not l.startswith("| Rede") and not l.startswith("|---")}

        def fmt(n: int) -> str:
            return f"{n:,}".replace(",", ".")

        p = platforms()
        esperado = {
            "LinkedIn": [p["linkedin"]["text"]["max_chars"], p["linkedin"]["media"]["alt_text"]["max_chars"]],
            "X": [p["x"]["text"]["max_chars"], p["x"]["text"]["premium_max_chars"], p["x"]["media"]["video"]["max_seconds"], p["x"]["media"]["alt_text"]["max_chars"]],
            "Threads": [p["threads"]["text"]["max_chars"], p["threads"]["media"]["alt_text"]["max_chars"]],
            "Bluesky": [p["bluesky"]["text"]["max_chars"], p["bluesky"]["media"]["alt_text"]["max_chars"]],
            "Reddit": [p["reddit"]["text"]["title_max_chars"], p["reddit"]["text"]["max_chars"], p["reddit"]["text"]["premium_max_chars"]],
            "YouTube": [p["youtube"]["text"]["title_max_chars"], p["youtube"]["text"]["max_chars"], p["youtube"]["hashtags"]["error_at"] - 1,
                        p["youtube"]["chapters"]["min_seconds"], p["youtube"]["media"]["image"]["min_long_side"]],
        }
        bad = [(rede, fmt(n)) for rede, numeros in esperado.items() for n in numeros if fmt(n) not in linhas.get(rede, "")]
        # dimensões em pixels vão sem separador de milhar (3840×2160), como na linha do LinkedIn
        bad += [("YouTube", f"{r['width']}×{r['height']}") for r in p["youtube"]["media"]["image"]["recommended"]
                if f"{r['width']}×{r['height']}" not in linhas.get("YouTube", "")]
        self.assertFalse(bad, f"número de platforms.json ausente da linha da rede no SKILL.md: {bad}")

    # --- mídia x imagecheck ------------------------------------------------------------------------------

    @staticmethod
    def synthetic_info(kind, width=None, height=None, nbytes=100_000, **extra) -> dict:
        """Dicionário no formato de `imagecheck.inspect_bytes`, sem arquivo e sem rede."""
        ratio = None
        if width and height:
            w, h = int(round(width)), int(round(height))
            ratio = f"{w // gcd(w, h)}:{h // gcd(w, h)}"
        info = {"file": f"sintetico.{kind}", "kind": kind, "bytes": nbytes, "width": width, "height": height, "ratio": ratio,
                "ratio_float": round(width / height, 4) if width and height else None, "pages": None, "page_width_pt": None, "page_height_pt": None,
                "duration_s": None, "frames": 1, "animated": False, "has_alpha": False, "encrypted": False,
                "metadata": {k: (list(v) if isinstance(v, list) else v) for k, v in imagecheck.META_DEFAULTS.items()}}
        info.update(extra)
        return info

    def media_cases(self):
        """(plataforma, asset, nome, info, specs) para cada tamanho recomendado de cada mídia declarada em platforms.json."""
        for name, p in sorted(platforms().items()):
            media = p.get("media") or {}
            specs = dict(media, platform=name)  # como em cli.cmd_image_check
            for asset, block in media.items():
                if asset == "alt_text":
                    continue
                formats = [("jpeg" if str(f).lower() == "jpg" else str(f).lower()) for f in block.get("formats") or []]
                if asset in ("image", "gif"):
                    recs = [r for r in (media.get("image", {}).get("recommended") or []) if r.get("width") and r.get("height")]
                    recs = recs or [{"name": "padrão", "width": 1080, "height": 1080}]
                    kind = "gif" if asset == "gif" else (formats[0] if formats else "png")
                    for r in recs:
                        yield name, asset, r.get("name", "?"), self.synthetic_info(kind, r["width"], r["height"]), specs
                elif asset == "document":
                    rec = block.get("recommended_page") or {"width": 1080, "height": 1350}
                    w, h = float(rec["width"]), float(rec["height"])
                    pages = (block.get("ideal_pages") or [10])[0]
                    yield name, asset, "pdf", self.synthetic_info("pdf", w, h, pages=pages, page_width_pt=w, page_height_pt=h), specs
                elif asset == "video":
                    kind = next((f for f in formats if f in imagecheck.VIDEO_KINDS), "mp4")
                    yield name, asset, kind, self.synthetic_info(kind, 1280, 720, nbytes=5_000_000, duration_s=20.0), specs

    def test_every_platform_media_spec_is_accepted_by_imagecheck(self):
        """Peça sintética dentro dos limites de cada plataforma: `evaluate` não levanta exceção, devolve veredito e a peça é aprovada."""
        casos = list(self.media_cases())
        self.assertGreaterEqual(len(casos), 15, "poucos casos: platforms.json perdeu as mídias?")
        bad = []
        for name, asset, nome, info, specs in casos:
            try:
                out = imagecheck.evaluate(info, specs, None, ALT)
            except Exception as exc:  # noqa: BLE001
                bad.append((name, asset, nome, "EXCEÇÃO", repr(exc)))
                continue
            self.assertIn(out["verdict"], {"aprovado", "ajustar", "reprovado"})
            self.assertEqual(out["platform"], name)
            expected_asset = "gif" if info["kind"] == "gif" and "gif" in specs else asset  # um arquivo GIF usa a spec de GIF quando a rede a declara
            self.assertEqual(out["asset"], expected_asset)
            self.assertEqual(sum(out["counts"].values()), len(out["checks"]))
            if out["verdict"] != "aprovado":
                bad.append((name, asset, nome, out["verdict"], [c["id"] for c in out["checks"] if c["severity"] in ("warn", "error")]))
        self.assertFalse(bad, summary(bad))




# --------------------------------------------------------------------------- lexicon


class LexiconTests(unittest.TestCase):
    FOLDED_SECTIONS = ("patterns", "vocab", "closers_generic", "engagement_bait", "chatbot_artifacts", "superlatives")

    def all_regexes(self):
        """(rótulo, regex) de TODA regex do lexicon: chaves `regex` aninhadas e as listas/dicts de strings que o linter compila."""
        lex = data("lexicon")
        for path, key, value in walk(lex):
            if key == "regex" and isinstance(value, str):
                yield "/".join(map(str, path)) + "/regex", value
        for i, rx in enumerate(lex["proof_patterns"]):
            yield f"proof_patterns/{i}", rx
        for sec in ("first_person", "second_person_prescriptive", "first_comment_link"):
            for lang, rx in lex[sec].items():
                yield f"{sec}/{lang}", rx
        yield "adjective_suffixes", lex["adjective_suffixes"]

    def test_every_regex_compiles_and_never_matches_the_empty_string(self):
        total, bad = 0, []
        for label, rx in self.all_regexes():
            total += 1
            try:
                compiled = re.compile(rx, re.IGNORECASE)
            except re.error as exc:
                bad.append((label, "não compila", str(exc)))
                continue
            if compiled.search(""):
                bad.append((label, "casa com texto vazio (dispararia em qualquer texto)"))
        self.assertGreater(total, 200, "poucas regexes: o lexicon perdeu seções?")
        self.assertFalse(bad, summary(bad))

    def test_regexes_applied_to_folded_text_have_no_accents_or_uppercase(self):
        """Contrato do lexicon (campo `note`): regex em texto minúsculo e SEM acentos, porque o motor dobra o texto 1:1."""
        bad = []
        for sec in self.FOLDED_SECTIONS:
            for e in data("lexicon")[sec]:
                rx = re.sub(r"\\[A-Za-z]", "", e["regex"])  # \S, \W, \B... são escapes, não maiúsculas
                letras = [c for c in rx if (ord(c) > 127 and c.isalpha()) or c.isupper()]
                if letras:
                    bad.append((sec, e.get("id", e["regex"][:40]), "".join(letras)))
        self.assertFalse(bad, summary(bad))

    def test_ids_are_unique_and_rule_ids_exist_in_the_linter(self):
        lex = data("lexicon")
        for sec in ("patterns", "vocab", "engagement_bait"):
            ids = [e["id"] for e in lex[sec]]
            self.assertEqual(sorted(k for k, n in Counter(ids).items() if n > 1), [], f"ids duplicados em {sec}")
        bad = [(p["id"], p["rule"]) for p in lex["patterns"] if p["rule"] not in lint.RULE_META]
        self.assertFalse(bad, summary(bad))
        langs = [(sec, e.get("id")) for sec in ("patterns", "vocab") for e in lex[sec] if e.get("lang") not in ("pt", "en")]
        self.assertFalse(langs, summary(langs))
        self.assertTrue(all(e["weight"] > 0 for e in lex["vocab"]))

    def test_secret_patterns_cover_the_families_scanned_in_the_repo(self):
        """O detector de segredos do linter reconhece as mesmas famílias que o scan do repositório (chaves falsas montadas em execução)."""
        falsas = {"OpenRouter": "sk-or-v1-" + "ab12" * 8, "GitHub": "ghp_" + "A1b2C3d4E5" * 4, "Tavily": "tvly-" + "x1y2" * 6,
                  "chave privada": "-----BEGIN " + "RSA PRIVATE KEY-----"}
        regexes = [re.compile(s["regex"]) for s in data("lexicon")["secrets"]]
        for familia, segredo in falsas.items():
            with self.subTest(familia=familia):
                self.assertTrue(any(rx.search(f"minha chave: {segredo} fim") for rx in regexes))
        self.assertFalse(any(rx.search("hash curto abc123 e sk-curto") for rx in regexes))


# --------------------------------------------------------------------------- checklist, cobertura, canais, ativos


class ChecklistTests(unittest.TestCase):
    MODES = {"auto", "manual", "auto+manual", "image-check", "manual+image-check"}

    def test_ten_numbered_items_with_all_fields(self):
        items = data("checklist")["items"]
        self.assertEqual([i["n"] for i in items], list(range(1, 11)))
        self.assertEqual(len({i["id"] for i in items}), 10)
        bad = [(i["n"], f) for i in items for f in ("id", "title", "mode", "check", "evidence", "how") if not str(i.get(f, "")).strip()]
        self.assertFalse(bad, summary(bad))

    def test_modes_and_rules_are_coherent_with_the_linter(self):
        bad = []
        for i in data("checklist")["items"]:
            if i["mode"] not in self.MODES:
                bad.append((i["n"], "mode", i["mode"]))
            if i["mode"] in ("auto", "auto+manual") and not i["rules"]:
                bad.append((i["n"], "item automático sem regras"))
            if i["mode"] == "manual" and i["rules"]:
                bad.append((i["n"], "item manual com regras"))
            for r in i["rules"]:
                if r not in lint.RULE_META and not (r.startswith("alt.") and "image-check" in i["mode"]):
                    bad.append((i["n"], "regra inexistente no linter", r))
        self.assertFalse(bad, summary(bad))


class CoverageTests(unittest.TestCase):
    def test_expected_lines_are_fully_covered(self):
        cov = data("coverage")
        self.assertTrue(cov["lines"], "coverage.json sem `lines`")
        self.assertIn("expected_lines", cov, "scripts/check_skill.py exige `expected_lines`")
        faltando = sorted(set(cov["expected_lines"]) - set(cov["lines"]))
        self.assertEqual(faltando, [], "linhas do manual de origem sem nenhum item da base")

    def test_coverage_matches_the_kb_both_ways(self):
        cov, items = data("coverage")["lines"], kb_items()
        por_linha: dict[str, set[str]] = defaultdict(set)
        verdict = {it["id"]: it["manual_verdict"] for it in items}
        for it in items:
            for ln in it["manual_lines"]:
                por_linha[ln].add(it["id"])
        bad = []
        for ln, entry in cov.items():
            if not entry.get("items"):
                bad.append((ln, "sem itens"))
            if set(entry.get("items", [])) != por_linha.get(ln, set()):
                bad.append((ln, "items diferem dos manual_lines da base"))
            if dict(Counter(verdict.get(i) for i in entry.get("items", []))) != entry.get("verdicts"):
                bad.append((ln, "verdicts não batem com a contagem real", entry.get("verdicts")))
        bad += [(ln, "usada na base mas ausente em coverage.json") for ln in sorted(set(por_linha) - set(cov))]
        self.assertFalse(bad, summary(bad))

    def test_structural_lines_are_well_formed_and_disjoint(self):
        cov = data("coverage")
        estrut = cov.get("structural", [])
        bad = [(e.get("id"), "campos") for e in estrut if not all(str(e.get(f, "")).strip() for f in ("id", "kind", "text", "where"))]
        ids = [e.get("id") for e in estrut]
        bad += [(i, "duplicada") for i, n in Counter(ids).items() if n > 1]
        bad += [(i, "também aparece em lines/expected_lines") for i in ids if i in cov["lines"] or i in cov.get("expected_lines", [])]
        self.assertFalse(bad, summary(bad))


class ChannelsTests(unittest.TestCase):
    def test_every_channel_declares_ai_text_policy_honestly(self):
        """T41: todo canal diz se texto de IA é proibido/tolerado/não verificado; kb só existe quando há política lida."""
        ch = data("channels")
        ids = kb_ids()
        bad = []
        for cid, c in ch["channels"].items():
            ai = c.get("ai_text")
            if not isinstance(ai, dict):
                bad.append((cid, "ai_text ausente"))
                continue
            if ai.get("status") not in ("proibida", "tolerada", "nao-verificada"):
                bad.append((cid, "status inválido", ai.get("status")))
            if ai.get("status") != "nao-verificada" and ai.get("kb") not in ids:
                bad.append((cid, "status exige item de kb que exista", ai.get("kb")))
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(ai.get("checked", ""))):
                bad.append((cid, "checked deve ser AAAA-MM-DD", ai.get("checked")))
        self.assertFalse(bad, summary(bad))

    def test_every_channel_is_complete_and_consistent(self):
        ch = data("channels")
        tipos, objetivos = set(ch["company_types"]), set(ch["goals"])
        blueprints, campanhas = set(data("blueprints")["blueprints"]), data("benchmarks")["campaigns"]
        ids = kb_ids()
        bad = []
        for cid, c in ch["channels"].items():
            if set(c["fit"]) != tipos:
                bad.append((cid, "fit deve ter nota para TODOS os tipos de empresa (o planner assume 2 se faltar)", sorted(set(c["fit"]) ^ tipos)))
            if set(c["goal_fit"]) != objetivos:
                bad.append((cid, "goal_fit deve ter nota para TODOS os objetivos", sorted(set(c["goal_fit"]) ^ objetivos)))
            notas = list(c["fit"].values()) + list(c["goal_fit"].values())
            if not all(isinstance(n, int) and 1 <= n <= 5 for n in notas):
                bad.append((cid, "notas fora de 1–5"))
            if not set(c["languages"]) <= {"en", "pt", "any"} or not c["languages"]:
                bad.append((cid, "languages", c["languages"]))
            if not set(c["geo"]) <= {"global", "BR"} or not c["geo"]:
                bad.append((cid, "geo", c["geo"]))
            if c["effort_level"] not in ("baixo", "medio", "alto"):
                bad.append((cid, "effort_level", c["effort_level"]))
            if not (isinstance(c["launch_order"], int) and 1 <= c["launch_order"] <= 9):
                bad.append((cid, "launch_order", c["launch_order"]))
            for r in c["requires_all"] + c["requires_any"]:
                if r not in ASSET_KINDS:
                    bad.append((cid, "pré-requisito desconhecido (não é um ativo de planner.KNOWN_ASSETS)", r))
            for b in c["blueprints"]:
                if b not in blueprints:
                    bad.append((cid, "blueprint inexistente", b))
            if c["platform"] and c["platform"] not in platforms():
                bad.append((cid, "platform", c["platform"]))
            if c.get("expect_campaign") and c["expect_campaign"] not in campanhas:
                bad.append((cid, "expect_campaign inexistente", c["expect_campaign"]))
            if c.get("expect_campaign") and bool(c["paid"]) != bool(campanhas[c["expect_campaign"]]["paid"]):
                bad.append((cid, "flag paid difere da campanha de expectativa"))
            if bool(c["paid"]) != (c["kind"] == "paid"):
                bad.append((cid, "paid e kind incoerentes", c["paid"], c["kind"]))
            if not c["kb"] or not set(c["kb"]) <= ids:
                bad.append((cid, "kb vazio ou com item inexistente"))
            for f in ("name", "effort", "cadence", "window"):
                if not str(c.get(f, "")).strip():
                    bad.append((cid, f"{f} vazio"))
        self.assertFalse(bad, summary(bad))

    def test_planner_asset_list_matches_the_channel_prerequisites_and_the_example_profile(self):
        from adlib import planner

        self.assertEqual(tuple(planner.KNOWN_ASSETS), ASSET_KINDS)
        exemplo = json.loads((ROOT / "assets" / "profile.example.json").read_text(encoding="utf-8"))
        self.assertEqual(set(exemplo["assets"]), set(ASSET_KINDS))

    def test_channel_names_are_unique(self):
        nomes = [c["name"] for c in data("channels")["channels"].values()]
        self.assertEqual(len(nomes), len(set(nomes)))


class AssetsTests(unittest.TestCase):
    def test_platform_ratios_match_sizes_and_platform_recommendations(self):
        a = data("assets")
        bad = []
        for plat, r in a["platform_ratios"].items():
            if plat not in platforms():
                bad.append((plat, "plataforma inexistente"))
            if r is None:
                continue
            w, h = (int(x) for x in r["size"].split("x"))
            n, d = (int(x) for x in r["ratio"].split(":"))
            if abs(w / h - n / d) > 0.01:
                bad.append((plat, "size não bate com ratio", r))
            recs = {(x["width"], x["height"]) for x in platforms()[plat].get("media", {}).get("image", {}).get("recommended", [])}
            if (w, h) not in recs:
                bad.append((plat, "tamanho fora das proporções recomendadas de platforms.json", r["size"]))
        self.assertFalse(bad, summary(bad))

    def test_styles_families_and_models(self):
        a = data("assets")
        for nome, s in a["styles"].items():
            with self.subTest(estilo=nome):
                self.assertTrue(re.findall(r"#[0-9A-Fa-f]{6}", s["default_palette_desc"]), "paleta padrão sem hex")
                self.assertTrue(s["background"].strip())
        modelos = set()
        for nome, f in a["model_families"].items():
            with self.subTest(familia=nome):
                self.assertIn(f["negative"], {"explicit", "positive-only"})
                self.assertTrue(f["negative_note"].strip() and f["tips"] and f["openrouter_models"])
                for m in f["openrouter_models"]:
                    self.assertRegex(m, r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:+-]*")
                modelos |= set(f["openrouter_models"])
        self.assertIn(a["default_model"], modelos)
        self.assertIn(a["default_resolution"], openrouter.ALLOWED_RESOLUTIONS)

    def test_photoreal_guard_patterns_compile(self):
        guard = data("assets")["photoreal_guard"]
        self.assertTrue(guard["message"].strip())
        self.assertGreaterEqual(len(guard["patterns"]), 5)
        for rx in guard["patterns"]:
            with self.subTest(regex=rx[:40]):
                re.compile(rx, re.IGNORECASE)
                self.assertIsNone(re.search(rx, "", re.IGNORECASE))

    def test_capture_guides_have_steps_and_checks(self):
        for nome, g in data("assets")["capture"].items():
            with self.subTest(captura=nome):
                self.assertTrue(g["label"].strip())
                self.assertTrue(g["steps"] and all(s.strip() for s in g["steps"]))
                self.assertTrue(g["checks"] and all(s.strip() for s in g["checks"]))


# --------------------------------------------------------------------------- segredos no repositório


SECRET_PATTERNS = {
    "chave OpenRouter/OpenAI (sk-or-v1)": re.compile(r"sk-or-v1-[0-9a-fA-F]{16,}"),
    "token do GitHub": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "token fine-grained do GitHub": re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    "chave Tavily": re.compile(r"tvly-[A-Za-z0-9]{10,}"),
    "token do Slack": re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    "chave AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "chave de API do Google": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "chave privada": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
}
TEXT_SUFFIXES = {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".tape", ".toml", ".cfg", ".ini", ".gitignore", ".gitattributes", ""}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "out", ".work", ".pytest_cache"}


def repo_text_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            p = Path(folder, f)
            if p.suffix.lower() in TEXT_SUFFIXES:
                yield p


class RepositorySecretsTests(unittest.TestCase):
    def test_no_text_file_contains_a_secret_pattern(self):
        """AGENTS.md: zero segredos no código, nos dados e nos testes (chaves falsas devem ser montadas em tempo de execução)."""
        achados, escaneados = [], 0
        for p in repo_text_files():
            try:
                if p.stat().st_size > 8 * 1024 * 1024:
                    continue
                texto = p.read_text(encoding="utf-8", errors="replace")
            except OSError:  # arquivo removido/bloqueado durante a varredura
                continue
            escaneados += 1
            for nome, rx in SECRET_PATTERNS.items():
                for m in rx.finditer(texto):
                    achados.append((str(p.relative_to(ROOT)), texto.count("\n", 0, m.start()) + 1, nome))
        self.assertGreater(escaneados, 40, "a varredura quase não encontrou arquivos de texto")
        self.assertFalse(achados, summary(achados))

    def test_env_files_are_gitignored(self):
        linhas = {l.strip() for l in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}
        self.assertTrue({".env", ".env*", "*.env"} & linhas, ".gitignore precisa ignorar .env (a chave do OpenRouter pode morar lá)")

    def test_scanner_itself_detects_runtime_built_secrets(self):
        """Sem isto o scan acima poderia passar vazio: confirma que cada padrão pega uma amostra montada em execução."""
        amostras = ["sk-or-v1-" + "ab12" * 8, "ghp_" + "A1b2C3d4E5" * 4, "github_pat_" + "A1b2C3d4E5" * 4, "tvly-" + "x1y2" * 6,
                    "xoxb-" + "1234567890", "AKIA" + "ABCDEFGHIJKLMNOP", "AIza" + "A" * 35, "-----BEGIN " + "PRIVATE KEY-----"]
        for amostra in amostras:
            with self.subTest(amostra=amostra[:8]):
                self.assertTrue(any(rx.search(amostra) for rx in SECRET_PATTERNS.values()))
        self.assertFalse(any(rx.search("sk-or-v1-…cdef e ghp_ curto e tvly-") for rx in SECRET_PATTERNS.values()))


if __name__ == "__main__":
    unittest.main()
