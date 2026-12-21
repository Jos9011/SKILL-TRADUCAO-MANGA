"""
test_modelo_local.py - Avisos antes de começar, download com andamento e escolha placa x processador.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import io
import json
import tempfile
import unittest
from unittest import mock

import modelo_local as ml
import ollama_client


class TestReady(unittest.TestCase):
    def ready(self, models=None, ram=8.0, loaded=False, offline=False, **kw):
        listing = mock.patch.object(ollama_client, "list_models", return_value=models or [],
                                    side_effect=OSError("recusado") if offline else None)
        with listing, mock.patch.object(ml, "free_ram_gb", return_value=ram), \
                mock.patch.object(ml, "is_loaded", return_value=loaded):
            return ml.check_ready({}, **kw)

    def test_each_problem_has_its_own_message(self):
        ok, msg = self.ready(offline=True)
        self.assertFalse(ok)
        self.assertIn("Ollama ligado", msg)
        ok, msg = self.ready(models=["gemma3:4b"])
        self.assertFalse(ok)
        self.assertIn("Baixe o modelo", msg)
        ok, msg = self.ready(models=[ml.MODEL], ram=3.2)
        self.assertFalse(ok)
        self.assertIn("3.2 GB", msg)

    def test_ready(self):
        self.assertEqual(self.ready(models=[ml.MODEL]), (True, ""))

    def test_memory_does_not_matter_when_already_loaded_or_on_the_card(self):
        self.assertTrue(self.ready(models=[ml.MODEL], ram=1.0, loaded=True)[0])
        with mock.patch.object(ml, "saved_choice", return_value={}):
            self.assertTrue(self.ready(models=[ml.MODEL], ram=1.0, data_dir="x")[0])

    def test_does_not_use_the_colab_address(self):
        self.assertEqual(ml.host_from({"ollama_host": "https://colab.example"}), ml.DEFAULT_HOST)
        self.assertEqual(ml.host_from({"modelo_local_host": "http://outro:1/"}), "http://outro:1")


class TestDownload(unittest.TestCase):
    def setUp(self):
        ml._set_download(baixando=False, pct=0, erro="")
        self.addCleanup(ml._set_download, baixando=False, pct=0, erro="")

    def pull(self, *items):
        body = io.BytesIO(b"".join(json.dumps(i).encode() + b"\n" for i in items))
        with mock.patch.object(ml, "_post", return_value=body):
            ml._pull("http://x")
        return dict(ml._download)

    def test_progress_follows_the_big_file(self):
        seen = []
        real = ml._set_download
        with mock.patch.object(ml, "_set_download", side_effect=lambda **k: (seen.append(k.get("pct")), real(**k))):
            out = self.pull({"status": "pulling"}, {"total": 4000, "completed": 1000}, {"total": 4000, "completed": 3000},
                            {"total": 10, "completed": 1}, {"status": "success"})
        self.assertEqual(seen, [25, 75, 100])
        self.assertEqual(out, {"baixando": False, "pct": 100, "erro": ""})

    def test_error_is_reported(self):
        out = self.pull({"error": "sem espaço em disco"})
        self.assertIn("sem espaço em disco", out["erro"])
        self.assertFalse(out["baixando"])

    def test_only_one_download_at_a_time(self):
        with mock.patch.object(ml.threading, "Thread") as th:
            self.assertTrue(ml.start_download({}))
            self.assertFalse(ml.start_download({}))
        th.assert_called_once()


class TestBestOptions(unittest.TestCase):
    def choose(self, d, cpu, gpu):
        def speed(host, options, prompt, stop):
            val = cpu if options == ml.CPU_ONLY else gpu
            if isinstance(val, Exception):
                raise val
            return val
        with mock.patch.object(ml, "_speed", side_effect=speed) as sp:
            return ml.best_options({}, d, "p", []), sp.call_count

    def test_picks_the_fastest_and_measures_once(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.choose(d, 8.0, 3.0), ({"num_gpu": 0}, 2))
            self.assertEqual(self.choose(d, 1.0, 99.0), ({"num_gpu": 0}, 0))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.choose(d, 8.0, 40.0), ({}, 2))
            self.assertEqual(ml.saved_choice(d), {})

    def test_card_failure_keeps_the_processor(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.choose(d, 8.0, RuntimeError("sem memória de vídeo"))[0], {"num_gpu": 0})


if __name__ == "__main__":
    unittest.main()
