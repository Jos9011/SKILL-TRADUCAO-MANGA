"""Testes do revisor (Fase 3): regras (revisor_regras.py) e revisor com IA + ponte (revisor_llm.py)."""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)

import ficha_obra  # noqa: E402
import revisor_llm  # noqa: E402
import revisor_regras as rr  # noqa: E402

FICHA = {"personagens": [{"original": "楓", "pt": "Kaede", "genero": "F"},
                         {"original": "MANABU TOKITO", "pt": "Manabu Tokito", "genero": "M"}],
         "termos": []}
M, N = ficha_obra.mentions, ficha_obra.normalize_key


def codes(probs):
    return sorted(c for c, _ in probs)


class TestRegras(unittest.TestCase):
    def test_ok_bubble(self):
        self.assertEqual(rr.check_bubble("楓さん、待って", "ESPERA, KAEDE!", 30, FICHA, M, N), [])

    def test_each_criterion(self):
        self.assertEqual(codes(rr.check_bubble("x", "", 30)), ["sem_traducao"])
        self.assertEqual(codes(rr.check_bubble("x", "すごい!", 30)), ["cjk"])
        self.assertEqual(codes(rr.check_bubble("x", "Desculpe, mas não posso ajudar com isso.", 80)), ["recusa"])
        self.assertEqual(codes(rr.check_bubble("x", "I can't help with that", 80)), ["recusa"])
        self.assertEqual(codes(rr.check_bubble("x", "A" * 60, 30)), ["longa"])
        self.assertEqual(codes(rr.check_bubble("楓さん", "ESPERA, SENHORITA!", 30, FICHA, M, N)), ["nome"])
        self.assertEqual(codes(rr.check_bubble("楓さん", "O KAEDE CHEGOU", 30, FICHA, M, N)), ["genero"])
        self.assertEqual(codes(rr.check_bubble("MANABU TOKITO", "A MANABU VEIO", 30, FICHA, M, N)), ["genero"])

    def test_tolerances(self):
        self.assertEqual(rr.check_bubble("x", "A" * 38, 30), [])  # até 30% acima e +10 passa
        self.assertEqual(rr.check_bubble("MANABU TOKITO!", "TOKITO-KUN!", 30, FICHA, M, N), [])
        self.assertEqual(rr.check_bubble("x", "É DA KAEDE", 30, FICHA, M, N), [])  # "da" + feminino = ok
        self.assertEqual(rr.check_bubble("x", "não posso mais, Kaede!", 40, FICHA, M, N), [])

    def test_single_kanji_name_needs_honorific(self):
        f = {"personagens": [{"original": "優", "pt": "Yuu", "genero": "M"},
                             {"original": "空", "pt": "Sora", "genero": "F"}]}
        self.assertEqual(rr.check_bubble("優しいね", "VOCÊ É TÃO GENTIL", 30, f, M, N), [])
        self.assertEqual(rr.check_bubble("空が青い", "O CÉU ESTÁ AZUL", 30, f, M, N), [])
        self.assertEqual(codes(rr.check_bubble("優くん!", "EI, VOCÊ!", 30, f, M, N)), ["nome"])
        self.assertEqual(codes(rr.check_bubble("空!!", "EI!!", 30, f, M, N)), ["nome"])
        self.assertTrue(rr.check_bubble("楓さん", "ESPERA!", 30, FICHA, M, N)[0][1].startswith("possível"))

    def test_short_latin_kept_and_severity_order(self):
        items = [{"orig": "KIRARA!", "trans": "", "page": 1},
                 {"orig": "WHAT ARE YOU DOING HERE", "trans": "", "page": 1},
                 {"orig": "x", "trans": "A" * 90, "max_chars": 30, "page": 2},
                 {"orig": "y", "trans": "I can't help with that", "max_chars": 80, "page": 3}]
        flagged = rr.scan(items)
        self.assertEqual([f["orig"] for f in flagged], ["y", "x", "WHAT ARE YOU DOING HERE"])

    def test_scan_dedup_and_summary(self):
        items = [{"orig": "あ", "trans": "", "page": 1}, {"orig": "あ", "trans": "", "page": 2},
                 {"orig": "b", "trans": "OK", "page": 2, "max_chars": 20}]
        flagged = rr.scan(items)
        self.assertEqual([f["orig"] for f in flagged], ["あ"])
        self.assertEqual(rr.summary(flagged), "1 sem_traducao")

    def test_is_improvement(self):
        old = [("longa", ""), ("nome", "")]
        self.assertTrue(rr.is_improvement(old, [("nome", "")]))
        self.assertFalse(rr.is_improvement(old, [("nome", ""), ("cjk", "")]))
        self.assertFalse(rr.is_improvement(old, old))


class TestParse(unittest.TestCase):
    def test_parse_items(self):
        self.assertEqual(revisor_llm.parse_items('<think>x</think>{"itens":[{"id":1,"final":"OI"}]}', "final"),
                         {1: "OI"})
        self.assertEqual(revisor_llm.parse_items('lixo [{"id":"2","sugestao":"A"}] fim', "sugestao"), {2: "A"})
        self.assertEqual(revisor_llm.parse_items("sem json", "final"), {})


def _validate(orig, text):
    return text.strip()


def _recheck_factory(flagged):
    by = {it["orig"]: it for it in flagged}
    return lambda o, t: rr.check_bubble(o, t, by[o].get("max_chars"), FICHA, M, N)


