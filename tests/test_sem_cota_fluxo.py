"""
test_sem_cota_fluxo.py - process_manga de verdade no modo "Sem cota": chaves configuradas, rede proibida,
OCR e modelo simulados. Se qualquer etapa tentar falar com a internet, o teste falha.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import os
import shutil
import tempfile
import unittest
import urllib.request
from unittest import mock

from PIL import Image

import auto_translate as at
import ficha_obra
import lider_capitulo
import modelo_local
import modo_local
import tradutor_local

KEYS = {"groq_api_key": "gsk_x", "groq_api_keys": ["gsk_x"], "openrouter_api_keys": ["sk-or-x"],
        "openrouter_api_key": "sk-or-x", "gemini_api_key": "AIza_x", "gemini_api_keys": ["AIza_x"],
        "gemini_chapter": True, "revisor": True, "lider_capitulo": True}
ANSWERS = {"Welcome home, Yu-kun!": "Bem-vindo de volta, Yu-kun!", "Are you okay?": "Você está bem?"}


class TestSemCotaFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.obra = os.path.join(self.tmp, "Obra Teste")
        self.cap = os.path.join(self.obra, "Cap 1")
        self.out = os.path.join(self.tmp, "saida")
        os.makedirs(self.cap)
        os.makedirs(self.out)
        for i in (1, 2):
            Image.new("RGB", (800, 1200), "white").save(os.path.join(self.cap, f"{i:03d}.png"))
        ficha = ficha_obra.empty_ficha("Obra Teste")
        ficha["personagens"].append({"original": "Yu-kun", "pt": "Yu-kun", "genero": "M", "nota": ""})
        ficha_obra.save_ficha(ficha, os.path.join(self.obra, ficha_obra.FICHA_FILENAME))
        self.prompts, self.net, self.ocr_modes, self.google = [], [], [], []
        self.fail_text = None

    def fake_ocr(self, manga_dir, out_path, **kw):
        pages = [{"img_path": f"{i:03d}.png", "img_width": 800, "img_height": 1200,
                  "blocks": [{"box": [200, 200, 600, 360], "lines": [t], "vertical": False}]}
                 for i, t in enumerate(ANSWERS, 1)]
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"version": "rapidocr", "pages": pages}, f)

    def fake_generate(self, host, prompt, options, stop, **kw):
        self.prompts.append(prompt)
        if self.fail_text and prompt.endswith(f"{self.fail_text}<|extra_0|>"):
            raise urllib.error.URLError("recusado")
        return {"response": next((pt for en, pt in ANSWERS.items() if prompt.endswith(f"{en}<|extra_0|>")), "")}

    def forbid_net(self, req, *a, **k):
        self.net.append(getattr(req, "full_url", req))
        raise AssertionError(f"rede usada: {self.net[-1]}")

    def run_flow(self, call=None, ready=(True, ""), **config):
        cfg = dict(KEYS, translated_mangas_dir=self.out, colorize=False, provider="sem_cota", **config)
        with mock.patch.object(at, "generate_rapidocr_json", side_effect=self.fake_ocr), \
                mock.patch.object(at, "lookup_translation_memory", return_value=None), \
                mock.patch.object(at, "update_global_translation_memory"), \
                mock.patch.object(at, "load_config", side_effect=lambda *a: dict(cfg, provider="auto")), \
                mock.patch.object(modelo_local, "check_ready", return_value=ready), \
                mock.patch.object(modelo_local, "best_options", return_value={"num_gpu": 0}), \
                mock.patch.object(modelo_local, "generate", side_effect=self.fake_generate), \
                mock.patch.object(modelo_local, "unload") as self.unload, \
                mock.patch.object(lider_capitulo, "make_call_fn", side_effect=AssertionError("Líder chamou IA")), \
                mock.patch.object(urllib.request, "urlopen", side_effect=self.forbid_net), \
                mock.patch.dict(os.environ, {"MANGA_RAG": "0", "MANGA_FICHA": "", "GROQ_API_KEY": "gsk_env"}):
            return (call or (lambda: at.process_manga(self.cap, ocr_mode="rapidocr", config=cfg)))()

    def cache(self, *name):
        return os.path.join(self.out, "Cap 1 [PT-BR]", "cache", *name)

    def test_whole_chapter_without_network(self):
        res = self.run_flow()
        self.assertTrue(res)
        self.assertEqual(self.net, [])
        with open(self.cache("translation_cache.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), ANSWERS)
        self.assertEqual(len(self.prompts), 2)
        self.assertIn("Yu-kun is a man.", self.prompts[0])
        self.assertIn("Previous lines:\nWelcome home, Yu-kun!", self.prompts[1])
        self.unload.assert_called_once()
        self.assertFalse(modo_local.active())

    def test_not_ready_stops_before_anything(self):
        with self.assertRaisesRegex(RuntimeError, "Abra o Ollama"):
            self.run_flow(ready=(False, "Abra o Ollama"))
        self.assertEqual(self.prompts, [])

    def test_server_down_midway_keeps_what_was_done(self):
        self.fail_text = "Are you okay?"
        with self.assertRaises(tradutor_local.OllamaParou):
            self.run_flow()
        with open(self.cache("translation_cache.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)), ["Welcome home, Yu-kun!"])
        self.assertFalse(modo_local.active())
        self.unload.assert_called_once()

    def test_ai_vision_becomes_automatic(self):
        seen = {}

        def process(manga_dir, ocr_mode, config, **kw):
            seen.update(ocr=ocr_mode, key=config["groq_api_key"], google=modo_local.google_allowed())
            return True
        with mock.patch.object(modelo_local, "check_ready", return_value=(True, "")), \
                mock.patch.object(modelo_local, "unload"):
            tradutor_local.run_chapter(process, dict(KEYS, sem_cota_google=False), self.tmp, "x", ocr_mode="ai_vision")
        self.assertEqual(seen, {"ocr": "auto", "key": "", "google": False})

    def test_audit_redo_stays_local(self):
        self.run_flow()
        self.assertTrue(modo_local.marked(self.cache()))
        os.remove(self.cache("translation_cache.json"))
        self.prompts.clear()
        with mock.patch.object(at, "detect_manga_language_and_engine", return_value="rapidocr"):
            self.run_flow(call=lambda: at.retranslate_with_audit_fixes(self.cap))  # config geral: provider "auto"
        self.assertEqual(self.net, [])
        self.assertEqual(len(self.prompts), 2)


if __name__ == "__main__":
    unittest.main()
