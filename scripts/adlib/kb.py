"""Carrega a base de conhecimento (data/*.json), valida referências e oferece busca determinística."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from .errors import AdError

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"


def data_dir() -> Path:
    return DATA_DIR


@lru_cache(maxsize=None)
def load(name: str) -> Any:
    """Lê data/<name>.json (cacheado). AdError se ausente ou inválido."""
    path = DATA_DIR / f"{name}.json"
    if not path.is_file():
        raise AdError(f"arquivo de dados ausente: data/{name}.json", hint="reinstale a skill (git pull) ou rode scripts/check_skill.py")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AdError(f"data/{name}.json inválido ({exc.__class__.__name__})", hint="restaure o arquivo com git checkout -- data/") from exc


def reload() -> None:
    load.cache_clear()


def sources() -> dict[str, dict]:
    return load("sources")["sources"]


def platform(name: str) -> dict:
    plats = load("platforms")["platforms"]
    key = name.lower()
    aliases = load("platforms").get("aliases", {})
    key = aliases.get(key, key)
    if key not in plats:
        raise AdError(f"plataforma desconhecida: {name}", hint="use uma de: " + ", ".join(sorted(plats)))
    return plats[key]


def platform_names() -> list[str]:
    return sorted(load("platforms")["platforms"])


def fold_text(s: str) -> str:
    """Minúsculas sem acentos, MESMO comprimento da entrada (1 caractere -> 1 caractere)."""
    out = []
    for ch in s:
        d = unicodedata.normalize("NFD", ch)
        base = d[0] if d and unicodedata.category(d[0]) != "Mn" else ch
        out.append(base.lower() if len(base.lower()) == 1 else base)
    return "".join(out)


def _tokens(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", fold_text(s)) if len(t) > 1]


def search(query: str, limit: int = 8, platform: str | None = None, topic: str | None = None) -> list[dict]:
    """Busca por palavras em data/kb.json (afirmações verificadas). Pontuação: ocorrências ponderadas por campo."""
    items = load("kb")["items"]
    qt = _tokens(query)
    if not qt:
        raise AdError("consulta vazia", hint="ex.: ad.py kb search 'hashtags linkedin'")
    scored = []
    for it in items:
        if platform and it.get("platform") not in (platform, "all", None):
            continue
        if topic and it.get("topic") != topic:
            continue
        hay_tags = set(_tokens(" ".join(it.get("tags", []))))
        hay_title = _tokens(it.get("title", ""))
        hay_claim = _tokens(it.get("claim", "") + " " + str(it.get("value", "")))
        score = 0.0
        for t in qt:
            if t in hay_tags:
                score += 3
            if t in hay_title:
                score += 2
            score += min(2, hay_claim.count(t)) * 1.0
        if score > 0:
            scored.append((score, it))
    # Itens substituídos vão para o fim e levam o rótulo legível que o CLI renderiza. Quando há muitos
    # resultados, reserva-se a última vaga para o substituído mais bem pontuado — senão o `limit` o esconderia.
    actives = sorted((x for x in scored if not x[1].get("superseded_by")), key=lambda x: (-x[0], x[1]["id"]))
    olds = sorted((x for x in scored if x[1].get("superseded_by")), key=lambda x: (-x[0], x[1]["id"]))
    reserve = 1 if olds and limit > 1 else 0
    scored = actives[: max(0, limit - reserve)] + olds[:reserve]
    results = []
    for score, it in scored[:limit]:
        row = dict(it, _score=round(score, 1))
        if it.get("superseded_by"):
            row["_label"] = f"substituído por {it['superseded_by']}"
        results.append(row)
    return results


def get_item(item_id: str) -> dict | None:
    for it in load("kb")["items"]:
        if it["id"] == item_id:
            return it
    return None


def stale_items(today: str, max_age_days: dict[str, int] | None = None) -> list[dict]:
    """Itens cujo `verified_on` passou do limite da sua `volatility` (high/medium/low)."""
    from datetime import date

    limits = max_age_days or {"high": 120, "medium": 240, "low": 540}
    try:
        y, m, d = (int(x) for x in today.split("-"))
        now = date(y, m, d)
    except (ValueError, TypeError) as exc:
        raise AdError(f"data inválida: {today!r}", hint="use o formato AAAA-MM-DD, ex.: --today 2026-12-03") from exc
    out = []
    for it in load("kb")["items"]:
        v = it.get("verified_on")
        if not v:
            out.append(dict(it, _age_days=None))
            continue
        yy, mm, dd = (int(x) for x in v.split("-"))
        age = (now - date(yy, mm, dd)).days
        if age > limits.get(it.get("volatility", "medium"), 240):
            out.append(dict(it, _age_days=age))
    return out
