"""Planejador de canais: dado o perfil da empresa, recomenda ONDE publicar (ranking explicável), em que ordem e o que evitar.

Determinístico: a mesma entrada produz sempre a mesma saída. Os pesos e os fatos vêm de data/channels.json;
nada aqui promete resultado (use `ad.py expect` para faixas honestas). A pontuação interna (0–100) é só uma
heurística da skill: NÃO é probabilidade de sucesso e não deve ser lida como medição."""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

from . import kb
from . import textutil as tu
from .errors import AdError

KNOWN_ASSETS = ("public_repo", "demo_no_signup", "landing_page", "video_demo", "benchmarks", "case_studies", "founder_photo", "screenshots", "newsletter",
                "published_package", "portfolio", "client_reviews")

# canais que entram no plano; os demais tiers são "evitar" e "ainda-nao"
PLAN_TIERS = ("principal", "secundario", "opcional")

# tipos de empresa em que anúncio só faz sentido depois de medir o orgânico (T47)
PAID_ORGANIC_TYPES = ("b2b-saas", "agency-consultancy")
ORGANIC_WAIT = "meça o orgânico antes (informe organic_baseline=true no perfil)"

ANSWER_YES = frozenset({"sim", "s", "true", "1", "yes"})
ANSWER_NO = frozenset({"nao", "não", "n", "false", "0", "no"})


# --------------------------------------------------------------------------- perfil


def _split(s: str | None) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def _answer_bool(value: Any, key: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ANSWER_YES:
            return True
        if low in ANSWER_NO:
            return False
    raise AdError(f"resposta inválida para '{key}': {value!r}", hint="use sim ou nao, ex.: --answer self_hostable=nao")


def _parse_answers(raw: Any) -> dict[str, bool]:
    """Aceita {"chave": true} (perfil JSON) ou ["chave=sim", ...] (flag --answer repetível)."""
    if raw is None:
        return {}
    if isinstance(raw, dict):
        answers: dict[str, bool] = {}
        for key, value in raw.items():
            name = str(key).strip().lower()
            if not name:
                raise AdError("resposta sem chave em 'answers'", hint="use chave=sim|nao, ex.: self_hostable=nao")
            answers[name] = _answer_bool(value, name)
        return answers
    items = [raw] if isinstance(raw, str) else raw
    if isinstance(items, (list, tuple)):
        answers = {}
        for item in items:
            if not isinstance(item, str) or "=" not in item:
                raise AdError(f"--answer inválido: {item!r}", hint="use chave=sim|nao, ex.: --answer self_hostable=nao")
            key, value = item.split("=", 1)
            name = key.strip().lower()
            if not name:
                raise AdError(f"--answer inválido: {item!r}", hint="use chave=sim|nao, ex.: --answer self_hostable=nao")
            answers[name] = _answer_bool(value.strip(), name)
        return answers
    raise AdError("perfil inválido: 'answers' deve ser um objeto {\"chave\": true} ou uma lista 'chave=sim|nao'", hint="ex.: --answer self_hostable=nao")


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
    # A flag --answer (repetível) chega como lista de strings; o cli.py do integrador pode ainda não criá-la.
    if getattr(args, "answer", None):
        answers = _parse_answers(prof.get("answers"))
        answers.update(_parse_answers(list(args.answer)))
        prof["answers"] = answers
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
    valid_networks = sorted({str(c["platform"]) for c in ch["channels"].values() if c.get("platform")})
    raw_fol = p.get("followers")
    if raw_fol is not None and not isinstance(raw_fol, dict):
        raise AdError("perfil inválido: 'followers' deve ser um objeto { \"linkedin\": 800 }", hint="ex.: --followers linkedin=800")
    followers: dict[str, int] = {}
    for k, v in (raw_fol or {}).items():
        key = str(k).strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", key):
            raise AdError(f"--followers/followers inválido: canal '{k}'", hint="use o nome da rede, ex.: linkedin=500")
        if key not in valid_networks:
            raise AdError(f"rede desconhecida em followers: {k}", hint="redes válidas (canal com platform): " + ", ".join(valid_networks))
        followers[key] = _number(v, f"followers.{key}", as_int=True)  # type: ignore[assignment]
        if followers[key] is None:
            raise AdError(f"followers.{key} sem valor", hint="use canal=N, ex.: linkedin=500")
    constraints = _as_list(p.get("constraints"), "constraints")
    for c in constraints:
        if c not in KNOWN_CONSTRAINTS:
            raise AdError(f"restrição desconhecida: {c}", hint="use: " + ", ".join(KNOWN_CONSTRAINTS))
    raw_buyer = p.get("buyer")
    if raw_buyer is not None and not isinstance(raw_buyer, str):
        raise AdError("perfil inválido: 'buyer' deve ser texto (quem compra: cargo/área)", hint='ex.: "buyer": "CFO e time financeiro"')
    buyer = (raw_buyer or "").strip() or None
    organic = p.get("organic_baseline")
    if organic is not None and not isinstance(organic, bool):
        raise AdError("perfil inválido: 'organic_baseline' deve ser true ou false", hint='ex.: "organic_baseline": true')
    answers = _parse_answers(p.get("answers"))
    ask_keys = sorted({a["key"] for c in ch["channels"].values() for a in c.get("ask", [])})
    for key in answers:
        if key not in ask_keys:
            raise AdError(f"resposta para pergunta desconhecida: {key}", hint="perguntas disponíveis: " + (", ".join(ask_keys) if ask_keys else "nenhuma"))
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
        "buyer": buyer,
        "organic_baseline": organic,
        "answers": answers,
    }


