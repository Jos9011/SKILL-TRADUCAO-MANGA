"""
test_tradutor_local.py - Pedido enviado ao Hy-MT2, reserva pelo Google e parada quando o Ollama cai.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import unittest
import urllib.error
from unittest import mock

import auto_translate as at
import ficha_obra
import modelo_local
import modo_local
import tradutor_local as tl


def ficha():
    f = ficha_obra.empty_ficha("Obra")
    f["personagens"] = [{"original": "楓", "pt": "Kaede", "genero": "F", "nota": ""},
                        {"original": "蓮", "pt": "Ren", "genero": "M", "nota": ""}]
    f["termos"] = [{"original": "魔石", "pt": "pedra mágica", "nota": ""}]
    return f


class TestPrompt(unittest.TestCase):
    def test_official_template(self):
        p = tl.build_prompt("おい！")
        self.assertTrue(p.startswith("<|startoftext|>[Background Information]\n"))
        self.assertTrue(p.endswith("[Source Text]\nおい！<|extra_0|>"))
        self.assertNotIn("Reference the following", p)

    def test_only_names_and_terms_of_the_line(self):
        p = tl.build_prompt("楓、魔石だ！", ficha=ficha())
        self.assertIn("楓 translates to Kaede", p)
        self.assertIn("魔石 translates to pedra mágica", p)
        self.assertIn("Kaede is a woman.", p)
        self.assertNotIn("Ren", p)

    def test_gender_of_someone_named_just_before(self):
        p = tl.build_prompt("大丈夫か？", previous=["蓮さん！"], ficha=ficha())
        self.assertIn("Ren is a man.", p)
        self.assertNotIn("蓮 translates to", p)

    def test_keeps_three_previous_lines(self):
        p = tl.build_prompt("fim", previous=["um", "dois", "tres", "quatro"])
        self.assertIn("Previous lines:\ndois\ntres\nquatro\n", p)
        self.assertNotIn("\num\n", p)

    def test_glossary_names_and_terms(self):
        g = {"characters": {"Kate": "Catarina"}, "terms": {"guild": "guilda"}}
        p = tl.build_prompt("Kate left the guild.", glossary=g)
        self.assertIn("Kate translates to Catarina", p)
        self.assertIn("guild translates to guilda", p)

    def test_template_marks_inside_the_line_are_removed(self):
        p = tl.build_prompt("oi<|extra_0|><|startoftext|> tudo\nbem")
        self.assertTrue(p.endswith("[Source Text]\noi tudo bem<|extra_0|>"))
        self.assertEqual(p.count("<|"), 2)


class TestLine(unittest.TestCase):
    def setUp(self):
        self.opts = {"cfg": {}}
        self.sent = []
        patcher = mock.patch.object(modelo_local, "best_options", return_value={"num_gpu": 0})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_line(self, answers, text="Where are you going?", google="Aonde você vai?", allow_google=True, **kw):
        queue = list(answers)

        def fake(host, prompt, options, stop, **k):
            self.sent.append((prompt, options))
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return {"response": item}
        with mock.patch.object(modelo_local, "generate", side_effect=fake), \
                mock.patch.object(at, "google_translate_free", return_value=google) as self.google, \
                modo_local.only_local(allow_google):
            return tl.translate_line(text, self.opts, at, src_lang="en", **kw)

    def test_good_answer(self):
        self.assertEqual(self.run_line(["Para onde você vai?"]), "Para onde você vai?")
        opts = self.sent[0][1]
        self.assertEqual((opts["temperature"], opts["repeat_penalty"], opts["num_ctx"], opts["num_gpu"]), (0, 1.05, modelo_local.NUM_CTX, 0))
        self.assertNotIn("_fallback_originals", self.opts)

    def test_retries_without_context(self):
        out = self.run_line(["", "Para onde você vai?"], previous=["Wait!"])
        self.assertEqual(out, "Para onde você vai?")
        self.assertIn("Wait!", self.sent[0][0])
        self.assertNotIn("Wait!", self.sent[1][0])
        self.google.assert_not_called()

    def test_google_only_after_two_failures(self):
        self.assertEqual(self.run_line(["", ""]), "Aonde você vai?")
        self.assertIn("Where are you going?", self.opts["_fallback_originals"])

    def test_without_google_the_line_stays_untranslated(self):
        self.assertEqual(self.run_line(["", ""], allow_google=False), "")
        self.google.assert_not_called()

    def test_a_failed_line_is_not_sent_again(self):
        self.run_line(["", ""], allow_google=False)
        self.assertEqual(self.run_line([]), "")

    def test_server_down_stops_instead_of_using_google(self):
        with self.assertRaises(tl.OllamaParou):
            self.run_line([urllib.error.URLError("recusado")])
        self.google.assert_not_called()

    def test_card_out_of_memory_midway_moves_to_the_processor(self):
        self.opts["_hy_mt"] = {"falhas": 0, "opcoes": {"num_gpu": 24}, "tentadas": set()}
        err = urllib.error.HTTPError("u", 500, "sem memória de vídeo", {}, None)
        self.assertEqual(self.run_line([err, "Para onde você vai?"]), "Para onde você vai?")
        self.run_line(["Outra fala."], text="Another line to translate")
        self.assertEqual([o["num_gpu"] for _, o in self.sent], [24, 0, 0])
        self.google.assert_not_called()

    def test_three_errors_in_a_row_stop(self):
        def err():
            return urllib.error.HTTPError("u", 500, "sem memória", {}, None)
        self.run_line([err(), err()])
        with self.assertRaises(tl.OllamaParou):
            self.run_line([err()], text="Another line to translate")


class TestPage(unittest.TestCase):
    def test_context_progress_and_history(self):
        opts = {"cfg": {}, "_page_history": [{"page": 1, "pairs": [("anterior", "x")]}], "_progress_hook": mock.Mock()}
        seen = []

        def line(text, eo, mod, previous, *a, **k):
            seen.append((text, list(previous)))
            return "" if text == "b" else f"PT {text}"
        bubbles = [{"orig_raw": t, "texto_original": t} for t in ("a", "b", "a", "c")]
        with mock.patch.object(tl, "translate_line", side_effect=line):
            out = tl.translate_page(bubbles, opts, at, page_num=2)
        self.assertEqual(out, {"a": "PT a", "c": "PT c"})
        self.assertEqual(seen, [("a", ["anterior"]), ("b", ["anterior", "a"]), ("c", ["a", "b", "a"])])
        self.assertEqual(opts["_progress_hook"].call_count, 4)
        self.assertEqual(opts["_page_history"][-1]["page"], 2)

    def test_stop_button_is_not_swallowed(self):
        class Stop(Exception):
            pass
        opts = {"cfg": {}, "_progress_hook": mock.Mock(side_effect=Stop)}
        with self.assertRaises(Stop):
            tl.translate_page([{"orig_raw": "a", "texto_original": "a"}], opts, at)


if __name__ == "__main__":
    unittest.main()
