"""
test_ficha_routes.py - Rotas de Revisar falas e Personagens: listar, trocar, salvar e recusar com motivo.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio"))

import escolhas_genero as eg
import ficha_routes
import server

ITEM = {"pagina": 1, "orig": "Thanks!", "base": "Obrigado!", "quem": "M", "fonte": eg.UNKNOWN, "personagem": "",
        "M": "Obrigado!", "F": "Obrigada!"}


class TestFichaRoutes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.raw = os.path.join(self.tmp, "Obra", "Cap 1")
        self.out = os.path.join(self.tmp, "Cap 1 [PT-BR]")
        os.makedirs(self.raw)
        os.makedirs(self.out)
        eg.save({"origem": self.raw, "opcoes": {}, "sugestoes": [["美咲", 4]], "paginas": {"1": "001.jpg"},
                 "falas": {"1:0": dict(ITEM)}}, os.path.join(self.out, "cache"))
        with open(os.path.join(self.out, "001.jpg"), "wb") as f:
            f.write(b"imagem")
        self.client = server.app.test_client()
        p = mock.patch.object(server, "_allowed_roots", return_value=[os.path.realpath(self.tmp)])
        p.start()
        self.addCleanup(p.stop)

    def post(self, url, **body):
        return self.client.post(url, json=dict({"path": self.out}, **body))

    def test_list_and_page(self):
        data = self.client.get("/api/falas_genero", query_string={"path": self.out}).get_json()
        self.assertEqual((data["falas"][0]["id"], data["falas"][0]["revisar"], data["sugestoes"]), ("1:0", True, [["美咲", 4]]))
        res = self.client.get("/api/falas_genero/pagina", query_string={"path": self.out, "pagina": 1})
        self.assertEqual(res.data, b"imagem")
        res.close()
        self.assertEqual(self.client.get("/api/falas_genero/pagina", query_string={"path": self.out, "pagina": "../x"}).status_code, 404)

    def test_click_redoes_that_page(self):
        with mock.patch.object(eg, "redo_page") as redo:
            data = self.post("/api/falas_genero", id="1:0", quem="F").get_json()
        self.assertEqual((data["ok"], data["texto"], redo.call_args.args[-1]), (True, "Obrigada!", 1))
        self.assertEqual(self.post("/api/falas_genero", id="9:9", quem="F").status_code, 404)

    def test_refusals(self):
        self.assertEqual(self.client.get("/api/falas_genero", query_string={"path": "C:/Windows"}).status_code, 403)
        self.assertEqual(self.client.get("/api/falas_genero", query_string={"path": self.raw}).status_code, 404)
        with mock.patch.dict(server.job_state, status="running"):
            self.assertEqual(self.post("/api/falas_genero", id="1:0", quem="F").status_code, 409)
        self.assertEqual(eg.load(os.path.join(self.out, "cache"))["falas"]["1:0"]["quem"], "M")
        with ficha_routes._redo_lock:
            self.assertEqual(self.client.post("/api/start", json={"path": self.raw}).status_code, 409)

    def test_characters_are_saved_in_the_work(self):
        res = self.post("/api/personagens", personagens=[{"original": "Kate", "pt": "Kate", "genero": "F"}, {"original": " "}])
        self.assertEqual([p["genero"] for p in res.get_json()["personagens"]], ["F"])
        data = self.client.get("/api/falas_genero", query_string={"path": self.out}).get_json()
        self.assertEqual(data["personagens"][0]["original"], "Kate")


if __name__ == "__main__":
    unittest.main()