# --------------------------------------------------------------------------- pontuação


def _goal_score(c: dict, goals: list[str], sc: dict) -> float:
    if not goals:
        return float(sc["goal_none"])
    vals = sorted((c.get("goal_fit", {}).get(g, sc["goal_default"]) for g in goals), reverse=True)[: int(sc["goal_top_n"])]
    return sum(vals) / len(vals)


def _missing(c: dict, assets: dict) -> list[str]:
    miss = [r for r in c.get("requires_all", []) if not assets.get(r)]
    anys = c.get("requires_any", [])
    if anys and not any(assets.get(r) for r in anys):
        miss.append(" ou ".join(anys))
    return miss


def score_channel(cid: str, c: dict, prof: dict, scoring: dict | None = None) -> dict:
    """Pontua um canal. TODOS os pesos vêm de channels.json → scoring (nada de números mágicos)."""
    sc = scoring or kb.load("channels")["scoring"]
    reasons: list[str] = []
    t = prof["type"]
    fit = c.get("fit", {}).get(t, sc["fit_missing"]) if t else sc["fit_default"]
    goal = _goal_score(c, prof["goals"], sc)
    raw = sc["fit_weight"] * fit + sc["goal_weight"] * goal
    reasons.append(f"encaixe com o tipo de empresa: {fit}/5" if t else "tipo de empresa não informado (peso neutro)")
    if prof["goals"]:
        reasons.append(f"encaixe com o objetivo ({', '.join(prof['goals'])}): {round(goal, 1)}/5")
    # idioma e geografia
    langs = c.get("languages", [])
    plang = prof["lang"][:2].lower()
    if langs and plang not in langs and "any" not in langs:
        raw -= sc["language_penalty"]
        reasons.append(f"o canal opera em {'/'.join(langs)}; seu texto está em {prof['lang']} (barreira de idioma)")
    if prof["geo"] == "BR" and "BR" in c.get("geo", []):
        raw += sc["br_geo_bonus"]
        reasons.append("audiência brasileira no canal")
    elif prof["geo"] == "BR" and c.get("geo") == ["global"] and langs == ["en"]:
        reasons.append("canal global em inglês: o público brasileiro ali é minoria")
    # audiência própria
    plat = c.get("platform")
    fol = prof["followers"].get(plat) if plat else None
    fol_cfg = sc["followers"]
    if c.get("needs_audience") and fol is None:
        reasons.append(f"seguidores em {plat} não informados (peso neutro; informe com --followers {plat}=N)")
    elif c.get("needs_audience"):
        if fol >= fol_cfg["high"]:
            raw += fol_cfg["high_bonus"]
            reasons.append(f"você já tem {fol} seguidores em {plat}")
        elif fol >= fol_cfg["mid"]:
            raw += fol_cfg["mid_bonus"]
            reasons.append(f"você tem {fol} seguidores em {plat}")
        elif fol < fol_cfg["low"]:
            raw -= fol_cfg["low_penalty"]
            reasons.append(f"audiência própria pequena em {plat} ({fol}): o alcance inicial será baixo")
    # tempo
    h = prof["hours_per_week"]
    eff = c.get("effort_level", "medio")
    hours_cfg = sc["hours"]
    if h is not None:
        if h < hours_cfg["high_effort_below"] and eff == "alto":
            raw -= hours_cfg["high_effort_penalty"]
            reasons.append("esforço alto para poucas horas semanais")
        elif h >= hours_cfg["low_effort_from"] and eff == "baixo":
            raw += hours_cfg["low_effort_bonus"]
    # pré-requisitos
    missing = _missing(c, prof["assets"])
    if missing:
        raw -= sc["missing_prerequisite_penalty"]
        reasons.append("falta: " + "; ".join(missing))
    return {"raw": raw, "reasons": reasons, "missing": missing}


