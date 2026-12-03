"""Planejador de canais: dado o perfil da empresa, recomenda ONDE publicar (ranking explicável), em que ordem e o que evitar.

Determinístico: a mesma entrada produz sempre a mesma saída. Os pesos e os fatos vêm de data/channels.json;
nada aqui promete resultado (use `ad.py expect` para faixas honestas)."""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

from . import kb
from . import textutil as tu
from .errors import AdError

KNOWN_ASSETS = ("public_repo", "demo_no_signup", "landing_page", "video_demo", "benchmarks", "case_studies", "founder_photo", "screenshots", "newsletter")


# --------------------------------------------------------------------------- perfil


def _split(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def load_profile(args: Any) -> dict:
    """Combina --profile (JSON) com flags. Flags vencem o arquivo."""
    prof: dict = {}
    path = getattr(args, "profile", None)
    if path:
        if not os.path.isfile(path):
            raise AdError(f"perfil não encontrado: {path}", hint="veja assets/profile.example.json")
        try:
            with open(path, "rb") as fh:
                raw_profile = fh.read()
            profile_text, _encoding, warning = tu.decode_bytes(raw_profile)
            if warning:
                print(warning, file=sys.stderr)
            prof = json.loads(profile_text)
        except ValueError as exc:
            raise AdError(f"perfil inválido (JSON): {exc}", hint="valide com um parser JSON; veja assets/profile.example.json") from exc
        if not isinstance(prof, dict):
            raise AdError("perfil inválido: a raiz do JSON deve ser um objeto { ... }", hint="veja assets/profile.example.json")
    ch = kb.load("channels")
    if getattr(args, "type", None):
        prof["type"] = args.type
    if getattr(args, "goal", None):
        prof["goals"] = list(args.goal)
    if getattr(args, "geo", None):
        prof["geo"] = args.geo
    if getattr(args, "lang", None):
        prof["lang"] = args.lang
    if getattr(args, "hours", None) is not None:
        prof["hours_per_week"] = args.hours
    if getattr(args, "budget", None) is not None:
        prof["budget_usd_month"] = args.budget
    if getattr(args, "has", None):
        prof["assets"] = _split(args.has)
    if getattr(args, "followers", None):
        f = prof.get("followers") if isinstance(prof.get("followers"), dict) else {}
        f = dict(f)
        for item in args.followers:
            if "=" not in item:
                raise AdError(f"--followers inválido: {item}", hint="use canal=N, ex.: --followers linkedin=500")
            k, v = item.split("=", 1)
            f[k.strip().lower()] = v.strip()
        prof["followers"] = f
    return normalize_profile(prof, ch)


def _as_list(v: Any, what: str) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return _split(v)
    if isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v):
        return [x.strip() for x in v if x and x.strip()]
    raise AdError(f"perfil inválido: '{what}' deve ser uma lista de textos (ou texto separado por vírgulas)", hint="veja assets/profile.example.json")


def _number(v: Any, what: str, as_int: bool = False) -> float | int | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        raise AdError(f"perfil inválido: '{what}' deve ser um número", hint="ex.: 4 (horas) ou 0 (orçamento)")
    if isinstance(v, str):
        try:
            n = tu.parse_pt_number(v, "int" if as_int else "money")
        except AdError as exc:
            raise AdError(f"perfil inválido: '{what}': {exc.message}", hint=exc.hint) from exc
        if n < 0:
            raise AdError(f"perfil inválido: '{what}' deve ser um número finito e não negativo (recebi {v!r})", hint="ex.: 4 (horas) ou 0 (orçamento)")
        return int(n) if as_int else float(n)
    try:
        n = float(v)
    except (TypeError, ValueError) as exc:
        raise AdError(f"perfil inválido: '{what}' deve ser um número (recebi {v!r})", hint="ex.: 4 (horas) ou 0 (orçamento)") from exc
    if n != n or n in (float("inf"), float("-inf")) or n < 0:
        raise AdError(f"perfil inválido: '{what}' deve ser um número finito e não negativo (recebi {v!r})", hint="ex.: 4 (horas) ou 0 (orçamento)")
    return int(n) if as_int else n


