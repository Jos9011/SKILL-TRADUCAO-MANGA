"""
test_escolhas_genero.py - Mesma fala em dois balões, clique do usuário e refazer uma página, com o capítulo inteiro simulado.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import json
import os
import urllib.error

import auto_translate as at
import escolhas_genero as eg
import tradutor_local
import test_sem_cota_fluxo as base

THANKS, SISTER, HOME = "Thank you for saving me!", "I am your sister, and I am tired.", "Let's go home."
LINES = {THANKS: ("Obrigado por me salvar!", "Obrigada por me salvar!"),
         SISTER: ("Sou sua irmã e estou cansado.", "Sou sua irmã e estou cansada."), HOME: ("Vamos para casa.",) * 2}
PAGES = [[THANKS, THANKS], [SISTER, HOME]]


class TestGenderFlow(base.TestSemCotaFlow):
    def fake_ocr(self, manga_dir, out_path, **kw):
        pages = [{"img_path": f"{n:03d}.png", "img_width": 800, "img_height": 1200,
                  "blocks": [{"box": [100, y, 700, y + 160], "lines": [t], "vertical": False} for t, y in zip(texts, (150, 800))]}
                 for n, texts in enumerate(PAGES, 1)]
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"version": "rapidocr", "pages": pages}, f)

    def fake_generate(self, host, prompt, options, stop, **kw):
        self.prompts.append(prompt)
        if self.fail_text and self.fail_text in prompt:
            raise urllib.error.URLError("recusado")
        text = next(t for t in LINES if prompt.endswith(f"{t}<|extra_0|>"))
        return {"response": LINES[text]["speaker is a WOMAN" in prompt]}

    def lines(self):
        return eg.load(self.cache())["falas"]

    def redo(self, page):
        cfg = dict(base.KEYS, translated_mangas_dir=self.out, colorize=False)
        return self.run_flow(call=lambda: eg.redo_page(at.process_manga, cfg, os.path.dirname(self.cache()), page))

    def page(self, n):
        with open(os.path.join(os.path.dirname(self.cache()), f"{n:03d}.jpg"), "rb") as f:
            return f.read()

    def test_versions_and_clues(self):
        self.run_flow()
        falas = self.lines()
        self.assertEqual(set(falas), {"1:0", "1:1", "2:0"})  # "Vamos para casa" não muda com o gênero
        self.assertEqual((falas["1:0"]["M"], falas["1:0"]["F"], falas["1:0"]["quem"]), (*LINES[THANKS], "M"))
        self.assertEqual([eg.needs_review(falas[k]) for k in ("1:0", "2:0")], [True, False])
        self.assertEqual((falas["2:0"]["quem"], falas["2:0"]["F"]), ("F", LINES[SISTER][1]))
        self.assertEqual(len(self.prompts), 3 + 1 + 1)  # 3 falas, a versão F do obrigado (1 vez só) e a da irmã

    def test_same_line_said_by_two_people(self):
        self.run_flow()
        eg.choose(self.cache(), "1:1", "F")
        pages = [{"page": 1, "bubbles": [{"combined_text": THANKS, "translated_text": ""} for _ in range(2)]}]
        eg.apply(pages, self.cache())
        self.assertEqual([b["translated_text"] for b in pages[0]["bubbles"]], list(LINES[THANKS]))

    def test_click_changes_only_that_page_without_the_model(self):
        self.run_flow()
        before = [self.page(1), self.page(2)]
        self.prompts.clear()
        eg.choose(self.cache(), "1:0", "F")
        res = self.redo(1)
        self.assertEqual((res["pages"], self.prompts, self.net), ([1], [], []))
        self.assertNotEqual(self.page(1), before[0])
        self.assertEqual(self.page(2), before[1])
        self.assertEqual(self.lines()["1:0"]["quem"], "F")

    def test_missing_version_is_translated_on_the_click(self):
        self.run_flow()
        asked = []
        item = eg.choose(self.cache(), "2:0", "M", translate=lambda t, g: asked.append((t, g)) or LINES[t][0])
        self.assertEqual((asked, item["M"], item["fonte"]), ([(SISTER, "M")], LINES[SISTER][0], eg.YOU))
        with self.assertRaises(KeyError):
            eg.choose(self.cache(), "9:9", "F")

    def test_choice_survives_a_new_translation(self):
        self.run_flow()
        eg.choose(self.cache(), "1:1", "F", "Kaede")
        os.remove(self.cache("translation_cache.json"))
        self.run_flow()
        self.assertEqual([self.lines()["1:1"][k] for k in ("quem", "fonte", "personagem")], ["F", eg.YOU, "Kaede"])

    def test_server_down_in_the_gender_step_keeps_choices(self):
        self.run_flow()
        eg.choose(self.cache(), "1:1", "F")
        data = eg.load(self.cache())
        for item in data["falas"].values():
            item["base"] = "outra"
        eg.save(data, self.cache())
        self.fail_text = "speaker is a"
        with self.assertRaises(tradutor_local.OllamaParou):
            self.run_flow()
        self.assertEqual(self.lines()["1:1"]["quem"], "F")

    def test_varying_lines_stay_out_of_the_global_memory(self):
        self.run_flow()
        self.assertEqual(eg.varying_texts(self.cache()), {THANKS, SISTER})


for _name in [n for n in dir(base.TestSemCotaFlow) if n.startswith("test_")]:
    setattr(TestGenderFlow, _name, None)  # os testes herdados já rodam no arquivo deles


if __name__ == "__main__":
    import unittest
    unittest.main()