class TestReview(unittest.TestCase):
    def setUp(self):
        self.flagged = rr.scan([
            {"orig": "楓さん", "trans": "ESPERA, SENHORITA!", "max_chars": 30, "page": 1},
            {"orig": "長い", "trans": "B" * 70, "max_chars": 30, "page": 2},
        ], FICHA, M, N)
        self.calls = []

    def test_bridge_accepts_only_improvements(self):
        def reviewer(msgs, mt):
            self.calls.append(("rev", msgs))
            sug = {"楓さん": "ESPERA, KAEDE!", "長い": "CURTO"}
            return json.dumps({"itens": [{"id": i + 1, "sugestao": sug[it["orig"]]} for i, it in enumerate(self.flagged)]})

        def writer(msgs, mt):
            self.calls.append(("wri", msgs))
            # aceita a 1ª; na 2ª devolve algo ainda longo e com japonês (pior): deve ser recusado
            fin = {"楓さん": "ESPERA, KAEDE!", "長い": "C" * 70 + "です"}
            return json.dumps({"itens": [{"id": i + 1, "final": fin[it["orig"]]} for i, it in enumerate(self.flagged)]})

        accepted, rep = revisor_llm.review(self.flagged, reviewer, writer, _validate,
                                           _recheck_factory(self.flagged),
                                           lambda texts: ficha_obra.build_prompt_block(FICHA, texts), log=lambda m: None)
        self.assertEqual(accepted, {"楓さん": "ESPERA, KAEDE!"})
        self.assertEqual((rep["corrigidos"], rep["mantidos"]), (1, 1))
        # Revisor tem contexto limpo (sem ficha); o escritor recebe a ficha
        rev_sys = self.calls[0][1][0]["content"]
        wri_sys = self.calls[1][1][0]["content"]
        self.assertNotIn("FICHA DA OBRA", rev_sys)
        self.assertIn("FICHA DA OBRA", wri_sys)
        self.assertIn("Kaede", wri_sys)

    def test_reviewer_failure_keeps_everything(self):
        def boom(msgs, mt):
            raise RuntimeError("cota")
        accepted, rep = revisor_llm.review(self.flagged, boom, boom, _validate, _recheck_factory(self.flagged),
                                           log=lambda m: None)
        self.assertEqual(accepted, {})
        self.assertEqual(rep["vistos"], [])


def _fake_at(responses):
    """Imita o módulo auto_translate só no que o revisor usa."""
    calls = []

    def execute(messages, engine_opts=None, **kw):
        sys_txt = messages[0]["content"]
        calls.append(sys_txt)
        engine_opts["_last_used_fallback"] = False
        return responses["rev" if sys_txt.startswith("Você é o REVISOR") else "wri"]

    def dossier(pairs, page_w=1200, page_h=1800, src_lang="auto"):
        return {"baloes": [{"orig_raw": o, "max_chars": 30} for o, _ in pairs]}, {}

    at = types.SimpleNamespace(
        is_credits_page=lambda bubbles: False, is_scan_watermark=lambda t: False,
        build_page_spatial_dossier=dossier, is_valid_translation=lambda o, t: bool(t) and not rr.CJK_RE.search(t),
        clean_ai_translation=lambda t, **kw: t.strip(), execute_translation_request=execute)
    return at, calls


class TestRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pages = [{"page": 1, "bubbles": [{"combined_text": "楓さん"}, {"combined_text": "はい"}]}]
        self.cache = {"楓さん": "ESPERA, SENHORITA!", "はい": "SIM."}
        self.at, self.calls = _fake_at({
            "rev": '{"itens":[{"id":1,"sugestao":"ESPERA, KAEDE!"}]}',
            "wri": '{"itens":[{"id":1,"final":"ESPERA, KAEDE!"}]}'})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, **kw):
        return revisor_llm.run(self.pages, self.cache, kw.pop("config", {}), {}, self.at, ficha=FICHA,
                               ficha_module=ficha_obra, cache_dir=self.tmp, log=lambda m: None, **kw)

    def test_fixes_cache_and_does_not_review_twice(self):
        rep = self._run()
        self.assertEqual(self.cache["楓さん"], "ESPERA, KAEDE!")
        self.assertEqual(self.cache["はい"], "SIM.")
        self.assertEqual((rep["marcados"], rep["corrigidos"]), (1, 1))
        self.assertEqual(len(self.calls), 2)  # 1 revisor + 1 escritor, só para o balão marcado
        self.cache["楓さん"] = "ESPERA, SENHORITA!"  # mesma tradução já revisada antes? pula (estado)
        state = revisor_llm.load_state(self.tmp)
        state["楓さん"] = "ESPERA, SENHORITA!"
        revisor_llm.save_state(self.tmp, state)
        self.assertEqual(self._run(), {"marcados": 0})
        self.assertEqual(len(self.calls), 2)

    def test_disabled_and_no_ai(self):
        self.assertIsNone(self._run(config={"revisor": False}))
        self.assertEqual(self._run(has_ai=False), {"marcados": 1})
        self.assertEqual(self.calls, [])
        self.assertEqual(self.cache["楓さん"], "ESPERA, SENHORITA!")

    def test_google_fallback_answer_is_discarded(self):
        def execute(messages, engine_opts=None, **kw):
            engine_opts["_last_used_fallback"] = True
            return '{"itens":[{"id":1,"sugestao":"X","final":"X"}]}'
        self.at.execute_translation_request = execute
        self._run()
        self.assertEqual(self.cache["楓さん"], "ESPERA, SENHORITA!")

    def test_limit(self):
        rep = self._run(config={"revisor_max_baloes": 0})
        self.assertEqual(rep["marcados"], 0)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
