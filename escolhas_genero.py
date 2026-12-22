"""
escolhas_genero.py - Versões masculina e feminina de cada fala, por página e balão (modo "Sem cota").

O cache comum guarda uma tradução por texto; aqui "ありがとう" pode ser "obrigado" num balão e "obrigada" no outro.
- run: depois da tradução, acha as falas que mudam com o gênero e guarda as versões em cache/generos.json.
- apply: antes de diagramar, troca o texto do balão pela versão escolhida.
- choose/redo_page: o clique do usuário troca a versão e refaz só aquela página.
A escolha do usuário manda e sobrevive à retradução (menos quando o OCR é refeito do zero).
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import os
import tempfile

import genero_fala
import modo_local
import tradutor_local

FILENAME = "generos.json"
YOU, CLUE, WEAK, UNKNOWN = "voce", "pista", "pista_fraca", "nao_sei"
_KEEP = ("quem", "fonte", "personagem")


def _path(cache_dir):
    return os.path.join(cache_dir, FILENAME)


def load(cache_dir):
    try:
        with open(_path(cache_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("falas"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"versao": 1, "origem": "", "opcoes": {}, "sugestoes": [], "falas": {}}


def save(data, cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".generos_", suffix=".tmp", dir=cache_dir)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _path(cache_dir))


def needs_review(item):
    return item.get("fonte") in (WEAK, UNKNOWN)


def _bubbles(pages_data, at):
    """(id, página, texto, falas anteriores, falas da página) de cada balão que é fala."""
    previous = []
    for p in pages_data:
        if at.is_credits_page(p["bubbles"]):
            continue
        texts = [b["combined_text"].strip() for b in p["bubbles"]]
        for i, text in enumerate(texts):
            if text and not at.is_scan_watermark(text):
                yield f"{p['page']}:{i}", p["page"], text, list(previous), texts
                previous = [*previous, text][-tradutor_local.CONTEXT_LINES:]


def _versions(text, base, gender, strong, translate):
    """{"M": ..., "F": ...} (ou só a da pista forte); None se o gênero não muda esta fala."""
    if gender and strong:
        only = translate(text, gender) or base
        return {gender: only} if genero_fala.varies(only) else None
    fem = translate(text, "F")
    if not fem:
        return None
    # A tradução comum quase sempre sai no masculino e serve de versão M sem gastar outro pedido
    masc = base if genero_fala.differs(base, fem) else translate(text, "M")
    return {"M": masc, "F": fem} if masc and genero_fala.differs(masc, fem) else None


def run(pages_data, cache, engine_opts, at, cache_dir, manga_dir="", options=None, ficha=None, glossary=None,
        is_adult=True, src_lang="auto", progress=None):
    """Passada do gênero. Devolve quantas falas ficaram para o usuário conferir."""
    data = load(cache_dir)
    old, new, memo = data["falas"], {}, {}
    items = list(_bubbles(pages_data, at))
    try:
        for n, (key, page, text, previous, page_texts) in enumerate(items, 1):
            base = cache.get(text, "")
            if not base or not at.is_valid_translation(text, base):
                continue
            kept = old.get(key) if (old.get(key) or {}).get("orig") == text else None
            if kept and kept.get("base") == base:
                new[key] = kept
                continue
            if not genero_fala.varies(base):
                continue
            if progress:
                progress(f"Sem cota: conferindo quem fala, balão {n} de {len(items)}")

            def translate(t, gender):
                if (t, gender) not in memo:
                    memo[t, gender] = tradutor_local.translate_as(t, gender, engine_opts, at, previous, ficha, glossary,
                                                                  is_adult, src_lang)
                return memo[t, gender]
            chosen = kept["quem"] if kept and kept.get("fonte") == YOU else None
            gender, strong = (chosen, False) if chosen else genero_fala.speaker(text)
            if not gender:
                gender = genero_fala.by_elimination(text, page_texts, ficha)
            versions = _versions(text, base, gender, strong, translate)
            if versions:
                item = {"pagina": page, "orig": text, "base": base, "quem": gender or "M", "personagem": "",
                        "fonte": CLUE if strong else WEAK if gender else UNKNOWN, **versions}
                if chosen:
                    item.update({k: kept[k] for k in _KEEP if k in kept})
                new[key] = item
    except BaseException:
        new = {**old, **new}  # parou no meio: as escolhas das páginas que faltavam continuam guardadas
        raise
    finally:
        data.update(origem=os.path.abspath(manga_dir) if manga_dir else data.get("origem", ""), opcoes=options or {}, falas=new,
                    paginas={str(p["page"]): os.path.splitext(p["img"])[0] + ".jpg" for p in pages_data},
                    sugestoes=genero_fala.suggest_names([i[2] for i in items], ficha))
        save(data, cache_dir)
    pending = sum(map(needs_review, new.values()))
    print(f"[+] [Gênero] {len(new)} fala(s) mudam com o gênero de quem fala; {pending} para conferir em Revisar falas.")
    return pending


def page_file(out_dir, page):
    """Arquivo da página pronta (001.jpg...), pela mesma ordem usada na tradução. None se não existir."""
    names = load(os.path.join(out_dir, "cache")).get("paginas") or {}
    path = os.path.join(out_dir, os.path.basename(str(names.get(str(page)) or "-")))
    return path if os.path.isfile(path) else None


def varying_texts(cache_dir):
    """Originais que não podem ir para a memória global: a tradução certa depende de quem fala."""
    return {i.get("orig") for i in load(cache_dir)["falas"].values()}


def apply(pages_data, cache_dir):
    """Põe em cada balão a versão escolhida. Só confere página, posição e texto original."""
    chosen = load(cache_dir)["falas"]
    for p in pages_data:
        for i, b in enumerate(p["bubbles"]):
            item = chosen.get(f"{p['page']}:{i}")
            if item and item.get("orig") == b["combined_text"].strip() and item.get(item.get("quem")):
                b["translated_text"] = item[item["quem"]]


def choose(cache_dir, key, gender, personagem="", translate=None):
    """Guarda o clique do usuário. `translate(texto, gênero)` só é chamado se a versão pedida não existir."""
    data = load(cache_dir)
    item = data["falas"].get(key)
    if not item or gender not in ("M", "F"):
        raise KeyError("Fala não encontrada neste capítulo.")
    if not item.get(gender):
        item[gender] = translate(item["orig"], gender) if translate else ""
        if not item[gender]:
            raise RuntimeError("Não consegui traduzir a outra versão desta fala.")
    item.update(quem=gender, fonte=YOU, personagem=str(personagem or "")[:40])
    save(data, cache_dir)
    return item


def redo_page(process, config, out_dir, page):
    """Refaz só uma página do capítulo pronto, com as mesmas opções da tradução."""
    data = load(os.path.join(out_dir, "cache"))
    if not os.path.isdir(data.get("origem") or ""):
        raise RuntimeError("Não achei a pasta com as páginas originais deste capítulo.")
    cfg = dict(config or {}, provider=modo_local.PROVIDER, _so_paginas=[int(page)])
    res = process(data["origem"], config=cfg, **data.get("opcoes") or {})
    if not res:
        raise RuntimeError("A página não pôde ser refeita.")
    if os.path.normcase(os.path.abspath(res["output_dir"])) != os.path.normcase(os.path.abspath(out_dir)):
        raise RuntimeError("A pasta de traduções mudou em Configurações; a página foi salva em " + res["output_dir"])
    return res
