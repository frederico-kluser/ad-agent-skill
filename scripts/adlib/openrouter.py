"""Cliente mínimo do endpoint de imagens do OpenRouter (POST /api/v1/images).

Contrato conferido na documentação oficial em 2026-12-03: resposta em data[i].b64_json (ou url assinada, até 24 h), usage.cost,
saldo mínimo de US$ 1 verificado em CADA requisição, GET /images/models como fonte autoritativa de parâmetros por modelo.
Somente biblioteca padrão. A chave nunca é impressa nem entra em exceções (só máscara)."""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Mapping

from .errors import AdError

BASE_URL = "https://openrouter.ai/api/v1"
APP_TITLE = "ad-agent-skill"
MAX_RESPONSE_BYTES = 64 * 1024 * 1024
MAX_PROMPT_CHARS = 32000
ALLOWED_RESOLUTIONS = ("512", "768", "1K", "1.5K", "2K", "4K")
ALLOWED_OUTPUT_FORMATS = ("png", "jpeg", "webp", "svg", "gif")
ALLOWED_RESPONSE_FORMATS = ("b64_json", "url")
CHECKED_PARAMS = ("aspect_ratio", "resolution", "size", "quality", "n", "output_format", "input_references", "background", "seed")

Transport = Callable[[str, str, dict, "bytes | None", float], "tuple[int, dict, bytes]"]

# Curadoria estática (pista, NÃO garantia: o catálogo muda; confirme com list_image_models).
RECOMMENDED_MODELS = {
    "texto_legivel_em_card": ["openai/gpt-image-2", "google/gemini-3.1-flash-image", "google/gemini-3-pro-image"],
    "vetorial_editavel": ["recraft/recraft-v4.1-vector", "recraft/recraft-v4-vector"],
    "barato_rascunho": ["google/gemini-3.1-flash-lite-image", "bytedance-seed/seedream-5-0-lite", "black-forest-labs/flux-3-image-klein"],
    "nota": "confirme com list_image_models; catálogo e preços mudam",
}


# --------------------------------------------------------------------------- chave


def mask_key(key: str | None) -> str:
    if not key or not key.strip():
        return "(ausente)"
    k = key.strip()
    if len(k) <= 12:
        return "****"
    prefix = "sk-or-v1-" if k.startswith("sk-or-v1-") else k[:4]
    return f"{prefix}…{k[-4:]}"


def _key_from_text(text: str) -> str | None:
    for line in text.splitlines():
        m = re.match(r"\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*(.*)$", line)
        if not m:
            continue
        v = m.group(1).strip()
        if v[:1] in ("'", '"'):
            end = v.find(v[0], 1)
            v = v[1:end] if end > 0 else v[1:]
        else:
            v = v.split("#", 1)[0].strip()
        if v:
            return v
    return None


def load_api_key(env: Mapping[str, str] | None = None, search_files: bool = True, cwd: str | None = None, home: str | None = None) -> tuple[str | None, str]:
    """Ordem: variável de ambiente → ./.env → ~/.secrets. Retorna (chave|None, origem). Nunca levanta por arquivo ausente."""
    env = os.environ if env is None else env
    k = (env.get("OPENROUTER_API_KEY") or "").strip()
    if k:
        return k, "env"
    if not search_files:
        return None, "ausente"
    cwd = cwd or os.getcwd()
    home = home or os.path.expanduser("~")
    for label, path in ((".env", os.path.join(cwd, ".env")), ("~/.secrets", os.path.join(home, ".secrets"))):
        try:
            if os.path.isfile(path) and os.path.getsize(path) <= 256 * 1024:
                with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                    v = _key_from_text(fh.read())
                if v:
                    return v, label
        except OSError:
            continue
    return None, "ausente"


def _need_key(key: str | None) -> str:
    key = key or load_api_key()[0]
    if not key:
        raise AdError("OPENROUTER_API_KEY ausente", hint="exporte a variável (sk-or-v1-...; crie em https://openrouter.ai/keys) ou ponha OPENROUTER_API_KEY=... num .env (fora do git)", code=4)
    return key