KNOWN_CONSTRAINTS = ("no_english", "no_paid")


def normalize_profile(p: dict, ch: dict | None = None) -> dict:
    ch = ch or kb.load("channels")
    if not isinstance(p, dict):
        raise AdError("perfil inválido: esperava um objeto", hint="veja assets/profile.example.json")
    types = ch["company_types"]
    goals_def = ch["goals"]
    t = p.get("type") or None
    if t is not None and not isinstance(t, str):
        raise AdError("perfil inválido: 'type' deve ser texto", hint="use um de: " + ", ".join(sorted(types)))
    if t and t not in types:
        raise AdError(f"tipo de empresa desconhecido: {t}", hint="use um de: " + ", ".join(sorted(types)))
    goals = _as_list(p.get("goals"), "goals")
    for g in goals:
        if g not in goals_def:
            raise AdError(f"objetivo desconhecido: {g}", hint="use: " + ", ".join(sorted(goals_def)))
    raw_assets = p.get("assets")
    assets: dict[str, bool] = {}
    if isinstance(raw_assets, dict):
        assets = {k: bool(v) for k, v in raw_assets.items()}
    elif raw_assets is not None:
        assets = {k: True for k in _as_list(raw_assets, "assets")}
    for k in assets:
        if k not in KNOWN_ASSETS:
            raise AdError(f"ativo desconhecido: {k}", hint="use: " + ", ".join(KNOWN_ASSETS))
    raw_fol = p.get("followers")
    if raw_fol is not None and not isinstance(raw_fol, dict):
        raise AdError("perfil inválido: 'followers' deve ser um objeto { \"linkedin\": 800 }", hint="ex.: --followers linkedin=800")
    followers: dict[str, int] = {}
    for k, v in (raw_fol or {}).items():
        key = str(k).strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", key):
            raise AdError(f"--followers/followers inválido: canal '{k}'", hint="use o nome da rede, ex.: linkedin=500")
        followers[key] = _number(v, f"followers.{key}", as_int=True)  # type: ignore[assignment]
        if followers[key] is None:
            raise AdError(f"followers.{key} sem valor", hint="use canal=N, ex.: linkedin=500")
    constraints = _as_list(p.get("constraints"), "constraints")
    for c in constraints:
        if c not in KNOWN_CONSTRAINTS:
            raise AdError(f"restrição desconhecida: {c}", hint="use: " + ", ".join(KNOWN_CONSTRAINTS))
    geo = p.get("geo")
    lang = p.get("lang") or ("pt-BR" if str(geo or "").upper() == "BR" else "en")
    if not isinstance(lang, str) or not isinstance(geo or "", str):
        raise AdError("perfil inválido: 'lang' e 'geo' devem ser texto", hint="ex.: lang pt-BR, geo BR")
    return {
        "name": str(p.get("name") or ""),
        "one_liner": str(p.get("one_liner") or ""),
        "type": t,
        "goals": goals,
        "geo": str(geo or "").upper() or None,
        "lang": lang,
        "hours_per_week": _number(p.get("hours_per_week"), "hours_per_week"),
        "budget_usd_month": _number(p.get("budget_usd_month"), "budget_usd_month"),
        "assets": assets,
        "followers": followers,
        "constraints": constraints,
    }


# --------------------------------------------------------------------------- pontuação


def _goal_score(c: dict, goals: list[str]) -> float:
    gf = c.get("goal_fit", {})
    if not goals:
        return 3.0
    vals = sorted((gf.get(g, 1) for g in goals), reverse=True)[:2]
    return sum(vals) / len(vals)


def _missing(c: dict, assets: dict) -> list[str]:
    miss = [r for r in c.get("requires_all", []) if not assets.get(r)]
    anys = c.get("requires_any", [])
    if anys and not any(assets.get(r) for r in anys):
        miss.append(" ou ".join(anys))
    return miss


