"""Unit tests for DrawingCanvas (flood fill, PNG export) and SlotStorage."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from PIL import Image
import pygame

from tuxologo.canvas import DrawingCanvas
from tuxologo.interpreter import compile_program
from tuxologo.storage import NUM_SLOTS, SlotStorage
from tuxologo.theme import NAMED_COLORS


class TestCanvasAndStorage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_flood_fill_closed_polygon_no_leak(self):
        canvas = DrawingCanvas(size=400)
        steps = compile_program("""
        SZÍN fekete
        VASTAGSÁG 2
        SOKSZÖG 4 100
        TOLLFEL
        UGRÁS 50 50
        KITÖLT piros
        """)
        for st in steps:
            canvas.apply_step(st)

        # Inside square (x=50, y=50) should be red
        in_px = canvas.to_pixel(50, 50)
        self.assertEqual(canvas.surface.get_at(in_px)[:3], NAMED_COLORS["piros"])

        # Outside square (x=-50, y=-50) must still be white (no leak!)
        out_px = canvas.to_pixel(-50, -50)
        self.assertEqual(canvas.surface.get_at(out_px)[:3], (255, 255, 255))

    def test_flood_fill_circle_no_leak(self):
        canvas = DrawingCanvas(size=400)
        steps = compile_program("""
        SZÍN sötétkék
        VASTAGSÁG 2
        KÖR 60
        KITÖLT kék
        """)
        for st in steps:
            canvas.apply_step(st)

        center = canvas.to_pixel(0, 0)
        outside = canvas.to_pixel(120, 120)
        self.assertEqual(canvas.surface.get_at(center)[:3], NAMED_COLORS["kék"])
        self.assertEqual(canvas.surface.get_at(outside)[:3], (255, 255, 255))

    def test_png_export(self):
        canvas = DrawingCanvas(size=680)
        for st in compile_program("SZÍN zöld\nVASTAGSÁG 4\nKÖR 80\nKITÖLT sárga"):
            canvas.apply_step(st)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "rajz.png")
            saved = canvas.export_png(out_path)
            self.assertTrue(os.path.exists(saved))
            with Image.open(saved) as img:
                self.assertEqual(img.size, (680, 680))
                self.assertEqual(img.getpixel((340, 340))[:3], NAMED_COLORS["sárga"])
                self.assertEqual(img.getpixel((10, 10))[:3], (255, 255, 255))

    def test_slot_storage_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            st1 = SlotStorage(data_dir=tmp)
            self.assertEqual(len(st1.slots), NUM_SLOTS)
            self.assertFalse(st1.has_code(2))
            st1.set_slot(2, "; Próbaprogram ékezetekkel\nELŐRE 50\nKÖR 20")
            st1.settings["lang"] = "en"
            st1.save_settings()

            st2 = SlotStorage(data_dir=tmp)
            self.assertTrue(st2.has_code(2))
            self.assertIn("Próbaprogram ékezetekkel", st2.get_slot(2)["code"])
            self.assertEqual(st2.settings["lang"], "en")


if __name__ == "__main__":
    unittest.main()
