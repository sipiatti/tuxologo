"""Headless smoke tests for TuxoLogoApp and CodeEditor."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from tuxologo.app import TuxoLogoApp
from tuxologo.examples import EXAMPLES


class TestAppHeadless(unittest.TestCase):
    def test_boot_examples_editor_and_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = TuxoLogoApp(mute=True, data_dir=tmp)
            try:
                app.draw()

                # Run every built-in example cleanly
                for i in range(len(EXAMPLES)):
                    app.load_example(i, run_now=True, silent=True)
                    app.draw()
                    self.assertIsNone(app.editor.error_line)

                # Test Hungarian UTF-8 TEXTINPUT and undo/redo
                app.editor.set_text("")
                for ch in "ELŐRE 50 ; áéíóöőúüű":
                    ev = pygame.event.Event(pygame.TEXTINPUT, text=ch)
                    app.editor.handle_event(ev)
                self.assertEqual(app.editor.get_text(), "ELŐRE 50 ; áéíóöőúüű")
                app.editor.undo()
                self.assertEqual(app.editor.get_text(), "ELŐRE 50 ; áéíóöőúü")
                app.editor.redo()
                self.assertEqual(app.editor.get_text(), "ELŐRE 50 ; áéíóöőúüű")

                # Test slot save & load
                app.active_slot = 3
                app.save_to_active_slot()
                self.assertTrue(app.storage.has_code(3))
                app.editor.set_text("")
                app.select_slot(3)
                self.assertEqual(app.editor.get_text(), "ELŐRE 50 ; áéíóöőúüű")

                # Test help overlay and language toggle
                app.show_help = True
                app.draw()
                app._toggle_lang()
                self.assertEqual(app.lang, "en")
                app.draw()

                # Test palette color insertion
                app.show_help = False
                app.editor.set_text("")
                app._insert_palette_color(2)
                self.assertIn("COLOR red", app.editor.get_text())
            finally:
                pygame.quit()


if __name__ == "__main__":
    unittest.main()
