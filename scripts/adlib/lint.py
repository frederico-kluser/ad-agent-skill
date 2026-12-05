"""Linter determinístico de posts/campanhas. Cada regra devolve achados com evidência, correção e fontes.

Limites, limiares e léxicos vêm de data/*.json (platforms, lexicon, lint_config, blueprints) para que a
pesquisa possa corrigir números sem mexer no código."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable

from . import kb
from . import textutil as tu
from .errors import AdError

SEVERITIES = ("error", "warn", "info")
PLATFORM_KINDS = {"post", "title", "comment", "thread", "alt"}
FOOTER = "Mede forma (limites, padrões, resíduos, segredos). Não verifica fatos, autoria nem detectores de IA."
OUTPUT_LANGS = ("pt", "en", "auto")


# --------------------------------------------------------------------------- saída em inglês


_MESSAGES_EN: dict | None = None


def messages_en() -> dict:
    """Camada de tradução da saída (`data/messages.en.json`); o português continua sendo a fonte."""
    global _MESSAGES_EN
    if _MESSAGES_EN is None:
        try:
            _MESSAGES_EN = kb.load("messages.en")
        except AdError:
            _MESSAGES_EN = {}
    return _MESSAGES_EN


def _format_en(template: str, params: dict) -> str:
    try:
        return template.format(**params)
    except (KeyError, IndexError, ValueError):
        return ""


def ui_text(key: str, default: str, **params) -> str:
    """Texto de interface em inglês; sem tradução, cai para o português com o prefixo `[pt]`."""
    block = messages_en().get("_ui")
    text = block.get(key) if isinstance(block, dict) else None
    if not isinstance(text, str):
        return "[pt] " + default
    rendered = _format_en(text, params)
    return rendered if rendered else "[pt] " + default


def checklist_titles_en() -> dict[str, str]:
    block = messages_en().get("_checklist")
    return {str(k): v for k, v in block.items() if isinstance(v, str)} if isinstance(block, dict) else {}


def _native_label_en(method: str, default: str) -> str:
    block = messages_en().get("_labels")
    text = block.get("native." + method) if isinstance(block, dict) else None
    return text if isinstance(text, str) else "[pt] " + default


def _category_en(category: str) -> str:
    block = messages_en().get("_labels")
    text = block.get("category." + category) if isinstance(block, dict) else None
    return text if isinstance(text, str) else category


def _reading_band_en(band: str) -> str:
    block = messages_en().get("_labels")
    text = block.get("reading." + band) if isinstance(block, dict) else None
    return text if isinstance(text, str) else band


def _grade_en(grade: str) -> str:
    block = messages_en().get("_labels")
    text = block.get("grade." + grade) if isinstance(block, dict) else None
    return text if isinstance(text, str) else grade


def _label_en(prefix: str, value: str) -> str:
    block = messages_en().get("_labels")
    text = block.get(prefix + value) if isinstance(block, dict) else None
    return text if isinstance(text, str) else value


def _localize(findings: list["Finding"]) -> None:
    """Troca mensagem/correção pela tradução quando a saída pedida é inglês (fallback `[pt]`)."""
    data = messages_en()
    for f in findings:
        entry = data.get(f.en_id or f.id)
        chosen = entry if isinstance(entry, dict) else {}
        variants = chosen.get("variants")
        if f.en_variant and isinstance(variants, dict) and isinstance(variants.get(f.en_variant), dict):
            chosen = {**chosen, **variants[f.en_variant]}
        if f.en_message:
            f.message = f.en_message
        else:
            text = chosen.get("message")
            rendered = _format_en(text, f.en_params) if isinstance(text, str) else ""
            f.message = rendered or "[pt] " + f.message
        if not f.fix:
            continue
        if f.en_fix:
            f.fix = f.en_fix
            continue
        text = chosen.get("fix")
        rendered = _format_en(text, f.en_params) if isinstance(text, str) else ""
        f.fix = rendered or "[pt] " + f.fix


# --------------------------------------------------------------------------- modelos


@dataclass
class Finding:
    id: str
    severity: str
    message: str
    fix: str = ""
    evidence: list[str] = field(default_factory=list)
    count: int = 1
    src: list[str] = field(default_factory=list)
    category: str = ""
    grade: str = ""
    en_id: str = ""  # regra usada na tradução (blueprint.* é dinâmico; o resto usa o próprio id)
    en_variant: str = ""
    en_params: dict = field(default_factory=dict)
    en_message: str = ""
    en_fix: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "severity": self.severity,
            "grade": self.grade,
            "category": self.category or self.id.split(".")[0],
            "message": self.message,
            "fix": self.fix,
            "evidence": self.evidence[:6],
            "count": self.count,
            "src": self.src,
        }


@dataclass
class Ctx:
    text: str
    folded: str
    platform: str
    kind: str
    lang: str
    out_lang: str
    lex_lang: str
    premium: bool
    pcfg: dict
    lex: dict
    cfg: dict
    paragraphs: list[str]
    sentences: list[str]
    lines: list[str]
    blueprint: str | None = None
    alt: str | None = None

    @property
    def th(self) -> dict:
        return self.cfg["thresholds"]


# Força da evidência por regra (o agente deve comunicar isto ao usuário; ver SKILL.md).
GRADES = {
    "limit.text": "oficial", "limit.bytes": "oficial", "limit.title": "oficial",
    "fold.hook_cut": "medição de fornecedores", "fold.blank_line": "medição de fornecedores",
    "hook.question": "observacional (Flypost, intra-criador)", "hook.unpopular_opinion": "observacional (Flypost, intra-criador)",
    "hook.prescriptive": "observacional (Flypost, intra-criador)", "hook.number": "observacional (Flypost, intra-criador)",
    "voice.first_person": "observacional (fonte única)", "close.generic_question": "observacional (Flypost, intra-criador)",
    "cta.engagement_bait": "observacional (Flypost, intra-criador)",
    "hashtags.count": "observacional / oficial por rede", "hashtags.block_end": "heurística", "hashtags.format": "oficial",
    "links.body": "evidência conflitante", "links.first_comment": "alegação de fornecedores", "links.count": "oficial", "links.utm_chatbot": "resíduo objetivo",
    "unicode.bold": "pouco provado", "format.chatbot_residue": "resíduo objetivo", "format.markdown": "resíduo objetivo", "format.emoji_bullets": "catálogo (Wikipédia)",
    "format.em_dash": "sinal fraco", "format.curly_quotes": "sinal fraco", "format.title_case": "sinal fraco", "format.broetry": "heurística do manual (sem estudo)",
    "format.paragraph_wall": "heurística", "ai.chatbot_artifact": "resíduo objetivo", "ai.accumulation": "acúmulo de sinais (ACL 2025; Flypost)",
    "ai.negative_parallelism": "catálogo (README/Wikipédia)", "ai.dramatic_closer": "catálogo (README)", "ai.aphorism": "catálogo (README)",
    "ai.staged_opener": "catálogo (README)", "ai.strawman": "catálogo (README)", "lex.blacklist": "indício (léxico muda por geração)", "lex.cluster": "indício",
    "style.burstiness": "heurística sem limiar validado", "style.rule_of_three": "catálogo (Wikipédia)", "style.reading_level": "estimativa de fornecedor",
    "style.long_sentence": "heurística", "proof.first_hand": "observacional (Flypost)", "secrets.leak": "resíduo objetivo", "draft.placeholder": "resíduo objetivo", "privacy.pii": "LGPD (orientação)",
    "privacy.revenue": "prática", "x.thread": "heurística", "x.first_tweet_link": "evidência conflitante", "hn.title": "oficial (diretrizes)", "hn.body": "oficial (diretrizes)",
    "reddit.title": "oficial (API)", "reddit.disclosure": "regra de comunidade", "youtube.chapters": "oficial (Ajuda do YouTube)",
    "alt.empty": "oficial/boa prática", "alt.max_chars": "oficial", "alt.filler_prefix": "boa prática",
    "alt.hashtags": "boa prática", "alt.too_short": "boa prática",
}

RULES: list[tuple[str, Callable[[Ctx], list[Finding]]]] = []
RULE_META: dict[str, dict] = {}
RULE_SUMMARY = {
    "ai.accumulation": "Meta-regra: sinais de IA de 2+ famílias independentes (aviso) ou 3+ (erro); cada sinal é fraco sozinho",
    "limit.text": "Limite de caracteres da rede (LinkedIn UTF-16, X por peso, Threads emoji = bytes, Bluesky grafemas)",
    "limit.bytes": "Limite de bytes do texto (Bluesky: 3.000 bytes)",
    "limit.title": "Limite de título (Hacker News 80, YouTube 100, Reddit 300)",
    "fold.blank_line": "Linha em branco no topo consome uma das ~3 linhas da dobra",
    "fold.hook_cut": "Primeira frase cortada no 'ver mais' (~140 celular / ~210 desktop)",
    "fold.preview": "Prévia do que aparece antes do 'ver mais'",
    "hook.question": "Abertura em pergunta (−17% das reações, Flypost)",
    "hook.unpopular_opinion": "Abertura 'opinião impopular' (efeito ≈ 0)",
    "hook.prescriptive": "Gancho prescritivo 'você deveria…' (−10%)",
    "hook.number": "Número nos primeiros 140 caracteres (+8%)",
    "voice.first_person": "Primeira pessoa (+19% das reações)",
    "close.generic_question": "Fecho genérico ('O que você acha?')",
    "close.question": "Post termina em pergunta (aceitável se técnica e específica)",
    "cta.engagement_bait": "Isca de engajamento ('Comente PALAVRA', 'marque alguém')",
    "hashtags.count": "Quantidade de hashtags conforme a política da rede",
    "hashtags.block_end": "Bloco de hashtags no rodapé",
    "hashtags.format": "Formato da hashtag (tamanho; Topic Tag do Threads)",
    "links.body": "Link no corpo do post (evidência conflitante; URL limpa no fim)",
    "links.count": "Quantidade de links únicos (Threads ≤5)",
    "links.utm_chatbot": "utm_source de chatbot no link (resíduo de colagem)",
    "links.first_comment": "Promessa de 'link nos comentários'",
    "unicode.bold": "Negrito/itálico Unicode (símbolos matemáticos)",
    "format.chatbot_residue": "Markdown residual de chatbot (**negrito**)",
    "format.markdown": "Título Markdown ('# …') fora de lugar",
    "format.emoji_bullets": "Linhas que começam com emoji (lista de chatbot)",
    "format.em_dash": "Travessões (sinal fraco)",
    "format.curly_quotes": "Aspas curvas (sinal fraco)",
    "format.title_case": "Linha em Title Case (EN; sinal fraco)",
    "format.broetry": "Parágrafos de uma frase só ('broetry'; heurística)",
    "format.paragraph_wall": "Parágrafo-muro (>700 caracteres)",
    "ai.chatbot_artifact": "Frases de chatbot e marcadores de citação (oaicite etc.)",
    "ai.negative_parallelism": "'Não é X, é Y' (paralelismo negativo)",
    "ai.dramatic_closer": "Fecho dramático de uma linha",
    "ai.aphorism": "Aforismo vazio ('No fundo, o que importa é…')",
    "ai.staged_opener": "Arranque encenado ('Vamos mergulhar')",
    "ai.strawman": "Espantalho ('Não estou dizendo que X, mas…')",
    "lex.blacklist": "Léxico de indícios de IA/buzzwords (peso por termo)",
    "lex.cluster": "Vários termos do léxico no mesmo parágrafo",
    "style.burstiness": "Variação baixa do comprimento de frase (pista, sem limiar validado)",
    "style.rule_of_three": "Lista forçada de três adjetivos",
    "style.reading_level": "Nível de leitura alto (proxy não validado em português)",
    "style.long_sentence": "Frase com mais de 35 palavras",
    "proof.first_hand": "Falta detalhe de primeira mão (número, versão, código, erro)",
    "secrets.leak": "Chave, token ou credencial no texto (inclui senha em URL de conexão)",
    "draft.placeholder": "Marcador não preenchido ([PREENCHER: …], TODO)",
    "privacy.pii": "E-mail, telefone, CPF/CNPJ ou IP interno",
    "privacy.revenue": "Número de receita no texto",
    "x.thread": "Threads do X: cada tweet ≤ limite; substância nos 2–3 primeiros",
    "x.first_tweet_link": "Link no primeiro tweet de uma thread",
    "hn.title": "Título Show HN: prefixo, sem MAIÚSCULAS/!/emoji/superlativos",
    "hn.body": "Texto do HN: prosa corrida, sem Markdown",
    "reddit.title": "Título do Reddit (ideia nos primeiros 80–100 caracteres)",
    "reddit.disclosure": "Autopromoção sem declarar a afiliação",
    "youtube.chapters": "Capítulos do YouTube: primeiro tempo 00:00, 3+ marcações em ordem, 10 s ou mais cada",
    "alt.empty": "Alt text vazio", "alt.max_chars": "Alt text acima do limite da rede", "alt.filler_prefix": "Alt text começando com 'imagem de…'",
    "alt.hashtags": "Hashtags no alt text", "alt.too_short": "Alt text curto demais",
}


def rule(*ids: str):
    """Registra uma função de regra. `ids` documenta quais ids ela pode emitir (para `ad.py rules`)."""

    def deco(fn):
        RULES.append((ids[0], fn))
        for i in ids:
            RULE_META.setdefault(i, {"fn": fn.__name__, "doc": RULE_SUMMARY.get(i) or (fn.__doc__ or "").strip().splitlines()[0]})
        return fn

    return deco


# --------------------------------------------------------------------------- utilidades de regex


_CACHE: dict[int, dict] = {}

_EN_WORDS = {
    "the", "of", "and", "to", "in", "is", "that", "for", "it", "with", "as", "was", "on", "are", "this", "be", "by", "at",
    "or", "from", "have", "an", "not", "but", "we", "you", "i", "my", "our", "they", "what", "which", "when", "how", "can",
    "will", "would", "if", "about", "into", "than", "them", "has", "had", "been", "were", "your", "just", "so", "its",
}
_PT_WORDS = {
    "de", "que", "e", "o", "a", "os", "as", "um", "uma", "para", "com", "não", "nao", "em", "do", "da", "dos", "das", "no",
    "na", "é", "foi", "por", "mais", "como", "mas", "se", "eu", "nós", "nos", "você", "voce", "seu", "sua", "ao", "ou", "já",
    "ja", "quando", "muito", "também", "tambem", "só", "so", "pela", "pelo", "isso", "esse", "essa", "isto", "tem", "são",
    "ser", "ter", "fazer", "entre", "depois", "sem", "mesmo", "até", "onde", "meu", "minha", "nosso", "nossa", "vamos",
}


def _fallback_lang(text: str) -> str:
    """Idioma para filtrar o léxico quando o detector devolve `und` (texto curto): PT é o padrão do produto,
    mas um texto curto cheio de palavras funcionais inglesas conta como inglês (era o furo do `_lang_ok`)."""
    lang = tu.detect_lang(text)
    if lang in ("pt", "en"):
        return lang
    toks = re.findall(r"[^\W\d_]+", text.lower())
    en = sum(1 for w in toks if w in _EN_WORDS)
    pt = sum(1 for w in toks if w in _PT_WORDS)
    return "en" if en > pt else "pt"


def _compiled(lex: dict) -> dict:
    key = id(lex)
    if key in _CACHE:
        return _CACHE[key]
    c = {"patterns": {}, "vocab": [], "closers": [], "bait": [], "chatbot": [], "superlatives": [], "secrets": [], "pii": [],
         "hn_hype": []}
    for p in lex.get("patterns", []):
        c["patterns"].setdefault(p["rule"], []).append((p, re.compile(p["regex"], re.IGNORECASE)))
    for v in lex.get("vocab", []):
        ex = re.compile(v["exclude"], re.IGNORECASE) if v.get("exclude") else None
        c["vocab"].append((v, re.compile(r"(?<![a-z0-9])(?:" + v["regex"] + r")(?![a-z0-9])", re.IGNORECASE), ex))
    for x in lex.get("closers_generic", []):
        c["closers"].append((x, re.compile(x["regex"], re.IGNORECASE)))
    for x in lex.get("engagement_bait", []):
        c["bait"].append((x, re.compile(x["regex"], re.IGNORECASE)))
    for x in lex.get("chatbot_artifacts", []):
        c["chatbot"].append((x, re.compile(x["regex"], re.IGNORECASE | re.MULTILINE)))
    for x in lex.get("superlatives", []):
        c["superlatives"].append((x, re.compile(x["regex"], re.IGNORECASE)))
    for x in lex.get("secrets", []):
        c["secrets"].append((x, re.compile(x["regex"])))
    for x in lex.get("pii", []):
        c["pii"].append((x, re.compile(x["regex"])))
    for rx in lex.get("hn_hype", []):
        c["hn_hype"].append(re.compile(rx, re.IGNORECASE))
    _CACHE[key] = c
    return c


def _lang_ok(entry_lang: str, lang: str) -> bool:
    """Entrada `both` vale sempre; entrada de um idioma só vale quando o texto está naquele idioma.

    Idioma indefinido (`und`) NÃO libera entradas específicas de PT ou EN: era por aí que um texto em
    inglês curto (o detector devolve `und`) recebia regras do léxico português."""
    return entry_lang == "both" or entry_lang == lang


def _variant_ok(variant: str | None, lang: str) -> bool:
    return True


def _ev(ctx: Ctx, m: "re.Match[str]") -> str:
    return tu.snippet(ctx.text, m.start(), m.end())


def _first_sentence(ctx: Ctx) -> str:
    for line in ctx.lines:
        if line.strip():
            sents = tu.split_sentences(line)
            return sents[0] if sents else line.strip()
    return ""


def _body_paragraphs(ctx: Ctx) -> list[str]:
    """Parágrafos sem o(s) bloco(s) finais só de hashtags/links (o 'fecho' real vem antes deles)."""
    paras = list(ctx.paragraphs)
    while paras:
        rest = re.sub(r"#\S+|https?://\S+|www\.\S+", "", paras[-1]).strip()
        if rest:
            break
        paras.pop()
    return paras


# --------------------------------------------------------------------------- 1. limites e dobra


def _native_count(ctx: Ctx, text: str) -> tuple[int, str]:
    """Contagem na unidade nativa da rede (a mesma que `r_limits` compara com o limite)."""
    method = ctx.pcfg.get("text", {}).get("count_method", "chars")
    if method == "threads":
        return tu.threads_len(text), "unidades do Threads (emoji = bytes UTF-8)"
    if method == "x_weighted":
        return tu.x_weighted_len(text), "peso do X (URL = 23, emoji/CJK = 2)"
    if method == "utf16":
        return tu.utf16_len(text), "unidades UTF-16"
    if method == "graphemes":
        return tu.grapheme_len(text), "grafemas"
    return len(text), "caracteres"


def _native_unit_en(ctx: Ctx) -> str:
    """Nome da unidade nativa em inglês (o rótulo em pt continua sendo o padrão da saída)."""
    method = ctx.pcfg.get("text", {}).get("count_method", "chars")
    return _native_label_en(method, _native_count(ctx, "")[1])


@rule("limit.text", "limit.bytes", "limit.title")
def r_limits(ctx: Ctx) -> list[Finding]:
    """Limites de texto por plataforma (post, título, bytes)."""
    out: list[Finding] = []
    t = ctx.pcfg.get("text", {})
    src = ctx.pcfg.get("sources", [])
    text = ctx.text
    if ctx.kind == "title":
        mx = t.get("title_max_chars")
        if mx and len(text.strip()) > mx:
            out.append(Finding("limit.title", "error", f"Título com {len(text.strip())} caracteres; o limite em {ctx.pcfg['name']} é {mx}.",
                               "Reescreva mais curto: corte o que não é fato nem diferencial.", src=src,
                               en_params={"n": len(text.strip()), "platform": ctx.pcfg["name"], "limit": mx}))
        return out
    if ctx.kind == "thread":
        # thread: o limite vale por post (separadores: linha '---', '***', '===' ou numeração '1/', '2.', '3)'); o X já é checado por x.thread
        if ctx.platform == "x":
            return out
        parts = _split_thread(text)
        if len(parts) >= 2:
            mxp = t.get("max_chars")
            for i, p in enumerate(parts, 1):
                n, _label = _native_count(ctx, p)
                if mxp and n > mxp:
                    out.append(Finding("limit.text", "error", f"Post {i} da thread com {n} unidades; o limite em {ctx.pcfg['name']} é {mxp} por post.", "Divida ou encurte esse post.", [p[:80]], src=src,
                                       en_variant="thread", en_params={"i": i, "n": n, "unit": _native_unit_en(ctx), "platform": ctx.pcfg["name"], "limit": mxp}))
            return out
    n, label = _native_count(ctx, text)
    if ctx.premium and t.get("premium_max_chars"):
        mx = t["premium_max_chars"]
    else:
        mx = t.get("max_chars")
    if mx and n > mx:
        out.append(Finding("limit.text", "error", f"Texto com {n} {label}; o limite em {ctx.pcfg['name']} é {mx}.",
                           "Corte ~30% das palavras supérfluas ou divida em thread/primeiro comentário.", src=src,
                           en_params={"n": n, "unit": _native_unit_en(ctx), "platform": ctx.pcfg["name"], "limit": mx}))
    elif mx and n > 0.92 * mx:
        out.append(Finding("limit.text", "warn", f"Texto com {n} {label}, a {round(100 * n / mx)}% do limite de {mx}.",
                           "Deixe folga: a contagem real da rede pode diferir (emojis, URLs).", src=src,
                           en_variant="near", en_params={"n": n, "unit": _native_unit_en(ctx), "pct": round(100 * n / mx), "limit": mx}))
    mb = t.get("max_bytes")
    if mb and tu.utf8_len(text) > mb:
        out.append(Finding("limit.bytes", "error", f"Texto com {tu.utf8_len(text)} bytes UTF-8; o limite é {mb}.", "Encurte o texto.", src=src,
                           en_params={"n": tu.utf8_len(text), "limit": mb}))
    return out


@rule("fold.blank_line", "fold.hook_cut", "fold.preview")
def r_fold(ctx: Ctx) -> list[Finding]:
    """Dobra do LinkedIn: ~140 caracteres no celular, ~210 no desktop, 3 linhas (linha em branco conta)."""
    fold = ctx.pcfg.get("fold")
    if not fold or ctx.kind not in ("post", "thread"):
        return []
    out: list[Finding] = []
    pv = tu.fold_preview(ctx.text, fold["mobile_chars"], fold["desktop_chars"], fold["lines"])
    src = ctx.pcfg.get("sources", [])
    if fold.get("blank_line_consumes_line") and pv["blank_in_visible_lines"]:
        first_para = ctx.paragraphs[0] if ctx.paragraphs else ""
        complete_hook = len(first_para) >= ctx.th.get("fold_min_first_para_chars", 60) or bool(re.search(r"\d", first_para))
        if not complete_hook:
            out.append(Finding("fold.blank_line", "warn", "Gancho curto/vago seguido de linha em branco: a linha em branco consome uma das 3 linhas da dobra antes de o leitor saber do que trata o post.",
                               "Junte o gancho e a segunda frase, ou torne a primeira linha autossuficiente (número medido, falha ou veredito).", [repr(pv["first_lines"])[:160]], src=src))
    if len(ctx.text.strip()) > fold["mobile_chars"] and not pv["first_sentence_fits_mobile"]:
        sev = "warn"
        out.append(Finding("fold.hook_cut", sev, f"A primeira frase tem {pv['first_sentence_len']} caracteres e é cortada no 'ver mais' "
                           f"(~{fold['mobile_chars']} no celular / ~{fold['desktop_chars']} no desktop).",
                           "Entregue o número medido, a falha ou o veredito nos primeiros 140 caracteres.", [pv["mobile_text"] + " [corte]"], src=src,
                           en_params={"n": pv["first_sentence_len"], "mobile": fold["mobile_chars"], "desktop": fold["desktop_chars"]}))
    return out


# --------------------------------------------------------------------------- 2. gancho, fecho, CTA


@rule("hook.question", "hook.unpopular_opinion", "hook.prescriptive", "hook.number", "voice.first_person")
def r_hook(ctx: Ctx) -> list[Finding]:
    """Gancho: pergunta (-17%), 'opinião impopular' (-2%), tom prescritivo (-10%), número e 1ª pessoa (+)."""
    if ctx.kind not in ("post", "thread", "comment") or ctx.platform in ("hn",) and ctx.kind == "title":
        return []
    out: list[Finding] = []
    src = ["flypost-linkedin-study"]
    first = _first_sentence(ctx)
    first_line = next((l for l in ctx.lines if l.strip()), "")
    ff = kb.fold_text(first_line)
    if first.strip().endswith("?"):
        out.append(Finding("hook.question", "warn", "Abre com pergunta: na comparação intra-criador da Flypost (observacional, só criadores B2B), as reações caíram ~17% no LinkedIn.",
                           "Abra com o fato, o número ou o veredito; guarde a pergunta para um fecho técnico específico.", [first_line[:120]], src=src))
    if re.match(r"\s*(opiniao (impopular|polemica)|unpopular opinion|hot take|controversial opinion|polemica:)", ff):
        out.append(Finding("hook.unpopular_opinion", "info", "Abertura 'opinião impopular': efeito medido ≈ 0 (cara ou coroa) e soa a fórmula.",
                           "Diga a opinião diretamente, com a evidência da sua experiência.", [first_line[:120]], src=src))
    pres = ctx.lex.get("second_person_prescriptive", {})
    for lang_key, rx in pres.items():
        if _lang_ok(lang_key, ctx.lex_lang):
            m = re.search(rx, kb.fold_text(first), re.IGNORECASE)
            if m:
                out.append(Finding("hook.prescriptive", "info", "Gancho prescritivo ('você deveria…'): dirigir-se ao leitor deu ~-10% de reações (observacional, intra-criador); contar experiência própria tende a funcionar melhor.",
                                   "Reescreva na 1ª pessoa: 'Eu/Nós fizemos X e medimos Y'.", [first[:120]], src=src))
                break
    fm = ctx.th.get("hook_number_chars", 140)
    if ctx.kind == "post" and not re.search(r"\d", ctx.text[:fm]):
        out.append(Finding("hook.number", "info", f"Nenhum número nos primeiros {fm} caracteres. Primeira linha com número rendeu ~+8% de reações (Flypost); em X, ~1/3 dos posts virais de fundadores abre com número concreto.",
                           "Se houver um dado real (custo, latência, tempo, tamanho), traga-o para a primeira linha. Não invente número.", src=["flypost-linkedin-study", "postel-founder-viral-x"],
                           en_params={"n": fm}))
    fp = ctx.lex.get("first_person", {})
    if ctx.kind == "post" and len(ctx.text) > 140:
        has = False
        for lang_key, rx in fp.items():
            if _lang_ok(lang_key, ctx.lex_lang) and re.search(rx, ctx.text.lower(), re.IGNORECASE):
                has = True
        if not has:
            out.append(Finding("voice.first_person", "info", "Sem 1ª pessoa: abrir e contar na 1ª pessoa ('Eu', 'Nós', 'O nosso') deu ~+19% de reações; história real deu ~+33%.",
                               "Escreva por quem constrói (perfil pessoal), não em voz institucional.", src=src))
    return out


@rule("close.generic_question", "close.question")
def r_close(ctx: Ctx) -> list[Finding]:
    """Fecho: pergunta genérica ('O que acha?') soa a preenchimento; pergunta técnica específica é aceitável."""
    body = _body_paragraphs(ctx)
    if ctx.kind not in ("post", "thread", "comment") or not body:
        return []
    last = body[-1]
    last_sents = tu.split_sentences(last)
    tail = last_sents[-1] if last_sents else last
    out: list[Finding] = []
    comp = _compiled(ctx.lex)
    for cand in (last_sents[-2:] if len(last_sents) >= 2 else [tail]):
        fcand = kb.fold_text(cand)
        for x, rx in comp["closers"]:
            if _lang_ok(x["lang"], ctx.lex_lang) and rx.search(fcand):
                out.append(Finding("close.generic_question", "warn", f"Fecho genérico: '{cand.strip()[:100]}'. Perguntas genéricas soam a enchimento (terminar com pergunta: −7% das reações na comparação intra-criador da Flypost; observacional, efeito pequeno e não replicado).",
                                   "Feche no último fato concreto, ou faça UMA pergunta técnica específica sobre um trade-off real do post.", [cand.strip()[:120]],
                                   src=["flypost-linkedin-study"], en_params={"candidate": cand.strip()[:100]}))
                return out
    if tail.strip().endswith("?"):
        specific = bool(re.search(r"\d|`|\b(vs|versus|ou)\b", tail)) and len(tu.words(tail)) >= 8
        out.append(Finding("close.question", "info", "O post termina com pergunta. " + ("Parece específica: ótimo se for um trade-off real." if specific else
                           "Se for genérica, troque por um fato; só mantenha se for uma pergunta técnica específica."),
                           "Perguntas técnicas específicas convidam resposta substantiva (discussão real eleva alcance); genéricas não.", [tail.strip()[:120]],
                           src=["flypost-linkedin-study", "authoredup-linkedin-algorithm"],
                           en_variant="specific" if specific else "generic"))
    return out


@rule("cta.engagement_bait")
def r_cta(ctx: Ctx) -> list[Finding]:
    """CTAs de isca de engajamento: 'Comente PALAVRA' (-24% no LinkedIn), 'marque alguém', 'link nos comentários'."""
    if ctx.kind == "alt":
        return []
    out: list[Finding] = []
    comp = _compiled(ctx.lex)
    taken: list[tuple[int, int]] = []
    for x, rx in comp["bait"]:
        if not _lang_ok(x["lang"], ctx.lex_lang):
            continue
        plats = x.get("platforms")
        if plats and ctx.platform not in plats:
            continue
        m = rx.search(ctx.folded)
        if m and not any(a < m.end() and m.start() < b for a, b in taken):
            taken.append((m.start(), m.end()))
            out.append(Finding("cta.engagement_bait", x.get("severity", "warn"), x["msg"], x.get("fix", "Entregue o valor no próprio post; não exija palavra-chave nos comentários."),
                               [tu.snippet(ctx.text, m.start(), m.end())], src=x.get("src", ["flypost-linkedin-study"]),
                               en_message=x.get("msg_en") or (x["msg"] if x.get("lang") == "en" else ""),
                               en_fix=x.get("fix_en") or (x.get("fix", "") if x.get("lang") == "en" else "")))
    return out


# --------------------------------------------------------------------------- 3. hashtags, links, Unicode


@rule("hashtags.count", "hashtags.block_end", "hashtags.format")
def r_hashtags(ctx: Ctx) -> list[Finding]:
    """Política de hashtags por plataforma (LinkedIn 0, X 0, HN 0, Reddit 0, Threads 1 Topic Tag, Bluesky 1-3)."""
    if ctx.kind == "alt":
        return []
    pol = ctx.pcfg.get("hashtags")
    if not pol:
        return []
    tags = tu.find_hashtags(ctx.text)
    n = len(tags)
    out: list[Finding] = []
    src = pol.get("sources", ctx.pcfg.get("sources", []))
    name = ctx.pcfg["name"]
    sev = None
    if n >= pol.get("error_at", 99):
        sev = "error"
    elif n >= pol.get("warn_at", 99):
        sev = "warn"
    elif n >= pol.get("info_at", 99):
        sev = "info"
    if sev:
        out.append(Finding("hashtags.count", sev, f"{n} hashtag(s) em {name}. {pol.get('message', '')}".strip(),
                           pol.get("fix", "Escreva os nomes técnicos naturalmente no texto e elimine o bloco de hashtags."),
                           [("#" + t["tag"]) for t in tags[:6]], count=n, src=src,
                           en_variant="over", en_params={"n": n, "platform": name, "recommended": pol.get("recommended", "?")}))
    elif n == 0 and pol.get("recommended_min", 0) > 0:
        out.append(Finding("hashtags.count", "info", f"Sem hashtag/tópico: em {name} {pol.get('missing_message', 'a etiqueta nativa ajuda a descoberta.')}",
                           pol.get("missing_fix", ""), src=src,
                           en_variant="missing", en_params={"platform": name, "recommended": pol.get("recommended", "?")}))
    # bloco de hashtags no final
    if tags and pol.get("block_end_severity") and ctx.paragraphs:
        last = ctx.paragraphs[-1]
        lt = tu.find_hashtags(last)
        rest = re.sub(r"#\S+", "", last).strip()
        if len(lt) >= 2 and not rest:
            out.append(Finding("hashtags.block_end", pol["block_end_severity"], f"Bloco de {len(lt)} hashtags no rodapé: comunica texto automatizado a pares técnicos e não ajuda a classificação.",
                               "Apague o bloco; modelos semânticos leem o texto inteiro.", [last[:120]], src=src,
                               en_params={"n": len(lt)}))
    # formato (Threads Topic Tag / Bluesky tamanho)
    max_len = pol.get("max_tag_len")
    bad_chars = pol.get("forbidden_chars")
    for t in tags:
        if max_len and len(t["tag"]) > max_len:
            out.append(Finding("hashtags.format", "warn", f"#{t['tag'][:20]}… tem {len(t['tag'])} caracteres (máximo {max_len}).", "Use uma etiqueta curta.", src=src,
                               en_variant="too_long", en_params={"tag": t["tag"][:20], "n": len(t["tag"]), "max": max_len}))
        if bad_chars and re.search("[" + re.escape(bad_chars) + "]", t["tag"]):
            out.append(Finding("hashtags.format", "warn", f"#{t['tag']} contém caracteres não aceitos ({bad_chars}).", "Use só letras e números, sem espaços.", src=src,
                               en_variant="bad_chars", en_params={"tag": t["tag"], "chars": bad_chars}))
    return out


@rule("links.body", "links.utm_chatbot", "links.count", "links.first_comment")
def r_links(ctx: Ctx) -> list[Finding]:
    """Links externos: política por plataforma (evidência CONFLITANTE; URL limpa no fim; Threads ≤5 URLs únicas)."""
    if ctx.kind == "alt":
        return []
    out: list[Finding] = []
    links = tu.find_links(ctx.text)
    pol = ctx.pcfg.get("links", {})
    src = pol.get("sources", ctx.pcfg.get("sources", []))
    for l in links:
        if re.search(r"utm_source=(chatgpt|openai|claude|perplexity|gemini|copilot)", l["url"], re.IGNORECASE):
            out.append(Finding("links.utm_chatbot", "error", "Link com utm_source de chatbot: resíduo de colagem que denuncia texto gerado por IA.",
                               "Remova os parâmetros utm_source=… do link.", [l["url"][:100]], src=["wikipedia-signs-of-ai-writing"]))
    if links:
        uniq = {l["url"].lower().rstrip("/") for l in links}
        mx = pol.get("max_links")
        if mx and len(uniq) > mx:
            out.append(Finding("links.count", "error", f"{len(uniq)} links únicos; {ctx.pcfg['name']} aceita até {mx} por publicação.", "Reduza os links.", [l["url"][:80] for l in links[:4]], count=len(uniq), src=src,
                               en_params={"n": len(uniq), "platform": ctx.pcfg["name"], "limit": mx}))
        sev = pol.get("in_body")
        if sev and ctx.kind != "title":
            msg, fix = pol.get("message", "Link externo no corpo do post."), pol.get("fix", "")
            position = "body"
            if ctx.platform == "linkedin":
                at_end = links[-1]["end"] >= len(ctx.text.rstrip()) - 2
                if at_end:
                    msg = "URL no final do post (posição recomendada). " + msg
                    position = "end"
                else:
                    sev = "warn"
                    msg = "Link no meio do texto: interrompe a leitura e o clique tira o leitor do post. " + msg
                    position = "mid"
            out.append(Finding("links.body", sev, msg, fix, [l["url"][:100] for l in links[:3]], count=len(links), src=src,
                               en_variant=position, en_params={"platform": ctx.pcfg["name"]}))
    comp = ctx.lex.get("first_comment_link", {})
    if comp and ctx.platform == "linkedin":
        for lang_key, rx in comp.items():
            if _lang_ok(lang_key, ctx.lex_lang):
                m = re.search(rx, ctx.folded, re.IGNORECASE)
                if m:
                    out.append(Finding("links.first_comment", "info", "Promete o link 'nos comentários'. A afirmação de que o atalho do 1º comentário foi 'corrigido' em 2026 vem de fornecedores, sem método; o LinkedIn não confirmou, e há relatos de que o próprio VP de Conteúdo usa o 1º comentário.",
                                       "Entregue o valor no post; se o clique importa, use URL limpa no fim do post e meça no seu perfil.", [tu.snippet(ctx.text, m.start(), m.end())], src=src))
                    break
    return out


@rule("unicode.bold")
def r_unicode_bold(ctx: Ctx) -> list[Finding]:
    """Negrito/itálico Unicode (símbolos matemáticos): uso fora do propósito do bloco; efeitos pouco provados."""
    styled = [c for c in ctx.text if 0x1D400 <= ord(c) <= 0x1D7FF]
    if not styled:
        return []
    letters = sum(1 for c in ctx.text if c.isalpha())
    ratio = len(styled) / max(1, letters)
    sev = "warn" if ratio > ctx.th.get("unicode_bold_warn_ratio", 0.20) else "info"
    return [Finding("unicode.bold", sev, f"{len(styled)} letras em negrito/itálico Unicode ({round(100 * ratio)}% do texto). O bloco 'Mathematical Alphanumeric Symbols' não se destina a texto corrido; "
                    f"o efeito na busca e em leitores de tela é pouco provado (relatos variam), pode virar caixa vazia em aparelhos antigos e (estimativa de fornecedor) conta 2 unidades UTF-16 por letra. "
                    f"O botão de negrito nativo do LinkedIn está só em teste restrito.",
                    "Crie hierarquia com quebras de linha e números. Se usar, só em 1–2 frases curtas de resultado (heurística da skill, sem estudo), nunca em palavras-chave nem nomes de projeto.",
                    ["".join(styled[:30])], count=len(styled), src=["linkedin-unicode-bold"],
                    en_params={"n": len(styled), "pct": round(100 * ratio)})]


# --------------------------------------------------------------------------- 4. formatação "de chatbot" e ritmo


@rule("format.chatbot_residue", "format.emoji_bullets", "format.title_case", "format.curly_quotes", "format.em_dash", "format.broetry", "format.paragraph_wall", "format.markdown")
def r_format(ctx: Ctx) -> list[Finding]:
    """Resíduos de chatbot, emojis como marcadores, travessões, 'broetry', parágrafos-muro, markdown fora de lugar."""
    if ctx.kind in ("alt", "title"):
        return []
    out: list[Finding] = []
    t = ctx.text
    plat = ctx.platform
    renders_md = plat == "reddit"
    if not renders_md:
        m = re.search(r"\*\*[^*\n]{1,80}\*\*|__[^_\n]{1,80}__", t)
        if m:
            out.append(Finding("format.chatbot_residue", "error", f"Markdown residual de chatbot ('**negrito**') em {ctx.pcfg['name']}: aparece como asteriscos literais.",
                               "Remova os asteriscos; use quebras de linha para hierarquia.", [_ev(ctx, m)], src=["wikipedia-signs-of-ai-writing"],
                               en_params={"platform": ctx.pcfg["name"]}))
        m = re.search(r"^\s{0,3}#{1,6}\s+\S", t, re.MULTILINE)
        if m and plat != "hn":
            out.append(Finding("format.markdown", "warn", "Título Markdown ('# …') não renderiza nesta rede e denuncia colagem de chatbot.", "Escreva o título como uma linha normal.", [_ev(ctx, m)], src=["wikipedia-signs-of-ai-writing"]))
    # emojis como marcadores
    emoji_lines = [l for l in ctx.lines if l.strip() and tu._is_pict(l.strip()[0]) and ord(l.strip()[0]) > 0x2000]
    if len(emoji_lines) >= ctx.th.get("emoji_bullet_lines", 3):
        out.append(Finding("format.emoji_bullets", "warn", f"{len(emoji_lines)} linhas começam com emoji (lista '🚀 Tópico: descrição'): padrão típico de resposta de chatbot.",
                           "Use frases normais ou números. Emoji só se for do seu jeito.", [l.strip()[:60] for l in emoji_lines[:3]], count=len(emoji_lines), src=["wikipedia-signs-of-ai-writing"],
                           en_params={"n": len(emoji_lines)}))
    # travessões
    dashes = len(re.findall(r"\u2014|(?<=\s)\u2013(?=\s)|(?<=\s)--(?=\s)", t))
    nwords = max(1, len(tu.words(t)))
    if dashes >= 1:
        many = dashes >= ctx.th.get("em_dash_many", 3)
        out.append(Finding("format.em_dash", "info", (f"{dashes} travessões (—) em {nwords} palavras: " if many else f"{dashes} travessão(ões): ") +
                           "é um sinal FRACO e datado de texto de LLM (humanos também usam); só pesa junto com outros sinais.",
                           "Prefira pontos finais, vírgulas, dois-pontos e parênteses se o texto soar encenado.", [], count=dashes, src=["wikipedia-signs-of-ai-writing", "humanizeai-signs"],
                           en_variant="many" if many else "single", en_params={"n": dashes, "words": nwords}))
    # aspas curvas duplas
    curly = len(re.findall(r"[\u201c\u201d]", t))
    if curly >= ctx.th.get("curly_quotes_info", 2):
        out.append(Finding("format.curly_quotes", "info", f"{curly} aspas curvas (“ ”): chatbots as usam; teclados de celular também. Prefira aspas retas se estiver colando de IA.", "", count=curly, src=["wikipedia-signs-of-ai-writing"],
                           en_params={"n": curly}))
    # Title Case (EN)
    if ctx.lang == "en":
        small = {"a", "an", "the", "of", "in", "on", "and", "or", "to", "for", "with", "at", "by", "vs"}
        for l in ctx.lines:
            ws = l.strip().split()
            if len(ws) >= 4 and l.strip()[-1] not in ".?!:" and all(w[:1].isupper() or w.lower() in small for w in ws if w[:1].isalpha()) and sum(w[:1].isupper() for w in ws) >= 4:
                out.append(Finding("format.title_case", "info", "Linha em Title Case: chatbots capitalizam cada palavra; use capitalização de frase (sentence case).", "", [l.strip()[:80]], src=["wikipedia-signs-of-ai-writing"]))
                break
    # broetry
    paras = ctx.paragraphs
    short_single = [p for p in paras if "\n" not in p and len(tu.words(p)) <= ctx.th.get("broetry_words", 14)]
    if len(paras) >= ctx.th.get("broetry_min_paragraphs", 6) and len(short_single) / len(paras) >= ctx.th.get("broetry_ratio", 0.75):
        out.append(Finding("format.broetry", "info", f"{len(short_single)} de {len(paras)} parágrafos são frases isoladas curtas ('broetry'). Heurística do manual: não há estudo lido que meça a perda de tração.",
                           "Agrupe em parágrafos respiráveis de 2 a 3 linhas se o texto soar como escadinha.", src=[],
                           en_params={"short": len(short_single), "total": len(paras)}))
    # paredes de texto
    wall = ctx.th.get("wall_chars", 700)
    walls = [p for p in paras if len(p) > wall]
    if walls and plat in ("linkedin", "threads", "bluesky", "x"):
        out.append(Finding("format.paragraph_wall", "info", f"{len(walls)} parágrafo(s) com mais de {wall} caracteres: no celular vira muro de texto.", "Quebre em blocos de 2–3 linhas.", [walls[0][:80] + "…"], count=len(walls),
                           en_params={"n": len(walls), "wall": wall}))
    return out


@rule("ai.chatbot_artifact")
def r_chatbot(ctx: Ctx) -> list[Finding]:
    """Frases de abertura/fecho de chatbot e marcadores de citação de ferramentas."""
    if ctx.kind == "alt":
        return []
    out: list[Finding] = []
    comp = _compiled(ctx.lex)
    for x, rx in comp["chatbot"]:
        if not _lang_ok(x["lang"], ctx.lex_lang):
            continue
        m = rx.search(ctx.text)
        if m:
            out.append(Finding("ai.chatbot_artifact", "error", x["msg"], "Apague o resíduo e releia o post inteiro.", [_ev(ctx, m)], src=["wikipedia-signs-of-ai-writing"],
                               en_message=x.get("msg_en") or (x["msg"] if x.get("lang") == "en" else "")))
    return out


def _pattern_rule(ctx: Ctx, rule_id: str, severity: str, msg: str, fix: str, src: list[str]) -> list[Finding]:
    """Padrões retóricos: os 'documentados' (README/Wikipédia, inclusive por tradução) usam `severity`; os 'heurísticos' só informam."""
    comp = _compiled(ctx.lex)
    strong: list[tuple[int, int]] = []
    weak: list[tuple[int, int]] = []
    for p, rx in comp["patterns"].get(rule_id, []):
        if not _lang_ok(p["lang"], ctx.lex_lang):
            continue
        bucket = weak if p.get("grade") == "heuristic" else strong
        for m in rx.finditer(ctx.folded):
            bucket.append((m.start(), m.end()))
    hits = sorted(set(strong) | set(weak))
    if not hits:
        return []
    sev = severity if strong else "info"
    note = "" if strong else " — heurística: extensão/tradução de padrão documentado em inglês; a frequência em português não foi validada"
    if strong:
        note_en = ""
    elif ctx.lang == "pt":
        note_en = " — heuristic: pattern catalogued in English and translated; frequency in Portuguese has not been validated"
    else:
        note_en = " — heuristic: frequency in English has not been validated"
    if ctx.lang == "pt" and rule_id in ("ai.negative_parallelism", "ai.dramatic_closer"):
        note += (" (padrão catalogado em inglês e traduzido; frequência em português não validada; "
                 "kb: ai.wikipedia.pt-translation-not-frequency)")
        note_en += " (kb: ai.wikipedia.pt-translation-not-frequency)"
    return [Finding(rule_id, sev, f"{msg} ({len(hits)}×){note}", fix, [tu.snippet(ctx.text, a, b) for a, b in hits[:4]], count=len(hits), src=src,
                    en_params={"n": len(hits), "note": note_en})]


@rule("ai.negative_parallelism")
def r_np(ctx: Ctx) -> list[Finding]:
    """'Não é X, é Y' (paralelismo negativo)."""
    return _pattern_rule(ctx, "ai.negative_parallelism", "warn", "Paralelismo negativo ('Não é apenas X, é Y' / 'Isto não significa X. Significa Y')",
                         "Afirme diretamente o que a coisa é; elimine a negação teatral.", ["blader-humanizer", "wikipedia-signs-of-ai-writing"])


@rule("ai.dramatic_closer")
def r_dc(ctx: Ctx) -> list[Finding]:
    """Fechos dramáticos de uma linha e fragmentos negativos soltos."""
    out = _pattern_rule(ctx, "ai.dramatic_closer", "warn", "Fecho dramático/fragmento de efeito",
                        "Apague a frase de efeito e termine no último fato concreto.", ["blader-humanizer"])
    body = _body_paragraphs(ctx)
    if ctx.kind in ("post", "thread") and len(body) >= 2:
        last = body[-1].strip()
        prev = body[-2]
        lw = tu.words(last)
        if 1 <= len(lw) <= ctx.th.get("dramatic_closer_words", 5) and "\n" not in last and not re.search(r"\d|https?://|`", last) and not last.endswith("?") and len(tu.words(prev)) >= 12 \
                and not any(f.id == "ai.dramatic_closer" for f in out):
            out.append(Finding("ai.dramatic_closer", "warn", f"Última linha curta de efeito ('{last[:60]}') depois de um parágrafo longo: fecho dramático clássico.",
                               "Termine no último fato concreto (número, limite, próximo passo).", [last[:80]], src=["blader-humanizer"],
                               en_variant="short_line", en_params={"candidate": last[:60]}))
    return out


@rule("ai.aphorism")
def r_aph(ctx: Ctx) -> list[Finding]:
    """Aforismos falsamente profundos."""
    return _pattern_rule(ctx, "ai.aphorism", "warn", "Aforismo vazio ('No fundo, o que importa é…')",
                         "Troque o provérbio pela restrição técnica ou pelo dado verificável.", ["blader-humanizer"])


@rule("ai.staged_opener")
def r_so(ctx: Ctx) -> list[Finding]:
    """Arranques encenados antes do ponto."""
    return _pattern_rule(ctx, "ai.staged_opener", "warn", "Arranque encenado ('Vamos mergulhar', 'Aqui vai a verdade:')",
                         "Corte a frase introdutória e comece direto na afirmação.", ["blader-humanizer"])


@rule("ai.strawman")
def r_sm(ctx: Ctx) -> list[Finding]:
    """Espantalhos inventados."""
    return _pattern_rule(ctx, "ai.strawman", "warn", "Objeção inventada ('Não estou dizendo que X, mas…')",
                         "Remova a objeção falsa; responda só a crítica real que alguém levantou.", ["blader-humanizer"])


@rule("lex.blacklist", "lex.cluster")
def r_lex(ctx: Ctx) -> list[Finding]:
    """Léxico de IA/buzzwords (PT/EN): INDÍCIO ponderado (o vocabulário de LLM muda por geração); pesa mais em cacho no mesmo parágrafo."""
    if ctx.kind == "alt":
        return []
    comp = _compiled(ctx.lex)
    hits: list[tuple[int, int, dict]] = []
    for v, rx, ex in comp["vocab"]:
        if not _lang_ok(v["lang"], ctx.lex_lang):
            continue
        for m in rx.finditer(ctx.folded):
            if ex:
                a = max(0, m.start() - 40)
                if ex.search(ctx.folded[a : m.end() + 40]):
                    continue
            hits.append((m.start(), m.end(), v))
    if not hits:
        return []
    out: list[Finding] = []
    hits.sort(key=lambda h: h[0])
    total_weight = sum(h[2].get("weight", 1) for h in hits)
    cats: dict[str, int] = {}
    for _, _, v in hits:
        cats[v["category"]] = cats.get(v["category"], 0) + 1
    prov = ctx.lex.get("provenance", {})
    en = ctx.out_lang == "en"

    def tag(v: dict) -> str:
        label = prov.get(v.get("provenance", ""), {}).get("short", "")
        category = _category_en(v["category"]) if en else v["category"]
        if en and label:
            label = _label_en("provenance.", label)
        parts = [category] + ([label] if label else []) + ([v["model"]] if v.get("model") else [])
        return " · ".join(parts)

    ev = [f"{tu.snippet(ctx.text, a, b, 18)}  [{tag(v)}] → {_label_en('suggest.', v.get('suggest', '')) if en else v.get('suggest', '')}".rstrip(" →")
          for a, b, v in hits[:5]]
    if total_weight >= ctx.th.get("lex_warn_total", 4):
        sev = "warn"
    elif total_weight >= ctx.th.get("lex_info_total", 2):
        sev = "info"
    else:
        return []
    cats_pt = ", ".join(f"{k}: {n}" for k, n in sorted(cats.items()))
    cats_en = ", ".join(f"{_category_en(k)}: {n}" for k, n in sorted(cats.items()))
    out.append(Finding("lex.blacklist", sev, f"{len(hits)} termo(s) da lista de indícios de IA/buzzwords ({cats_pt}; peso {round(total_weight, 1)}). "
                       "É indício, não prova: não existe corpus revisto em português (a lista vem de tradução do inglês, de blogs sem método e de uma única medição pequena, Sounday nov/2026); o vocabulário de LLM muda por geração e pessoas também usam vários desses termos.",
                       "Troque adjetivo por medição, 'serve como' por 'é', conectivo por vírgula/ponto; nomeie o objeto concreto.", ev, count=len(hits),
                       src=["wikipedia-signs-of-ai-writing", "max-planck-llm-words", "dailydev-style-guide"],
                       en_params={"n": len(hits), "categories": cats_en, "weight": round(total_weight, 1)}))
    offs = []
    pos = 0
    for p in ctx.paragraphs:
        i = ctx.text.find(p, pos)
        offs.append((i, i + len(p)))
        pos = i + len(p)
    worst = 0
    worst_snip = ""
    for a, b in offs:
        distinct = {h[2]["id"] for h in hits if a <= h[0] < b}
        if len(distinct) > worst:
            worst = len(distinct)
            worst_snip = ctx.text[a:b][:100]
    if worst >= ctx.th.get("lex_cluster_info", 2):
        sev = "warn" if worst >= ctx.th.get("lex_cluster_warn", 3) else "info"
        out.append(Finding("lex.cluster", sev, f"{worst} termos distintos do léxico de IA no MESMO parágrafo: a densidade (não a palavra isolada) é o sinal.",
                           "Reescreva esse parágrafo à mão, com verbos simples (é, tem, faz, corta) e números.", [worst_snip + "…"], count=worst, src=["wikipedia-signs-of-ai-writing"],
                           en_params={"n": worst}))
    return out


@rule("style.burstiness", "style.rule_of_three", "style.reading_level", "style.long_sentence")
def r_style(ctx: Ctx) -> list[Finding]:
    """Ritmo (burstiness), regra de três forçada, nível de leitura e frases longas."""
    if ctx.kind == "alt":
        return []
    out: list[Finding] = []
    sents = ctx.sentences
    stats = tu.sentence_stats(sents)
    if stats["count"] >= ctx.th.get("burstiness_min_sentences", 6) and stats["cv"] < ctx.th.get("burstiness_cv_min", 0.30):
        out.append(Finding("style.burstiness", "info", f"Variação baixa do comprimento de frase: {stats['count']} frases, média {stats['mean']} palavras, CV {stats['cv']} (não é a 'burstiness' do GPTZero, que mede a variação da perplexidade). Heurística SEM limiar validado: só vale em texto longo e dá falso alarme em texto técnico curto e em escritores não nativos.",
                           "Se o texto soar monótono, alterne uma frase seca de 4 palavras com um período mais longo que detalhe uma restrição real.", src=["burstiness-explainer"],
                           en_params={"n": stats["count"], "mean": stats["mean"], "cv": stats["cv"]}))
    # regra de três
    trip = re.compile(r"\b([a-zà-ú]{3,14}), ([a-zà-ú]{3,14}),? (?:e|and|ou|or|&) ([a-zà-ú]{3,14})\b")
    hype = set(ctx.lex.get("hype_adjectives", {}).get("pt", []) + ctx.lex.get("hype_adjectives", {}).get("en", []))
    suffix = re.compile(ctx.lex.get("adjective_suffixes", r"(vel|ivo|iva|oso|osa|ico|ica|ente|ante|ado|ada|able|ible|ive|ous|ful|ic|al|ent|ant|ed)$"))
    n3 = 0
    ex = []
    for m in trip.finditer(ctx.text):
        toks = [kb.fold_text(g) for g in m.groups()]
        adj = sum(1 for x in toks if x in hype or suffix.search(x))
        if adj >= 2:
            n3 += 1
            ex.append(m.group(0))
    if n3:
        sev = "warn" if n3 >= ctx.th.get("triplet_warn", 2) else "info"
        out.append(Finding("style.rule_of_three", sev, f"{n3} lista(s) de três adjetivos ('rápido, seguro e escalável'): regra de três forçada, catalogada como sinal de LLM (mais fraca em texto de marketing).",
                           "Use dois itens quando bastarem dois, ou quatro quando existirem quatro; troque adjetivos por medições.", ex[:3], count=n3, src=["wikipedia-signs-of-ai-writing"],
                           en_params={"n": n3}))
    # legibilidade
    if len(ctx.text) >= ctx.th.get("reading_min_chars", 400):
        rd = tu.readability(ctx.text, ctx.lang if ctx.lang in ("pt", "en") else None)
        if rd.get("too_hard"):
            idx = f"Flesch PT {rd.get('flesch_pt')}" if rd["lang"] == "pt" else f"nível FK {rd.get('fk_grade')}"
            out.append(Finding("style.reading_level", "info", f"Leitura {rd['band']} ({idx}; {rd['avg_sentence_words']} palavras/frase). A AuthoredUp (estimativa de fornecedor, sem método divulgado) cita >35% menos alcance acima do 10º ano; "
                               "o índice usado aqui é um proxy NÃO validado para o português (o ano escolar dos EUA não tem equivalente validado).",
                               "Frases curtas, vocabulário do dia a dia, sem empolação acadêmica.", src=["authoredup-linkedin-algorithm"],
                               en_variant="pt_text" if rd["lang"] == "pt" else "en_text",
                               en_params={"band": _reading_band_en(rd["band"]), "index": f"Flesch PT {rd.get('flesch_pt')}" if rd["lang"] == "pt" else f"FK grade {rd.get('fk_grade')}",
                                          "avg": rd["avg_sentence_words"]}))
    long_s = [s for s in sents if len(tu.words(s)) > ctx.th.get("long_sentence_words", 35)]
    if long_s:
        out.append(Finding("style.long_sentence", "info", f"{len(long_s)} frase(s) com mais de {ctx.th.get('long_sentence_words', 35)} palavras.", "Quebre em duas.", [long_s[0][:100] + "…"], count=len(long_s),
                           en_params={"n": len(long_s), "max": ctx.th.get("long_sentence_words", 35)}))
    return out


@rule("proof.first_hand")
def r_proof(ctx: Ctx) -> list[Finding]:
    """Detalhe de primeira mão: número com unidade, versão, código, commit, erro real, custo, latência p99."""
    if ctx.kind not in ("post", "thread", "comment") or len(ctx.text) < ctx.th.get("proof_min_chars", 280):
        return []
    pats = ctx.lex.get("proof_patterns", [])
    found = []
    for rx in pats:
        for m in re.finditer(rx, ctx.text, re.IGNORECASE):
            found.append(m.group(0).strip())
    distinct = sorted(set(found))
    if distinct:
        return []
    return [Finding("proof.first_hand", "warn", "Nenhuma prova de primeira mão detectada (número com unidade, versão, trecho de código, erro real, custo, p99). Detalhes concretos correlacionam com mais reações (Flypost, observacional); a skill só vê a FORMA, a veracidade é sua.",
                    "Inclua pelo menos UM detalhe que só quem executou o trabalho teria: a mensagem de erro, o diff, a latência antes/depois, o valor da fatura, a limitação ainda aberta.",
                    src=["acl2025-human-detectors", "flypost-linkedin-study"])]


# --------------------------------------------------------------------------- 5. segredos e privacidade


_ZW_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_SECRET_PREFIX_RE = re.compile(
    r"(?:sk-(?:or-v1-|proj-)?|gh[pousr]_|github_pat_|AKIA|ASIA|xox[baprs]-|AIza|tvly-|glpat-|hf_|"
    r"[sr]k_(?:live|test)_|npm_|SG\.|eyJ|Bearer\s+)"
)
_PLACEHOLDER_RE = re.compile(r"[xX.*<>…\s_\-]+")


def _secret_stream(s: str) -> tuple[str, list[tuple[int, int]]]:
    """Cópia do texto SÓ para detectar segredos: NFKC, sem zero-width, %2D/%5F decodificados e quebras
    de linha unidas. Devolve `(texto, mapa)` com o intervalo do original para cada caractere detectável."""
    out: list[str] = []
    spans: list[tuple[int, int]] = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch in "\r\n":
            while out and out[-1].isspace():
                out.pop()
                spans.pop()
            i += 1
            while i < n and s[i] in " \t\r\n":
                i += 1
            continue
        if _ZW_RE.match(ch):
            i += 1
            continue
        pct = s[i:i + 3]
        if pct in ("%2D", "%2d", "%5F", "%5f"):
            out.append("-" if pct[1] == "2" else "_")
            spans.append((i, i + 3))
            i += 3
            continue
        for c in unicodedata.normalize("NFKC", ch):
            out.append(c)
            spans.append((i, i + 1))
        i += 1
    return "".join(out), spans


def _is_placeholder_secret(value: str) -> bool:
    """`sk-or-v1-xxxxxxxx`, `API_KEY=<sua-chave>` ou `token=***`: valor só com x, ., *, <> ou … não é segredo."""
    tail = _SECRET_PREFIX_RE.sub("", value, count=1)
    tail = re.split(r"[:=]", tail)[-1].strip().strip("\"'")
    return bool(tail) and _PLACEHOLDER_RE.fullmatch(tail) is not None


def _secret_hits(lex: dict, text: str) -> list[tuple[str, int, int, bool]]:
    """Segredos em `(nome, início, fim, exato)`; `exato` diz se o trecho do original é igual ao detectado."""
    comp = _compiled(lex)
    stream, spans = _secret_stream(text or "")
    if not stream:
        return []
    hits: list[tuple[str, int, int, bool]] = []
    for x, rx in comp["secrets"]:
        for m in rx.finditer(stream):
            if not m.group(0) or _is_placeholder_secret(m.group(0)):
                continue
            a, b = spans[m.start()][0], spans[m.end() - 1][1]
            hits.append((x["name"], a, b, (text or "")[a:b] == m.group(0)))
    return hits


def _line_block(s: str, start: int, end: int) -> tuple[int, int]:
    """Linha inteira que contém o trecho e a linha seguinte (detecção só possível no texto normalizado)."""
    a = s.rfind("\n", 0, start) + 1
    b = s.find("\n", end)
    if b < 0:
        return a, len(s)
    nxt = s.find("\n", b + 1)
    return a, len(s) if nxt < 0 else nxt


def _mask(s: str) -> str:
    return tu.mask_secret(s)


@rule("draft.placeholder")
def r_placeholder(ctx: Ctx) -> list[Finding]:
    """Marcadores não preenchidos ([PREENCHER: …], TODO, XXX, lorem ipsum): o rascunho não está pronto para publicar."""
    if ctx.kind == "alt":
        return []
    hits = list(re.finditer(r"\[\s*(?:PREENCHER|PREENCHA|FILL(?: IN)?|TODO|TBD|INSERIR|INSIRA)\b[^\]\n]{0,80}\]|\bTODO\b|\bXXX+\b|lorem ipsum", ctx.text, re.IGNORECASE))
    if not hits:
        return []
    return [Finding("draft.placeholder", "error", f"{len(hits)} marcador(es) não preenchido(s) no texto: o rascunho ainda não é publicável.",
                    "Preencha com fatos reais do projeto (ou apague a frase) e rode o lint de novo.", [h.group(0)[:60] for h in hits[:4]], count=len(hits), src=[],
                    en_params={"n": len(hits)})]


@rule("secrets.leak", "privacy.pii")
def r_secrets(ctx: Ctx) -> list[Finding]:
    """Segredos (tokens/chaves) e dados pessoais no texto."""
    out: list[Finding] = []
    comp = _compiled(ctx.lex)
    ev = []
    for name, a, b, exact in _secret_hits(ctx.lex, ctx.text):
        ev.append(f"{name}: {_mask(ctx.text[a:b]) if exact else '[segredo mascarado]'}")
    if ev:
        out.append(Finding("secrets.leak", "error", f"Possível segredo no texto ({len(ev)}): chave/token/credencial.",
                           "Remova ANTES de publicar e revogue/rotacione a credencial se ela já saiu da sua máquina.", ev[:4], count=len(ev), src=[],
                           en_params={"n": len(ev)}))
    ev = []
    for x, rx in comp["pii"]:
        for m in rx.finditer(ctx.text):
            ev.append(f"{x['name']}: {_mask(m.group(0))}")
    if ev:
        out.append(Finding("privacy.pii", "warn", f"Possíveis dados pessoais ({len(ev)}): e-mail, telefone, CPF/CNPJ ou IP interno.",
                           "Confirme que são públicos e que há consentimento (LGPD); caso contrário, remova.", ev[:4], count=len(ev), src=["lgpd"],
                           en_params={"n": len(ev)}))
    m = re.search(r"\b(mrr|arr|receita|faturamento|revenue)\b[^.\n]{0,40}\d", ctx.folded)
    if m:
        out.append(Finding("privacy.revenue", "info", "Número de receita no texto. Fundadores relatam cautela acima de ~US$ 10 mil/mês (prática, não regra); mantenha fora clientes identificáveis, salários e vulnerabilidades abertas.",
                           "Decida conscientemente o que expor.", [_ev(ctx, m)], src=["buildinpublic-guide-2026"]))
    return out


# --------------------------------------------------------------------------- 6. regras por plataforma


def _split_thread(text: str) -> list[str]:
    if re.search(r"^\s*(?:-{3,}|\*{3,}|={3,})\s*$", text, re.MULTILINE):
        parts = re.split(r"^\s*(?:-{3,}|\*{3,}|={3,})\s*$", text, flags=re.MULTILINE)
        return [p.strip() for p in parts if p.strip()]
    nums = list(re.finditer(r"^\s*\(?(\d{1,2})\s*(?:/|\.|\))\s*(?:\d{1,2})?\s*", text, re.MULTILINE))
    if len(nums) >= 2:
        parts = []
        for i, m in enumerate(nums):
            end = nums[i + 1].start() if i + 1 < len(nums) else len(text)
            parts.append(text[m.start():end].strip())
        return parts
    return [text.strip()]


@rule("x.thread", "x.first_tweet_link")
def r_x_thread(ctx: Ctx) -> list[Finding]:
    """X: threads (cada tweet ≤ limite; substância nos 2–3 primeiros; sem link no primeiro)."""
    if ctx.platform != "x" or ctx.kind not in ("thread", "post"):
        return []
    parts = _split_thread(ctx.text)
    out: list[Finding] = []
    if len(parts) < 2:
        return out
    mx = ctx.pcfg["text"].get("max_chars", 280)
    for i, p in enumerate(parts, 1):
        n = tu.x_weighted_len(p)
        if n > mx and not ctx.premium:
            out.append(Finding("x.thread", "error", f"Tweet {i} da thread tem peso {n} (> {mx}).", "Divida o tweet.", [p[:80]], src=ctx.pcfg.get("sources", []),
                               en_variant="over", en_params={"i": i, "n": n, "limit": mx}))
    if tu.find_links(parts[0]):
        out.append(Finding("x.first_tweet_link", "warn", "Link no primeiro tweet da thread: o X rebaixou links no corpo; ponha o link do repositório/produto na primeira resposta própria.", "", src=ctx.pcfg.get("sources", [])))
    out.append(Finding("x.thread", "info", f"Thread com {len(parts)} tweets: concentre a substância nos 2–3 primeiros (autônomos); queda de interação nos seguintes penaliza a cadeia.", "", src=ctx.pcfg.get("sources", []),
                       en_variant="info", en_params={"n": len(parts)}))
    return out


@rule("hn.title", "hn.body")
def r_hn(ctx: Ctx) -> list[Finding]:
    """Hacker News: título Show HN (≤80, sem MAIÚSCULAS/!/emoji/superlativos) e comentário do autor em prosa corrida."""
    if ctx.platform != "hn":
        return []
    out: list[Finding] = []
    src = ctx.pcfg.get("sources", [])
    if ctx.kind == "title":
        t = ctx.text.strip()
        if not re.match(r"^(show|ask|tell) hn:", t, re.IGNORECASE) and ctx.blueprint == "show-hn":
            out.append(Finding("hn.title", "error", "Título sem o prefixo 'Show HN:'.", "Use 'Show HN: [Nome] – [o que faz em termos de programador] ([detalhe técnico])'.", [t[:80]], src=src,
                               en_variant="missing_prefix"))
        caps = [w for w in re.findall(r"\b[A-Z]{5,}\b", t) if w not in set(ctx.lex.get("allowed_caps", []))]
        if caps:
            out.append(Finding("hn.title", "warn", f"Palavras em MAIÚSCULAS no título ({', '.join(caps[:3])}): o HN pede títulos sem caixa alta.", "Use capitalização normal.", [t[:80]], src=src,
                               en_variant="caps", en_params={"words": ", ".join(caps[:3])}))
        if "!" in t:
            out.append(Finding("hn.title", "warn", "Ponto de exclamação no título: o HN desaconselha.", "Remova.", [t[:80]], src=src,
                               en_variant="exclamation"))
        if any(tu._is_pict(c) and ord(c) > 0x2000 for c in t):
            out.append(Finding("hn.title", "warn", "Emoji no título: soa a marketing no HN.", "Remova.", [t[:80]], src=src,
                               en_variant="emoji"))
        comp = _compiled(ctx.lex)
        for x, rx in comp["superlatives"]:
            m = rx.search(kb.fold_text(t))
            if m:
                out.append(Finding("hn.title", "warn", f"Superlativo/hype no título ('{t[m.start():m.end()]}'): o HN penaliza e os leitores desconfiam.", "Troque por um fato mensurável ou por uma descrição seca.", [t[:80]], src=src,
                                   en_variant="superlative", en_params={"word": t[m.start():m.end()]}))
                break
        if re.match(r"^show hn:", t, re.IGNORECASE) and not re.search(r"\s[–—-]\s|:\s|\(", t[8:]):
            out.append(Finding("hn.title", "info", "Padrão recomendado: 'Show HN: [Nome] – [o que faz] ([detalhe técnico])'.", "", [t[:80]], src=src,
                               en_variant="pattern"))
    else:
        npar = len(ctx.paragraphs)
        mn, mxp = ctx.th.get("hn_body_paragraphs", [2, 4])
        if npar > mxp + 1 or npar < 1:
            out.append(Finding("hn.body", "info", f"{npar} parágrafos: no HN prefira 2–4 parágrafos de prosa corrida.", "", src=src,
                               en_variant="paragraphs", en_params={"n": npar}))
        if re.search(r"^\s*(#{1,6}\s|[-*•]\s)", ctx.text, re.MULTILINE):
            out.append(Finding("hn.body", "warn", "Cabeçalhos/listas com marcadores soam corporativos e o HN não renderiza Markdown.", "Escreva em prosa corrida.", src=src,
                               en_variant="markdown"))
        if ctx.kind in ("post", "comment"):
            emojis = [c for c in ctx.text if tu._is_pict(c) and ord(c) > 0x2000]
            if emojis:
                out.append(Finding("hn.body", "warn", f"{len(emojis)} emoji(s) no texto: no HN emoji soa a marketing e os leitores desconfiam.",
                                   "Remova os emojis; o texto tem de se sustentar sozinho.", ["".join(emojis[:8])], count=len(emojis), src=src,
                                   en_variant="emoji", en_params={"n": len(emojis)}))
            comp = _compiled(ctx.lex)
            for rx in comp["hn_hype"]:
                m = rx.search(ctx.folded)
                if m:
                    out.append(Finding("hn.body", "warn", f"Frase de hype no texto ('{ctx.text[m.start():m.end()]}'): o HN valoriza descrição seca e fatos mensuráveis, não superlativo.",
                                       "Diga o que o projeto faz e qual problema resolve, com número medido.", [tu.snippet(ctx.text, m.start(), m.end())], src=src,
                                       en_variant="hype", en_params={"phrase": ctx.text[m.start():m.end()]}))
                    break
    return out


@rule("reddit.title", "reddit.disclosure")
def r_reddit(ctx: Ctx) -> list[Finding]:
    """Reddit: título (ideia nos primeiros 80–100), autopromoção sem divulgação."""
    if ctx.platform != "reddit":
        return []
    out: list[Finding] = []
    src = ctx.pcfg.get("sources", [])
    if ctx.kind == "title":
        t = ctx.text.strip()
        if len(t) > 100:
            out.append(Finding("reddit.title", "info", "Título longo: coloque a ideia central nos primeiros 80–100 caracteres (o feed corta).", "", [t[:100] + "…"], src=src))
    elif re.search(r"\b(eu |i )?(criei|construi|lancei|i built|i made|i created|my project|meu projeto|nosso projeto|our project)\b", ctx.folded) and \
            not re.search(r"(sou o autor|sou o criador|i'm the (author|creator|maker)|i am the (author|creator)|disclosure|afiliac|affiliat|full disclosure)", ctx.folded):
        out.append(Finding("reddit.disclosure", "info", "Post de autopromoção sem declarar a afiliação. Em vários subreddits (ex.: r/LocalLLaMA) declarar é obrigatório; em todos, ajuda.", "Diga 'sou o autor' e use o flair/megathread correto.", src=src))
    return out


# linha de capítulo: começa com o tempo (m:ss, mm:ss ou h:mm:ss), opcionalmente entre parênteses ou colchetes
CHAPTER_LINE_RE = re.compile(r"^\s*[(\[]?((?:\d{1,2}:)?\d{1,2}:\d{2})[)\]]?(?=\s|$)")


def _stamp_seconds(raw: str) -> int:
    secs = 0
    for part in raw.split(":"):
        secs = secs * 60 + int(part)
    return secs


@rule("youtube.chapters")
def r_youtube_chapters(ctx: Ctx) -> list[Finding]:
    """YouTube: capítulos na descrição (primeiro 00:00, 3+ marcações em ordem crescente, 10 s ou mais cada)."""
    cfg = ctx.pcfg.get("chapters")
    if not cfg or ctx.kind not in ("post", "thread"):
        return []
    stamps = []
    for line in ctx.lines:
        m = CHAPTER_LINE_RE.match(line)
        if m:
            stamps.append((m.group(1), _stamp_seconds(m.group(1)), line.strip()))
    if not stamps:  # capítulo é opcional: sem marcação de tempo não há o que conferir
        return []
    out: list[Finding] = []
    src = cfg.get("sources") or ctx.pcfg.get("sources", [])
    min_count, min_s, first_s = int(cfg["min_count"]), int(cfg["min_seconds"]), int(cfg["first_seconds"])
    first = stamps[0]
    if first[1] != first_s:
        out.append(Finding("youtube.chapters", "warn", f"Capítulos: o primeiro tempo é {first[0]}; a Ajuda do YouTube pede que a lista comece em 00:00.",
                           "Comece a lista com '00:00 <nome do trecho inicial>'.", [first[2][:80]], src=src,
                           en_variant="first", en_params={"stamp": first[0]}))
    if len(stamps) < min_count:
        out.append(Finding("youtube.chapters", "warn", f"Capítulos: {len(stamps)} marcação(ões) de tempo; a Ajuda do YouTube pede pelo menos {min_count}, em ordem crescente.",
                           f"Liste pelo menos {min_count} trechos ou apague as marcações.", [s[2][:60] for s in stamps], count=len(stamps), src=src,
                           en_variant="count", en_params={"n": len(stamps), "min": min_count}))
    pairs = list(zip(stamps, stamps[1:]))
    disorder = [(a, b) for a, b in pairs if b[1] <= a[1]]
    if disorder:
        a, b = disorder[0]
        out.append(Finding("youtube.chapters", "warn", f"Capítulos fora de ordem: {b[0]} vem depois de {a[0]}.", "Ordene as marcações do início para o fim do vídeo.",
                           [a[2][:60], b[2][:60]], src=src, en_variant="order", en_params={"after": b[0], "before": a[0]}))
    short = [(a, b) for a, b in pairs if 0 < b[1] - a[1] < min_s]
    if short:
        a, b = short[0]
        out.append(Finding("youtube.chapters", "warn", f"Capítulo de {b[1] - a[1]} s entre {a[0]} e {b[0]}; o mínimo do YouTube é {min_s} s por capítulo.",
                           f"Junte os trechos curtos: cada capítulo precisa de pelo menos {min_s} s.", [a[2][:60], b[2][:60]], src=src,
                           en_variant="short", en_params={"n": b[1] - a[1], "start": a[0], "end": b[0], "min": min_s}))
    return out


@rule("alt.text")
def r_alt(ctx: Ctx) -> list[Finding]:
    """Alt text (kind=alt): limite por plataforma, prefixo 'imagem de', hashtags, tamanho mínimo."""
    if ctx.kind != "alt":
        return []
    alt = ctx.text.strip()
    media = ctx.pcfg.get("media", {}).get("alt_text", {})
    out: list[Finding] = []
    src = ctx.pcfg.get("sources", [])
    mx = media.get("max_chars")
    if not alt:
        out.append(Finding("alt.empty", "warn", "Alt text vazio.", "Descreva o fato principal da imagem.", src=src))
        return out
    if mx and len(alt) > mx:
        out.append(Finding("alt.max_chars", "error", f"Alt text com {len(alt)} caracteres; o limite em {ctx.pcfg['name']} é {mx}.", "Encurte.", src=src,
                           en_params={"n": len(alt), "platform": ctx.pcfg["name"], "limit": mx}))
    if re.match(r"\s*(imagem|foto|print|captura|screenshot|image|picture|photo)\s+(de|do|da|of)\b", ctx.folded):
        out.append(Finding("alt.filler_prefix", "warn", "Alt text começa com 'imagem de…': dispense e comece pelo fato principal.", "Ex.: 'Gráfico de barras: latência p99 caiu de 200 ms para 84 ms após cache local'.", [alt[:80]], src=src))
    if tu.find_hashtags(alt):
        out.append(Finding("alt.hashtags", "warn", "Hashtags no alt text: não repita hashtags nem o texto do post.", "", src=src))
    if len(alt) < 20:
        out.append(Finding("alt.too_short", "warn", "Alt text muito curto: transcreva o código/texto da captura e a conclusão do gráfico.", "", src=src))
    return out


# --------------------------------------------------------------------------- 7. blueprints (estrutura)


def _small_sample_ok(spec: dict, folded: str) -> bool:
    """Aceita mín/mediana/máx. quando o texto declara poucas execuções (n < max_n) e não promete percentis."""
    accept = spec.get("regex")
    sample = spec.get("sample_regex")
    if not accept or not sample or not re.search(accept, folded):
        return False
    limit = spec.get("max_n", 30)
    return any(int(n) < limit for n in re.findall(sample, folded) if str(n).isdigit())


@rule("blueprint.missing")
def r_blueprint(ctx: Ctx) -> list[Finding]:
    """Checa os elementos obrigatórios do blueprint pedido (data/blueprints.json)."""
    if not ctx.blueprint:
        return []
    bps = kb.load("blueprints")["blueprints"]
    if ctx.blueprint not in bps:
        raise AdError(f"blueprint desconhecido: {ctx.blueprint}", hint="use um de: " + ", ".join(sorted(bps)))
    bp = bps[ctx.blueprint]
    out: list[Finding] = []
    src = bp.get("sources", [])
    for el in bp.get("checks", []):
        if el.get("kinds") and ctx.kind not in el["kinds"]:
            continue
        rx = re.compile(el["regex"], re.IGNORECASE) if el.get("regex") else None
        hay = kb.fold_text(ctx.text[: el.get("chars", 140)]) if el.get("where") == "first_chars" else ctx.folded
        found = bool(rx.search(hay)) if rx else True
        ok = (not found) if el.get("mode") == "absent" else found
        if not ok and el.get("small_sample") and _small_sample_ok(el["small_sample"], ctx.folded):
            ok = True
        if not ok:
            out.append(Finding(f"blueprint.{ctx.blueprint}.{el['id']}", el.get("severity", "warn"), f"[{bp['name']}] falta: {el['label']}.", el.get("hint", ""), src=src,
                               en_id="blueprint.*", en_variant="missing", en_params={"name": bp["name"], "label": el["label"]}))
    return out


# --------------------------------------------------------------------------- orquestração


def _checklist_items() -> list[tuple[int, str, list[str], str, list[str]]]:
    return [(i["n"], i["title"], i["rules"], i["mode"], i.get("platforms") or []) for i in kb.load("checklist")["items"]]


def _build_ctx(text: str, platform: str, kind: str, lang: str, premium: bool, blueprint: str | None, output_lang: str = "pt") -> Ctx:
    if not isinstance(text, str) or not text.strip():
        if output_lang == "en":
            raise AdError("empty text", hint="pass the text as a file or via stdin: ad.py lint draft.txt --platform linkedin")
        raise AdError("texto vazio", hint="passe o texto por arquivo ou stdin: ad.py lint rascunho.txt --platform linkedin")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if kind not in PLATFORM_KINDS:
        if output_lang == "en":
            raise AdError(f"invalid kind: {kind}", hint="use: " + ", ".join(sorted(PLATFORM_KINDS)))
        raise AdError(f"kind inválido: {kind}", hint="use: " + ", ".join(sorted(PLATFORM_KINDS)))
    pcfg = kb.platform(platform)
    detected_lang = tu.detect_lang(text)
    lang_eff = lang if lang in ("pt", "en") else detected_lang
    lex_lang = lang_eff if lang_eff in ("pt", "en") else _fallback_lang(text)
    out_lang = ctx_output_lang(output_lang, lang_eff)
    lex = kb.load("lexicon")
    cfg = kb.load("lint_config")
    return Ctx(
        text=text,
        folded=kb.fold_text(text),
        platform=next((k for k, v in kb.load("platforms")["platforms"].items() if v is pcfg), platform),
        kind=kind,
        lang=lang_eff,
        out_lang=out_lang,
        lex_lang=lex_lang,
        premium=premium,
        pcfg=pcfg,
        lex=lex,
        cfg=cfg,
        paragraphs=tu.split_paragraphs(text),
        sentences=tu.split_sentences(text),
        lines=tu.split_lines(text),
        blueprint=blueprint,
    )


def ctx_output_lang(output_lang: str, text_lang: str) -> str:
    """Idioma da SAÍDA: `auto` segue o idioma detectado do texto (indefinido cai para português)."""
    if output_lang == "en":
        return "en"
    if output_lang == "auto" and text_lang == "en":
        return "en"
    return "pt"


def _scrub(d: dict, redact: Callable[[str], str]) -> dict:
    d["message"] = redact(d["message"])
    d["evidence"] = [redact(e) for e in d["evidence"]]
    return d


def _native_limit(ctx: Ctx) -> int | None:
    """Limite que a contagem nativa compara: título usa o limite de título; X Premium usa o limite premium."""
    t = ctx.pcfg.get("text", {})
    if ctx.kind == "title":
        return t.get("title_max_chars")
    if ctx.premium and t.get("premium_max_chars"):
        return t["premium_max_chars"]
    return t.get("max_chars")


RULE_META.setdefault("ai.accumulation", {"fn": "_accumulation", "doc": RULE_SUMMARY["ai.accumulation"]})
RULE_META.setdefault("blueprint.*", {"fn": "r_blueprint", "doc": "Elementos obrigatórios do molde pedido com --blueprint (data/blueprints.json)"})


def _accumulation(findings: list[Finding], ctx: Ctx) -> list[Finding]:
    """Meta-regra: sinais de IA fracos isolados, fortes em conjunto (famílias independentes)."""
    if ctx.kind in ("alt", "title"):
        return []
    traps = {"ai.negative_parallelism", "ai.dramatic_closer", "ai.aphorism", "ai.staged_opener", "ai.strawman"}
    if ctx.out_lang == "en":
        names = {"negative_parallelism": "negative parallelism", "dramatic_closer": "dramatic closer", "aphorism": "vague aphorism",
                 "staged_opener": "staged opener", "strawman": "strawman"}
        lexicon_name, triplet_name, emoji_name, dash_name, chatbot_name = (
            "AI lexicon", "rule of three", "emoji bullets", "em dashes in a row", "chatbot residue")
    else:
        names = {"negative_parallelism": "paralelismo negativo", "dramatic_closer": "fecho dramático", "aphorism": "aforismo vago",
                 "staged_opener": "arranque encenado", "strawman": "espantalho"}
        lexicon_name, triplet_name, emoji_name, dash_name, chatbot_name = (
            "léxico de IA", "regra de três", "emojis como marcadores", "travessões em série", "resíduo de chatbot")
    fam: list[str] = []
    for f in findings:
        if f.id in traps and f.severity in ("warn", "error"):
            fam.append(names.get(f.id.split(".", 1)[1], f.id))
    if any(f.id in ("lex.cluster", "lex.blacklist") and f.severity == "warn" for f in findings):
        fam.append(lexicon_name)
    if any(f.id == "style.rule_of_three" and f.severity in ("warn", "error") for f in findings):
        fam.append(triplet_name)
    if any(f.id == "format.emoji_bullets" for f in findings):
        fam.append(emoji_name)
    if any(f.id == "format.em_dash" and f.count >= ctx.th.get("em_dash_many", 3) for f in findings):
        fam.append(dash_name)
    if any(f.id == "ai.chatbot_artifact" for f in findings):
        fam.append(chatbot_name)
    n = len(fam)
    if n < ctx.th.get("ai_accumulation_warn", 2):
        return []
    sev = "error" if n >= ctx.th.get("ai_accumulation_error", 3) else "warn"
    return [Finding("ai.accumulation", sev, f"Acúmulo de sinais de texto de IA: {n} famílias independentes ({', '.join(fam)}). Cada sinal é fraco sozinho; juntos pesam: leitores frequentes de LLM detectaram texto de IA com 92,7% de verdadeiros positivos e 3,3% de falsos positivos em artigos longos (ACL 2025; estudos em inglês; leitores não especialistas ficaram perto do acaso), "
                    "e posts 'majoritariamente IA' tiveram ≈24% menos reações (Flypost, observacional) na comparação intra-criador; não prova que o LinkedIn puna.",
                    "Reescreva à mão a partir dos seus fatos (erro real, número, decisão), com verbos simples; não 'humanize' com truques.", fam[:6], count=n,
                    src=["acl2025-human-detectors", "flypost-linkedin-study"],
                    en_params={"n": n, "families": ", ".join(fam)})]


def redact_text(s: str) -> str:
    """Mascara qualquer segredo conhecido em `s` (usado na saída de TODOS os comandos)."""
    return _redactor(kb.load("lexicon"))(s)


def find_secret_names(text: str) -> list[str]:
    """Nomes dos tipos de segredo encontrados em `text` (sem devolver o valor)."""
    return sorted({name for name, _a, _b, _exact in _secret_hits(kb.load("lexicon"), text or "")})


def _redactor(lex: dict) -> Callable[[str], str]:
    def red(s: str) -> str:
        if not s:
            return s
        hits = _secret_hits(lex, s)
        if not hits:
            return s
        intervals: list[tuple[int, int, str]] = []
        for _name, a, b, exact in hits:
            if exact:
                intervals.append((a, b, "span"))
            else:
                # só a cópia normalizada casa (linha quebrada, zero-width, %2D…): mascare a linha e a seguinte
                la, lb = _line_block(s, a, b)
                intervals.append((la, lb, "block"))
        intervals.sort()
        merged: list[tuple[int, int, str]] = []
        for a, b, kind in intervals:
            if merged and a <= merged[-1][1]:
                pa, pb, pkind = merged[-1]
                merged[-1] = (pa, max(pb, b), "block" if "block" in (pkind, kind) else "span")
            else:
                merged.append((a, b, kind))
        parts: list[str] = []
        pos = 0
        for a, b, kind in merged:
            if a > pos:
                parts.append(s[pos:a])
            parts.append("[segredo mascarado]" if kind == "block" else tu.mask_secret(s[a:b]))
            pos = max(pos, b)
        parts.append(s[pos:])
        return "".join(parts)

    return red


def lint_text(text: str, platform: str = "linkedin", kind: str = "post", lang: str = "auto", premium: bool = False, blueprint: str | None = None,
              output_lang: str = "pt") -> dict:
    """Roda todas as regras e devolve {verdict, counts, findings, checklist, stats, fold}. Segredos nunca são ecoados na saída."""
    if output_lang not in OUTPUT_LANGS:
        raise AdError(f"output-lang inválido: {output_lang}", hint="use: " + ", ".join(OUTPUT_LANGS))
    ctx = _build_ctx(text, platform, kind, lang, premium, blueprint, output_lang)
    redact = _redactor(ctx.lex)
    findings: list[Finding] = []
    for _rid, fn in RULES:
        findings.extend(fn(ctx))
    # Escopo por plataforma: regras medidas numa rede não valem nas outras (data/lint_config.json → rule_scope).
    scope = ctx.cfg.get("rule_scope", {})
    findings = [f for f in findings if not (f.id in scope and ctx.platform not in scope[f.id])]
    findings.extend(_accumulation(findings, ctx))
    for f in findings:
        f.grade = f.grade or GRADES.get(f.id, "")
        if ctx.out_lang == "en" and f.grade:
            f.grade = _grade_en(f.grade)
    order = {"error": 0, "warn": 1, "info": 2}
    findings.sort(key=lambda f: (order[f.severity], f.id))
    if ctx.out_lang == "en":
        _localize(findings)
    counts = {s: sum(1 for f in findings if f.severity == s) for s in SEVERITIES}
    verdict = "reprovado" if counts["error"] else "ajustar" if counts["warn"] else "aprovado"
    ids = {f.id for f in findings}
    checklist = []
    for n, title, rule_ids, mode, platforms in _checklist_items():
        if ctx.out_lang == "en":
            title = checklist_titles_en().get(str(n)) or "[pt] " + title
        if platforms and ctx.platform not in platforms:
            checklist.append({"n": n, "title": title, "status": "n/a", "rules": [], "mode": mode})
            continue
        failed = sorted(i for i in ids if any(i == r or i.startswith(r + ".") for r in rule_ids) and any(f.id == i and f.severity in ("error", "warn") for f in findings))
        if mode == "manual":
            status = "manual"
        elif failed:
            status = "falhou"
        elif mode == "auto":
            status = "ok"
        else:
            status = "ok-parcial (confirme manualmente)"
        checklist.append({"n": n, "title": title, "status": status, "rules": failed, "mode": mode})
    stats = tu.sentence_stats(ctx.sentences)
    stats.pop("lengths", None)
    if ctx.kind == "thread":
        parts = _split_thread(ctx.text)
        native_label = _native_count(ctx, "")[1]
        if ctx.out_lang == "en":
            native_label = _native_label_en(ctx.pcfg.get("text", {}).get("count_method", "chars"), native_label)
        out_native = {
            "label": native_label,
            "posts": [{"post": i, "count": _native_count(ctx, p)[0], "limit": ctx.pcfg.get("text", {}).get("max_chars")}
                      for i, p in enumerate(parts, 1)],
        }
    else:
        n, label = _native_count(ctx, ctx.text)
        if ctx.out_lang == "en":
            label = _native_label_en(ctx.pcfg.get("text", {}).get("count_method", "chars"), label)
        out_native = {"count": n, "limit": _native_limit(ctx), "label": label}
    out = {
        "platform": ctx.platform,
        "kind": ctx.kind,
        "lang": ctx.lang,
        "footer": ui_text("footer", FOOTER) if ctx.out_lang == "en" else FOOTER,
        "verdict": verdict,
        "counts": counts,
        "findings": [_scrub(f.to_dict(), redact) for f in findings],
        "checklist": checklist,
        "native": out_native,
        "stats": {
            "chars": len(ctx.text),
            "utf16": tu.utf16_len(ctx.text),
            "graphemes": tu.grapheme_len(ctx.text),
            "words": len(tu.words(ctx.text)),
            "paragraphs": len(ctx.paragraphs),
            "sentences": stats,
            "hashtags": len(tu.find_hashtags(ctx.text)),
            "links": len(tu.find_links(ctx.text)),
        },
    }
    if ctx.platform == "linkedin" and ctx.kind in ("post", "thread") and ctx.pcfg.get("fold"):
        f = ctx.pcfg["fold"]
        pv = tu.fold_preview(ctx.text, f["mobile_chars"], f["desktop_chars"], f["lines"])
        # redija as linhas JUNTAS: um segredo quebrado em duas linhas só é detectável no texto normalizado
        out["fold"] = {"mobile": redact(pv["mobile_text"]), "desktop": redact(pv["desktop_text"]),
                       "first_lines": redact("\n".join(pv["first_lines"])).split("\n")}
    return out
