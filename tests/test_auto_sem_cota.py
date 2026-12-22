"""
test_auto_sem_cota.py - Automático: quando a nuvem fica sem cota, o Hy-MT2 do PC assume no lugar do modelo antigo.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import unittest
import urllib.error
from unittest import mock

import auto_translate as at
import modelo_local
import quota_wait
import tradutor_local
import test_sem_cota_fluxo as base

PT = {"I am so tired.": "Estou tão cansado.", "Run!": "Corra!"}
SINGLE = "Traduza fielmente para PT-BR:\n\n"


class TestAutoSemCota(unittest.TestCase):
    def setUp(self):
        self.ready, self.down, self.local, self.old = True, False, [], []
        for target, name, fake in (
                (modelo_local, "check_ready", lambda *a: (self.ready, "" if self.ready else "Pouca memória livre")),
                (modelo_local, "best_options", lambda *a: {"num_gpu": 0}),
                (modelo_local, "generate", self.fake_generate),
                (at, "check_ollama_available", lambda **k: (True, "qwen3:4b")),
                (at, "query_ollama_chat", lambda *a, **k: self.old.append(a) or "resposta antiga"),
                (at, "google_translate_free", lambda text, **k: "google"),
                (at, "record_quota_event", lambda *a, **k: None),
                (quota_wait, "should_wait", lambda *a: False)):
            p = mock.patch.object(target, name, fake)
            p.start()
            self.addCleanup(p.stop)

    def fake_generate(self, host, prompt, options, stop, **kw):
        if self.down:
            raise urllib.error.URLError("recusado")
        self.local.append(prompt)
        return {"response": next((pt for en, pt in PT.items() if prompt.endswith(f"{en}<|extra_0|>")), "")}

    def opts(self, provider="auto", **extra):
        return dict({"cfg": {"provider": provider}, "active_engine": "groq",
                     "exhausted_engines": {"groq", "openrouter", "gemini"}}, **extra)

    def ask(self, engine_opts, batch=True):
        if batch:
            return json.loads(at.execute_translation_request(
                [{"role": "user", "content": "lote"}], engine_opts=engine_opts, is_batch=True,
                dialogue_map={"1": "I am so tired.", "2": "Run!"}))
        return at.execute_translation_request([{"role": "user", "content": SINGLE + "Run!"}], engine_opts=engine_opts)

    def test_batch_goes_to_the_new_model(self):
        engine_opts = self.opts()
        self.assertEqual(self.ask(engine_opts), {"1": "Estou tão cansado.", "2": "Corra!"})
        self.assertEqual(self.old, [])
        self.assertEqual((engine_opts["_last_provider_used"], engine_opts["_last_used_fallback"]), (tradutor_local.ENGINE, False))
        self.assertTrue(engine_opts["_sem_cota_usado"])

    def test_single_line_goes_to_the_new_model(self):
        self.assertEqual(self.ask(self.opts(), batch=False), "Corra!")
        self.assertEqual(self.old, [])

    def test_page_flow_gives_the_characters_to_the_new_model(self):
        ficha = {"personagens": [{"original": "Kaede", "pt": "Kaede", "genero": "F", "nota": ""}], "termos": []}
        bubbles = [("Kaede, run!", {"box": [0, 0, 100, 100], "lines": ["Kaede, run!"]})]
        at.translate_page_dialogue(bubbles, engine_opts=self.opts(), ficha=ficha)
        self.assertIn("Kaede is a woman.", self.local[0])

    def test_line_that_depends_on_the_speaker_stays_out_of_memory(self):
        engine_opts = self.opts()
        self.ask(engine_opts)
        self.assertEqual(engine_opts.get("_fallback_originals"), {"I am so tired."})

    def test_not_ready_keeps_the_old_path(self):
        self.ready = False
        self.assertEqual(self.ask(self.opts(), batch=False), "resposta antiga")
        self.assertEqual(self.local, [])

    def test_other_providers_are_not_changed(self):
        self.assertEqual(self.ask(self.opts(provider="groq"), batch=False), "resposta antiga")
        self.assertEqual(self.local, [])

    def test_requests_that_are_not_dialogue_are_not_translated(self):
        res = at.execute_translation_request([{"role": "user", "content": "Revise as falas"}], engine_opts=self.opts())
        self.assertEqual((res, self.local), ("resposta antiga", []))

    def test_server_down_falls_back_to_the_old_path(self):
        self.down = True
        engine_opts = self.opts()
        self.assertEqual(self.ask(engine_opts, batch=False), "resposta antiga")
        self.assertIn(tradutor_local.ENGINE, engine_opts["exhausted_engines"])

    def engine(self, **cfg):
        with mock.patch.object(at.ollama_client, "list_models", return_value=["qwen3:4b"]):
            return at.init_ai_translation_engine(dict({"provider": "auto", "ollama_priority": "fallback"}, **cfg))[0]

    def test_no_cloud_at_start_uses_the_new_model(self):
        self.assertEqual(self.engine(), tradutor_local.ENGINE)
        self.ready = False
        self.assertEqual(self.engine(), "ollama")


class TestAutomaticoCapitulo(base.TestSemCotaFlow):
    def test_automatic_without_cloud_translates_and_frees_the_model(self):
        cfg = {"provider": "auto", "ollama_priority": "fallback", "translated_mangas_dir": self.out, "colorize": False}
        res = self.run_flow(call=lambda: at.process_manga(self.cap, ocr_mode="rapidocr", config=cfg))
        self.assertTrue(res)
        with open(self.cache("translation_cache.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), base.ANSWERS)
        self.unload.assert_called_once()


for _name in [n for n in dir(base.TestSemCotaFlow) if n.startswith("test_")]:
    setattr(TestAutomaticoCapitulo, _name, None)  # os testes herdados já rodam no arquivo deles


if __name__ == "__main__":
    unittest.main()