def score_channel(cid: str, c: dict, prof: dict) -> dict:
    reasons: list[str] = []
    t = prof["type"]
    fit = c.get("fit", {}).get(t, 2) if t else 2.5
    goal = _goal_score(c, prof["goals"])
    raw = 2.0 * fit + 1.6 * goal
    reasons.append(f"encaixe com o tipo de empresa: {fit}/5" if t else "tipo de empresa não informado (peso neutro)")
    if prof["goals"]:
        reasons.append(f"encaixe com o objetivo ({', '.join(prof['goals'])}): {round(goal, 1)}/5")
    # idioma e geografia
    langs = c.get("languages", [])
    plang = prof["lang"][:2].lower()
    if langs and plang not in langs and "any" not in langs:
        raw -= 1.8
        reasons.append(f"o canal opera em {'/'.join(langs)}; seu texto está em {prof['lang']} (barreira de idioma)")
    if prof["geo"] == "BR" and "BR" in c.get("geo", []):
        raw += 1.0
        reasons.append("audiência brasileira no canal")
    elif prof["geo"] == "BR" and c.get("geo") == ["global"] and langs == ["en"]:
        reasons.append("canal global em inglês: o público brasileiro ali é minoria")
    # audiência própria
    plat = c.get("platform")
    fol = prof["followers"].get(plat) if plat else None
    if c.get("needs_audience") and fol is None:
        reasons.append(f"seguidores em {plat} não informados (peso neutro; informe com --followers {plat}=N)")
    elif c.get("needs_audience"):
        if fol >= 5000:
            raw += 1.0
            reasons.append(f"você já tem {fol} seguidores em {plat}")
        elif fol >= 1000:
            raw += 0.5
            reasons.append(f"você tem {fol} seguidores em {plat}")
        elif fol < 200:
            raw -= 0.8
            reasons.append(f"audiência própria pequena em {plat} ({fol}): o alcance inicial será baixo")
    # tempo
    h = prof["hours_per_week"]
    eff = c.get("effort_level", "medio")
    if h is not None:
        if h < 2 and eff == "alto":
            raw -= 1.2
            reasons.append("esforço alto para poucas horas semanais")
        elif h >= 6 and eff == "baixo":
            raw += 0.2
    # pré-requisitos
    missing = _missing(c, prof["assets"])
    if missing:
        raw -= 3.0
        reasons.append("falta: " + "; ".join(missing))
    return {"raw": raw, "reasons": reasons, "missing": missing}


