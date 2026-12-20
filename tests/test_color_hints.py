"""
tests/test_color_hints.py - v0.8.13: referência de cores por parte (cabelo, olhos, pele, roupa).
A IA Vision e o modelo de colorização são simulados; nada sai para a internet.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "studio"))

import color_hints
import color_reference
import manga_colorizer

YELLOW = (60, 200, 240)  # BGR de um cabelo loiro


def _ref_image():
    img = np.full((400, 400, 3), 250, np.uint8)
    cv2.rectangle(img, (40, 40), (200, 360), YELLOW, -1)        # "cabelo" à esquerda
    cv2.rectangle(img, (220, 100), (360, 300), (170, 190, 235), -1)  # "pele"
    return img


def _bw_page():
    """Página P&B: um 'cabelo' (elipse fechada com uma ponta aberta) e o resto fundo branco."""
    page = np.full((600, 500), 255, np.uint8)
    cv2.ellipse(page, (180, 300), (90, 170), 0, 0, 357, 0, 4)   # 3° abertos: ponta de mecha
    cv2.line(page, (300, 0), (300, 599), 0, 4)                    # outro traço na página
    return cv2.cvtColor(page, cv2.COLOR_GRAY2BGR)


def _fake_vision(ref_json, page_json):
    def call(b64, prompt):
        return json.dumps(ref_json if "COLORIDA" in prompt else page_json)
    return call


class TestPalette(unittest.TestCase):
    def test_colors_come_from_reference_pixels(self):
        vision = _fake_vision({"partes": [{"personagem": "moça loira", "parte": "cabelo", "ponto": [500, 300]},
                                          {"parte": "pele", "ponto": [500, 725]},
                                          {"parte": "fora", "ponto": [1500, 10]}]}, {})
        pal = color_hints.build_palette(_ref_image(), vision, log=lambda m: None)
        self.assertEqual([p["parte"] for p in pal], ["cabelo", "pele"])
        self.assertEqual(pal[0]["bgr"], YELLOW)
        self.assertEqual(pal[0]["personagem"], "moça loira")

    def test_vision_failure_or_garbage_gives_empty_palette(self):
        def boom(b64, prompt):
            raise RuntimeError("sem cota")
        logs = []
        self.assertEqual(color_hints.build_palette(_ref_image(), boom, log=logs.append), [])
        self.assertTrue(any("não leu" in m for m in logs))
        self.assertEqual(color_hints.build_palette(_ref_image(), lambda b, p: "não sei", log=logs.append), [])


class TestRegions(unittest.TestCase):
    def test_region_closes_open_strand_and_stays_inside_lines(self):
        page = cv2.cvtColor(_bw_page(), cv2.COLOR_BGR2GRAY)
        reg = color_hints.region_from_point(page, (180, 300))
        frac = reg.sum() / reg.size
        self.assertGreater(frac, 0.1)              # pegou o interior da elipse inteiro...
        self.assertLess(frac, color_hints.MAX_REGION_FRAC)
        self.assertFalse(reg[300, 400])            # ...e não vazou para o fundo
        self.assertFalse(reg[page < color_hints.LINE_GRAY].any())  # nunca pinta o traço

    def test_point_on_background_falls_back_to_small_disk(self):
        page = cv2.cvtColor(_bw_page(), cv2.COLOR_BGR2GRAY)
        reg = color_hints.region_from_point(page, (420, 50))
        self.assertLess(reg.sum() / reg.size, 0.02)

    def test_page_hints_with_fake_vision(self):
        pal = [{"id": 1, "personagem": "moça", "parte": "cabelo", "bgr": YELLOW}]
        vision = _fake_vision({}, {"pontos": [{"id": 1, "pontos": [[500, 360]]}, {"id": 9, "pontos": [[1, 1]]}]})
        hints = color_hints.page_hints(_bw_page(), pal, vision, log=lambda m: None)
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0][1], YELLOW)
        self.assertTrue(hints[0][0][300, 180])


class TestModelInputAndColors(unittest.TestCase):
    def test_hint_tensor_rgb_in_minus1_1_and_mask(self):
        mask = np.zeros((10, 10), bool)
        mask[2:5, 2:5] = True
        t = color_hints.hint_tensor([(mask, (0, 0, 255))], (10, 10))  # vermelho puro
        self.assertEqual(t.shape, (4, 10, 10))
        self.assertAlmostEqual(float(t[0, 3, 3]), 1.0)
        self.assertAlmostEqual(float(t[1, 3, 3]), -1.0)
        self.assertEqual(float(t[3, 3, 3]), 1.0)
        self.assertEqual(float(t[3, 8, 8]), 0.0)

    def test_apply_hint_colors_moves_region_to_reference_tone(self):
        img = np.full((60, 60, 3), (230, 230, 230), np.uint8)  # o modelo deixou cinza-claro
        mask = np.zeros((60, 60), bool)
        mask[10:50, 10:50] = True
        out = color_hints.apply_hint_colors(img, [(mask, YELLOW)])
        b, g, r = [int(v) for v in out[30, 30]]
        self.assertGreater(r - b, 60)              # virou amarelado
        self.assertEqual(tuple(out[2, 2]), (230, 230, 230))  # fora da região não muda

    def test_colorize_cv2_sends_hints_to_model_and_skips_global_tint(self):
        seen = {}

        class FakeSession:
            def get_providers(self):
                return ["CPUExecutionProvider"]

            def run(self, names, feeds):
                seen["input"] = feeds["input"].copy()
                _, _, h, w = feeds["input"].shape
                return [np.full((1, 3, h, w), 0.8, np.float32)]
        page = _bw_page()
        mask = np.zeros(page.shape[:2], bool)
        mask[200:400, 120:240] = True
        with mock.patch("color_reference.apply_reference_transfer") as tint:
            out = manga_colorizer.colorize_cv2(page, session=FakeSession(), max_size=0,
                                               reference={"mean_a": 1, "std_a": 1, "mean_b": 1, "std_b": 1},
                                               hints=[(mask, YELLOW)])
        tint.assert_not_called()
        self.assertGreater(float(seen["input"][0, 4].sum()), 0)
        b, g, r = [int(v) for v in out[300, 180]]
        self.assertGreater(r - b, 40)


class TestPrepareAndUpload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_or_unreadable_reference_is_logged(self):
        logs = []
        self.assertEqual(color_hints.prepare(os.path.join(self.tmp, "nao_existe.png"), {}, log=logs.append),
                         (None, None))
        bad = os.path.join(self.tmp, "ref.png")
        with open(bad, "wb") as f:
            f.write(b"isto nao e imagem")
        color_hints.prepare(bad, {}, log=logs.append)
        self.assertTrue(any("não encontrado" in m for m in logs))
        self.assertTrue(any("formato de imagem não reconhecido" in m for m in logs))

    def test_prepare_builds_hints_function(self):
        ref = os.path.join(self.tmp, "ref.png")
        cv2.imwrite(ref, _ref_image())
        vision = _fake_vision({"partes": [{"parte": "cabelo", "ponto": [500, 300]}]},
                              {"pontos": [{"id": 1, "pontos": [[500, 360]]}]})
        with mock.patch.object(color_hints, "make_vision_fn", return_value=vision):
            profile, fn = color_hints.prepare(ref, {"gemini_api_key": "x"}, log=lambda m: None)
            self.assertIsNotNone(profile)
            self.assertEqual(len(fn(_bw_page())), 1)
            _, off = color_hints.prepare(ref, {"color_reference_parts": False}, log=lambda m: None)
            self.assertIsNone(off)

    def test_stops_asking_after_repeated_misses(self):
        ref = os.path.join(self.tmp, "ref.png")
        cv2.imwrite(ref, _ref_image())
        calls = {"page": 0}

        def vision(b64, prompt):
            if "COLORIDA" in prompt:
                return json.dumps({"partes": [{"parte": "cabelo", "ponto": [500, 300]}]})
            calls["page"] += 1
            raise RuntimeError("página recusada")
        logs = []
        with mock.patch.object(color_hints, "make_vision_fn", return_value=vision):
            _, fn = color_hints.prepare(ref, {}, log=logs.append)
            for _ in range(6):
                self.assertEqual(fn(_bw_page()), [])
        self.assertEqual(calls["page"], color_hints.MAX_MISSES)
        self.assertTrue(any("dicas de cor em 0 de 3" in m for m in logs))

    def test_first_image_of_folder_and_pillow_fallback(self):
        cv2.imwrite(os.path.join(self.tmp, "02.png"), _ref_image())
        img, problem = color_reference.first_reference_image(self.tmp)
        self.assertIsNone(problem)
        self.assertEqual(img.shape, (400, 400, 3))
        with mock.patch("cv2.imdecode", return_value=None):  # formato que o OpenCV não abre
            ok, enc = True, cv2.imencode(".png", _ref_image())[1].tobytes()
            self.assertIsNotNone(color_reference.decode_image(enc))

    def test_upload_route_saves_only_images_with_safe_name(self):
        from flask import Flask
        import color_ref_routes
        app = Flask(__name__)
        app.register_blueprint(color_ref_routes.make_blueprint(self.tmp))
        client = app.test_client()
        png = cv2.imencode(".png", _ref_image())[1].tobytes()
        r = client.post("/api/color_reference/upload", data={"file": (io.BytesIO(png), "../../evil name!.png")},
                        content_type="multipart/form-data")
        data = r.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(os.path.dirname(data["path"]), os.path.join(self.tmp, "referencias_cor"))
        self.assertNotIn("..", data["name"])
        r2 = client.post("/api/color_reference/upload", data={"file": (io.BytesIO(b"<svg/>"), "x.svg")},
                         content_type="multipart/form-data")
        self.assertEqual(r2.status_code, 400)


if __name__ == "__main__":
    unittest.main()
