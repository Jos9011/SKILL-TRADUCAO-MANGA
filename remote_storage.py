"""
remote_storage.py - Envio das traduções para um servidor SFTP, como o NebulaFTP (v0.8.10).

O NebulaFTP (github.com/samucamg/NebulaFTP) guarda os arquivos num canal do Telegram e fala SFTP
(porta 2222, login e senha criados no painel web). Aqui o Studio escolhe onde salvar cada capítulo:
  - "pasta":  como sempre (pasta Traduzidos / Google Drive);
  - "nebula": só no SFTP. O capítulo é montado numa pasta local de envio (no Colab, o disco da sessão,
              fora do Drive) e depois enviado. Útil quando o Drive está cheio;
  - "ambos":  salva na pasta e também envia.
Falha no envio nunca derruba a tradução: a cópia local fica guardada e o erro aparece no log.
A senha fica só no config.json (fora do Git) e nunca vai para log nem mensagem de erro.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import posixpath
import stat as stat_mod

DESTINATIONS = ("pasta", "nebula", "ambos")
SEND_MODES = ("ambos", "cbz", "pasta")
DEFAULT_REMOTE_DIR = "/MANGAS [PT-BR]"
STAGING_NAME = "MANGAS [PT-BR] (envio SFTP)"
KNOWN_HOSTS_NAME = ".sftp_known_hosts"


def settings(cfg):
    """Lê do config as opções de destino, com valores padrão seguros."""
    cfg = cfg or {}
    dest = str(cfg.get("save_destination") or "pasta").strip().lower()
    send = str(cfg.get("sftp_send") or "ambos").strip().lower()
    try:
        port = int(cfg.get("sftp_port") or 2222)
    except (TypeError, ValueError):
        port = 2222
    remote = str(cfg.get("sftp_remote_dir") or DEFAULT_REMOTE_DIR).strip().replace("\\", "/") or "/"
    if not remote.startswith("/"):
        remote = "/" + remote
    return {
        "dest": dest if dest in DESTINATIONS else "pasta",
        "host": str(cfg.get("sftp_host") or "").strip(),
        "port": port if 0 < port < 65536 else 2222,
        "user": str(cfg.get("sftp_user") or "").strip(),
        "password": str(cfg.get("sftp_password") or ""),
        "remote_dir": remote.rstrip("/") or "/",
        "send": send if send in SEND_MODES else "ambos",
        "keep_local": cfg.get("sftp_keep_local", True) is not False,
    }


def uses_sftp(cfg):
    return settings(cfg)["dest"] in ("nebula", "ambos")


def staging_dir(data_dir):
    """Pasta local onde o capítulo é montado antes do envio quando o destino é só o SFTP.
    No Colab fica em /content (disco da sessão), nunca no Google Drive."""
    base = "/content" if os.path.isdir("/content") and not os.name == "nt" else data_dir
    return os.path.join(base, STAGING_NAME)


def known_hosts_path(data_dir):
    return os.path.join(data_dir, KNOWN_HOSTS_NAME)


def _paramiko():
    try:
        import paramiko  # noqa: WPS433 (import tardio: só quem usa SFTP precisa da biblioteca)
        return paramiko
    except ImportError:
        raise RuntimeError("Biblioteca 'paramiko' não instalada. Rode: pip install paramiko")


def _friendly_error(e):
    """Mensagem curta em português, sem detalhes que possam conter credenciais."""
    name = type(e).__name__
    if name == "AuthenticationException":
        return "Login ou senha recusados pelo servidor (o NebulaFTP bloqueia 60 s após 5 erros)."
    if name == "BadHostKeyException":
        return ("A identidade do servidor mudou desde a primeira conexão. Se você reinstalou o NebulaFTP, "
                "apague o arquivo .sftp_known_hosts da pasta de dados do Studio e teste de novo.")
    if name in ("NoValidConnectionsError", "ConnectionRefusedError"):
        return "Servidor não respondeu nesse endereço e porta (o NebulaFTP está aberto? porta 2222?)."
    if name in ("timeout", "TimeoutError", "socket.timeout"):
        return "Tempo esgotado ao conectar. No Colab, o endereço 127.0.0.1 é o próprio Colab, não o seu PC."
    if name == "gaierror":
        return "Endereço do servidor não encontrado (confira o host)."
    if isinstance(e, RuntimeError):
        return str(e)
    if isinstance(e, (IOError, OSError)) and getattr(e, "errno", None) is None and e.args:
        return f"Erro do servidor SFTP: {e.args[0]}"
    return f"Erro de conexão SFTP ({name})."


def _trust_on_first_use(paramiko, path):
    """Na primeira conexão guarda a chave do servidor; depois, chave diferente é recusada."""
    class _TOFU(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            client.get_host_keys().add(hostname, key.get_name(), key)
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                client.save_host_keys(path)
            except OSError:
                pass
    return _TOFU()


def connect(s, data_dir, timeout=15):
    """Abre a conexão. Devolve (client, sftp). Levanta exceção em caso de falha."""
    if not s["host"] or not s["user"]:
        raise RuntimeError("Preencha o endereço e o usuário do servidor SFTP em Configurações.")
    paramiko = _paramiko()
    client = paramiko.SSHClient()
    kh = known_hosts_path(data_dir)
    if os.path.isfile(kh):
        client.load_host_keys(kh)
    client.set_missing_host_key_policy(_trust_on_first_use(paramiko, kh))
    client.connect(s["host"], port=s["port"], username=s["user"], password=s["password"],
                   timeout=timeout, banner_timeout=timeout, auth_timeout=timeout,
                   allow_agent=False, look_for_keys=False)
    return client, client.open_sftp()


def ensure_remote_dirs(sftp, path):
    """Cria a pasta remota nível por nível (o NebulaFTP não cria pastas intermediárias)."""
    cur = "/"
    for part in [p for p in path.split("/") if p]:
        cur = posixpath.join(cur, part)
        try:
            if not stat_mod.S_ISDIR(sftp.stat(cur).st_mode):
                raise RuntimeError(f"'{cur}' existe no servidor e não é uma pasta.")
        except FileNotFoundError:
            sftp.mkdir(cur)
        except IOError as e:
            if getattr(e, "errno", None) == 2:
                sftp.mkdir(cur)
            else:
                raise


def _safe_remote_name(name):
    name = str(name or "").replace("/", "_").replace("\\", "_").replace("\x00", "")
    return name if name not in ("", ".", "..") else "manga"


def files_to_send(output_dir, cbz_path, send):
    """Lista (local, nome) do que vai: páginas e leitor.html (sem a pasta cache/) e/ou o CBZ."""
    pages = []
    if send in ("ambos", "pasta") and output_dir and os.path.isdir(output_dir):
        for f in sorted(os.listdir(output_dir)):
            p = os.path.join(output_dir, f)
            if os.path.isfile(p) and (f == "leitor.html" or f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))):
                pages.append(p)
    cbz = cbz_path if send in ("ambos", "cbz") and cbz_path and os.path.isfile(cbz_path) else None
    return pages, cbz


def test_connection(cfg, data_dir):
    s = settings(cfg)
    try:
        client, sftp = connect(s, data_dir)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": _friendly_error(e)}
    try:
        ensure_remote_dirs(sftp, s["remote_dir"])
        n = len(sftp.listdir(s["remote_dir"]))
        return {"ok": True, "msg": f"Conectado. A pasta {s['remote_dir']} tem {n} item(ns)."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": _friendly_error(e)}
    finally:
        client.close()


def publish(cfg, output_dir, cbz_path, data_dir, log=print):
    """Envia o capítulo. Devolve {ok, sent, remote, msg}. Nunca levanta exceção."""
    s = settings(cfg)
    pages, cbz = files_to_send(output_dir, cbz_path, s["send"])
    if not pages and not cbz:
        return {"ok": False, "sent": 0, "remote": None, "msg": "Nada para enviar."}
    folder = _safe_remote_name(os.path.basename(os.path.normpath(output_dir or "manga")))
    remote_folder = posixpath.join(s["remote_dir"], folder)
    log(f"[*] Enviando para o servidor SFTP ({s['host']}:{s['port']}{s['remote_dir']})...")
    sent = 0
    try:
        client, sftp = connect(s, data_dir)
    except Exception as e:  # noqa: BLE001
        msg = _friendly_error(e)
        log(f"[!] Envio SFTP não feito: {msg} A cópia local foi mantida.")
        return {"ok": False, "sent": 0, "remote": None, "msg": msg}
    try:
        ensure_remote_dirs(sftp, s["remote_dir"])
        if pages:
            ensure_remote_dirs(sftp, remote_folder)
            for i, p in enumerate(pages, 1):
                sftp.put(p, posixpath.join(remote_folder, os.path.basename(p)))  # confere o tamanho no fim
                sent += 1
                if i % 10 == 0 or i == len(pages):
                    log(f"[*] SFTP: {i}/{len(pages)} arquivos da pasta enviados.")
        if cbz:
            sftp.put(cbz, posixpath.join(s["remote_dir"], _safe_remote_name(os.path.basename(cbz))))
            sent += 1
            log(f"[*] SFTP: CBZ enviado ({os.path.getsize(cbz) // 1024} KB).")
        log(f"[+] Enviado para o SFTP: {remote_folder if pages else s['remote_dir']}")
        return {"ok": True, "sent": sent, "remote": remote_folder if pages else s["remote_dir"], "msg": "Enviado."}
    except Exception as e:  # noqa: BLE001
        msg = _friendly_error(e)
        log(f"[!] Envio SFTP interrompido após {sent} arquivo(s): {msg} A cópia local foi mantida.")
        return {"ok": False, "sent": sent, "remote": remote_folder, "msg": msg}
    finally:
        client.close()


def remove_local_copy(output_dir, cbz_path, send):
    """Depois de um envio confirmado (destino só SFTP e 'manter cópia' desligado): apaga o que foi
    enviado. A pasta cache/ (OCR e traduções) fica, para retraduzir sem gastar cota."""
    pages, cbz = files_to_send(output_dir, cbz_path, send)
    for p in pages + ([cbz] if cbz else []):
        try:
            os.remove(p)
        except OSError:
            pass


def after_translation(cfg, output_dir, cbz_path, data_dir, log=print):
    """Chamado no fim de process_manga. Devolve o resumo do envio (ou None se o SFTP está desligado)."""
    s = settings(cfg)
    if s["dest"] not in ("nebula", "ambos"):
        return None
    res = publish(cfg, output_dir, cbz_path, data_dir, log=log)
    if res["ok"] and s["dest"] == "nebula" and not s["keep_local"]:
        remove_local_copy(output_dir, cbz_path, s["send"])
        log("[*] Cópia local apagada (já está no servidor). O cache de OCR/tradução foi mantido.")
        res["local_removed"] = True
    return res