def recommend(prof: dict) -> dict:
    ch = kb.load("channels")
    scored = []
    excluded = []
    max_raw = 2.0 * 5 + 1.6 * 5 + 1.0 + 1.0
    for cid, c in sorted(ch["channels"].items()):
        if c.get("paid") and (prof["budget_usd_month"] is None or prof["budget_usd_month"] <= 0 or "no_paid" in prof["constraints"]):
            why = "orçamento não informado (informe --budget para considerar anúncios)" if prof["budget_usd_month"] is None and "no_paid" not in prof["constraints"] else "campanha paga e o orçamento informado é zero (ou 'no_paid')"
            excluded.append({"id": cid, "name": c["name"], "reason": why})
            continue
        if "no_english" in prof["constraints"] and c.get("languages") == ["en"]:
            excluded.append({"id": cid, "name": c["name"], "reason": "canal só em inglês e a restrição 'no_english' foi marcada"})
            continue
        s = score_channel(cid, c, prof)
        score = max(0, min(100, round(100 * s["raw"] / max_raw)))
        scored.append((score, cid, c, s))
    scored.sort(key=lambda x: (-x[0], x[1]))
    ranked = []
    principals = 0
    for score, cid, c, s in scored:
        if s["missing"]:
            tier = "ainda-nao"  # pré-requisito obrigatório ausente: nunca recomendar como principal/secundário
        elif principals < 2 and score >= 55:
            tier = "principal"
            principals += 1
        elif score >= 45:
            tier = "secundario"
        elif score >= 30:
            tier = "opcional"
        else:
            tier = "evitar"
        ranked.append({
            "id": cid, "name": c["name"], "score": score, "tier": tier, "kind": c.get("kind"),
            "why": s["reasons"], "missing": s["missing"], "blueprints": c.get("blueprints", []),
            "effort": c.get("effort"), "cadence": c.get("cadence"), "risks": c.get("risks", []), "avoid_when": c.get("avoid_when", []),
            "pros": c.get("pros", []), "launch_order": c.get("launch_order", 5), "window": c.get("window"), "kb": c.get("kb", []),
            "expect": c.get("expect_campaign"),
        })
    questions = []
    if not prof["type"]:
        questions.append("Que tipo de projeto/empresa é? (" + ", ".join(sorted(ch["company_types"])) + ")")
    if not prof["goals"]:
        questions.append("Qual é o objetivo principal? (" + ", ".join(sorted(ch["goals"])) + ")")
    if prof["hours_per_week"] is None:
        questions.append("Quantas horas por semana você consegue dedicar à divulgação (inclui responder comentários)?")
    if prof["budget_usd_month"] is None:
        questions.append("Há orçamento mensal para anúncios (US$)? Se for zero, só recomendo canais orgânicos.")
    if not prof["assets"]:
        questions.append("O que já existe? (" + ", ".join(KNOWN_ASSETS) + ")")
    if not prof["followers"]:
        questions.append("Quantos seguidores você tem em cada rede (LinkedIn, X, Bluesky)? Isso muda o alcance esperado.")
    top = [r for r in ranked if r["tier"] in ("principal", "secundario")][:5]
    plan = build_plan(top)
    prereq: dict[str, list[str]] = {}
    for r in ranked:
        if r["tier"] == "ainda-nao":
            for m in r["missing"]:
                prereq.setdefault(m, []).append(r["name"])
    return {
        "profile": prof,
        "ranked": ranked,
        "plan": plan,
        "prerequisites": [{"asset": k, "unlocks": v} for k, v in sorted(prereq.items())],
        "excluded": excluded,
        "avoid": [{"id": r["id"], "name": r["name"], "why": r["why"][:2]} for r in ranked if r["tier"] == "evitar"],
        "questions": questions,
        "disclaimer": "Recomendação baseada em regras verificadas em " + ch.get("verified_on", "?") + "; não é promessa de resultado. Regras das redes mudam: reconfirme limites e políticas antes de publicar (ad.py kb stale).",
    }


def build_plan(top: list[dict]) -> list[dict]:
    """Agrupa os canais escolhidos por ordem de lançamento (launch_order) em passos."""
    steps: dict[int, list[dict]] = {}
    for r in top:
        steps.setdefault(r["launch_order"], []).append(r)
    plan = []
    for i, (order, chs) in enumerate(sorted(steps.items()), 1):
        plan.append({
            "step": i,
            "channels": [c["id"] for c in chs],
            "names": [c["name"] for c in chs],
            "when": "; ".join(f"{c['name']}: {c['window']}" for c in chs if c.get("window")),
            "blueprints": sorted({b for c in chs for b in c.get("blueprints", [])}),
        })
    return plan


# --------------------------------------------------------------------------- saída


TIER_LABEL = {"principal": "PRINCIPAL", "secundario": "secundário", "opcional": "opcional", "evitar": "evitar", "ainda-nao": "AINDA NÃO (falta pré-requisito)"}


