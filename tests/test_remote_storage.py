"""Testes do envio para SFTP/NebulaFTP (remote_storage.py, v0.8.10).

Sobe um servidor SFTP de verdade (paramiko) numa thread, com uma pasta temporária como disco e
login por senha, igual ao NebulaFTP. Cobre envio completo, pasta cache/ ignorada, senha errada,
troca de chave do servidor, destino "só SFTP" e as rotas do Studio.
"""
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

try:
    import paramiko
except ImportError:  # pragma: no cover
    paramiko = None

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "studio"))

import remote_storage  # noqa: E402

USER, PASSWORD = "leitor", "senha-forte-123"


if paramiko:
    class _Server(paramiko.ServerInterface):
        def check_auth_password(self, username, password):
            ok = (username, password) == (USER, PASSWORD)
            return paramiko.AUTH_SUCCESSFUL if ok else paramiko.AUTH_FAILED

        def get_allowed_auths(self, username):
            return "password"

        def check_channel_request(self, kind, chanid):
            return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    class _Handle(paramiko.SFTPHandle):
        def stat(self):
            return paramiko.SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))

    class _SFTP(paramiko.SFTPServerInterface):
        ROOT = None

        def _real(self, path):
            return os.path.join(self.ROOT, self.canonicalize(path).lstrip("/"))

        def stat(self, path):
            try:
                return paramiko.SFTPAttributes.from_stat(os.stat(self._real(path)))
            except OSError as e:
                return paramiko.SFTPServer.convert_errno(e.errno)

        lstat = stat

        def list_folder(self, path):
            try:
                out = []
                for f in os.listdir(self._real(path)):
                    a = paramiko.SFTPAttributes.from_stat(os.stat(os.path.join(self._real(path), f)))
                    a.filename = f
                    out.append(a)
                return out
            except OSError as e:
                return paramiko.SFTPServer.convert_errno(e.errno)

        def mkdir(self, path, attr):
            p = self._real(path)
            if not os.path.isdir(os.path.dirname(p)):  # como o NebulaFTP: sem pastas intermediárias
                return paramiko.SFTP_NO_SUCH_FILE
            try:
                os.mkdir(p)
            except OSError as e:
                return paramiko.SFTPServer.convert_errno(e.errno)
            return paramiko.SFTP_OK

        def open(self, path, flags, attr):
            p = self._real(path)
            try:
                f = open(p, "wb" if flags & os.O_WRONLY else "rb")
            except OSError as e:
                return paramiko.SFTPServer.convert_errno(e.errno)
            h = _Handle(flags)
            h.filename = p
            h.readfile = f
            h.writefile = f
            return h


def _start_server(root, host_key):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(5)
    _SFTP.ROOT = root

    def serve():
        while True:
            try:
                conn, _ = sock.accept()
            except OSError:
                return
            t = paramiko.Transport(conn)
            t.add_server_key(host_key)
            t.set_subsystem_handler("sftp", paramiko.SFTPServer, _SFTP)
            try:
                t.start_server(server=_Server())
            except Exception:
                continue
    threading.Thread(target=serve, daemon=True).start()
    return sock


@unittest.skipUnless(paramiko, "paramiko não instalado")
class SftpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.remote_root = os.path.join(self.tmp, "remoto")
        self.data = os.path.join(self.tmp, "dados")
        os.makedirs(self.remote_root)
        os.makedirs(self.data)
        self.sock = _start_server(self.remote_root, paramiko.Ed25519Key.from_private_key_file(self._keyfile()))
        self.port = self.sock.getsockname()[1]
        self.out = os.path.join(self.tmp, "local", "Obra Ch.1 [PT-BR]")
        os.makedirs(os.path.join(self.out, "cache"))
        for f, data in (("001.jpg", b"a" * 3000), ("002.jpg", b"b" * 5000), ("leitor.html", b"<html>")):
            with open(os.path.join(self.out, f), "wb") as fh:
                fh.write(data)
        with open(os.path.join(self.out, "cache", "translation_cache.json"), "w") as fh:
            fh.write("{}")
        self.cbz = self.out + ".cbz"
        with open(self.cbz, "wb") as fh:
            fh.write(b"PK" + b"z" * 4000)

    def _keyfile(self):
        # Chave ed25519 do servidor de teste (o NebulaFTP também usa ssh-ed25519)
        path = os.path.join(self.tmp, "host_ed25519")
        if not os.path.exists(path):
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import ed25519
            k = ed25519.Ed25519PrivateKey.generate()
            with open(path, "wb") as fh:
                fh.write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                         serialization.NoEncryption()))
        return path

    def tearDown(self):
        self.sock.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cfg(self, **kw):
        c = {"save_destination": "ambos", "sftp_host": "127.0.0.1", "sftp_port": self.port,
             "sftp_user": USER, "sftp_password": PASSWORD, "sftp_remote_dir": "/MANGAS [PT-BR]/Obra"}
        c.update(kw)
        return c


