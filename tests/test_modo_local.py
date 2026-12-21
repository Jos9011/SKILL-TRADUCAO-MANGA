"""
test_modo_local.py - A trava do modo "Sem cota": com ela ligada, nenhuma IA de nuvem é chamada.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import tempfile
import unittest
import urllib.request
from unittest import mock

import auto_translate
import gemini_text
import modo_local

KEYS = {"groq_api_key": "gsk_x", "groq_api_keys": ["gsk_x"], "openrouter_api_key": "sk-or-x",
        "openrouter_api_keys": ["sk-or-x"], "gemini_api_key": "AIza_x", "gemini_api_keys": ["AIza_x"]}


class TestSanitize(unittest.TestCase):
    def test_removes_every_cloud_key_without_touching_the_original(self):
        cfg = dict(KEYS, provider="sem_cota", gemini_chapter=True, ollama_host="http://colab")
        out = modo_local.sanitize(cfg)
        for k in KEYS:
            self.assertFalse(out[k], k)
        self.assertFalse(out["gemini_chapter"])
        self.assertEqual(out["ollama_host"], "http://colab")
        self.assertEqual(cfg["groq_api_key"], "gsk_x")
        self.assertTrue(cfg["gemini_chapter"])

    def test_is_on(self):
        self.assertTrue(modo_local.is_on({"provider": "sem_cota"}))
        for p in ("auto", "groq", "ollama", "", None):
            self.assertFalse(modo_local.is_on({"provider": p}))
        self.assertFalse(modo_local.is_on(None))


class TestGuard(unittest.TestCase):
    def test_only_blocks_inside_the_context(self):
        modo_local.guard("groq")
        with modo_local.only_local():
            self.assertTrue(modo_local.active())
            with self.assertRaises(modo_local.NuvemBloqueada):
                modo_local.guard("groq")
        self.assertFalse(modo_local.active())
        modo_local.guard("groq")

    def test_released_after_error(self):
        with self.assertRaises(ValueError):
            with modo_local.only_local():
                raise ValueError("x")
        self.assertFalse(modo_local.active())

    def test_every_cloud_function_refuses_before_opening_a_connection(self):
        msgs = [{"role": "user", "content": "oi"}]
        at = auto_translate
        calls = {
            "groq": lambda: at.query_groq_chat(msgs, "m", "gsk_x"),
            "openrouter": lambda: at.query_openrouter_chat(msgs, "m", api_key="sk-or-x"),
            "gemini": lambda: gemini_text.chat(msgs, dict(KEYS)),
            "groq vision": lambda: at.query_groq_vision("aa", "p", dict(KEYS)),
            "gemini vision": lambda: at.query_gemini_vision("aa", "p", dict(KEYS)),
            "openrouter vision": lambda: at.query_openrouter_vision("aa", "p", dict(KEYS)),
            "ollama vision": lambda: at.query_ollama_vision("aa", "p", dict(KEYS)),
            "roteador": lambda: at.execute_translation_request(msgs, engine_opts={"cfg": dict(KEYS)}),
        }
        with mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("abriu conexão")) as net:
            with modo_local.only_local():
                for name, call in calls.items():
                    with self.subTest(name), self.assertRaises(modo_local.NuvemBloqueada):
                        call()
        net.assert_not_called()

    def test_google_follows_the_users_choice(self):
        self.assertTrue(modo_local.google_allowed())
        with modo_local.only_local(allow_google=True):
            self.assertTrue(modo_local.google_allowed())
        with modo_local.only_local(allow_google=False):
            self.assertFalse(modo_local.google_allowed())
            with mock.patch.object(urllib.request, "urlopen") as net:
                self.assertEqual(auto_translate.google_translate_free("Hello there", source_lang="en"), "Hello there")
            net.assert_not_called()


class TestMark(unittest.TestCase):
    def test_mark_and_unmark_chapter(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(modo_local.marked(d))
            modo_local.mark(d, True)
            self.assertTrue(modo_local.marked(d))
            modo_local.mark(d, False)
            self.assertFalse(modo_local.marked(d))


if __name__ == "__main__":
    unittest.main()
