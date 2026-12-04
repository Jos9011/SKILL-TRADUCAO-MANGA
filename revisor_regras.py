"""
revisor_regras.py - Revisor por regras (Fase 3, parte 1): marca os balões com problema SEM gastar cota.

Critérios (cada balão pode ter mais de um):
  - "longa":        passou bem do limite de caracteres que o Agente 1 calcula para o balão (max_chars);
  - "cjk":          sobrou japonês, chinês ou coreano na tradução;
  - "recusa":       o modelo respondeu com recusa/conversa ("não posso ajudar", "I can't") em vez da fala;
  - "sem_traducao": o balão ficou sem tradução válida;
  - "nome":         a fala cita um personagem da Ficha da Obra e a tradução não usa o nome fixo dele;
  - "genero":       artigo/tratamento contradiz o gênero da ficha ("o Kaede" com Kaede = F).
Só os balões marcados vão para o revisor com IA (revisor_llm.py).
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import re
import unicodedata

CJK_RE = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯ᄀ-ᇿ㄰-㆏]")
REFUSAL_RE = re.compile(
    r"(?i)(n[ãa]o posso (ajudar|cumprir|atender|traduzir|fazer isso)|desculpe,? mas (n[ãa]o|eu n[ãa]o)|"
    r"como (uma )?(ia|intelig[êe]ncia artificial|modelo de linguagem)|\bi can'?t (help|assist|translate|do that)|"
    r"\bi cannot\b|\bi'?m sorry,? but\b|\bas an ai\b|\bcannot fulfill\b|\bcan'?t fulfill\b)"
)
HONORIFICS = {"san", "kun", "sama", "chan", "senpai", "sensei", "dono", "tan", "nim", "ssi", "oppa", "unnie"}
LONG_RATIO = 1.3      # tolerância: o diagramador ainda reduz a letra um pouco
LONG_MIN_EXTRA = 10   # e balão pequeno não é marcado por 2-3 letras a mais

SEVERITY = {"recusa": 0, "cjk": 1, "longa": 2, "nome": 3, "genero": 4, "sem_traducao": 5}

LABELS = {
    "longa": "tradução longa demais para o balão",
    "cjk": "sobrou japonês/chinês/coreano",
    "recusa": "o modelo recusou ou conversou em vez de traduzir",
    "sem_traducao": "balão ficou sem tradução",
    "nome": "não usa o nome fixo da ficha",
    "genero": "artigo/tratamento contradiz o gênero da ficha",
}


def fold(text):
    """Minúsculas sem acento, pontuação vira espaço (para comparar nomes)."""
    s = unicodedata.normalize("NFKD", str(text or "")).casefold()
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " " + re.sub(r"[^\w]+", " ", s).strip() + " "


def name_tokens(pt_name):
    """Partes do nome PT que identificam o personagem ("Kaede-san" -> {"kaede"})."""
    return [t for t in fold(pt_name).split() if len(t) >= 3 and t not in HONORIFICS and not t.isdigit()]


def _uses_name(trans_fold, pt_name):
    toks = name_tokens(pt_name)
    return not toks or any(f" {t} " in trans_fold for t in toks)


CJK_HONORIFICS = ("さん", "くん", "君", "ちゃん", "様", "さま", "先輩", "せんぱい", "先生", "殿", "씨", "님")


def _single_char_name_cited(name, orig):
    name = str(name or "").strip()
    text = str(orig or "")
    if not name:
        return False
    if re.sub(r"[\W_]+", "", text) == name:
        return True
    return any(name + h in text for h in CJK_HONORIFICS)


def name_problems(orig, trans, ficha, mentions_fn=None, normalize_fn=None):
    """Personagens citados no original cujo nome PT não aparece na tradução."""
    out = []
    if not ficha or not trans:
        return out
    trans_fold = fold(trans)
    norm_orig = normalize_fn(orig) if normalize_fn else fold(orig).strip()
    for p in ficha.get("personagens") or []:
        key = normalize_fn(p.get("original")) if normalize_fn else fold(p.get("original")).strip()
        if not key:
            continue
        if len(key) < 2:
            # Nome de 1 ideograma (楓, 優, 空) também é palavra comum (優しい = gentil): só conta como
            # citação com honorífico logo depois ou quando o balão é só o nome.
            if not (CJK_RE.search(key) and _single_char_name_cited(p.get("original"), orig)):
                continue
            cited = True
        elif mentions_fn:
            cited = mentions_fn(key, norm_orig)
        else:
            cited = key in norm_orig if CJK_RE.search(key) else f" {key} " in f" {norm_orig} "
        if cited and not _uses_name(trans_fold, p.get("pt") or p.get("original")):
            out.append(p.get("pt") or p.get("original"))
    return out


_MASC = r"(?:o|do|no|ao|pelo|num|um|senhor|sr|seu)"
_FEM = r"(?:a|da|na|pela|numa|uma|senhora|sra|dona)"  # comparado sem acento: "à" vira "a"


def gender_problems(trans, ficha):
    """Nomes da ficha precedidos de artigo/tratamento do gênero contrário."""
    out = []
    if not ficha or not trans:
        return out
    text = fold(trans)
    for p in ficha.get("personagens") or []:
        gen = p.get("genero")
        if gen not in ("M", "F"):
            continue
        wrong = _FEM if gen == "M" else _MASC
        for tok in name_tokens(p.get("pt") or p.get("original")):
            if re.search(rf" {wrong} {re.escape(tok)} ", text):
                out.append(p.get("pt") or p.get("original"))
                break
    return out


def check_bubble(orig, trans, max_chars=None, ficha=None, mentions_fn=None, normalize_fn=None):
    """Lista de problemas do balão: [(código, detalhe)]. Vazia = balão ok."""
    probs = []
    t = str(trans or "").strip()
    if not t:
        return [("sem_traducao", LABELS["sem_traducao"])]
    if REFUSAL_RE.search(t):
        probs.append(("recusa", LABELS["recusa"]))
    if CJK_RE.search(t):
        probs.append(("cjk", LABELS["cjk"]))
    if max_chars:
        try:
            lim = int(max_chars)
            if len(t) > max(lim * LONG_RATIO, lim + LONG_MIN_EXTRA):
                probs.append(("longa", f"{len(t)} caracteres para um balão de ~{lim}"))
        except (TypeError, ValueError):
            pass
    for nome in name_problems(orig, t, ficha, mentions_fn, normalize_fn):
        probs.append(("nome", f"possível: a fala cita '{nome}' e a tradução não usa esse nome"))
    for nome in gender_problems(t, ficha):
        probs.append(("genero", f"possível: artigo/tratamento de '{nome}' no gênero errado"))
    return probs


def scan(items, ficha=None, mentions_fn=None, normalize_fn=None):
    """items: [{"orig", "trans", "max_chars", "page"}]. Devolve só os marcados, com "problemas"."""
    flagged = []
    seen = set()
    for it in items:
        orig = str(it.get("orig") or "").strip()
        if not orig or orig in seen:
            continue
        seen.add(orig)
        probs = check_bubble(orig, it.get("trans"), it.get("max_chars"), ficha, mentions_fn, normalize_fn)
        if probs and probs[0][0] == "sem_traducao" and kept_as_drawn(orig):
            continue
        if probs:
            flagged.append(dict(it, orig=orig, problemas=probs))
    flagged.sort(key=lambda it: min(SEVERITY.get(c, 9) for c, _ in it["problemas"]))  # sort estável
    return flagged


def kept_as_drawn(orig):
    """Balão curto só com letras latinas ("KIRARA!", "OK", "HUG!!") fica igual de propósito."""
    t = str(orig or "").strip()
    return bool(t) and not CJK_RE.search(t) and len(t) <= 12 and len(t.split()) <= 2


def is_improvement(old_probs, new_probs):
    """A nova versão só é aceita se não cria problema novo e resolve pelo menos um."""
    old_codes = {c for c, _ in old_probs}
    new_codes = {c for c, _ in new_probs}
    if new_codes - old_codes:
        return False
    return len(new_probs) < len(old_probs)


def summary(flagged):
    """Contagem por tipo para o log ("2 longa, 1 nome")."""
    counts = {}
    for it in flagged:
        for code, _ in it.get("problemas") or []:
            counts[code] = counts.get(code, 0) + 1
    return ", ".join(f"{n} {code}" for code, n in sorted(counts.items(), key=lambda kv: -kv[1]))