class TestPublish(SftpCase):
    def test_full_upload_skips_cache_and_creates_nested_dirs(self):
        logs = []
        res = remote_storage.publish(self.cfg(), self.out, self.cbz, self.data, log=logs.append)
        self.assertTrue(res["ok"], res)
        remote = os.path.join(self.remote_root, "MANGAS [PT-BR]", "Obra")
        self.assertEqual(sorted(os.listdir(os.path.join(remote, "Obra Ch.1 [PT-BR]"))),
                         ["001.jpg", "002.jpg", "leitor.html"])
        self.assertTrue(os.path.isfile(os.path.join(remote, "Obra Ch.1 [PT-BR].cbz")))
        self.assertEqual(os.path.getsize(os.path.join(remote, "Obra Ch.1 [PT-BR]", "002.jpg")), 5000)
        self.assertEqual(res["sent"], 4)
        self.assertNotIn(PASSWORD, "\n".join(logs))
        # Segunda vez: pastas já existem e os arquivos são substituídos
        self.assertTrue(remote_storage.publish(self.cfg(), self.out, self.cbz, self.data, log=lambda m: None)["ok"])

    def test_send_only_cbz(self):
        res = remote_storage.publish(self.cfg(sftp_send="cbz"), self.out, self.cbz, self.data, log=lambda m: None)
        self.assertTrue(res["ok"])
        remote = os.path.join(self.remote_root, "MANGAS [PT-BR]", "Obra")
        self.assertEqual(os.listdir(remote), ["Obra Ch.1 [PT-BR].cbz"])

    def test_wrong_password(self):
        logs = []
        res = remote_storage.publish(self.cfg(sftp_password="errada"), self.out, self.cbz, self.data, log=logs.append)
        self.assertFalse(res["ok"])
        self.assertIn("senha", res["msg"].lower())
        self.assertNotIn("errada", "\n".join(logs) + res["msg"])

    def test_host_key_change_refused(self):
        self.assertTrue(remote_storage.test_connection(self.cfg(), self.data)["ok"])
        self.assertTrue(os.path.isfile(remote_storage.known_hosts_path(self.data)))
        # Outro servidor com chave nova; o known_hosts diz que nesse endereço a chave era a antiga
        self.sock.close()
        os.remove(os.path.join(self.tmp, "host_ed25519"))
        self.sock = _start_server(self.remote_root, paramiko.Ed25519Key.from_private_key_file(self._keyfile()))
        kh = remote_storage.known_hosts_path(self.data)
        with open(kh) as fh:
            first = fh.read().splitlines()[0]
        with open(kh, "w") as fh:
            fh.write(first.replace(f"[127.0.0.1]:{self.port}", f"[127.0.0.1]:{self.sock.getsockname()[1]}") + "\n")
        res = remote_storage.test_connection(self.cfg(sftp_port=self.sock.getsockname()[1]), self.data)
        self.assertFalse(res["ok"])
        self.assertIn("identidade", res["msg"])

    def test_server_offline(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        free_port = s.getsockname()[1]
        s.close()
        res = remote_storage.test_connection(self.cfg(sftp_port=free_port), self.data)
        self.assertFalse(res["ok"])

    def test_after_translation_nebula_only_removes_local_but_keeps_cache(self):
        res = remote_storage.after_translation(self.cfg(save_destination="nebula", sftp_keep_local=False),
                                               self.out, self.cbz, self.data, log=lambda m: None)
        self.assertTrue(res["ok"] and res.get("local_removed"))
        self.assertEqual(os.listdir(self.out), ["cache"])
        self.assertFalse(os.path.exists(self.cbz))

    def test_after_translation_keeps_local_on_failure(self):
        res = remote_storage.after_translation(
            self.cfg(save_destination="nebula", sftp_keep_local=False, sftp_password="x"),
            self.out, self.cbz, self.data, log=lambda m: None)
        self.assertFalse(res["ok"])
        self.assertTrue(os.path.isfile(os.path.join(self.out, "001.jpg")))
        self.assertTrue(os.path.isfile(self.cbz))

    def test_disabled_destination_does_nothing(self):
        self.assertIsNone(remote_storage.after_translation({"save_destination": "pasta"}, self.out, self.cbz,
                                                           self.data))


class TestSettings(unittest.TestCase):
    def test_defaults_and_sanitizing(self):
        s = remote_storage.settings({"sftp_port": "abc", "save_destination": "x", "sftp_remote_dir": "MANGAS\\PT"})
        self.assertEqual((s["port"], s["dest"], s["remote_dir"], s["send"]), (2222, "pasta", "/MANGAS/PT", "ambos"))
        self.assertTrue(s["keep_local"])

    def test_staging_never_on_drive(self):
        self.assertNotIn("drive", remote_storage.staging_dir("/x/dados").lower())


@unittest.skipUnless(paramiko, "paramiko não instalado")
class TestRoutes(SftpCase):
    @classmethod
    def setUpClass(cls):
        import importlib
        os.environ.pop("MANGA_STUDIO_TOKEN", None)
        cls.server = importlib.import_module("server")

    def test_test_route_and_upload_route(self):
        client = self.server.app.test_client()
        kh = remote_storage.known_hosts_path(self.data)  # não grava na pasta de dados real
        with mock.patch.object(remote_storage, "known_hosts_path", lambda _d: kh), \
                mock.patch.object(self.server.auto_translate, "load_config", return_value=self.cfg()), \
                mock.patch.object(self.server, "_allowed_roots", lambda: [os.path.realpath(os.path.dirname(self.out))]):
            r = client.post("/api/sftp/test", json={"sftp_password": ""})
            self.assertTrue(r.get_json()["ok"], r.get_json())
            self.assertNotIn(PASSWORD, r.get_data(as_text=True))
            r = client.post("/api/sftp/upload", json={"path": self.out})
            self.assertEqual(r.status_code, 200, r.get_json())
            r = client.post("/api/sftp/upload", json={"path": self.tmp})
            self.assertEqual(r.status_code, 403)
            r = client.post("/api/sftp/test", json={}, headers={"Origin": "https://evil.example"})
            self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
