"""O que esperar de uma campanha: faixas honestas (pessimista/base/otimista) com fonte, escopo e confiança,
orçamento como aritmética (não previsão), funil e medição.

Regra de ouro (dos dados verificados): alcance NÃO é cliente; estrela NÃO é usuário. Nada aqui promete resultado.
Orçamento é aritmética sobre estimativas (orçamento ÷ CPC, orçamento ÷ CPL): é o que o dinheiro compra se o custo
for aquele, não o que a campanha vai entregar."""

from __future__ import annotations

import math
import re
from typing import Any

from . import kb
from .errors import AdError
from .textutil import parse_pt_number

DEFAULT_BASIS_SCOPE = "base global/anglófona; não validada para PT-BR"
NO_BASIS = "sem base verificada"
BASIS_SCOPES = (DEFAULT_BASIS_SCOPE, NO_BASIS)
_NETWORK_RE = re.compile(r"[a-z][a-z0-9_-]*")


def campaigns() -> dict:
    return kb.load("benchmarks")["campaigns"]


def _scope(obj: dict) -> str:
    return str(obj.get("basis_scope") or DEFAULT_BASIS_SCOPE)


def _band(bands: list[dict], followers: int) -> dict | None:
    for b in bands:
        if b["min"] <= followers <= b.get("max", 10**12):
            return b
    return None


# --------------------------------------------------------------------------- seguidores (por rede)


def _count(value: Any, label: str) -> int:
    """Inteiro de seguidores, aceitando o formato brasileiro (3.200 = 3200)."""
    if isinstance(value, bool):
        raise AdError(f"seguidores inválidos: {label}", hint="informe um inteiro, ex.: linkedin=900")
    if isinstance(value, str):
        n = parse_pt_number(value, "int")
    elif isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            raise AdError(f"seguidores inválidos: {label}", hint="informe um número finito, ex.: linkedin=900")
        n = int(value)
        if float(value) != n:
            raise AdError(f"seguidores inválidos: {label}", hint="informe um número inteiro, ex.: linkedin=900")
    else:
        raise AdError(f"seguidores inválidos: {label}", hint="informe um inteiro, ex.: linkedin=900")
    if n < 0:
        raise AdError(f"seguidores inválidos: {label}", hint="informe um número não negativo, ex.: linkedin=900")
    return int(n)


def parse_followers_arg(raw: Any) -> tuple[dict[str, int], int | None]:
    """Lê `--followers` como o CLI entrega: número (vale para todas as redes) ou lista de `canal=N`.

    Devolve `({rede: n}, número_global)`. Não importa o planner: a conversão é a mesma do textutil.
    """
    if raw is None:
        return {}, None
    items = list(raw) if isinstance(raw, (list, tuple)) else [raw]
    per: dict[str, int] = {}
    default: int | None = None
    for item in items:
        if isinstance(item, str) and "=" in item:
            name, _, value = item.partition("=")
            key = name.strip().lower()
            if not _NETWORK_RE.fullmatch(key):
                raise AdError(f"--followers inválido: {item!r}", hint="use canal=N, ex.: --followers linkedin=900")
            try:
                per[key] = _count(value, item)
            except AdError as exc:
                raise AdError(f"--followers inválido: {item!r}", hint="use canal=N com inteiro, ex.: --followers linkedin=3.200") from exc
        else:
            try:
                default = _count(item, str(item))
            except AdError as exc:
                raise AdError(f"--followers inválido: {item!r}", hint="use canal=N, ex.: --followers linkedin=900 (só o número vale para todas as redes)") from exc
    return per, default