def render(r: dict) -> str:
    p = r["profile"]
    L = []
    L.append(f"ONDE PUBLICAR — {p['name'] or 'sua empresa'} · tipo: {p['type'] or '?'} · objetivos: {', '.join(p['goals']) or '?'} · idioma: {p['lang']}")
    L.append("")
    shown = [x for x in r["ranked"] if x["tier"] != "evitar"]
    top = r.get("top") or 8
    for x in shown[:top]:
        L.append(f"[{TIER_LABEL[x['tier']]}] {x['name']} — pontuação {x['score']}/100")
        for w in x["why"]:
            L.append(f"    • {w}")
        if x["effort"]:
            L.append(f"    Esforço: {x['effort']}")
        if x["cadence"]:
            L.append(f"    Cadência: {x['cadence']}")
        if x["blueprints"]:
            L.append(f"    Moldes de texto: {', '.join(x['blueprints'])}  (ad.py blueprint <nome>)")
        if x["risks"]:
            L.append(f"    Riscos: {'; '.join(x['risks'][:3])}")
        if x["missing"]:
            L.append(f"    Antes de publicar, falta: {'; '.join(x['missing'])}")
        L.append("")
    if len(shown) > top:
        L.append("Outros canais ranqueados (use --top N para ver): " + "; ".join(f"{x['name']} ({x['score']})" for x in shown[top:]))
        L.append("")
    if r.get("prerequisites"):
        L.append("ANTES DE DIVULGAR (o que falta e o que isso destrava):")
        for q in r["prerequisites"]:
            L.append(f"  - {q['asset']}  →  {', '.join(q['unlocks'][:4])}")
        L.append("")
    if r["plan"]:
        L.append("PLANO EM ORDEM")
        for s in r["plan"]:
            L.append(f"  {s['step']}. {', '.join(s['names'])}" + (f" — {s['when']}" if s["when"] else ""))
        L.append("")
    if r["avoid"]:
        L.append("NÃO PRIORIZE: " + "; ".join(f"{a['name']}" for a in r["avoid"]))
        L.append("")
    if r["excluded"]:
        L.append("Excluídos pelo perfil: " + "; ".join(f"{e['name']} ({e['reason']})" for e in r["excluded"]))
        L.append("")
    if r["questions"]:
        L.append("PERGUNTAS PARA REFINAR:")
        for q in r["questions"]:
            L.append(f"  ? {q}")
        L.append("")
    L.append(r["disclaimer"])
    return "\n".join(L)


def run_cli(a: Any) -> int:
    from .cli import emit

    prof = load_profile(a)
    r = recommend(prof)
    r["top"] = getattr(a, "top", None) or 8
    emit(r, a.json, render)
    return 0


# --------------------------------------------------------------------------- blueprints


def run_blueprint_cli(a: Any) -> int:
    from .cli import emit

    bps = kb.load("blueprints")["blueprints"]
    if not a.name:
        rows = [{"id": k, "name": v["name"], "when": v["when"], "platforms": v.get("platforms", [])} for k, v in sorted(bps.items())]
        emit(rows, a.json, lambda rs: "\n".join(f"  {r['id']:20} {r['name']} — {r['when']}" for r in rs))
        return 0
    key = a.name.lower()
    if key not in bps:
        raise AdError(f"blueprint desconhecido: {a.name}", hint="use um de: " + ", ".join(sorted(bps)))
    bp = bps[key]

    def render(b):
        L = [f"BLUEPRINT · {b['name']}", f"Quando usar: {b['when']}", f"Redes: {', '.join(b.get('platforms', []))}", ""]
        L.append("Estrutura:")
        for i, st in enumerate(b["structure"], 1):
            L.append(f"  {i}. {st['label']} — {st['guidance']}")
        if b.get("do"):
            L.append("")
            L.append("Faça:")
            L += [f"  + {x}" for x in b["do"]]
        if b.get("dont"):
            L.append("Evite:")
            L += [f"  - {x}" for x in b["dont"]]
        if b.get("verified_examples"):
            L.append("")
            L.append("Exemplos reais verificados:")
            L += [f"  * {x}" for x in b["verified_examples"]]
        if b.get("caveats"):
            L.append("")
            L.append("Ressalvas de evidência:")
            L += [f"  ! {x}" for x in b["caveats"]]
        L.append("")
        L.append(f"Validar o rascunho: ad.py lint rascunho.txt --platform <rede> --blueprint {a.name.lower()}")
        return "\n".join(L)

    emit(bp, a.json, render)
    return 0