# --------------------------------------------------------------------------- transporte e erros


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Não segue redirecionamentos (evita reenviar o cabeçalho Authorization a outro host)."""

    def redirect_request(self, *args: Any, **kwargs: Any):  # noqa: D401
        return None


def default_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float) -> tuple[int, dict, bytes]:
    if not url.lower().startswith(("https://", "http://")):
        raise AdError("URL inválida para o OpenRouter", hint="use http(s)://")
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = resp.read(MAX_RESPONSE_BYTES + 1)
            status, hdrs = resp.status, {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as exc:
        data = exc.read(MAX_RESPONSE_BYTES + 1) if hasattr(exc, "read") else b""
        status, hdrs = exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        host = re.sub(r"^https?://([^/]+).*$", r"\1", url)
        # `from None`: a exceção original pode carregar valores de cabeçalho (inclui a chave); nunca encadear nem repassar str(exc).
        raise AdError(f"falha de rede ao falar com {host} ({exc.__class__.__name__})", hint="verifique conexão, proxy/firewall e tente de novo", code=3) from None
    if len(data) > MAX_RESPONSE_BYTES:
        raise AdError("resposta do OpenRouter grande demais (> 64 MiB)", hint="peça uma resolução menor ou n=1")
    return status, hdrs, data


def _provider_message(body: bytes) -> str:
    try:
        err = json.loads(body.decode("utf-8", "replace")).get("error")
        msg = err.get("message") if isinstance(err, dict) else err
        if msg:
            return str(msg)[:300]
    except (ValueError, AttributeError):
        pass
    return body[:300].decode("utf-8", "replace").strip()


def explain_http_error(status: int, body: bytes, model: str | None = None) -> AdError:
    msg = _provider_message(body)
    low = msg.lower()
    m = model or "o modelo"
    if status == 400:
        if "requested parameter" in low or "unsupported parameter" in low:
            return AdError(f"{m} não aceita um dos parâmetros pedidos ({msg})", hint="remova o parâmetro (resolution/quality/aspect_ratio/n...) ou escolha outro modelo: ad.py generate --list-models")
        return AdError(f"requisição inválida ({msg})", hint="revise o prompt e os parâmetros")
    if status == 401:
        return AdError("chave OpenRouter inválida ou ausente", hint="confira OPENROUTER_API_KEY (https://openrouter.ai/settings/keys)", code=4)
    if status == 402:
        return AdError("saldo insuficiente: a Image API exige saldo acima de US$ 1 antes de CADA requisição", hint="adicione créditos em https://openrouter.ai/settings/credits e tente de novo", code=4)
    if status == 404:
        return AdError(f"modelo não encontrado ou sem endpoint de imagem: {m}", hint="liste os disponíveis: ad.py generate --list-models")
    if status in (408, 429):
        return AdError("limite de taxa/tempo do OpenRouter", hint="aguarde e tente de novo")
    if status >= 500:
        return AdError(f"erro temporário do provedor (HTTP {status})", hint="tente de novo em instantes ou troque de modelo")
    return AdError(f"HTTP {status} do OpenRouter ({msg})", hint="veja a mensagem do provedor")


def _request(method: str, path: str, key: str | None, obj: Any, transport: Transport | None, base_url: str, timeout: float, auth: bool = True):
    headers = {"Accept": "application/json", "User-Agent": APP_TITLE, "X-OpenRouter-Title": APP_TITLE}
    if key and auth:
        headers["Authorization"] = f"Bearer {key}"
    data = None
    if obj is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(obj).encode("utf-8")
    url = path if path.startswith("http") else base_url.rstrip("/") + path
    return (transport or default_transport)(method, url, headers, data, timeout)


def _json(body: bytes, what: str) -> Any:
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise AdError(f"resposta inválida do OpenRouter ({what})", hint="tente de novo; se persistir, o serviço pode estar instável") from exc


def _retry_delay(headers: dict, attempt: int) -> float:
    ra = headers.get("retry-after")
    if ra:
        try:
            return float(min(max(float(ra), 0), 60))
        except ValueError:
            try:
                dt = parsedate_to_datetime(ra)
                return float(min(max(dt.timestamp() - time.time(), 0), 60))
            except (TypeError, ValueError):
                pass
    return float(min(2 ** (attempt - 1), 30))


# --------------------------------------------------------------------------- catálogo e requisição


def list_image_models(key: str | None = None, *, transport: Transport | None = None, base_url: str = BASE_URL, timeout: float = 30.0) -> list[dict]:
    """GET /images/models normalizado: [{id, name, supported_parameters: [str]}] ordenado por id."""
    status, _h, body = _request("GET", "/images/models", key, None, transport, base_url, timeout)
    if status != 200:
        raise explain_http_error(status, body)
    data = _json(body, "images/models")
    rows = data.get("data", []) if isinstance(data, dict) else data
    out = []
    for m in rows if isinstance(rows, list) else []:
        if not isinstance(m, dict) or not m.get("id"):
            continue
        sp = m.get("supported_parameters", [])
        sp = list(sp.keys()) if isinstance(sp, dict) else list(sp)
        out.append({"id": m["id"], "name": m.get("name") or m["id"], "supported_parameters": sorted(str(x) for x in sp)})
    return sorted(out, key=lambda x: x["id"])


def build_request(prompt: str, model: str, *, aspect_ratio: str | None = None, resolution: str | None = None, size: str | None = None, quality: str | None = None,
                  n: int = 1, output_format: str | None = None, response_format: str | None = None, input_references: list | None = None,
                  background: str | None = None, seed: int | None = None, session_id: str | None = None) -> dict:
    if not isinstance(prompt, str) or not prompt.strip():
        raise AdError("prompt vazio", hint="descreva o ativo (veja: ad.py image-prompt)")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise AdError(f"prompt com {len(prompt)} caracteres (máximo {MAX_PROMPT_CHARS})", hint="encurte o prompt")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:+-]*", model or ""):
        raise AdError(f"modelo inválido: {model!r}", hint="use o formato autor/modelo, ex.: google/gemini-3.1-flash-image")
    if not 1 <= int(n) <= 4:
        raise AdError("n deve estar entre 1 e 4", hint="gere uma imagem por vez para controlar custo")
    if aspect_ratio and aspect_ratio != "auto" and not re.fullmatch(r"[1-9]\d{0,2}:[1-9]\d{0,2}", aspect_ratio):
        raise AdError(f"aspect_ratio inválido: {aspect_ratio}", hint="use W:H (ex.: 4:5, 16:9) ou auto")
    if resolution and resolution not in ALLOWED_RESOLUTIONS:
        raise AdError(f"resolution inválida: {resolution}", hint="use uma de: " + ", ".join(ALLOWED_RESOLUTIONS))
    if output_format and output_format not in ALLOWED_OUTPUT_FORMATS:
        raise AdError(f"output_format inválido: {output_format}", hint="use: " + ", ".join(ALLOWED_OUTPUT_FORMATS))
    if response_format and response_format not in ALLOWED_RESPONSE_FORMATS:
        raise AdError(f"response_format inválido: {response_format}", hint="use b64_json ou url")
    if size and not (size in ALLOWED_RESOLUTIONS or re.fullmatch(r"\d{2,5}x\d{2,5}", size)):
        raise AdError(f"size inválido: {size}", hint="use um tier (2K) ou pixels (2048x2048)")
    if session_id and len(session_id) > 256:
        raise AdError("session_id com mais de 256 caracteres", hint="encurte")
    body: dict = {"model": model, "prompt": prompt}
    for k, v in (("aspect_ratio", aspect_ratio), ("resolution", resolution), ("size", size), ("quality", quality), ("output_format", output_format),
                 ("response_format", response_format), ("input_references", input_references), ("background", background), ("seed", seed), ("session_id", session_id)):
        if v is not None and v != "":
            body[k] = v
    if int(n) > 1:
        body["n"] = int(n)
    return body


def check_params_supported(request: dict, supported_parameters: list[str]) -> list[str]:
    """Parâmetros PEDIDOS que o modelo NÃO declara aceitar (antes de gastar)."""
    return [p for p in CHECKED_PARAMS if p in request and p not in supported_parameters]


# --------------------------------------------------------------------------- geração


_MAGIC = ((b"\x89PNG\r\n\x1a\n", "image/png", ".png"), (b"\xff\xd8\xff", "image/jpeg", ".jpg"), (b"GIF8", "image/gif", ".gif"))


def _sniff(data: bytes) -> tuple[str, str] | None:
    for sig, mt, ext in _MAGIC:
        if data.startswith(sig):
            return mt, ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    head = data[:512].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:2048].lower()):
        return "image/svg+xml", ".svg"
    return None


def _targets(out_path: str, count: int, ext: str) -> list[str]:
    base, _old = os.path.splitext(out_path)
    if count == 1:
        return [base + ext]
    return [f"{base}-{i}{ext}" for i in range(1, count + 1)]


def _preflight_exists(out_path: str, count: int) -> str | None:
    """Detecta ANTES de gastar saldo se algum destino provável já existe (a extensão real só se sabe depois)."""
    base, _old = os.path.splitext(out_path)
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
        cands = [base + ext] if count == 1 else [f"{base}-{i}{ext}" for i in range(1, count + 1)]
        for c in cands:
            if os.path.exists(c):
                return c
    return out_path if os.path.exists(out_path) else None


def _dims(data: bytes) -> tuple[int | None, int | None]:
    try:
        from . import imageparse

        r = imageparse.inspect_image(data)
        return r.get("width"), r.get("height")
    except Exception:  # noqa: BLE001
        return None, None


def generate_image(prompt: str, model: str, out_path: str, *, key: str | None = None, aspect_ratio: str | None = None, resolution: str | None = None,
                   size: str | None = None, quality: str | None = None, n: int = 1, output_format: str | None = None, response_format: str | None = None,
                   input_references: list | None = None, seed: int | None = None, overwrite: bool = False, dry_run: bool = False,
                   transport: Transport | None = None, base_url: str = BASE_URL, timeout: float = 240.0, max_retries: int = 3,
                   sleep: Callable[[float], None] = time.sleep, validate_params: bool = True, models_cache: list[dict] | None = None) -> dict:
    body = build_request(prompt, model, aspect_ratio=aspect_ratio, resolution=resolution, size=size, quality=quality, n=n, output_format=output_format,
                         response_format=response_format, input_references=input_references, seed=seed)
    if dry_run:
        return {"dry_run": True, "method": "POST", "url": base_url.rstrip("/") + "/images",
                "headers": {"Authorization": "Bearer " + mask_key(key) if key else "(sem chave: dry-run)", "Content-Type": "application/json"}, "body": body, "out_path": out_path}
    key = _need_key(key)
    if not overwrite:
        hit = _preflight_exists(out_path, int(n))
        if hit:
            raise AdError(f"já existe: {hit}", hint="use --overwrite ou outro --out (checado antes de gastar saldo)")
    if validate_params:
        models = models_cache if models_cache is not None else list_image_models(key, transport=transport, base_url=base_url)
        entry = next((m for m in models if m["id"] == model), None)
        if entry is None:
            raise AdError(f"modelo não encontrado na Image API: {model}", hint="liste os disponíveis: ad.py generate --list-models")
        bad = check_params_supported(body, entry["supported_parameters"])
        if bad:
            raise AdError(f"{model} não aceita: {', '.join(bad)} (aceitos: {', '.join(entry['supported_parameters']) or 'nenhum extra'})",
                          hint="remova esses parâmetros ou escolha outro modelo ANTES de gastar")
    attempts = 0
    while True:
        attempts += 1
        try:
            status, hdrs, resp = _request("POST", "/images", key, body, transport, base_url, timeout)
        except AdError:
            if attempts > max_retries:
                raise
            sleep(_retry_delay({}, attempts))
            continue
        if status == 200:
            break
        if status in (408, 429) or status >= 500:
            if attempts > max_retries:
                raise explain_http_error(status, resp, model)
            sleep(_retry_delay(hdrs, attempts))
            continue
        raise explain_http_error(status, resp, model)
    data = _json(resp, "images")
    items = data.get("data") if isinstance(data, dict) else None
    if not items:
        raise AdError("o OpenRouter respondeu sem imagem", hint="tente de novo ou troque de modelo")
    decoded: list[tuple[bytes, str, str]] = []
    notes: list[str] = []
    for it in items:
        if it.get("b64_json"):
            try:
                raw = base64.b64decode(it["b64_json"], validate=False)
            except ValueError as exc:
                raise AdError("imagem base64 inválida na resposta", hint="tente de novo") from exc
        elif it.get("url"):
            st, _h, raw = _request("GET", it["url"], None, None, transport, base_url, timeout, auth=False)
            if st != 200:
                raise AdError(f"não consegui baixar a imagem assinada (HTTP {st})", hint="a URL expira em 24 h; gere de novo")
        else:
            raise AdError("item de resposta sem b64_json nem url", hint="tente de novo")
        sniffed = _sniff(raw)
        if not sniffed:
            raise AdError("os bytes recebidos não são uma imagem reconhecida (PNG/JPEG/WebP/GIF/SVG)", hint="tente de novo; se persistir, troque de modelo")
        declared = it.get("media_type")
        if declared and declared != sniffed[0] and not (declared == "image/jpg" and sniffed[0] == "image/jpeg"):
            raise AdError(f"media_type declarado ({declared}) não bate com o conteúdo ({sniffed[0]})", hint="tente de novo")
        decoded.append((raw, sniffed[0], sniffed[1]))
    exts = {e for _r, _m, e in decoded}
    ext = decoded[0][2] if len(exts) == 1 else os.path.splitext(out_path)[1] or ".png"
    paths = _targets(out_path, len(decoded), ext)
    if os.path.splitext(out_path)[1].lower() not in (ext, ".jpeg") and len(decoded) == 1:
        notes.append(f"extensão ajustada para {ext} (formato real devolvido pelo modelo)")
    for p in paths:
        if os.path.exists(p) and not overwrite:
            raise AdError(f"já existe: {p}", hint="use --overwrite ou outro --out")
    files = []
    for (raw, mt, _e), p in zip(decoded, paths):
        folder = os.path.dirname(os.path.abspath(p))
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".ad-img-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
            os.replace(tmp, p)
        except OSError as exc:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise AdError(f"não consegui gravar {p} ({exc.__class__.__name__})", hint="verifique permissões e espaço em disco") from exc
        w, h = _dims(raw)
        files.append({"path": p, "bytes": len(raw), "media_type": mt, "width": w, "height": h})
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    return {"ok": True, "model": model, "files": files, "cost": usage.get("cost"), "usage": usage, "created": data.get("created"), "notes": notes, "attempts": attempts}


def account_status(key: str | None = None, *, transport: Transport | None = None, base_url: str = BASE_URL, timeout: float = 30.0) -> dict:
    key = _need_key(key)
    status, _h, body = _request("GET", "/key", key, None, transport, base_url, timeout)
    if status != 200:
        raise explain_http_error(status, body)
    d = _json(body, "key").get("data", {})
    lr = d.get("limit_remaining")
    return {"label": d.get("label"), "limit": d.get("limit"), "limit_remaining": lr, "usage": d.get("usage"), "is_free_tier": d.get("is_free_tier"),
            "enough_for_images": None if lr is None else lr >= 1.0, "key_masked": mask_key(key)}