def _resolve_followers(c: dict, raw: Any) -> int | None:
    """Número de seguidores que interessa a ESTA campanha (a rede dela), ou None se não informado."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise AdError(f"--followers inválido: {raw!r}", hint="use canal=N, ex.: --followers linkedin=900")
    if isinstance(raw, dict):
        net = c.get("network")
        value = raw.get(net) if net else None
        if value is None:
            value = raw.get("*")
        if value is None:
            return None
        try:
            return _count(value, f"seguidores de {net or 'todas as redes'}")
        except AdError as exc:
            raise AdError(f"--followers inválido: {value!r}", hint="use canal=N com inteiro, ex.: --followers linkedin=900") from exc
    if isinstance(raw, (int, float)):
        return _count(raw, str(raw))
    per, default = parse_followers_arg(raw)
    net = c.get("network")
    return per.get(net, default) if net else default


# --------------------------------------------------------------------------- orçamento (campanhas pagas)


def parse_budget(raw: Any) -> float | None:
    """US$/mês como o CLI entrega (já convertido) ou como texto no formato brasileiro."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise AdError(f"orçamento inválido: {raw!r}", hint="informe US$/mês, ex.: --budget 500")
    if isinstance(raw, str):
        try:
            n = float(parse_pt_number(raw, "money"))
        except AdError as exc:
            raise AdError(f"--budget inválido: {raw!r}", hint="informe US$/mês, ex.: 500 (aceita 5.000,50)") from exc
    elif isinstance(raw, (int, float)):
        n = float(raw)
    else:
        raise AdError(f"orçamento inválido: {raw!r}", hint="informe US$/mês, ex.: --budget 500")
    if not math.isfinite(n) or n <= 0:
        raise AdError(f"orçamento inválido: {raw!r}", hint="informe US$/mês maior que zero, ex.: --budget 500; para campanha orgânica omita --budget")
    return n


def budget_plan(cid: str, budget: Any) -> dict:
    """Cliques = orçamento ÷ CPC e leads = orçamento ÷ CPL, com a fonte de cada faixa.

    Sem `calc` (ou campanha orgânica), devolve `available: False` e o motivo honesto — nunca inventa cenário."""
    cs = campaigns()
    if cid not in cs:
        raise AdError(f"campanha desconhecida: {cid}", hint="liste com: ad.py expect --list")
    c = cs[cid]
    amount = parse_budget(budget)
    if amount is None:
        raise AdError("orçamento ausente", hint="informe US$/mês, ex.: --budget 500")
    out: dict[str, Any] = {"campaign": cid, "label": c["label"], "budget_usd": amount,
                           "period": "mês", "available": False, "basis_scope": NO_BASIS}
    if not c.get("paid"):
        out["reason"] = "campanha orgânica: orçamento de mídia paga não se aplica"
        out["note"] = "sem base verificada para cenários de orçamento"
        return out
    calc = c.get("calc")
    if not calc:
        out["reason"] = "sem base verificada para cenários de orçamento"
        out["note"] = "o kb não tem CPC e CPL com fonte para este canal"
        return out
    cpc = [float(v) for v in calc.get("cpc", []) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0]
    cpl = {str(k): float(v) for k, v in (calc.get("cpl") or {}).items()
           if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0}
    if not cpc or not cpl:
        out["reason"] = "sem base verificada para cenários de orçamento"
        out["note"] = "CPC ou CPL ausente no kb"
        return out
    cpc_labels = calc.get("cpc_labels") or []
    cpl_labels = calc.get("cpl_labels") or {}
    sources = []
    if calc.get("cpc_source"):
        sources.append(f"{calc['cpc_source']} ({calc.get('cpc_type', 'estimativa-de-fornecedor')})")
    if calc.get("cpl_source"):
        sources.append(f"{calc['cpl_source']} ({calc.get('cpl_type', 'estudo-observacional')})")
    out.update(
        available=True,
        clicks=[{"cpc": v, "clicks": round(amount / v, 1), "label": cpc_labels[i] if i < len(cpc_labels) else ""}
                for i, v in enumerate(cpc)],
        leads=[{"key": key, "cpl": v, "leads": round(amount / v, 2), "label": cpl_labels.get(key, key)}
               for key, v in cpl.items()],
        basis_scope=_scope(calc),
        sources=sources,
    )
    minimum = calc.get("minimum_usd")
    if isinstance(minimum, (int, float)) and not isinstance(minimum, bool) and amount < minimum:
        out["minimum_note"] = str(calc.get("minimum_note") or f"orçamento mínimo informado: US$ {minimum:g}")
    return out


# --------------------------------------------------------------------------- campanha


