#!/usr/bin/env python3
"""Verificações offline do pacote da skill (não é um validador YAML/spec genérico).

Confere: arquivos obrigatórios, frontmatter do SKILL.md, JSON/Python válidos, links internos, formato (BOM, espaços no fim),
workflows (permissions + actions fixadas por SHA), integridade dos dados (fontes citadas existem; invariantes de evidência;
cobertura do manual de origem),
ausência de segredos e de imports de rede fora do módulo permitido. Uso: python scripts/check_skill.py"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
NAME = "ad-agent-skill"

REQUIRED = (
    "SKILL.md", "README.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
    "scripts/ad.py", "scripts/install.py", "scripts/check_skill.py",
    "scripts/adlib/cli.py", "scripts/adlib/lint.py", "scripts/adlib/textutil.py", "scripts/adlib/kb.py", "scripts/adlib/planner.py",
    "scripts/adlib/expect.py", "scripts/adlib/imageprompt.py", "scripts/adlib/imagecheck.py", "scripts/adlib/imageparse.py",
    "scripts/adlib/mediaparse.py", "scripts/adlib/imagestrip.py", "scripts/adlib/openrouter.py", "scripts/adlib/agents.py", "scripts/adlib/titles.py",
    "data/platforms.json", "data/lexicon.json", "data/lint_config.json", "data/kb.json", "data/sources.json", "data/coverage.json",
    "data/blueprints.json", "data/channels.json", "data/benchmarks.json", "data/assets.json", "data/checklist.json", "data/agents.json", "data/titles.json",
    "assets/profile.example.json",
)
ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility"}
NETWORK_MODULES = {"socket", "http", "requests", "ftplib", "smtplib", "ssl", "urllib.request", "urllib.error"}
NETWORK_ALLOWED_IN = {"scripts/adlib/openrouter.py"}
EXEC_MODULES = {"subprocess", "ctypes", "pty"}
SECRET_PATTERNS = (
    re.compile(r"sk-or-v1-[0-9a-f]{24,}"),
    re.compile(r"tvly-[A-Za-z0-9]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
TEXT_SUFFIXES = {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".tape", ".toml"}
LOW_CONFIDENCE = {"baixa", "muito-baixa"}
EVIDENCE_TYPE_REQUIRES_A = {"oficial", "codigo-aberto"}
EVIDENCE_TIERS_FOR_HIGH = {"A", "B"}


def check_frontmatter(root: Path, errors: list[str]) -> None:
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    lines = skill.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        errors.append("SKILL.md precisa de frontmatter YAML delimitado")
        return
    end = lines.index("---", 1)
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(":")
        if not sep or key in fields:
            errors.append("frontmatter deve usar chaves únicas e valores escalares em uma linha")
            continue
        fields[key] = value.strip()
    if fields.get("name") != NAME or root.name != NAME:
        errors.append(f"name/pasta devem ser '{NAME}' (name={fields.get('name')!r}, pasta={root.name!r})")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fields.get("name", "")) or len(fields.get("name", "")) > 64:
        errors.append("name fora do padrão (minúsculas, números e hífens; até 64)")
    if not 1 <= len(fields.get("description", "")) <= 1024:
        errors.append("description deve conter de 1 a 1024 caracteres")
    if len(fields.get("compatibility", "")) > 500:
        errors.append("compatibility ultrapassa 500 caracteres")
    if set(fields) - ALLOWED_FRONTMATTER:
        errors.append(f"frontmatter com campo não previsto: {sorted(set(fields) - ALLOWED_FRONTMATTER)}")
    # `valor: com dois-pontos e espaço` quebra QUALQUER parser YAML: Claude Code, Codex, DSH e OpenCode
    # ignoram a skill em silêncio. Aspas (ou vírgula/parênteses no lugar) resolvem.
    for key, value in fields.items():
        if value[:1] not in ("'", '"') and ": " in value:
            errors.append(f"frontmatter {key}: valor com ': ' sem aspas quebra YAML — troque por vírgula/parênteses ou use aspas")
    if len(lines[end + 1:]) >= 500:
        errors.append("corpo da skill excede o orçamento de 499 linhas (mova detalhes para references/)")


def check_files(root: Path, errors: list[str]) -> None:
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts or "out" in path.parts[:1]:
            continue
        if path.suffix not in TEXT_SUFFIXES:
            continue
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        if text.startswith("\ufeff"):
            errors.append(f"UTF-8 BOM não permitido: {relative}")
        if path.suffix in {".md", ".py", ".yml", ".yaml", ".tape"}:
            for index, line in enumerate(text.splitlines(), 1):
                if line.rstrip() != line:
                    errors.append(f"espaço no fim da linha: {relative}:{index}")
                    break
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                errors.append(f"possível segredo em {relative}")
        if path.suffix == ".json":
            try:
                json.loads(text)
            except ValueError as exc:
                errors.append(f"JSON inválido: {relative}: {exc}")
        if path.suffix == ".py":
            try:
                tree = ast.parse(text, filename=relative)
            except SyntaxError as exc:
                errors.append(f"Python inválido: {relative}: {exc}")
                continue
            if relative.startswith("scripts/"):
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        mods = [a.name for a in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        base = node.module or ""
                        mods = [base] + [f"{base}.{a.name}" for a in node.names] if not node.level else []
                    else:
                        continue
                    tops = {m.split(".")[0] for m in mods}
                    if EXEC_MODULES.intersection(tops):
                        errors.append(f"import de execução proibido em {relative}: {sorted(EXEC_MODULES.intersection(tops))}")
                    bad_net = sorted(m for m in mods if m in NETWORK_MODULES or m.split(".")[0] in NETWORK_MODULES)
                    if bad_net and relative not in NETWORK_ALLOWED_IN:
                        errors.append(f"import de rede fora de openrouter.py: {relative}: {bad_net}")
        if path.suffix == ".md":
            for match in re.finditer(r"\[[^\]\n]*\]\((?:<([^>]+)>|([^)\s]+))\)", text):
                target = match.group(1) or match.group(2)
                if urlsplit(target).scheme or target.startswith("#"):
                    continue
                local = unquote(target.split("#", 1)[0])
                if local and not (path.parent / local).exists():
                    errors.append(f"link interno inexistente: {relative} -> {local}")
        if relative.startswith(".github/workflows/"):
            if not re.search(r"^permissions:", text, re.M):
                errors.append(f"workflow sem permissions: {relative}")
            for match in re.finditer(r"uses:\s*([^\s#]+)", text):
                if not re.fullmatch(r"[\w.-]+/[\w./-]+@[a-f0-9]{40}", match.group(1)):
                    errors.append(f"action sem SHA: {relative}: {match.group(1)}")


def evidence_errors(items: list[dict], sources: dict) -> list[str]:
    """Invariantes de evidência do AGENTS.md, por item (T51):

    (a) todas as fontes de nível D exigem confiança `baixa`/`muito-baixa`;
    (b) `oficial`/`codigo-aberto` exigem ao menos uma fonte de nível A;
    (c) confiança `alta` exige ao menos uma fonte de nível A ou B;
    (d) item sem fonte só existe como `nao-verificavel` com confiança `baixa`/`muito-baixa`."""
    errors: list[str] = []
    for it in items:
        item_id = it.get("id")
        confidence = it.get("confidence")
        source_ids = it.get("sources") or []
        tiers = [sources[slug].get("tier") for slug in source_ids if slug in sources]
        if tiers and all(tier == "D" for tier in tiers) and confidence not in LOW_CONFIDENCE:
            errors.append(f"kb {item_id}: todas as fontes são de nível D e a confiança é {confidence} (deve ser baixa ou muito-baixa)")
        if it.get("type") in EVIDENCE_TYPE_REQUIRES_A and "A" not in tiers:
            errors.append(f"kb {item_id}: tipo {it.get('type')} exige ao menos uma fonte de nível A")
        if confidence == "alta" and not EVIDENCE_TIERS_FOR_HIGH.intersection(tiers):
            errors.append(f"kb {item_id}: confiança alta exige ao menos uma fonte de nível A ou B")
        if not source_ids and not (it.get("manual_verdict") == "nao-verificavel" and confidence in LOW_CONFIDENCE):
            errors.append(f"kb {item_id}: item sem fonte exige manual_verdict nao-verificavel e confiança baixa ou muito-baixa")
    return errors


def check_data(root: Path, errors: list[str]) -> None:
    def load(name: str):
        return json.loads((root / "data" / f"{name}.json").read_text(encoding="utf-8"))

    try:
        sources = load("sources")["sources"]
        kb = load("kb")["items"]
        cov = load("coverage")
        plats = load("platforms")["platforms"]
        lex = load("lexicon")
        chan = load("channels")
        bench = load("benchmarks")
        bps = load("blueprints")["blueprints"]
        agents = load("agents")
        titles = load("titles")
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f"dados ilegíveis: {exc}")
        return
    ids = [i["id"] for i in kb]
    if len(ids) != len(set(ids)):
        errors.append("kb.json: ids duplicados")
    kb_ids = set(ids)
    enums = {"confidence": {"alta", "moderada", "baixa", "muito-baixa"}, "volatility": {"high", "medium", "low"},
             "verification_level": {"integral", "trechos"}}
    for it in kb:
        for field in ("id", "title", "claim", "type", "confidence", "sources", "verified_on", "topic", "platform",
                      "verification_level", "supersedes", "superseded_by"):
            if field not in it:
                errors.append(f"kb {it.get('id')}: campo ausente {field}")
        for k, allowed in enums.items():
            if it.get(k) not in allowed:
                errors.append(f"kb {it['id']}: {k} inválido ({it.get(k)})")
        for s in it.get("sources", []):
            if s not in sources:
                errors.append(f"kb {it['id']}: fonte inexistente {s}")
        # `integral` só quando TODAS as fontes do item foram lidas por inteiro; sem fonte não há leitura integral.
        expected_level = "integral" if it.get("sources") and all(sources.get(s, {}).get("read") == "integral" for s in it["sources"]) else "trechos"
        if "verification_level" in it and it["verification_level"] != expected_level:
            errors.append(f"kb {it['id']}: verification_level {it['verification_level']} não condiz com a leitura das fontes ({expected_level})")
        supersedes = it.get("supersedes")
        if not isinstance(supersedes, list) or not all(isinstance(old, str) for old in supersedes):
            errors.append(f"kb {it['id']}: supersedes deve ser lista de ids")
            supersedes = []
        for old in supersedes:
            if old not in kb_ids:
                errors.append(f"kb {it['id']}: supersedes aponta para id inexistente ({old})")
            elif old == it["id"]:
                errors.append(f"kb {it['id']}: supersedes aponta para o próprio item")
        superseded_by = it.get("superseded_by")
        if superseded_by is not None:
            if not isinstance(superseded_by, str) or superseded_by not in kb_ids:
                errors.append(f"kb {it['id']}: superseded_by aponta para id inexistente ({superseded_by})")
            elif superseded_by == it["id"]:
                errors.append(f"kb {it['id']}: superseded_by aponta para o próprio item")
            elif it.get("confidence") == "alta":
                errors.append(f"kb {it['id']}: item substituído mantém confiança alta")
    errors.extend(evidence_errors(kb, sources))
    # Ciclo de substituição: a aresta vai do item substituído para o substituto (as duas grafias do campo).
    graph: dict[str, set[str]] = {item_id: set() for item_id in kb_ids}
    for it in kb:
        for old in it.get("supersedes") or []:
            if isinstance(old, str) and old in kb_ids and old != it["id"]:
                graph[old].add(it["id"])
        nxt = it.get("superseded_by")
        if isinstance(nxt, str) and nxt in kb_ids and nxt != it["id"]:
            graph[it["id"]].add(nxt)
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
        cyclic = sorted(item_id for item_id, degree in indegree.items() if degree > 0)
        errors.append(f"kb: ciclo em supersedes/superseded_by envolvendo {', '.join(cyclic[:5])}")
    for name, p in plats.items():
        for s in p.get("sources", []):
            if s not in sources:
                errors.append(f"platforms.{name}: fonte inexistente {s}")
    # fontes citadas pelo código do linter
    lint_src = (root / "scripts/adlib/lint.py").read_text(encoding="utf-8")
    for slug in set(re.findall(r'"([a-z0-9][a-z0-9-]{4,})"', "".join(re.findall(r"src=\[([^\]]*)\]", lint_src)))):
        if slug not in sources:
            errors.append(f"lint.py cita fonte inexistente: {slug}")
    for blob_name, blob in (("lexicon", lex), ("blueprints", bps), ("channels", chan), ("benchmarks", bench), ("agents", agents), ("titles", titles)):
        text = json.dumps(blob)
        for ref in set(re.findall(r'"kb": \[([^\]]*)\]', text)):
            for kid in re.findall(r'"([^"]+)"', ref):
                if kid not in kb_ids:
                    errors.append(f"{blob_name}: referência a item de kb inexistente: {kid}")
    expected = set(cov.get("expected_lines", []))
    covered = set(cov.get("lines", {}))
    if not expected:
        errors.append("coverage.json sem expected_lines")
    for ln in sorted(expected - covered):
        errors.append(f"cobertura: a linha {ln} do manual de origem não está assimilada em nenhum item da base")
    if (root / "ads-search.md").exists():
        errors.append("o manual de origem (ads-search.md) não deve permanecer no repositório")


def check(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for name in REQUIRED:
        if not (root / name).is_file():
            errors.append(f"recurso obrigatório ausente: {name}")
    if errors:
        return errors
    check_frontmatter(root, errors)
    check_files(root, errors)
    check_data(root, errors)
    contracts = [root / "AGENTS.md", root / "CLAUDE.md"]
    if all(p.exists() for p in contracts) and contracts[0].read_bytes() != contracts[1].read_bytes():
        errors.append("AGENTS.md e CLAUDE.md divergiram")
    return errors


def main() -> int:
    errors = check()
    for error in errors:
        print(f"FAIL: {error}")
    if errors:
        print(f"Erro: {len(errors)} falha(s) no pacote — Solução: corrigir e repetir scripts/check_skill.py")
        return 1
    print("PASS: pacote, frontmatter, links, JSON, Python, formato, fontes, cobertura e pins")
    print("Nota: verificação offline local; não substitui revisão semântica nem os testes (python -m unittest discover -s tests).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