def _adequacy(score: int, sc: dict) -> str:
    cfg = sc["adequacy"]
    if score >= cfg["alta_min"]:
        return "alta"
    if score >= cfg["media_min"]:
        return "média"
    return "baixa"


def _br_int(value: Any) -> str:
    return f"{int(round(float(value))):,}".replace(",", ".")


def _paid_exclusion(c: dict, prof: dict) -> str | None:
    """Motivo para excluir um canal pago do ranking (None = pode entrar)."""
    if "no_paid" in prof["constraints"]:
        return "campanha paga e a restrição 'no_paid' foi marcada"
    budget = prof["budget_usd_month"]
    if budget is None:
        return "orçamento não informado (informe --budget para considerar anúncios)"
    if budget <= 0:
        return "campanha paga e o orçamento informado é zero"
    minimum = c.get("min_budget_usd_month")
    if minimum is not None and budget < minimum:
        return f"orçamento abaixo do mínimo oficial (US$ {_br_int(minimum)}/mês)"
    return None


GATED_SHOWN = 5  # perguntas de nicho exibidas no texto; o JSON traz todas


def _gate(c: dict, prof: dict) -> dict | None:
    """Pergunta-portão sem resposta: o canal só serve a um tipo de produto (extensão de editor, servidor MCP, projeto Rust…).

    Sem a resposta, o canal fica fora do ranking (com a pergunta), em vez de ser recomendado a quem não se encaixa."""
    for ask in c.get("ask", []):
        if ask.get("gate") and ask["key"] not in prof["answers"]:
            answer = "não" if ask.get("avoid_if") else "sim"
            return {"key": ask["key"], "question": ask["question"], "answer": answer}
    return None


def _exclusion_reason(c: dict, prof: dict) -> str | None:
    """Motivo para o canal ficar fora do ranking (None = entra)."""
    if "no_english" in prof["constraints"] and c.get("languages") == ["en"]:
        return "canal só em inglês e a restrição 'no_english' foi marcada"
    if (prof["geo"] and prof["geo"] != "BR" and not prof["lang"].lower().startswith("pt")
            and c.get("geo") == ["BR"] and c.get("languages") == ["pt"]):
        return "canal brasileiro, em português; o perfil é de público fora do Brasil e texto em outro idioma"
    if c.get("paid"):
        why = _paid_exclusion(c, prof)
        if why:
            return why
    gate = _gate(c, prof)
    if gate:
        return f"só vale se a resposta for '{gate['answer']}': {gate['question']} (--answer {gate['key']}={gate['answer']})"
    return None


def _foundation_applies(f: dict, prof: dict) -> bool:
    """Base que vale para o perfil: `types` restringe a esses tipos; `exclude_types` tira um tipo (sem tipo, só as gerais)."""
    if f.get("types"):
        return prof["type"] in f["types"]
    return prof["type"] not in f.get("exclude_types", [])


def _profile_questions(prof: dict, ch: dict) -> list[str]:
    questions: list[str] = []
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
        questions.append("Quantos seguidores você tem em cada rede (LinkedIn, X, Bluesky, inscritos no YouTube)? Isso muda o alcance esperado.")
    if prof["type"] in PAID_ORGANIC_TYPES and not prof.get("buyer"):
        questions.append("Quem compra (cargo/área)?")
    return questions


