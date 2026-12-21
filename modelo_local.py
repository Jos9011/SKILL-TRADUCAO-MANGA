"""
modelo_local.py - O modelo Hy-MT2 7B do modo "Sem cota": está instalado? cabe na memória? onde roda melhor?

- status/check_ready: avisam ANTES de começar (Ollama desligado, modelo ausente, pouca RAM).
- start_download: baixa pelo Ollama só quando o usuário clica, com andamento.
- best_options: mede placa de vídeo e processador uma vez e guarda o mais rápido. Em placas AMD de 6 GB
  (Vulkan) o processador pode ganhar com folga: na RX 5600 XT foram 32 contra 12 tokens/s num modelo menor.
Usa "modelo_local_host" e não "ollama_host", que pode apontar para o Colab.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import os
import threading
import urllib.request

import ollama_client

MODEL = "hf.co/unsloth/Hy-MT2-7B-GGUF:Q4_K_M"
MODEL_LABEL = "Hy-MT2 7B"
DOWNLOAD_GB = 4.6
MIN_FREE_RAM_GB = 5.0
DEFAULT_HOST = "http://127.0.0.1:11434"
CPU_ONLY = {"num_gpu": 0}
CHOICE_FILE = "modelo_local.json"

_lock = threading.Lock()
_download = {"baixando": False, "pct": 0, "erro": ""}


def host_from(cfg):
    return str((cfg or {}).get("modelo_local_host") or DEFAULT_HOST).strip().rstrip("/")


def _is_this_pc(host):
    return any(h in host for h in ("127.0.0.1", "localhost", "[::1]"))


def _post(host, path, payload, timeout):
    req = urllib.request.Request(f"{host}{path}", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def generate(host, prompt, options, stop, keep_alive="30m", timeout=240):
    """Pedido direto (raw): o molde de conversa que o Ollama deduz para o Hy-MT2 pode descartar a fala."""
    payload = {"model": MODEL, "prompt": prompt, "raw": True, "stream": False, "keep_alive": keep_alive,
               "options": dict(options, stop=stop)}
    with _post(host, "/api/generate", payload, timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("error"):
        raise RuntimeError(f"Ollama: {data['error']}")
    return data


def free_ram_gb():
    try:
        import psutil
        return round(psutil.virtual_memory().available / 1024 ** 3, 1)
    except Exception:
        return None


def is_loaded(host):
    try:
        with urllib.request.urlopen(f"{host}/api/ps", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False
    return any(MODEL.lower() == str(m.get("name", "")).lower() for m in data.get("models") or [])


def status(cfg):
    """Situação para a tela Traduzir."""
    host = host_from(cfg)
    out = {"modelo": MODEL_LABEL, "tamanho_gb": DOWNLOAD_GB, "ollama": False, "instalado": False,
           "ram_livre_gb": free_ram_gb() if _is_this_pc(host) else None}
    with _lock:
        out.update(_download)
    try:
        models = ollama_client.list_models(host, timeout=3)
    except Exception:
        return out
    out["ollama"] = True
    out["instalado"] = any(MODEL.lower() == m.lower() for m in models)
    return out


def check_ready(cfg, data_dir=None):
    """(pode começar?, mensagem para o usuário)."""
    st = status(cfg)
    if not st["ollama"]:
        return False, "O modo Sem cota precisa do Ollama ligado. Abra o Ollama e tente de novo."
    if not st["instalado"]:
        if st["baixando"]:
            return False, f"O modelo {MODEL_LABEL} ainda está baixando ({st['pct']}%)."
        return False, f"Baixe o modelo {MODEL_LABEL} ({DOWNLOAD_GB} GB) na tela Traduzir antes de usar o modo Sem cota."
    ram = st["ram_livre_gb"]
    uses_ram = data_dir is None or saved_choice(data_dir) in (None, CPU_ONLY)
    if ram is not None and uses_ram and ram < MIN_FREE_RAM_GB and not is_loaded(host_from(cfg)):
        return False, (f"Pouca memória livre: {ram} GB. O modo Sem cota precisa de cerca de {MIN_FREE_RAM_GB:.0f} GB. "
                       "Feche programas pesados (navegador, jogos) e tente de novo.")
    return True, ""


# --- Download ----------------------------------------------------------------
def _set_download(**kw):
    with _lock:
        _download.update(kw)


def _pull(host):
    try:
        biggest = 0
        with _post(host, "/api/pull", {"model": MODEL, "stream": True}, 600) as resp:
            for raw in resp:
                if not raw.strip():
                    continue
                item = json.loads(raw)
                if item.get("error"):
                    raise RuntimeError(item["error"])
                total = item.get("total") or 0
                if total and total >= biggest:  # o arquivo grande é o modelo; os outros são minúsculos
                    biggest = total
                    _set_download(pct=min(100, int(100 * (item.get("completed") or 0) / total)))
        _set_download(baixando=False, pct=100)
    except Exception as e:
        _set_download(baixando=False, erro=f"O download parou: {e}")


def start_download(cfg):
    """Começa a baixar em segundo plano. False se já houver um download em andamento."""
    with _lock:
        if _download["baixando"]:
            return False
        _download.update(baixando=True, pct=0, erro="")
    threading.Thread(target=_pull, args=(host_from(cfg),), daemon=True).start()
    return True


# --- Placa de vídeo ou processador ---------------------------------------------
def saved_choice(data_dir):
    """Opções guardadas ({} = placa, {"num_gpu": 0} = processador) ou None se ainda não mediu."""
    try:
        with open(os.path.join(data_dir, CHOICE_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("modelo") == MODEL:
            return dict(CPU_ONLY) if data.get("usar") == "processador" else {}
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _speed(host, options, prompt, stop):
    data = generate(host, prompt, dict(options, num_ctx=4096, num_predict=32, temperature=0), stop)
    secs = (data.get("eval_duration") or 0) / 1e9
    return round((data.get("eval_count") or 0) / secs, 1) if secs else 0.0


def best_options(cfg, data_dir, prompt, stop):
    """Mede uma vez e guarda. Se a placa falhar (memória de vídeo curta), fica no processador."""
    saved = saved_choice(data_dir)
    if saved is not None:
        return saved
    host = host_from(cfg)
    print(f"[*] [Sem cota] Primeira vez: medindo se o {MODEL_LABEL} roda melhor na placa ou no processador...")
    cpu = _speed(host, CPU_ONLY, prompt, stop)
    try:
        gpu = _speed(host, {}, prompt, stop)
    except Exception as e:
        print(f"[*] [Sem cota] Placa de vídeo não serviu para este modelo ({e}).")
        gpu = 0.0
    use = "placa" if gpu > cpu else "processador"
    print(f"[+] [Sem cota] Processador: {cpu} tokens/s | placa: {gpu} tokens/s -> usando {use}.")
    try:
        with open(os.path.join(data_dir, CHOICE_FILE), "w", encoding="utf-8") as f:
            json.dump({"modelo": MODEL, "usar": use, "processador_tok_s": cpu, "placa_tok_s": gpu}, f, indent=2)
    except OSError as e:
        print(f"[!] [Sem cota] Não foi possível guardar a medição: {e}")
    return {} if use == "placa" else dict(CPU_ONLY)


def unload(cfg):
    """Tira o modelo da memória no fim do capítulo."""
    try:
        with _post(host_from(cfg), "/api/generate", {"model": MODEL, "keep_alive": 0}, 15) as resp:
            resp.read()
    except Exception:
        pass