def describe(cid: str, followers: Any = None, *, budget: Any = None) -> dict:
    cs = campaigns()
    if cid not in cs:
        raise AdError(f"campanha desconhecida: {cid}", hint="liste com: ad.py expect --list")
    c = cs[cid]
    resolved = _resolve_followers(c, followers)
    out = {
        "id": cid,
        "label": c["label"],
        "paid": bool(c.get("paid")),
        "network": c.get("network"),
        "metrics": [dict(m, basis_scope=_scope(m)) for m in c.get("metrics", [])],
        "timeline": c.get("timeline", ""),
        "caveats": c.get("caveats", []),
        "measure": c.get("measure", []),
        "do_not_promise": c.get("do_not_promise", []),
        "kb": c.get("kb", []),
    }
    if c.get("by_followers"):
        bands = [dict(b, basis_scope=_scope(b)) for b in c["by_followers"]]
        if resolved is None:
            out["followers_needed"] = True
            out["followers_network"] = c.get("network")
            out["bands"] = bands
        else:
            out["followers"] = resolved
            out["band"] = _band(bands, resolved)
    if budget is not None:
        out["budget"] = budget_plan(cid, budget)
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
    # Com as três taxas do usuário as linhas seriam idênticas: devolve UMA linha "resultado".
    rows = []
    labels = ("pessimista", "base", "otimista") if used_defaults else ("resultado",)
    indexes = range(3) if used_defaults else range(1, 2)
    for i, label in zip(indexes, labels):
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
        "basis_scope": _scope(d.get("signup_rate", {})) if used_defaults else None,
    }


def principles() -> list[dict]:
    return kb.load("benchmarks").get("principles", [])


# --------------------------------------------------------------------------- saída


def _fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _num(v: float, decimals: int) -> str:
    """1234.5 → 1.234,5 (ponto de milhar, vírgula decimal)."""
    s = f"{v:,.{decimals}f}"
    return s.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")


def _money(v: float) -> str:
    if float(v).is_integer():
        return "US$ " + _fmt_int(int(v))
    return "US$ " + _num(float(v), 2)


def _plural(n: float, one: str, many: str) -> str:
    return one if abs(n - 1) < 1e-9 else many


def _fmt(v: Any) -> str:
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, int):
        return _fmt_int(v)
    if isinstance(v, float):
        return f"{v}".replace(".", ",")
    return str(v)


def _scenario_values(m: dict) -> tuple[list, bool]:
    scen = m.get("scenarios")
    if not scen:
        return [], False
    vals = [scen.get(k) for k in ("pessimista", "base", "otimista")]
    ok = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals) and len(set(vals)) == 3
    return vals, ok


def render_budget(b: dict) -> str:
    period = b.get("period", "mês")
    L = [f"  ORÇAMENTO — {_money(b['budget_usd'])}/{period} · {b['label']}"]
    if not b.get("available"):
        L.append(f"    {b.get('reason', NO_BASIS)}; {b.get('note', 'sem base verificada para cenários')}.")
        L.append(f"    Escopo: {b.get('basis_scope', NO_BASIS)}")
        return "\n".join(L)
    L.append("    cliques = orçamento ÷ CPC · leads = orçamento ÷ CPL — aritmética com estimativas; NÃO é previsão de resultado")
    L.append("    Cliques (orçamento ÷ CPC):")
    for row in b["clicks"]:
        label = f" — {row['label']}" if row.get("label") else ""
        L.append(f"      {_money(row['cpc'])}{label} → {_num(row['clicks'], 1)} {_plural(row['clicks'], 'clique', 'cliques')}")
    L.append("    Leads (orçamento ÷ CPL):")
    for row in b["leads"]:
        label = f" — {row['label']}" if row.get("label") else ""
        L.append(f"      {_money(row['cpl'])}{label} → {_num(row['leads'], 2)} {_plural(row['leads'], 'lead', 'leads')}")
    L.append(f"    Fonte: {'; '.join(b.get('sources', []))}" if b.get("sources") else "    Fonte: não informada")
    L.append(f"    Escopo: {b.get('basis_scope', DEFAULT_BASIS_SCOPE)}")
    if b.get("minimum_note"):
        L.append(f"    Atenção: {b['minimum_note']}.")
    return "\n".join(L)