def recommend(prof: dict) -> dict:
    ch = kb.load("channels")
    sc = ch["scoring"]
    disclaimer = (
        "Recomendação baseada em regras verificadas em " + ch.get("verified_on", "?") +
        "; a adequação é inferência da skill (confiança baixa), não probabilidade de sucesso (não é promessa de resultado). "
        "Regras das redes mudam: reconfirme limites e políticas antes de publicar (ad.py kb stale)."
    )
    if not prof["type"] and not prof["goals"]:
        return {
            "profile": prof,
            "ranked": [],
            "plan": [],
            "overflow": [],
            "prerequisites": [],
            "excluded": [],
            "avoid": [],
            "foundations": [],
            "questions": _profile_questions(prof, ch),
            "needs_info": True,
            "disclaimer": disclaimer,
        }
    scored = []
    excluded = []
    max_raw = float(sc["fit_weight"] * sc["max_note"] + sc["goal_weight"] * sc["max_note"] + sc["br_geo_bonus"] + sc["followers"]["high_bonus"])
    pending_questions: list[str] = []
    asked: set[str] = set()
    for cid, c in sorted(ch["channels"].items()):
        why = _exclusion_reason(c, prof)
        if why:
            entry = {"id": cid, "name": c["name"], "reason": why}
            gate = _gate(c, prof) if why.startswith("só vale se") else None
            if gate:
                entry["gate"] = gate
                # adequação se a resposta for a esperada: só serve para ordenar as perguntas (não entra no ranking)
                entry["score_if_yes"] = max(0, min(100, round(100 * score_channel(cid, c, prof, sc)["raw"] / max_raw)))
            excluded.append(entry)
            continue
        s = score_channel(cid, c, prof, sc)
        score = max(0, min(100, round(100 * s["raw"] / max_raw)))
        scored.append((score, cid, c, s))
        for ask in c.get("ask", []):
            if ask["key"] in prof["answers"] or ask["key"] in asked:
                continue
            asked.add(ask["key"])
            pending_questions.append(ask["question"])
    scored.sort(key=lambda x: (-x[0], x[1]))
    ranked = []
    principals = 0
    tiers = sc["tiers"]
    effort_hours = sc["effort_hours"]
    for score, cid, c, s in scored:
        avoid_reason = None
        for ask in c.get("ask", []):
            key = ask["key"]
            if key not in prof["answers"]:
                continue
            answer = prof["answers"][key]
            if answer == bool(ask.get("avoid_if", False)):
                answer_text = "sim" if answer else "não"
                avoid_reason = f"você respondeu '{answer_text}' para \"{ask['question']}\"; por isso o canal não encaixa"
        if c.get("paid") and prof["type"] in PAID_ORGANIC_TYPES and prof["organic_baseline"] is not True:
            if ORGANIC_WAIT not in s["missing"]:
                s["missing"].append(ORGANIC_WAIT)
        if avoid_reason:
            tier = "evitar"
            s["reasons"].insert(0, avoid_reason)
        elif s["missing"]:
            tier = "ainda-nao"  # pré-requisito obrigatório ausente: nunca recomendar como principal/secundário
        elif principals < tiers["max_principals"] and score >= tiers["principal_min"]:
            tier = "principal"
            principals += 1
        elif score >= tiers["secundario_min"]:
            tier = "secundario"
        elif score >= tiers["opcional_min"]:
            tier = "opcional"
        else:
            tier = "evitar"
        ranked.append({
            "id": cid, "name": c["name"], "score": score, "tier": tier, "kind": c.get("kind"),
            "adequacy": _adequacy(score, sc),
            "why": s["reasons"], "missing": s["missing"], "blueprints": c.get("blueprints", []),
            "effort": c.get("effort"), "cadence": c.get("cadence"), "risks": c.get("risks", []), "avoid_when": c.get("avoid_when", []),
    "pros": c.get("pros", []), "br_notes": c.get("br_notes", []), "launch_order": c.get("launch_order", 5),
    "window": c.get("window"), "kb": c.get("kb", []), "expect": c.get("expect_campaign"),
    "effort_level": c.get("effort_level", "medio"), "weekly_hours": effort_hours.get(c.get("effort_level", "medio")),
    "ask": c.get("ask", []), "ai_text": c.get("ai_text"),
        })
    questions = _profile_questions(prof, ch)
    questions.extend(pending_questions)
    candidates = [r for r in ranked if r["tier"] in PLAN_TIERS]
    plan, overflow = build_plan(candidates, prof["hours_per_week"], effort_hours)
    prereq: dict[str, list[str]] = {}
    for r in ranked:
        if r["tier"] == "ainda-nao":
            for m in r["missing"]:
                prereq.setdefault(m, []).append(r["name"])
    return {
        "profile": prof,
        "ranked": ranked,
        "plan": plan,
        "overflow": overflow,
        "prerequisites": [{"asset": k, "unlocks": v} for k, v in sorted(prereq.items())],
        "excluded": excluded,
        "avoid": [{"id": r["id"], "name": r["name"], "why": r["why"][:2]} for r in ranked if r["tier"] == "evitar"],
        "foundations": [f for f in ch.get("foundations", []) if _foundation_applies(f, prof)],
        "questions": questions,
        "needs_info": False,
        "scoring_note": ch.get("scoring_note", ""),
        "disclaimer": disclaimer,
    }


