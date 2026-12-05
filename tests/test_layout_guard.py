"""
test_layout_guard.py - Conferência final da diagramação (v0.8.12): nenhuma linha no contorno nem fora da página,
e a letra não encolhe à toa. Balões sintéticos com as medidas da pág. 15 do ISEKAI MESHIAMA VII.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import unittest

import cv2
import numpy as np
from PIL import Image, ImageDraw

import auto_translate
import layout_guard as lg
import typography_ptbr as tp


def _page(w=900, h=1000, art=90):
    """Página com 'arte' cinza escura (como o desenho em volta dos balões)."""
    return np.full((h, w), art, np.uint8)


def _oval(gray, center, axes, thick=3):
    cv2.ellipse(gray, center, axes, 0, 0, 360, 255, -1)
    cv2.ellipse(gray, center, axes, 0, 0, 360, 0, thick)
    return gray


def _ink_in_boxes(gray, widths, cx, start_y, line_h, thr=lg.LIGHT_THR):
    half = lg.GLYPH_FRAC * line_h
    hits = 0
    for i, w in enumerate(widths):
        yc = start_y + i * line_h
        y0, y1 = int(yc - half), int(yc + half)
        x0, x1 = int(cx - w / 2.0), int(cx + w / 2.0)
        if x0 < 0 or x1 > gray.shape[1] or y0 < 0 or y1 > gray.shape[0]:
            return 10 ** 6
        hits += int((gray[y0:y1, x0:x1] < thr).sum())
    return hits


class _Font:
    def __init__(self, size):
        self.size = size


class TestSettle(unittest.TestCase):
    def test_block_against_left_contour_is_moved_inside(self):
        # Balão oval grande; o bloco veio centrado 40 px à esquerda (como "DA GENITÁLIA," na pág. 15)
        g = _oval(_page(), (450, 500), (150, 170))
        widths, line_h = [180.0, 220.0, 220.0, 180.0], 30.0
        cx, start_y = 410.0, 455.0
        self.assertGreater(_ink_in_boxes(g, widths, cx, start_y, line_h), 0)  # antes encostava
        r = lg.settle(g, widths, cx, start_y, line_h)
        self.assertIsNotNone(r)
        dx, dy = r
        self.assertGreater(dx, 0)
        self.assertEqual(_ink_in_boxes(g, widths, cx + dx, start_y + dy, line_h), 0)

    def test_centered_block_is_left_alone(self):
        g = _oval(_page(), (450, 500), (150, 170))
        self.assertEqual(lg.settle(g, [160.0, 200.0, 160.0], 450.0, 470.0, 30.0), (0.0, 0.0))

    def test_too_wide_returns_none(self):
        g = _oval(_page(), (450, 500), (80, 120))
        self.assertIsNone(lg.settle(g, [240.0, 240.0], 450.0, 485.0, 30.0))

    def test_page_edge_without_ink_check(self):
        # Texto sobre o desenho perto da borda esquerda: só a página conta, e nada pode sair dela
        g = _page()
        r = lg.settle(g, [120.0], 40.0, 300.0, 30.0, check_ink=False)
        self.assertIsNotNone(r)
        self.assertGreaterEqual(40.0 + r[0] - 60.0, lg.EDGE_MARGIN)

    def test_small_specks_do_not_block(self):
        # Restos minúsculos da limpeza dentro do balão não podem derrubar a largura
        g = _oval(_page(), (450, 500), (150, 170))
        for x, y in ((400, 490), (500, 510), (450, 470)):
            g[y:y + 2, x:x + 2] = 0
        self.assertEqual(lg.settle(g, [160.0, 200.0, 160.0], 450.0, 470.0, 30.0), (0.0, 0.0))


class TestGuardBlock(unittest.TestCase):
    def test_refit_keeps_letter_size(self):
        g = _oval(_page(), (450, 500), (100, 140))
        big = (_Font(20), ["LINHA LARGA DEMAIS"], 26.0)

        def width_of(ln, f):
            return 260.0 if ln == "LINHA LARGA DEMAIS" else 120.0

        def refit(tw, prof):
            return _Font(18), ["LINHA", "LARGA", "DEMAIS"], 24.0
        cx, sy, font, lines, lh, state = lg.guard_block(g, 450.0, 500.0, big, width_of, refit,
                                                        y_top=380.0, y_bot=620.0)
        self.assertEqual(state, "refit")
        self.assertEqual(lines, ["LINHA", "LARGA", "DEMAIS"])
        self.assertEqual(_ink_in_boxes(g, [120.0] * 3, cx, sy, lh), 0)

    def test_refit_too_small_is_refused(self):
        g = _oval(_page(), (450, 500), (100, 140))
        big = (_Font(20), ["LINHA LARGA DEMAIS"], 26.0)

        def refit(tw, prof):
            return _Font(9), ["LINHA", "LARGA", "DEMAIS"], 12.0  # 9 px: pior que encostar de leve
        out = lg.guard_block(g, 450.0, 500.0, big, lambda ln, f: 260.0, refit, y_top=380.0, y_bot=620.0)
        self.assertEqual(out[2].size, 20)
        self.assertEqual(out[5], "page")

    def test_block_off_page_is_pulled_in(self):
        g = _page()
        out = lg.guard_block(g, 30.0, 300.0, (_Font(20), ["ABC"], 26.0), lambda ln, f: 150.0,
                             check_ink=False)
        self.assertGreaterEqual(out[0] - 75.0, lg.EDGE_MARGIN - 0.5)


class TestMeasuredProfile(unittest.TestCase):
    def test_oval_profile_is_wider_in_the_middle(self):
        g = _oval(_page(), (450, 500), (150, 170))
        prof, wmax = lg.measured_profile(g, 450.0, 360.0, 640.0)
        ws = [w for _, w in prof]
        self.assertGreater(ws[4], ws[0])
        self.assertGreater(ws[4], ws[-1])
        self.assertLessEqual(wmax, 300.0)


class TestBestCenter(unittest.TestCase):
    def test_picks_the_height_with_bigger_letter(self):
        sizes = {0.5: 9, 0.3: 15}

        def fit(c):
            return _Font(sizes.get(round(c, 2), 11)), ["X"], 20.0
        font, lines, lh, c = lg.best_center(fit, 0.5, ok_size=14)
        self.assertEqual(font.size, 15)
        self.assertAlmostEqual(c, 0.3)

    def test_good_size_keeps_center(self):
        font, lines, lh, c = lg.best_center(lambda c: (_Font(20), ["X"], 26.0), 0.5, ok_size=14)
        self.assertEqual((font.size, c), (20, 0.5))

    def test_real_fit_small_balloon_covered_at_the_bottom(self):
        # Perfil medido do balão "É IGUAL AO QUE O DOCUMENTO DIZ." (terço de baixo coberto por outro balão)
        prof = [(0.0, 46), (0.12, 84), (0.25, 100), (0.38, 108), (0.5, 110), (0.62, 108),
                (0.75, 24), (0.88, 24), (1.0, 24)]
        draw = ImageDraw.Draw(Image.new("L", (10, 10)))
        text = "É IGUAL AO QUE O DOCUMENTO DIZ."
        fp = auto_translate.select_font_for_bubble(text)

        def fit(c):
            return tp.fit_text_ptbr(draw, text, 110, 194, fp, measure_fn=auto_translate.measure_manga_line_width,
                                    stroke_width=0, band_profile=prof, page_w=1451, band_center=c)
        before = fit(0.5)[0].size
        font, lines, lh, c = lg.best_center(fit, 0.5, ok_size=17)
        self.assertLessEqual(before, 9)          # antes: 9 px
        self.assertGreaterEqual(font.size, 13)   # agora usa a parte larga do balão
        self.assertLess(c, 0.5)


if __name__ == "__main__":
    unittest.main()
