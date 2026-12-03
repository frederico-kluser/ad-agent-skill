"""O que esperar de uma campanha: faixas honestas (pessimista/base/otimista) com fonte e confiança, funil e medição.

Regra de ouro (dos dados verificados): alcance NÃO é cliente; estrela NÃO é usuário. Nada aqui promete resultado."""

from __future__ import annotations

import math
from typing import Any

from . import kb
from .errors import AdError


def campaigns() -> dict:
    return kb.load("benchmarks")["campaigns"]


def _band(bands: list[dict], followers: int) -> dict | None:
    for b in bands:
        if b["min"] <= followers <= b.get("max", 10**12):
            return b
    return None


def describe(cid: str, followers: int | None = None) -> dict:
    cs = campaigns()
    if cid not in cs:
        raise AdError(f"campanha desconhecida: {cid}", hint="liste com: ad.py expect --list")
    c = cs[cid]
    out = {
        "id": cid,
        "label": c["label"],
        "paid": bool(c.get("paid")),
        "metrics": c.get("metrics", []),
        "timeline": c.get("timeline", ""),
        "caveats": c.get("caveats", []),
        "measure": c.get("measure", []),
        "do_not_promise": c.get("do_not_promise", []),
        "kb": c.get("kb", []),
    }
    if c.get("by_followers"):
        if followers is None:
            out["followers_needed"] = True
            out["bands"] = c["by_followers"]
        else:
            out["followers"] = followers
            out["band"] = _band(c["by_followers"], followers)
    return out


def funnel(impressions: float, ctr: float | None, signup_rate: float | None, paid_rate: float | None) -> dict:
    d = kb.load("benchmarks").get("funnel_defaults", {})
    used_defaults = []
    if not isinstance(impressions, (int, float)) or isinstance(impressions, bool) or not math.isfinite(impressions) or impressions < 0:
        raise AdError(f"impressões inválidas: {impressions!r}", hint="informe um número finito e não negativo, ex.: --impressions 20000")

    def pick(name: str, val: float | None) -> tuple[float, float, float]:
        if val is not None:
            if not (isinstance(val, (int, float)) and math.isfinite(val) and 0 <= val <= 1):
                raise AdError(f"{name} fora de 0–1: {val}", hint="use fração, ex.: 0.01 para 1%")
            return val, val, val
        rng = d.get(name)
        if not rng:
            raise AdError(f"informe --{name.replace('_', '-')} (não há faixa de referência para ele)", hint="ex.: --ctr 0.01 --signup-rate 0.05 --paid-rate 0.02")
        used_defaults.append(name)
        return rng["low"], rng["base"], rng["high"]

    c = pick("ctr", ctr)
    s = pick("signup_rate", signup_rate)
    p = pick("paid_rate", paid_rate) if paid_rate is not None else None  # opcional: sem taxa de pagamento o funil termina nos cadastros
    rows = []
    for i, label in enumerate(("pessimista", "base", "otimista")):
        clicks = impressions * c[i]
        signups = clicks * s[i]
        paying = signups * p[i] if p else None
        rows.append({"scenario": label, "impressions": round(impressions), "clicks": round(clicks, 2), "signups": round(signups, 2), "paying": round(paying, 3) if paying is not None else None,
                     "ctr": c[i], "signup_rate": s[i], "paid_rate": p[i] if p else None})
    return {
        "rows": rows,
        "used_defaults": used_defaults,
        "note": "Taxas informadas por você valem tal qual. Faixas de referência (quando usadas) vêm de fornecedores/casos isolados e são ilustrativas: meça as suas." if used_defaults
        else "Todas as taxas vieram de você; o resultado é só aritmética do funil.",
    }


def principles() -> list[dict]:
    return kb.load("benchmarks").get("principles", [])


def _fmt(v: Any) -> str:
    if isinstance(v, (int, float)):
        return f"{v:,}".replace(",", ".") if isinstance(v, int) else f"{v}".replace(".", ",")
    return str(v)


