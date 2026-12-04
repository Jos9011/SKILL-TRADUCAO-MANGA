"""
revisor_llm.py - Revisor com IA (Fase 3, parte 2) e a "ponte" de volta para o escritor.

Roda uma vez por capítulo, depois da tradução e antes da diagramação:
  1. revisor_regras.scan marca os balões com problema (sem gastar cota);
  2. o REVISOR (gpt-oss-120b, contexto limpo) vê só original, tradução, limite e problemas, e sugere;
  3. a PONTE: o ESCRITOR (o motor normal de tradução) recebe a sugestão junto com a Ficha da Obra e
     decide a versão final. A nova versão só entra se resolver problema sem criar outro.
Só os balões marcados gastam cota (em lotes de BATCH). Um balão já revisado com a mesma tradução não é
revisado de novo (revisor_estado.json na pasta cache/).
config.json: "revisor" (padrão ligado), "revisor_max_baloes" (30), "revisor_model" (padrão = "lider_model").
Desligar também por MANGA_REVISOR=0. Qualquer erro é engolido: o revisor nunca quebra a tradução.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import os

import revisor_regras

BATCH = 8
DEFAULT_MAX = 30
STATE_FILE = "revisor_estado.json"

REVIEWER_PROMPT = (
    "Você é o REVISOR de uma tradução de mangá para PT-BR. Para cada balão você recebe o texto original "
    "(OCR, pode ter ruído), a tradução atual, o limite de caracteres do balão e os problemas detectados.\n"
    "Sugira uma tradução corrigida que resolva os problemas: fala natural e coloquial em PT-BR, dentro do "
    "limite, sem japonês/chinês/coreano, sem comentários. Se a tradução atual já estiver certa, repita-a.\n"
    'Responda APENAS JSON: {"itens":[{"id":1,"sugestao":"...","motivo":"curto"}]}'
)
WRITER_PROMPT = (
    "Você é o TRADUTOR (escritor) deste mangá para PT-BR. Um revisor apontou problemas em alguns balões e "
    "sugeriu correções. Decida a versão FINAL de cada balão: aceite a sugestão, ajuste-a ou mantenha a "
    "atual. Respeite a FICHA DA OBRA (nomes e gêneros fixos), o limite de caracteres e o tom da cena.\n"
    'Responda APENAS JSON: {"itens":[{"id":1,"final":"..."}]}'
)


def enabled(config=None):
    env = os.environ.get("MANGA_REVISOR", "").strip().lower()
    if env in ("0", "false", "off", "nao", "não"):
        return False
    return (config or {}).get("revisor", True) is not False


def _max_items(config):
    try:
        return max(0, min(200, int((config or {}).get("revisor_max_baloes", DEFAULT_MAX))))
    except (TypeError, ValueError):
        return DEFAULT_MAX


def load_state(cache_dir):
    try:
        with open(os.path.join(cache_dir, STATE_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(cache_dir, state):
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(os.path.join(cache_dir, STATE_FILE), "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def parse_items(text, field):
    """Lê {"itens":[{"id":..,field:..}]} (ou a lista solta) e devolve {id: texto}."""
    s = str(text or "").strip()
    if "</think>" in s:
        s = s.split("</think>")[-1]
    start = min([i for i in (s.find("{"), s.find("[")) if i >= 0] or [-1])
    if start < 0:
        return {}
    try:
        data, _ = json.JSONDecoder().raw_decode(s[start:])
    except ValueError:
        return {}
    items = data.get("itens") if isinstance(data, dict) else data
    out = {}
    for it in items if isinstance(items, list) else []:
        if isinstance(it, dict) and str(it.get(field) or "").strip():
            try:
                out[int(it.get("id"))] = str(it[field]).strip()
            except (TypeError, ValueError):
                continue
    return out


def reviewer_messages(batch):
    payload = [{"id": i + 1, "original": it["orig"], "traducao": it.get("trans") or "",
                "max_chars": it.get("max_chars"), "problemas": [d for _, d in it["problemas"]]}
               for i, it in enumerate(batch)]
    return [{"role": "system", "content": REVIEWER_PROMPT},
            {"role": "user", "content": json.dumps({"itens": payload}, ensure_ascii=False)}]


def writer_messages(batch, suggestions, ficha_block=""):
    payload = []
    for i, it in enumerate(batch):
        sug = suggestions.get(i + 1)
        if sug:
            payload.append({"id": i + 1, "original": it["orig"], "atual": it.get("trans") or "",
                            "sugestao_do_revisor": sug, "problemas": [d for _, d in it["problemas"]],
                            "max_chars": it.get("max_chars")})
    return [{"role": "system", "content": WRITER_PROMPT + (ficha_block or "")},
            {"role": "user", "content": json.dumps({"itens": payload}, ensure_ascii=False)}]


def review(flagged, reviewer_call, writer_call, validate, recheck, ficha_block_fn=None, log=print):
    """
    Revisa os balões marcados. reviewer_call/writer_call(messages, max_tokens) -> texto;
    validate(orig, texto) -> texto limpo ou "" ; recheck(orig, texto) -> problemas da nova versão.
    Devolve ({orig: final aceito}, relatório).
    """
    accepted, report = {}, {"revisados": 0, "corrigidos": 0, "mantidos": 0, "vistos": []}
    for start in range(0, len(flagged), BATCH):
        batch = flagged[start:start + BATCH]
        max_tok = min(1500, 120 + 90 * len(batch))
        try:
            suggestions = parse_items(reviewer_call(reviewer_messages(batch), max_tok), "sugestao")
        except Exception as e:  # noqa: BLE001
            log(f"[!] [Revisor] Lote ignorado ({type(e).__name__}).")
            continue
        if not suggestions:
            report["mantidos"] += len(batch)
            continue
        block = ""
        if ficha_block_fn:
            try:
                block = ficha_block_fn([it["orig"] for it in batch]) or ""
            except Exception:  # noqa: BLE001
                block = ""
        try:
            finals = parse_items(writer_call(writer_messages(batch, suggestions, block), max_tok), "final")
        except Exception as e:  # noqa: BLE001
            log(f"[!] [Revisor] Escritor não respondeu ({type(e).__name__}); traduções mantidas.")
            finals = {}
        for i, it in enumerate(batch):
            if (i + 1) not in suggestions:
                report["mantidos"] += 1
                continue  # revisor não respondeu por este balão: pode ser revisado de novo depois
            report["vistos"].append(it["orig"])
            report["revisados"] += 1
            final = validate(it["orig"], finals.get(i + 1, ""))
            if final and final != (it.get("trans") or "") and \
                    revisor_regras.is_improvement(it["problemas"], recheck(it["orig"], final)):
                accepted[it["orig"]] = final
                report["corrigidos"] += 1
                log(f"    [Revisor] pág {it.get('page', '?')}: \"{(it.get('trans') or '')[:40]}\" -> \"{final[:40]}\"")
            else:
                report["mantidos"] += 1
    return accepted, report


def run(pages_data, cache, config, engine_opts, at, ficha=None, ficha_module=None, cache_dir="",
        src_lang="auto", is_adult=True, has_ai=True, log=print, progress=None):
    """Chamado por process_manga. Atualiza `cache` com as versões aceitas. Devolve o relatório."""
    if not enabled(config):
        return None
    items = []
    for p in pages_data:
        if at.is_credits_page(p["bubbles"]):
            continue
        pairs = [(b["combined_text"].strip(), b) for b in p["bubbles"]
                 if b["combined_text"].strip() and not at.is_scan_watermark(b["combined_text"].strip())]
        if not pairs:
            continue
        try:
            dossier, _ = at.build_page_spatial_dossier(pairs, page_w=p.get("width", 1200),
                                                       page_h=p.get("height", 1800), src_lang=src_lang)
            budgets = {d["orig_raw"]: d.get("max_chars") for d in dossier.get("baloes", [])}
        except Exception:  # noqa: BLE001
            budgets = {}
        for orig, _b in pairs:
            trans = cache.get(orig, "")
            if trans and not at.is_valid_translation(orig, trans):
                trans = ""
            items.append({"orig": orig, "trans": trans, "max_chars": budgets.get(orig), "page": p.get("page")})

    mfn = getattr(ficha_module, "mentions", None)
    nfn = getattr(ficha_module, "normalize_key", None)
    flagged = revisor_regras.scan(items, ficha, mfn, nfn)
    state = load_state(cache_dir)
    flagged = [it for it in flagged if state.get(it["orig"]) != (it.get("trans") or "")]
    if not flagged:
        log("[+] [Revisor] Nenhum balão com problema.")
        return {"marcados": 0}
    log(f"[*] [Revisor] {len(flagged)} balão(ões) com problema: {revisor_regras.summary(flagged)}.")
    if not has_ai:
        log("[*] [Revisor] Sem IA ativa (modo Google): só o aviso acima.")
        return {"marcados": len(flagged)}
    limit = _max_items(config)
    if len(flagged) > limit:
        log(f"[*] [Revisor] Revisando os {limit} primeiros (revisor_max_baloes) para poupar cota.")
        flagged = flagged[:limit]
    if progress:
        progress(f"Revisor: conferindo {len(flagged)} balão(ões) com problema")

    import lider_capitulo
    model = (config or {}).get("revisor_model") or (config or {}).get("lider_model") or lider_capitulo.DEFAULT_LEADER_MODEL
    reviewer_call = lider_capitulo.make_call_fn(engine_opts, at.execute_translation_request, model)

    def writer_call(messages, max_tokens):
        resp = at.execute_translation_request(messages, engine_opts=engine_opts, is_adult=is_adult,
                                              max_tokens=max_tokens, is_batch=False, raise_on_oversize=False)
        return "" if engine_opts.get("_last_used_fallback") else (resp or "")

    def validate(orig, text):
        if not text:
            return ""
        clean = at.clean_ai_translation(text, original_text=orig, is_adult=is_adult, src_lang=src_lang)
        return clean if clean and at.is_valid_translation(orig, clean) else ""

    by_orig = {it["orig"]: it for it in flagged}

    def recheck(orig, text):
        return revisor_regras.check_bubble(orig, text, by_orig[orig].get("max_chars"), ficha, mfn, nfn)

    ficha_block_fn = (lambda texts: ficha_module.build_prompt_block(ficha, texts)) if ficha and ficha_module else None
    accepted, report = review(flagged, reviewer_call, writer_call, validate, recheck, ficha_block_fn, log)
    for orig, final in accepted.items():
        cache[orig] = final
    for orig in report.pop("vistos", []):
        state[orig] = accepted.get(orig, by_orig[orig].get("trans") or "")
    save_state(cache_dir, state)
    log(f"[+] [Revisor] {report['corrigidos']} corrigido(s), {report['mantidos']} mantido(s).")
    report["marcados"] = len(flagged)
    return report
