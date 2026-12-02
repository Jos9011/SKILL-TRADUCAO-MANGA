"""
security_guard.py - Regras de segurança do servidor local (v0.8.9, auditoria de segurança).

Até a v0.8.8, no modo PC (sem MANGA_STUDIO_TOKEN) o servidor confiava só no endereço 127.0.0.1.
Qualquer site aberto no navegador conseguia mandar pedidos para http://127.0.0.1:5050 (CSRF) ou,
trocando o DNS do próprio domínio para 127.0.0.1 (DNS rebinding), ler /api/config com as chaves.
Aqui ficam as checagens que o server.py usa: Host local, origem do pedido, nomes de upload,
arquivos de mangá que podem ser servidos e extraídos.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import re
import zipfile

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")
_BAD_NAME_CHARS = re.compile(r'[\\/*?:"<>|\x00-\x1f]')


def host_name(host_header):
    """Nome do Host sem a porta ("[::1]:5050" -> "::1", "localhost:5050" -> "localhost")."""
    h = str(host_header or "").strip().lower()
    if h.startswith("["):
        return h[1:h.find("]")] if "]" in h else h[1:]
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


def is_local_host(host_header):
    """O Host do pedido é o próprio computador? Um domínio que aponta para 127.0.0.1 (rebinding) não é."""
    return host_name(host_header) in LOCAL_HOSTS


def same_site_ok(method, headers, host_header):
    """Pedido que altera dados precisa vir da própria página do Studio.
    Navegadores mandam Sec-Fetch-Site e/ou Origin; ferramentas locais (curl, testes) não mandam nenhum."""
    if str(method or "").upper() in SAFE_METHODS:
        return True
    sfs = headers.get("Sec-Fetch-Site")
    if sfs is not None and sfs.lower() not in ("same-origin", "none"):
        return False
    origin = headers.get("Origin")
    if origin is not None:
        o = origin.strip().lower()
        if o in ("null", ""):
            return False
        o_host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", o).split("/", 1)[0]
        if o_host != str(host_header or "").strip().lower():
            return False
    return True


def local_request_problem(method, headers, host_header):
    """None se o pedido local é legítimo; senão, o motivo (para a resposta 403)."""
    if not is_local_host(host_header):
        return "Endereço não reconhecido: abra o Studio por http://127.0.0.1:5050."
    if not same_site_ok(method, headers, host_header):
        return "Pedido vindo de outro site bloqueado."
    return None


def safe_child_dir(root, name, default="Manga_Upload"):
    """Pasta `name` DIRETAMENTE dentro de `root`. Nomes vazios, só com pontos ('..') ou com barras
    viram `default`; se ainda assim o caminho final sair de `root`, levanta ValueError."""
    clean = _BAD_NAME_CHARS.sub("", str(name or "")).strip()
    if not clean or set(clean) <= {".", " "}:
        clean = default
    root_real = os.path.realpath(root)
    target = os.path.realpath(os.path.join(root_real, clean))
    if os.path.dirname(target) != root_real:
        raise ValueError("Nome de envio inválido.")
    return target, clean


def is_image_name(name):
    return str(name or "").lower().endswith(IMAGE_EXT)


def extract_images_only(zip_path, target_dir):
    """Extrai do ZIP/CBZ só as imagens. HTML, SVG, scripts, JSON de glossário etc. de um arquivo
    baixado nunca chegam à pasta servida pelo leitor (antes um leitor.html do arquivo rodava no Studio).
    A proteção do zipfile contra '..' e caminhos absolutos continua valendo em cada membro."""
    count = 0
    with zipfile.ZipFile(zip_path, "r") as z:
        for info in z.infolist():
            if info.is_dir() or not is_image_name(info.filename):
                continue
            z.extract(info, target_dir)
            count += 1
    return count


def reader_file_allowed(filename):
    """O leitor só serve o leitor.html gerado pelo próprio Studio e imagens."""
    f = str(filename or "")
    return f == "leitor.html" or is_image_name(f)


def split_archive_path(path):
    """'arquivo.cbz::interna.png' -> ('arquivo.cbz', 'interna.png'); sem '::' -> (path, None).
    O nome interno não pode ser absoluto nem conter '..'."""
    arc, sep, inner = str(path or "").partition("::")
    if not sep:
        return arc, None
    parts = inner.replace("\\", "/").split("/")
    if inner.startswith(("/", "\\")) or ".." in parts:
        raise ValueError("Nome interno inválido.")
    return arc, inner


def mask_key(key):
    k = str(key or "")
    return k[:8] + "..." + k[-4:] if len(k) > 12 else "***"
