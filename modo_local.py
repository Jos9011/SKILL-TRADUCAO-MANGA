"""
modo_local.py - Modo "Sem cota": traduz no próprio PC e proíbe qualquer pedido às IAs de nuvem.

Duas proteções juntas: a configuração usada no capítulo perde as chaves (sanitize) e as funções que falam
com Groq, OpenRouter e Gemini recusam o pedido enquanto a trava estiver ligada (guard). Se alguma etapa
nova esquecer do modo, ela falha com aviso em vez de gastar crédito.
Só uma tradução roda por vez (job_lock no server.py), então a trava vale para o processo inteiro, inclusive
para as threads que a tradução abre.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import contextlib
import os
import threading

PROVIDER = "sem_cota"
MARK_FILE = "sem_cota.flag"
CLOUD_KEYS = {"groq_api_key": "", "groq_api_keys": [], "openrouter_api_key": "", "openrouter_api_keys": [],
              "gemini_api_key": "", "gemini_api_keys": []}

_lock = threading.Lock()
_stack = []  # um item por only_local() aberto: True se o Google pode ser usado como reserva


class NuvemBloqueada(RuntimeError):
    """Alguma etapa tentou usar IA de nuvem no modo Sem cota."""


def is_on(cfg):
    return str((cfg or {}).get("provider") or "").strip().lower() == PROVIDER


def sanitize(cfg):
    """Cópia da configuração sem nenhuma chave de nuvem."""
    out = dict(cfg or {})
    for key, empty in CLOUD_KEYS.items():
        out[key] = type(empty)()
    out["gemini_chapter"] = False
    return out


@contextlib.contextmanager
def only_local(allow_google=True):
    with _lock:
        _stack.append(bool(allow_google))
    try:
        yield
    finally:
        with _lock:
            _stack.pop()


def active():
    return bool(_stack)


def guard(name):
    if _stack:
        raise NuvemBloqueada(f"Modo Sem cota: pedido para {name} bloqueado.")


def google_allowed():
    return all(_stack)


def mark(cache_dir, on):
    """Lembra no cache do capítulo se ele foi feito Sem cota ("Avaliar tradução" refaz do mesmo jeito)."""
    path = os.path.join(cache_dir, MARK_FILE)
    try:
        if on:
            with open(path, "w", encoding="utf-8") as f:
                f.write("1")
        elif os.path.exists(path):
            os.remove(path)
    except OSError as e:
        print(f"[!] [Sem cota] Não foi possível gravar a marca do capítulo: {e}")


def marked(cache_dir):
    return os.path.exists(os.path.join(cache_dir, MARK_FILE))