def build_plan(channels: list[dict], hours_per_week: float | None = None, effort_hours: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Agrupa os canais recomendáveis por ordem de lançamento (menor primeiro; dentro do grupo, maior score primeiro).

    Devolve (plano, sobra). O plano é completo: todo canal recomendável entra no passo do seu launch_order.
    Um canal cujo esforço semanal (effort_level → channels.json → scoring.effort_hours) excede as horas
    disponíveis vai para "se sobrar tempo" — ele só cabe achando mais tempo. Sem horas informadas, nada sobra.
    """
    effort_hours = effort_hours or kb.load("channels")["scoring"]["effort_hours"]
    ordered = sorted(channels, key=lambda r: (r["launch_order"], -r["score"], r["id"]))
    selected: list[dict] = []
    overflow: list[dict] = []
    for r in ordered:
        cost = float(effort_hours.get(r.get("effort_level", "medio"), effort_hours["medio"]))
        if hours_per_week is None or cost <= float(hours_per_week) + 1e-9:
            selected.append(r)
        else:
            overflow.append(r)
    steps: dict[int, list[dict]] = {}
    for r in selected:
        steps.setdefault(r["launch_order"], []).append(r)
    plan = []
    for i, (order, chs) in enumerate(sorted(steps.items()), 1):
        chs.sort(key=lambda r: (-r["score"], r["id"]))
        plan.append({
            "step": i,
            "launch_order": order,
            "channels": [c["id"] for c in chs],
            "names": [c["name"] for c in chs],
            "when": "; ".join(c["window"] for c in chs if c.get("window")),
            "blueprints": sorted({b for c in chs for b in c.get("blueprints", [])}),
        })
    return plan, overflow


# --------------------------------------------------------------------------- saída


TIER_LABEL = {"principal": "PRINCIPAL", "secundario": "secundário", "opcional": "opcional", "evitar": "evitar", "ainda-nao": "AINDA NÃO (falta pré-requisito)"}

MAX_RISKS_VERBATIM = 5
RISKS_SHOWN = 3


def _fmt_hours(value: Any) -> str:
    n = float(value)
    if n.is_integer():
        return str(int(n))
    return f"{n:g}".replace(".", ",")


def _risks_text(x: dict) -> str:
    risks = x.get("risks", [])
    if len(risks) <= MAX_RISKS_VERBATIM:
        return "; ".join(risks)
    kb_ids = x.get("kb") or ["?"]
    return "; ".join(risks[:RISKS_SHOWN]) + f" (+{len(risks) - RISKS_SHOWN} riscos: ad.py kb show {kb_ids[0]})"


def render(r: dict) -> str:
    p = r["profile"]
    if r.get("needs_info"):
        lines = ["Preciso de mais informações para recomendar canais:", ""]
        lines += [f"  ? {q}" for q in r["questions"]]
        return "\n".join(lines)
    L = []
    L.append(f"ONDE PUBLICAR — {p['name'] or 'sua empresa'} · tipo: {p['type'] or '?'} · objetivos: {', '.join(p['goals']) or '?'} · idioma: {p['lang']}")
    L.append("")
    L.append("Adequação é inferência da skill (confiança baixa), não probabilidade de sucesso: alta (≥ 70), média (45–69) ou baixa.")
    L.append("")
    shown = [x for x in r["ranked"] if x["tier"] != "evitar"]
    top = r.get("top") or 8
    for x in shown[:top]:
        L.append(f"[{TIER_LABEL[x['tier']]}] {x['name']} — adequação: {x['adequacy']}")
        for w in x["why"]:
            L.append(f"    • {w}")
        if x["effort"]:
            L.append(f"    Esforço: {x['effort']}")
        if x["cadence"]:
            L.append(f"    Cadência: {x['cadence']}")
        if x["blueprints"]:
            L.append(f"    Moldes de texto: {', '.join(x['blueprints'])}  (ad.py blueprint <nome>)")
        if x.get("pros"):
            L.append(f"    Prós: {'; '.join(x['pros'])}")
        if x.get("risks"):
            L.append(f"    Riscos: {_risks_text(x)}")
        if x.get("avoid_when"):
            L.append(f"    Evite quando: {'; '.join(x['avoid_when'])}")
        if x.get("br_notes") and p["geo"] == "BR":
            L.append(f"    {'; '.join(x['br_notes'])}")
        ai = x.get("ai_text") or {}
        if ai.get("status"):
            status = {"proibida": "proibida", "tolerada": "tolerada", "nao-verificada": "não verificada"}.get(ai["status"], ai["status"])
            detail = ai.get("kb") or ai.get("note") or ""
            L.append(f"    IA no texto: {status}" + (f" ({detail})" if detail else ""))
            if ai["status"] == "proibida":
                L.append("      → o agente entrega roteiro e revisão, não o texto pronto")
            elif ai["status"] == "nao-verificada":
                L.append("      → o agente entrega rascunho marcado como rascunho, para o autor reescrever com a própria voz")
        if x["missing"]:
            L.append(f"    Antes de publicar, falta: {'; '.join(x['missing'])}")
        L.append("")
    if len(shown) > top:
        L.append("Outros canais ranqueados (use --top N para ver): " + "; ".join(f"{x['name']} (adequação: {x['adequacy']})" for x in shown[top:]))
        L.append("")
    if r.get("foundations") or r.get("prerequisites"):
        L.append("ANTES DE DIVULGAR (o que falta e o que isso destrava):")
        for f in r.get("foundations", []):
            L.append(f"  - {f['name']} — {f['why']}")
        for q in r["prerequisites"]:
            L.append(f"  - {q['asset']}  →  {', '.join(q['unlocks'][:4])}")
        L.append("")
    if r["plan"]:
        L.append("PLANO EM ORDEM")
        for s in r["plan"]:
            line = f"  {s['step']}. {', '.join(s['names'])}"
            if s["when"]:
                line += f" — {s['when']}"
            L.append(line)
        L.append("")
    if r.get("overflow"):
        L.append(f"SE SOBRAR TEMPO (canais que pedem mais de {_fmt_hours(p['hours_per_week'])} h/semana):")
        for x in r["overflow"]:
            L.append(f"  - {x['name']} — {_fmt_hours(x['weekly_hours'])} h/semana")
        L.append("")
    if r["avoid"]:
        L.append("NÃO PRIORIZE: " + "; ".join(f"{a['name']}" + (f" ({a['why'][0]})" if a.get("why") else "") for a in r["avoid"]))
        L.append("")
    plain = [e for e in r["excluded"] if not e.get("gate")]
    gated = [e for e in r["excluded"] if e.get("gate")]
    if plain:
        por_motivo: dict[str, list[str]] = {}
        for e in plain:
            por_motivo.setdefault(e["reason"], []).append(e["name"])
        L.append("Excluídos pelo perfil: " + "; ".join(f"{', '.join(nomes)} ({motivo})" for motivo, nomes in por_motivo.items()))
        L.append("")
    if gated:
        L.append("DEPENDEM DE UMA RESPOSTA (canais de nicho; responda com --answer e rode de novo):")
        por_pergunta: dict[str, list[dict]] = {}
        for e in sorted(gated, key=lambda e: (-e.get("score_if_yes", 0), e["id"])):
            por_pergunta.setdefault(e["gate"]["key"], []).append(e)
        limite = GATED_SHOWN if not r.get("top") or r["top"] < 99 else len(por_pergunta)
        for key, es in list(por_pergunta.items())[:limite]:
            g = es[0]["gate"]
            L.append(f"  ? {g['question']} → {', '.join(e['name'] for e in es)} (--answer {key}={g['answer']})")
        if len(por_pergunta) > limite:
            L.append(f"  (+{len(por_pergunta) - limite} pergunta(s) de nicho: ad.py where ... --json, campo excluded[].gate)")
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

    # --answer (repetível) é lido com getattr em load_profile: o cli.py do integrador é quem cria a flag.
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
