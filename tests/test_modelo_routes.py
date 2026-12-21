"""
test_modelo_routes.py - Rotas do modo "Sem cota": situação, download com clique e recusa clara ao começar.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio"))

import modelo_local
import server

BASE = {"modelo": "Hy-MT2 7B", "tamanho_gb": 4.6, "ollama": True, "instalado": False, "baixando": False, "pct": 0,
        "erro": "", "ram_livre_gb": 8.0}


class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()

    def with_status(self, **kw):
        return mock.patch.object(modelo_local, "status", return_value=dict(BASE, **kw))

    def test_status(self):
        with self.with_status():
            data = self.client.get("/api/modelo_local/status").get_json()
        self.assertFalse(data["instalado"])
        self.assertEqual(data["ram_minima_gb"], 5.0)

    def test_download_only_when_needed(self):
        with mock.patch.object(modelo_local, "start_download") as dl:
            with self.with_status(ollama=False):
                self.assertEqual(self.client.post("/api/modelo_local/baixar").status_code, 409)
            with self.with_status(instalado=True):
                self.assertTrue(self.client.post("/api/modelo_local/baixar").get_json()["ok"])
            dl.assert_not_called()
            with self.with_status():
                self.assertTrue(self.client.post("/api/modelo_local/baixar").get_json()["ok"])
            dl.assert_called_once()

    def test_start_refuses_with_the_reason(self):
        with tempfile.TemporaryDirectory() as d, self.with_status(ram_livre_gb=2.0), \
                mock.patch.object(server.threading, "Thread") as th:
            res = self.client.post("/api/start", json={"path": d, "provider": "sem_cota"})
            self.assertEqual(res.status_code, 409)
            self.assertIn("Baixe o modelo", res.get_json()["error"])
            th.assert_not_called()
        self.assertNotIn(server.job_state["status"], ("running", "paused"))


if __name__ == "__main__":
    unittest.main()