def render_campaign(d: dict) -> str:
    L = [f"O QUE ESPERAR — {d['label']}" + ("  [PAGA]" if d["paid"] else "  [orgânica]")]
    for m in d["metrics"]:
        if "text" in m:
            L.append(f"  • {m['label']}: {m['text']}  (confiança {m['confidence']})")
        else:
            L.append(f"  • {m['label']} ({m['unit']}): pessimista {_fmt(m['low'])} · base {_fmt(m['base'])} · otimista {_fmt(m['high'])}  (confiança {m['confidence']})")
        if m.get("basis"):
            L.append(f"      Base: {m['basis']}")
    if d.get("followers_needed"):
        L.append("  Para estimar por seguidores informe --followers N. Faixas observadas:")
        for b in d["bands"]:
            hi = b.get("max", "∞")
            L.append(f"      {b['min']}–{hi} seguidores: {b['text']}")
    if d.get("band"):
        b = d["band"]
        L.append(f"  Com {d['followers']} seguidores: {b['text']}")
    elif d.get("followers") is not None and not d.get("band"):
        L.append("  Nenhuma faixa cobre esse número de seguidores.")
    if d["timeline"]:
        L.append(f"  Horizonte: {d['timeline']}")
    if d["caveats"]:
        L.append("  Ressalvas:")
        L += [f"    ! {x}" for x in d["caveats"]]
    if d["measure"]:
        L.append("  Como medir:")
        L += [f"    - {x}" for x in d["measure"]]
    if d["do_not_promise"]:
        L.append("  NÃO prometa:")
        L += [f"    x {x}" for x in d["do_not_promise"]]
    return "\n".join(L)


def render_funnel(f: dict) -> str:
    L = ["FUNIL (aritmética; não é previsão)"]
    L.append(f"  {'cenário':11} {'impressões':>11} {'cliques':>9} {'cadastros':>10} {'pagantes':>9}   taxas (clique / cadastro / pagante)")
    for r in f["rows"]:
        paying = "—" if r["paying"] is None else r["paying"]
        paid_rate = "—" if r["paid_rate"] is None else f"{r['paid_rate']:.4f}"
        L.append(f"  {r['scenario']:11} {r['impressions']:>11} {r['clicks']:>9} {r['signups']:>10} {paying:>9}   {r['ctr']:.4f} / {r['signup_rate']:.4f} / {paid_rate}")
    L.append("  " + f["note"])
    return "\n".join(L)


def run_cli(a: Any) -> int:
    from .cli import emit

    cs = campaigns()
    if a.list or (not a.channel and a.impressions is None):
        rows = [{"id": k, "label": v["label"], "paid": bool(v.get("paid"))} for k, v in sorted(cs.items())]
        out = {"campaigns": rows, "principles": principles()}

        def render(o):
            L = ["Campanhas disponíveis (ad.py expect --channel <id>):"]
            L += [f"  {r['id']:22} {r['label']}" + ("  [paga]" if r["paid"] else "") for r in o["campaigns"]]
            L.append("")
            L.append("Princípios (valem para todas):")
            L += [f"  • {p['text']}" for p in o["principles"]]
            return "\n".join(L)

        emit(out, a.json, render)
        return 0
    result: dict = {}
    parts = []
    for cid in a.channel or []:
        d = describe(cid, a.followers)
        result.setdefault("campaigns", []).append(d)
        parts.append(render_campaign(d))
    if a.impressions is not None:
        f = funnel(a.impressions, a.ctr, a.signup_rate, a.paid_rate)
        result["funnel"] = f
        parts.append(render_funnel(f))
    result["principles"] = principles()
    parts.append("PRINCÍPIOS:\n" + "\n".join(f"  • {p['text']}" for p in result["principles"]))
    emit(result, a.json, lambda _r: "\n\n".join(parts))
    return 0
