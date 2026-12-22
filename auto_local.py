"""
auto_local.py - No "Automático", o Hy-MT2 do PC é o modelo local quando a nuvem não dá conta.

- available: só vale no Automático, com o Ollama aberto, o modelo baixado e memória suficiente.
- answer: traduz o pedido de falas que o roteador não conseguiu mandar para a nuvem. A cada pedido o
  roteador ainda tenta a nuvem primeiro, então ela volta sozinha quando a cota renovar.
Se não der (jogo aberto, Ollama fechado), tudo segue como antes.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json

import genero_fala
import modelo_local
import modo_local
import tradutor_local

SINGLE_PREFIX = "Traduza fielmente para PT-BR:\n\n"


def available(cfg, data_dir):
    if str((cfg or {}).get("provider") or "").lower() != "auto":
        return False
    try:
        return modelo_local.check_ready(cfg, data_dir)[0]
    except Exception:
        return False


def _texts(messages, dialogue_map):
    """{chave: fala} do pedido; {} quando o pedido não é uma tradução de falas (ex.: revisor)."""
    if dialogue_map:
        return dict(dialogue_map)
    last = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
    return {None: last[len(SINGLE_PREFIX):].strip()} if last.startswith(SINGLE_PREFIX) else {}


def answer(messages, engine_opts, at, data_dir, dialogue_map=None, is_adult=True, src_lang="auto"):
    """A resposta no formato que o chamador espera, ou None para o roteador seguir o caminho antigo."""
    cfg = engine_opts.get("cfg") or {}
    exhausted = engine_opts.setdefault("exhausted_engines", set())
    texts = _texts(messages, dialogue_map)
    if not texts or tradutor_local.ENGINE in exhausted or not available(cfg, data_dir):
        return None
    if not engine_opts.get("_sem_cota_usado"):
        print(f"\n[+] Automático: nuvem sem cota; continuando no seu PC com o {modelo_local.MODEL_LABEL}.")
    engine_opts.update(_sem_cota_usado=True, data_dir=data_dir)
    previous = [o for o, _ in (engine_opts.get("_page_history") or [{"pairs": []}])[-1]["pairs"]]
    hook, out = engine_opts.get("_progress_hook"), {}
    try:
        with modo_local.only_local(allow_google=cfg.get("sem_cota_google") is not False):
            for n, (key, text) in enumerate(texts.items(), 1):
                if hook:
                    hook(f"Nuvem sem cota, traduzindo no seu PC: fala {n} de {len(texts)}")  # atende Parar e Pausar
                out[key] = tradutor_local.translate_line(text, engine_opts, at, previous, is_adult=is_adult,
                                                         src_lang=src_lang, **engine_opts.get("_local_ctx") or {})
                previous = [*previous, text][-tradutor_local.CONTEXT_LINES:]
                if genero_fala.varies(out[key]):  # sem saber quem fala: não vai para a memória global
                    engine_opts.setdefault("_fallback_originals", set()).add(text.strip())
    except tradutor_local.OllamaParou as e:
        print(f"[!] {e}")
        exhausted.add(tradutor_local.ENGINE)
        return None
    return json.dumps(out, ensure_ascii=False) if dialogue_map else out[None]
