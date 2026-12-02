"""Testes de regressão da v0.8.9 (auditoria de segurança).

Cobrem: Host e origem no modo PC, upload com nome '..', CBZ com HTML/SVG, leitor sempre gerado,
open_reader/open_folder/open_cbz fora das pastas, miniatura com '::/../..', chave mascarada em
/api/status e o escape de nomes usado nos cards (core.js, via node quando disponível).
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "studio"))

import security_guard  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def make_zip(members):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    b.seek(0)
    return b


class TestGuardUnits(unittest.TestCase):
    def test_host_names(self):
        self.assertTrue(security_guard.is_local_host("127.0.0.1:5050"))
        self.assertTrue(security_guard.is_local_host("localhost"))
        self.assertTrue(security_guard.is_local_host("[::1]:5050"))
        self.assertFalse(security_guard.is_local_host("evil.example.com:5050"))
        self.assertFalse(security_guard.is_local_host("127.0.0.1.nip.io:5050"))
        self.assertFalse(security_guard.is_local_host(""))

    def test_same_site(self):
        ok = security_guard.same_site_ok
        h = "127.0.0.1:5050"
        self.assertTrue(ok("GET", {"Origin": "https://evil.com"}, h))  # leitura não altera nada
        self.assertTrue(ok("POST", {}, h))  # curl / ferramentas locais
        self.assertTrue(ok("POST", {"Origin": "http://127.0.0.1:5050", "Sec-Fetch-Site": "same-origin"}, h))
        self.assertFalse(ok("POST", {"Origin": "https://evil.com"}, h))
        self.assertFalse(ok("POST", {"Origin": "null"}, h))
        self.assertFalse(ok("POST", {"Sec-Fetch-Site": "cross-site"}, h))
        self.assertFalse(ok("POST", {"Origin": "http://127.0.0.1:9999"}, h))

    def test_safe_child_dir(self):
        tmp = tempfile.mkdtemp()
        try:
            for bad in ("..", ". .", "...", "", "../..", "..\\..", "/etc"):
                target, _ = security_guard.safe_child_dir(tmp, bad)
                self.assertEqual(os.path.dirname(target), os.path.realpath(tmp), bad)
            target, clean = security_guard.safe_child_dir(tmp, "Cap 01")
            self.assertEqual(clean, "Cap 01")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_split_archive_path(self):
        self.assertEqual(security_guard.split_archive_path("a.cbz::p/1.png"), ("a.cbz", "p/1.png"))
        self.assertEqual(security_guard.split_archive_path("a.png"), ("a.png", None))
        for bad in ("x.pdf::/../../MANGAS", "x.cbz::../a.png", "x.cbz::/etc/passwd"):
            with self.assertRaises(ValueError):
                security_guard.split_archive_path(bad)

    def test_reader_files(self):
        self.assertTrue(security_guard.reader_file_allowed("leitor.html"))
        self.assertTrue(security_guard.reader_file_allowed("001.PNG"))
        for bad in ("x.svg", "x.html", "a.js", "glossary.json", "sub/leitor.html"):
            self.assertFalse(security_guard.reader_file_allowed(bad), bad)

    def test_mask_key(self):
        self.assertEqual(security_guard.mask_key("gsk_1234567890abcdefWXYZ"), "gsk_1234...WXYZ")
        self.assertEqual(security_guard.mask_key("curta"), "***")


class ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib
        os.environ.pop("MANGA_STUDIO_TOKEN", None)
        cls.server = importlib.import_module("server")

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.uploads = os.path.join(self.tmp, "uploads")
        os.makedirs(self.uploads)
        self.outside = os.path.join(self.tmp, "fora")
        os.makedirs(self.outside)
        self.client = self.server.app.test_client()
        self.patches = [
            mock.patch.object(self.server, "UPLOAD_DIR", self.uploads),
            mock.patch.object(self.server, "_allowed_roots", lambda: [os.path.realpath(self.uploads)]),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestLocalGate(ServerCase):
    def test_foreign_host_blocked(self):
        r = self.client.get("/api/config", headers={"Host": "rebind.example.com:5050"})
        self.assertEqual(r.status_code, 403)
        r = self.client.get("/api/status", headers={"Host": "rebind.example.com"})
        self.assertEqual(r.status_code, 403)

    def test_cross_site_post_blocked(self):
        with mock.patch.object(self.server.threading, "Timer") as timer:
            r = self.client.post("/api/shutdown", headers={"Origin": "https://evil.example"})
            self.assertEqual(r.status_code, 403)
            r = self.client.post("/api/shutdown", headers={"Sec-Fetch-Site": "cross-site"})
            self.assertEqual(r.status_code, 403)
            timer.assert_not_called()
        r = self.client.post("/api/upload", data={"files[]": (io.BytesIO(PNG), "a.png"), "folder_name": "x"},
                             content_type="multipart/form-data", headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(os.path.exists(os.path.join(self.uploads, "x")))

    def test_same_origin_post_allowed(self):
        r = self.client.post("/api/upload", data={"files[]": (io.BytesIO(PNG), "a.png"), "folder_name": "x"},
                             content_type="multipart/form-data",
                             headers={"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(os.path.isfile(os.path.join(self.uploads, "x", "a.png")))


class TestUploadAndArchive(ServerCase):
    def test_zip_named_dotdot_stays_inside(self):
        for fname in ("..", ".. .zip", "../../x.cbz"):
            z = make_zip({"config.json": "{}", "planted.py": "print(1)", "001.png": PNG})
            r = self.client.post("/api/upload", data={"zip_file": (z, fname)}, content_type="multipart/form-data")
            self.assertEqual(r.status_code, 200, (fname, r.data))
            path = os.path.realpath(r.get_json()["path"])
            self.assertEqual(os.path.dirname(path), os.path.realpath(self.uploads), fname)
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "planted.py")))
            self.assertFalse(os.path.exists(os.path.join(path, "planted.py")))
            self.assertFalse(os.path.exists(os.path.join(path, "config.json")))

    def test_folder_named_dotdot_stays_inside(self):
        r = self.client.post("/api/upload", data={"files[]": (io.BytesIO(PNG), "evil.png"), "folder_name": ".."},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil.png")))
        self.assertEqual(os.path.dirname(os.path.realpath(r.get_json()["path"])), os.path.realpath(self.uploads))

    def test_cbz_html_and_svg_not_extracted_and_reader_regenerated(self):
        evil = "<!-- manga-studio-reader-v2 --><script>fetch('/api/config')</script>"
        z = make_zip({"cap/leitor.html": evil, "cap/x.svg": "<svg onload='alert(1)'/>", "cap/001.png": PNG})
        r = self.client.post("/api/upload", data={"zip_file": (z, "Cap1.cbz")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200, r.data)
        folder = r.get_json()["path"]
        self.assertEqual(sorted(os.listdir(folder)), ["001.png"])

        # Mesmo se um leitor.html malicioso existir na pasta, /read gera um novo
        with open(os.path.join(folder, "leitor.html"), "w", encoding="utf-8") as f:
            f.write(evil)
        with open(os.path.join(folder, "x.svg"), "w", encoding="utf-8") as f:
            f.write("<svg/>")
        r = self.client.post("/api/open_reader", json={"path": folder})
        self.assertEqual(r.status_code, 200, r.data)
        m_id = r.get_json()["id"]
        page = self.client.get(f"/read/{m_id}/")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b"fetch('/api/config')", page.data)
        self.assertEqual(page.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(self.client.get(f"/read/{m_id}/x.svg").status_code, 404)
        img = self.client.get(f"/read/{m_id}/001.png")
        self.assertEqual(img.status_code, 200)
        self.assertIn("sandbox", img.headers.get("Content-Security-Policy", ""))

    def test_reader_without_images_never_serves_old_file(self):
        folder = os.path.join(self.uploads, "vazio")
        os.makedirs(folder)
        with open(os.path.join(folder, "leitor.html"), "w", encoding="utf-8") as f:
            f.write("<script>x</script>")
        m_id = self.client.post("/api/open_reader", json={"path": folder}).get_json()["id"]
        self.assertEqual(self.client.get(f"/read/{m_id}/").status_code, 404)


class TestPathChecks(ServerCase):
    def test_open_reader_outside_roots(self):
        r = self.client.post("/api/open_reader", json={"path": self.outside})
        self.assertEqual(r.status_code, 403)

    def test_open_folder_and_cbz_outside_roots(self):
        bat = os.path.join(self.outside, "x.bat")
        open(bat, "w").close()
        with mock.patch.object(self.server.os, "startfile", create=True) as sf:
            self.assertNotEqual(self.client.post("/api/open_folder", json={"path": self.outside}).status_code, 200)
            self.assertNotEqual(self.client.post("/api/open_cbz", json={"path": bat}).status_code, 200)
            inside_bat = os.path.join(self.uploads, "y.bat")
            open(inside_bat, "w").close()
            self.assertNotEqual(self.client.post("/api/open_cbz", json={"path": inside_bat}).status_code, 200)
            sf.assert_not_called()

    def test_thumb_dotdot_inner_rejected(self):
        pdf = os.path.join(self.outside, "segredo.pdf")
        open(pdf, "wb").close()
        r = self.client.get("/api/thumb", query_string={"path": pdf + "::/../../uploads"})
        self.assertEqual(r.status_code, 400)
        with mock.patch.object(self.server, "ACCESS_TOKEN", "tok"):
            r = self.client.get("/api/thumb", query_string={"path": pdf + "::page0", "token": "tok"})
            self.assertEqual(r.status_code, 403)


class TestStatusKeyMasked(ServerCase):
    def test_check_single_groq_key_masks(self):
        key = "gsk_SECRETSECRETSECRET1234"
        with mock.patch.object(self.server.urllib.request, "urlopen", side_effect=OSError("sem rede")):
            res = self.server.check_single_groq_key(0, key, ["openai/gpt-oss-20b"])
        self.assertNotIn(key, json.dumps(res, default=str))
        self.assertEqual(res["key"], "gsk_SECR...1234")


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class TestEscapeQuotesJs(unittest.TestCase):
    def test_name_cannot_break_onclick(self):
        core = os.path.join(ROOT, "studio", "static", "js", "core.js")
        src = open(core, encoding="utf-8").read()
        start = src.index("function escapeHtml")
        end = src.index("// PWA")
        script = src[start:end] + r"""
const he = s => s.replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const names = ["Ch2&#39;);window.PWNED=1;(&#39;.cbz", "a'b\\c", 'x"onmouseover="alert(1)', "l1\nl2 "];
const out = [];
for (const n of names) {
  const attr = escapeQuotes(n);
  if (/["<>]/.test(attr)) throw new Error('caractere cru no atributo: ' + attr);
  const decoded = he(attr);               // o que o navegador entrega ao JS
  const got = eval("'" + decoded + "'");  // string do onclick
  out.push(got === n);
}
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.strip()), [True, True, True, True])


if __name__ == "__main__":
    unittest.main()