def render_campaign(d: dict) -> str:
    L = [f"O QUE ESPERAR — {d['label']}" + ("  [PAGA]" if d["paid"] else "  [orgânica]")]
    if d.get("budget"):
        L.append(render_budget(d["budget"]))
    scenario_ok = False
    scenario_denied = False
    for m in d["metrics"]:
        scope = m.get("basis_scope") or DEFAULT_BASIS_SCOPE
        if "text" in m:
            L.append(f"  • {m['label']}: {m['text']}  (confiança {m['confidence']})")
        else:
            triple = [m["low"], m["base"], m["high"]]
            if len(set(triple)) == 3:
                L.append(f"  • {m['label']} ({m['unit']}): pessimista {_fmt(m['low'])} · base {_fmt(m['base'])} · otimista {_fmt(m['high'])}  (confiança {m['confidence']})")
                scenario_ok = True
            else:
                L.append(f"  • {m['label']}: sem base verificada para cenários (valores não distintos)  (confiança {m['confidence']})")
                scenario_denied = True
        if m.get("basis"):
            L.append(f"      Base: {m['basis']}")
        L.append(f"      Escopo: {scope}")
        vals, scen_ok = _scenario_values(m)
        if scen_ok:
            unit = m["scenarios"].get("unit", "")
            L.append(f"      Cenários ({unit}): pessimista {_fmt(vals[0])} · base {_fmt(vals[1])} · otimista {_fmt(vals[2])}")
            scenario_ok = True
        elif m.get("scenarios"):
            L.append("      Cenários: sem base verificada para cenários")
            scenario_denied = True
    if d["metrics"] and not scenario_ok and not scenario_denied:
        L.append("  Cenários: sem base verificada para cenários (nenhuma métrica tem 3 valores distintos).")
    if d.get("followers_needed"):
        net = d.get("followers_network") or "<rede>"
        L.append(f"  Para estimar por seguidores informe --followers {net}=N (ex.: --followers linkedin=900). Faixas observadas:")
        for b in d["bands"]:
            hi = b.get("max", "∞")
            L.append(f"      {b['min']}–{hi} seguidores: {b['text']}  · Escopo: {b.get('basis_scope', DEFAULT_BASIS_SCOPE)}")
    if d.get("band"):
        b = d["band"]
        L.append(f"  Com {d['followers']} seguidores: {b['text']}")
        L.append(f"      Escopo: {b.get('basis_scope', DEFAULT_BASIS_SCOPE)}")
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
    if f.get("basis_scope"):
        L.append(f"  Escopo da faixa de referência usada: {f['basis_scope']}")
    return "\n".join(L)


def run_cli(a: Any) -> int:
    from .cli import emit

    cs = campaigns()
    channels = list(getattr(a, "channel", None) or [])
    show_list = bool(getattr(a, "list", False))
    impressions = getattr(a, "impressions", None)
    budget = parse_budget(getattr(a, "budget", None))
    followers = getattr(a, "followers", None)
    show_principles = show_list or bool(getattr(a, "principles", False))
    as_json = bool(getattr(a, "json", False))
    if show_list or (not channels and impressions is None and budget is None):
        rows = [{"id": k, "label": v["label"], "paid": bool(v.get("paid"))} for k, v in sorted(cs.items())]
        out = {"campaigns": rows, "principles": principles()}

        def render(o):
            L = ["Campanhas disponíveis (ad.py expect --channel <id>):"]
            L += [f"  {r['id']:22} {r['label']}" + ("  [paga]" if r["paid"] else "") for r in o["campaigns"]]
            L.append("")
            L.append("Princípios (valem para todas):")
            L += [f"  • {p['text']}" for p in o["principles"]]
            return "\n".join(L)

        emit(out, as_json, render)
        return 0
    if budget is not None and not channels:
        raise AdError("--budget exige --channel", hint="ex.: ad.py expect --channel linkedin-ads --budget 500")
    result: dict = {}
    parts = []
    for cid in channels:
        d = describe(cid, followers, budget=budget)
        result.setdefault("campaigns", []).append(d)
        parts.append(render_campaign(d))
    if impressions is not None:
        f = funnel(impressions, getattr(a, "ctr", None), getattr(a, "signup_rate", None), getattr(a, "paid_rate", None))
        result["funnel"] = f
        parts.append(render_funnel(f))
    if show_principles:
        result["principles"] = principles()
        parts.append("PRINCÍPIOS:\n" + "\n".join(f"  • {p['text']}" for p in result["principles"]))
    emit(result, as_json, lambda _r: "\n\n".join(parts))
    return 0
