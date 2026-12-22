"""
test_genero_fala.py - Pistas de quem fala por idioma (com os casos "não sei") e palavras que variam.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import unittest

import genero_fala as gf


class TestSpeaker(unittest.TestCase):
    def test_strong_clues(self):
        for text, want in (("俺は疲れた。", "M"), ("わしは知らん。", "M"), ("あたし、もう帰る。", "F"), ("寝かせないわよ？", "F"),
                           ("오빠, 어디 가?", "F"), ("고마워, 언니!", "F"), ("형! 기다려!", "M"), ("누나, 미안해.", "M"),
                           ("老娘不干了！", "F"), ("本少爷来了。", "M"), ("I'm a man, you know.", "M"), ("I AM YOUR SISTER!", "F"),
                           ("Estoy muy cansada.", "F"), ("Estoy perdido.", "M")):
            self.assertEqual(gf.speaker(text), (want, True), text)

    def test_weak_clue(self):
        self.assertEqual(gf.speaker("僕も行く。"), ("M", False))

    def test_unknown(self):
        for text in ("私は疲れた。", "I'm so tired.", "네 오빠 어디 있어?", "형사님!", "Do you think I'm a girl?", "I'm not a man.",
                     "If I'm a woman, so what", "俺って言うけど、あたしは女よ", "わたしは", "", None):
            self.assertIsNone(gf.speaker(text)[0], text)


class TestVariation(unittest.TestCase):
    def test_words_that_may_vary(self):
        for text in ("Estou tão cansado.", "Obrigada!", "Vou sozinho.", "Estou pronta.", "Que bom!", "Fiquei nu.", "Estou exausto."):
            self.assertTrue(gf.varies(text), text)
        for text in ("Não sei de nada.", "Corre!", "Vamos para casa.", "Tenha cuidado.", ""):
            self.assertFalse(gf.varies(text), text)

    def test_difference_must_be_of_gender(self):
        self.assertTrue(gf.differs("Estou cansado.", "Estou cansada."))
        self.assertTrue(gf.differs("Sou um bom professor.", "Sou uma boa professora."))
        self.assertTrue(gf.differs("Estou morto de cansaço!", "Estou exausta!"))
        self.assertFalse(gf.differs("Estou morto de cansaço!", "Estou sem forças!"))
        self.assertFalse(gf.differs("Ele está cansado.", "Ele está cansado."))
        self.assertFalse(gf.differs("O gato fugiu.", "O gato escapou."))


class TestNames(unittest.TestCase):
    ficha = {"personagens": [{"original": "Kate", "pt": "Kate", "genero": "F"}, {"original": "Ren", "pt": "Ren", "genero": "M"},
                             {"original": "Bob", "pt": "Bob", "genero": "?"}]}

    def test_elimination_needs_exactly_two(self):
        self.assertEqual(gf.by_elimination("Kate, wait!", ["Kate, wait!", "Ren is here."], self.ficha), "M")
        self.assertIsNone(gf.by_elimination("Kate, wait!", ["Kate, wait!"], self.ficha))
        self.assertIsNone(gf.by_elimination("Kate, wait!", ["Kate, wait!", "Ren and Bob"], self.ficha))
        self.assertIsNone(gf.by_elimination("Kate, wait!", ["Kate, wait!", "Bob?"], self.ficha))
        self.assertIsNone(gf.by_elimination("Wait!", ["Kate"], None))

    def test_suggestions(self):
        texts = ["美咲さん！"] * 3 + ["お客様"] * 5 + ["Kate-san"] * 4 + ["蓮くん"]
        self.assertEqual(gf.suggest_names(texts, self.ficha), [("美咲", 3)])


if __name__ == "__main__":
    unittest.main()
