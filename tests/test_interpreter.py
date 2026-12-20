"""Unit tests for TuxoLogo lexer, parser, and interpreter."""
from __future__ import annotations

import math
import unittest

from tuxologo.examples import EXAMPLES
from tuxologo.interpreter import LogoError, compile_program
from tuxologo.theme import NAMED_COLORS


class TestInterpreter(unittest.TestCase):
    def test_basic_movement_hu_and_en(self):
        steps = compile_program("ELŐRE 100\nJOBBRA 90\nFD 50\nBK 20\nLT 90\nHÁTRA 30")
        lines = [s for s in steps if s.kind == "line"]
        self.assertEqual(len(lines), 4)
        self.assertAlmostEqual(lines[0].x2, 0.0, places=3)
        self.assertAlmostEqual(lines[0].y2, 100.0, places=3)
        self.assertAlmostEqual(lines[1].x2, 50.0, places=3)
        self.assertAlmostEqual(lines[1].y2, 100.0, places=3)
        self.assertAlmostEqual(lines[2].x2, 30.0, places=3)
        self.assertAlmostEqual(lines[3].y2, 70.0, places=3)

    def test_unaccented_hu_and_negative_goto(self):
        steps = compile_program("TOLLFEL\nUGRAS -110 -140\nTOLLLE\nELORE 40\nHAZA")
        moves = [s for s in steps if s.kind == "move"]
        lines = [s for s in steps if s.kind == "line"]
        self.assertEqual(len(moves), 1)
        self.assertAlmostEqual(moves[0].x2, -110.0)
        self.assertAlmostEqual(moves[0].y2, -140.0)
        self.assertAlmostEqual(lines[0].y2, -100.0)
        self.assertAlmostEqual(lines[-1].x2, 0.0)
        self.assertAlmostEqual(lines[-1].y2, 0.0)

    def test_colors_and_pen(self):
        src = """
        SZÍN piros
        ELŐRE 10
        SZIN #112233
        ELORE 10
        COLOR RGB 10 20 30
        FD 10
        COLOR 40 50 60
        FD 10
        HÁTTÉR jégkék
        VASTAGSÁG 7
        FD 5
        """
        steps = compile_program(src)
        lines = [s for s in steps if s.kind == "line"]
        self.assertEqual(lines[0].color, NAMED_COLORS["piros"])
        self.assertEqual(lines[1].color, (0x11, 0x22, 0x33))
        self.assertEqual(lines[2].color, (10, 20, 30))
        self.assertEqual(lines[3].color, (40, 50, 60))
        self.assertEqual(lines[4].width, 7)
        bgs = [s for s in steps if s.kind == "bg"]
        self.assertEqual(bgs[0].color, NAMED_COLORS["jégkék"])

    def test_shapes_circle_arc_polygon_star_rays_dot(self):
        steps = compile_program("""
        KÖR 40
        KÖRÍV 50 90
        ARC 50 -90
        SOKSZÖG 6 30
        CSILLAG 5 60
        STAR 6 60
        SUGARAK 8 50
        PONT
        PONT 12
        """)
        lines = [s for s in steps if s.kind == "line"]
        dots = [s for s in steps if s.kind == "dot"]
        self.assertGreater(len(lines), 80)
        self.assertEqual(len(dots), 2)
        self.assertAlmostEqual(dots[1].radius, 12.0)

    def test_variables_and_expressions(self):
        src = """
        LEGYEN a 10
        b = a * 2 + 5
        MAKE "c (b - 5) / 4
        SET d 2 ^ 3
        ELŐRE (:a + b + c + d)
        ELŐRE (SQRT(16) + ABS(-3) + ROUND(2.6) + INT(1.9) + SIN(90) + COS(0))
        """
        steps = compile_program(src)
        lines = [s for s in steps if s.kind == "line"]
        # a=10, b=25, c=5, d=8 -> sum = 48
        self.assertAlmostEqual(lines[0].y2, 48.0, places=3)
        # 4 + 3 + 3 + 1 + 1 + 1 = 13 -> y = 61
        self.assertAlmostEqual(lines[1].y2, 61.0, places=3)

    def test_loops_repeat_for_while(self):
        src = """
        LEGYEN s 0
        ISMÉT 4 [
          s = s + CIKLUS
        ]
        CIKLUS i 2 6 2 [
          s = s + i
        ]
        LEGYEN k 3
        AMÍG k > 0 [
          s = s + 1
          k = k - 1
        ]
        ELŐRE s
        """
        steps = compile_program(src)
        lines = [s for s in steps if s.kind == "line"]
        # repeat: 1+2+3+4=10; for: 2+4+6=12; while: 3 -> total 25
        self.assertAlmostEqual(lines[0].y2, 25.0, places=3)

    def test_conditionals_and_logic(self):
        src = """
        LEGYEN x 5
        HA (x > 3 ÉS NEM (x == 10)) [
          ELŐRE 40
        ] KÜLÖNBEN [
          ELŐRE 999
        ]
        IFELSE (x < 2 VAGY x == 5) [
          ELŐRE 10
        ] [
          ELŐRE 999
        ]
        """
        steps = compile_program(src)
        lines = [s for s in steps if s.kind == "line"]
        self.assertEqual(len(lines), 2)
        self.assertAlmostEqual(lines[-1].y2, 50.0, places=3)

    def test_procedures_def_to_and_recursion(self):
        src = """
        ELJÁRÁS lépcső [n] [
          HA n > 0 [
            ELŐRE 10
            lépcső (n - 1)
          ]
        ]
        TO dupláz :d
          FD (:d * 2)
        END
        lépcső 4
        dupláz 15
        """
        steps = compile_program(src)
        lines = [s for s in steps if s.kind == "line"]
        self.assertEqual(len(lines), 5)
        self.assertAlmostEqual(lines[-1].y2, 70.0, places=3)

    def test_error_line_numbers_and_loop_guard(self):
        with self.assertRaises(LogoError) as ctx:
            compile_program("ELŐRE 10\n\nROSSZPARANCS 5")
        self.assertEqual(ctx.exception.line, 3)

        with self.assertRaises(LogoError) as ctx2:
            compile_program("ELŐRE 10\nELŐRE (10 / 0)")
        self.assertEqual(ctx2.exception.line, 2)

        with self.assertRaises(LogoError):
            compile_program("AMÍG 1 == 1 [ ELŐRE 1 ]")

        with self.assertRaises(LogoError):
            compile_program("ELJÁRÁS inf [] [ inf ]\ninf")

    def test_all_builtin_examples_compile(self):
        for ex in EXAMPLES:
            with self.subTest(example=ex["id"]):
                steps = compile_program(ex["code"], seed=42)
                self.assertGreater(len(steps), 5)


if __name__ == "__main__":
    unittest.main()
