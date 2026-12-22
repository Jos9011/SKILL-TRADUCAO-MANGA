"""
tradutor_local.py - Traduz as falas com o Hy-MT2 7B (modo "Sem cota"), uma por vez, no próprio PC.

O Hy-MT2 é um tradutor, não um assistente: não segue regras longas nem devolve JSON. Por isso o pedido leva
só o que ajuda aquela fala: gênero dos personagens citados, nomes e termos que aparecem nela e as 3 falas
anteriores. Limpeza e validação são as mesmas do resto do sistema.
Se uma fala falha, tenta de novo e depois usa o Google (se permitido). Se o Ollama cair, para o capítulo com
aviso em vez de mandar o resto para o Google; o que já foi traduzido fica no cache.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import re
import urllib.error

import chapter_context
import ficha_obra
import modelo_local
import modo_local

ENGINE = "hy_mt"
STOP = ["<|eos|>", "<|startoftext|>", "<|extra_0|>"]
CONTEXT_LINES = 3
MAX_FAILS_IN_A_ROW = 3
OPTIONS = {"temperature": 0, "repeat_penalty": 1.05, "num_ctx": modelo_local.NUM_CTX, "seed": 1}
# Fala fixa e comprida para medir a velocidade: uma fala de 2 palavras não dá uma medida confiável
BENCH_LINE = ("You drank a lot yesterday, and then you told everybody that you would never come back to this "
              "village again. Are you okay?")
_GENDER = {"M": "man", "F": "woman"}
_SPEAKER = {"M": "The speaker is a MAN (use masculine forms for the speaker).",
            "F": "The speaker is a WOMAN (use feminine forms for the speaker)."}
_TEMPLATE_TOKEN_RE = re.compile(r"<[|｜][^<>|｜]{1,40}[|｜]>")


class OllamaParou(RuntimeError):
    """O servidor local parou de responder no meio do capítulo."""


def _one_line(text):
    return re.sub(r"\s+", " ", _TEMPLATE_TOKEN_RE.sub(" ", str(text or ""))).strip()


def _wrap(content):
    return f"<|startoftext|>{content}<|extra_0|>"


def _known_names(ficha, glossary):
    """[(original, pt, gênero)] da ficha e, depois, do glossário da obra."""
    names = [(p["original"], p.get("pt") or p["original"], p.get("genero")) for p in (ficha or {}).get("personagens") or []]
    seen = {ficha_obra.normalize_key(n[0]) for n in names}
    for orig, pt in ((glossary or {}).get("characters") or {}).items():
        if isinstance(pt, str) and pt.strip() and ficha_obra.normalize_key(orig) not in seen:
            names.append((orig, pt.strip(), None))
    return names


def _known_terms(ficha, glossary):
    terms = [(t["original"], t["pt"]) for t in (ficha or {}).get("termos") or []]
    seen = {ficha_obra.normalize_key(t[0]) for t in terms}
    terms += [(o, pt.strip()) for o, pt in ((glossary or {}).get("terms") or {}).items()
              if isinstance(pt, str) and pt.strip() and ficha_obra.normalize_key(o) not in seen]
    return terms


def build_prompt(text, previous=(), ficha=None, glossary=None, speaker=None):
    """Formato oficial do Hy-MT2 para "contexto + termos", testado em 21/12/2026 com JA/KO/ZH/EN."""
    text = _one_line(text)
    previous = [p for p in map(_one_line, list(previous)[-CONTEXT_LINES:]) if p]
    here = ficha_obra.normalize_key(text)
    scene = ficha_obra.normalize_key(" ".join([*previous, text]))
    background = ["Comic scene."] + ([_SPEAKER[speaker]] if speaker in _SPEAKER else [])
    pairs = []
    for orig, pt, gender in _known_names(ficha, glossary):
        key = ficha_obra.normalize_key(orig)
        if gender in _GENDER and ficha_obra.mentions(key, scene):
            background.append(f"{pt} is a {_GENDER[gender]}.")
        if ficha_obra.mentions(key, here):
            pairs.append((orig, pt))
    pairs += [(o, pt) for o, pt in _known_terms(ficha, glossary) if ficha_obra.mentions(ficha_obra.normalize_key(o), here)]
    parts = ["[Background Information]\n" + " ".join(background)]
    if previous:
        parts[0] += "\nPrevious lines:\n" + "\n".join(previous)
    if pairs:
        parts.append("Reference the following translations:\n"
                     + "\n".join(f"{_one_line(o)} translates to {_one_line(pt)}" for o, pt in pairs))
    parts.append("Please translate the following text into Brazilian Portuguese, taking the provided background "
                 "information into consideration. Only output the translated result without any additional explanation.")
    parts.append(f"[Source Text]\n{text}")
    return _wrap("\n\n".join(parts))


def _state(engine_opts):
    return engine_opts.setdefault("_hy_mt", {"falhas": 0, "opcoes": None, "tentadas": set()})


def _ask(prompt, text, engine_opts):
    """Resposta do modelo ou "" se este pedido falhou. OllamaParou se o servidor caiu."""
    cfg, state = engine_opts.get("cfg") or {}, _state(engine_opts)
    try:
        if state["opcoes"] is None:
            state["opcoes"] = modelo_local.best_options(cfg, engine_opts.get("data_dir") or ".",
                                                         build_prompt(BENCH_LINE), STOP)
        options = dict(OPTIONS, **state["opcoes"], num_predict=max(64, min(400, len(text) * 4)))
        try:
            data = modelo_local.generate(modelo_local.host_from(cfg), prompt, options, STOP)
        except urllib.error.HTTPError as e:  # ex.: um jogo aberto no meio do capítulo tomou a memória da placa
            if not state["opcoes"].get("num_gpu"):
                raise
            print(f"[!] [Sem cota] A placa falhou ({e}); o resto do capítulo segue no processador.")
            state["opcoes"] = dict(modelo_local.CPU_ONLY)
            data = modelo_local.generate(modelo_local.host_from(cfg), prompt, dict(options, **state["opcoes"]), STOP)
        state["falhas"] = 0
        return str(data.get("response") or "").strip()
    except Exception as e:
        state["falhas"] += 1
        offline = isinstance(e, (urllib.error.URLError, ConnectionError)) and not isinstance(e, urllib.error.HTTPError)
        if offline or state["falhas"] >= MAX_FAILS_IN_A_ROW:
            raise OllamaParou("O Ollama parou de responder no modo Sem cota. As páginas já traduzidas ficaram salvas; "
                              f"abra o Ollama e traduza de novo para continuar. ({e})") from e
        print(f"[!] [Sem cota] Uma fala falhou ({e}).")
        return ""


def translate_line(text, engine_opts, at, previous=(), ficha=None, glossary=None, is_adult=True, src_lang="auto"):
    """Uma fala. "" se nem o modelo nem o Google resolverem. `at` é o módulo auto_translate."""
    state = _state(engine_opts)
    key = str(text or "").strip()
    if key in state["tentadas"]:  # o laço do capítulo tenta de novo o que sobrou: não repetir o mesmo pedido
        return ""
    cleaned = at.clean_ocr_scan_noise(key, src_lang=src_lang)
    for attempt in range(2):
        # A 2ª tentativa vai sem contexto: é o que mais confunde o modelo numa fala curta
        prompt = build_prompt(cleaned, previous if attempt == 0 else (), ficha, glossary)
        answer = at.clean_ai_translation(_one_line(_ask(prompt, cleaned, engine_opts)), original_text=cleaned,
                                         is_adult=is_adult, src_lang=src_lang)
        if answer and at.is_valid_translation(cleaned, answer):
            return answer
    state["tentadas"].add(key)
    engine_opts.setdefault("_fallback_originals", set()).add(key)
    if not modo_local.google_allowed():
        print(f"[!] [Sem cota] Fala sem tradução (Google desligado): {cleaned[:60]}")
        return ""
    print(f"[*] [Sem cota] Fala enviada ao Google: {cleaned[:60]}")
    answer = at.google_translate_free(cleaned, source_lang=src_lang)
    return answer if answer and at.is_valid_translation(cleaned, answer) else ""


def translate_as(text, gender, engine_opts, at, previous=(), ficha=None, glossary=None, is_adult=True, src_lang="auto"):
    """A fala dita por um homem ("M") ou por uma mulher ("F"). Uma tentativa e sem Google: já existe a tradução comum."""
    cleaned = at.clean_ocr_scan_noise(str(text or "").strip(), src_lang=src_lang)
    prompt = build_prompt(cleaned, previous, ficha, glossary, speaker=gender)
    answer = at.clean_ai_translation(_one_line(_ask(prompt, cleaned, engine_opts)), original_text=cleaned,
                                     is_adult=is_adult, src_lang=src_lang)
    return answer if answer and at.is_valid_translation(cleaned, answer) else ""


def _history(engine_opts, page_num):
    """Últimas falas originais das páginas anteriores."""
    return [o for h in engine_opts.get("_page_history") or [] if h["page"] != page_num for o, _ in h["pairs"]]


def translate_page(bubbles, engine_opts, at, page_num=1, ficha=None, glossary=None, is_adult=True, src_lang="auto"):
    """bubbles: balões do Agente 1, já em ordem de leitura. Devolve {fala original: tradução}."""
    results = {}
    previous = _history(engine_opts, page_num)[-CONTEXT_LINES:]
    hook = engine_opts.get("_progress_hook")
    for i, b in enumerate(bubbles, 1):
        if hook:
            hook(f"Sem cota: página {page_num}, fala {i} de {len(bubbles)}")  # também atende Parar e Pausar
        orig = b["orig_raw"]
        if orig not in results:
            results[orig] = translate_line(orig, engine_opts, at, previous, ficha, glossary, is_adult, src_lang)
        previous = [*previous, b["texto_original"]][-CONTEXT_LINES:]
    done = {o: t for o, t in results.items() if t}
    chapter_context.remember_page(engine_opts, page_num, [(b["orig_raw"], done.get(b["orig_raw"], "")) for b in bubbles])
    print(f"[+] [Sem cota] Página {page_num}: {len(done)} de {len(results)} falas traduzidas.")
    return done


def make_engine(cfg, data_dir):
    """Mesmo formato de init_ai_translation_engine: (motor, modelo, opções)."""
    return ENGINE, modelo_local.MODEL_LABEL, {"cfg": cfg, "active_engine": ENGINE, "data_dir": data_dir,
                                              "exhausted_engines": {"groq", "openrouter", "gemini", "ollama"}}


def run_chapter(process, config, data_dir, manga_dir, ocr_mode="auto", **kw):
    """Roda o process_manga com a trava da nuvem ligada e sem chaves. Avisa antes se não der para começar."""
    redo_only = bool((config or {}).get("_so_paginas"))  # refazer página usa o que já foi traduzido, sem o modelo
    ok, msg = (True, "") if redo_only else modelo_local.check_ready(config, data_dir)
    if not ok:
        raise RuntimeError(msg)
    if str(ocr_mode or "").lower().strip() in ("ai_vision", "vision", "ia_vision", "ia", "ai"):
        print("[*] [Sem cota] A leitura por IA Vision usa a nuvem; usando a leitura automática do PC.")
        ocr_mode = "auto"
    try:
        with modo_local.only_local(allow_google=(config or {}).get("sem_cota_google") is not False):
            return process(manga_dir, ocr_mode=ocr_mode, config=modo_local.sanitize(config), **kw)
    finally:
        if not redo_only:
            modelo_local.unload(config)
