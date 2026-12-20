"""TuxoLogo main pygame desktop application."""
from __future__ import annotations

import os
import sys

import pygame

from . import __version__
from .art import create_app_icon, create_tuxo_cursor
from .audio import AudioManager
from .canvas import DrawingCanvas
from .editor import CodeEditor
from .examples import EXAMPLES
from .i18n import tr
from .interpreter import DrawStep, LogoError, compile_program
from .storage import (
    NUM_SLOTS,
    SlotStorage,
    ask_open_code_file,
    ask_save_code_file,
    ask_save_png_file,
)
from . import theme

SPEED_STEPS_PER_FRAME = [0, 12, 3, 1]  # 0 = instant, 1 = fast, 2 = medium, 3 = slow


class Button:
    """Rounded pastel Tuxo-style button."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        palette: tuple[tuple[int, int, int], tuple[int, int, int]] = theme.BTN_BLUE,
        active: bool = False,
        dot: bool = False,
        enabled: bool = True,
    ):
        self.rect = rect
        self.label = label
        self.palette = palette
        self.active = active
        self.dot = dot
        self.enabled = enabled

    def draw(self, surf: pygame.Surface, font: pygame.font.Font, hover: bool = False) -> None:
        face, edge = self.palette
        if not self.enabled:
            face = (224, 220, 236)
            edge = (194, 188, 212)
        elif hover:
            face = tuple(min(255, c + 14) for c in face)

        pygame.draw.rect(surf, edge, self.rect.move(0, 2), border_radius=9)
        pygame.draw.rect(surf, face, self.rect, border_radius=9)
        if self.active:
            pygame.draw.rect(surf, theme.TEXT, self.rect, width=2, border_radius=9)

        txt_col = theme.WHITE if sum(face) < 560 else theme.TEXT
        if not self.enabled:
            txt_col = theme.TEXT_SOFT
        lbl = font.render(self.label, True, txt_col)
        surf.blit(lbl, lbl.get_rect(center=self.rect.center))

        if self.dot:
            pygame.draw.circle(surf, theme.GOOD, (self.rect.right - 6, self.rect.top + 6), 4)
            pygame.draw.circle(surf, theme.WHITE, (self.rect.right - 6, self.rect.top + 6), 4, 1)


def _load_font(filename: str, size: int, fallback: str = "dejavusans") -> pygame.font.Font:
    path = theme.font_path(filename)
    if os.path.exists(path):
        try:
            return pygame.font.Font(path, size)
        except Exception:
            pass
    return pygame.font.SysFont(fallback, size, bold="Bold" in filename)


def _draw_bg_gradient(surf: pygame.Surface) -> None:
    w, h = surf.get_size()
    top = theme.BG_TOP
    bot = theme.BG_BOTTOM
    grad = pygame.Surface((1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        col = (
            int(top[0] + (bot[0] - top[0]) * t),
            int(top[1] + (bot[1] - top[1]) * t),
            int(top[2] + (bot[2] - top[2]) * t),
        )
        grad.set_at((0, y), col)
    surf.blit(pygame.transform.scale(grad, (w, h)), (0, 0))


class TuxoLogoApp:
    """Main interactive TuxoLogo window and controller."""

    def __init__(self, mute: bool = False, data_dir: str | None = None):
        pygame.init()
        try:
            pygame.key.set_repeat(360, 35)
            pygame.key.start_text_input()
        except Exception:
            pass

        self.storage = SlotStorage(data_dir=data_dir)
        self.lang: str = self.storage.settings.get("lang", "hu")
        if self.lang not in ("hu", "en"):
            self.lang = "hu"
        self.show_grid: bool = bool(self.storage.settings.get("grid", True))
        self.speed_idx: int = int(self.storage.settings.get("speed_idx", 0)) % len(SPEED_STEPS_PER_FRAME)

        sfx_on = False if mute else bool(self.storage.settings.get("sfx", True))
        music_on = False if mute else bool(self.storage.settings.get("music", False))
        self.audio = AudioManager(sfx_on=sfx_on, music_on=music_on)

        self.screen = pygame.display.set_mode((theme.WIDTH, theme.HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption(f"TuxoLogo {__version__}")
        try:
            pygame.display.set_icon(create_app_icon())
        except Exception:
            pass
        try:
            pygame.scrap.init()
        except Exception:
            pass

        self.clock = pygame.time.Clock()
        self.running = True
        self._pending_dialog: str | None = None

        # Fonts
        self.f_title = _load_font("Baloo2-ExtraBold.ttf", 24)
        self.f_btn = _load_font("Baloo2-Bold.ttf", 15)
        self.f_small = _load_font("Baloo2-Medium.ttf", 13)
        self.f_help_h = _load_font("Baloo2-Bold.ttf", 17)
        self.f_mono = pygame.font.SysFont("dejavusansmono,ubuntumono,monospace", 12)
        self.f_grid = pygame.font.SysFont("dejavusansmono,monospace", 11)

        self.mini_tux = pygame.transform.smoothscale(create_tuxo_cursor(64), (32, 32))
        self.editor = CodeEditor(font_size=15)
        self.canvas = DrawingCanvas(size=theme.CANVAS_SIZE)

        # Execution state
        self.pending_steps: list[DrawStep] = []
        self.step_idx = 0
        self.is_executing = False
        self.active_slot = 0  # 0..5
        self.current_label = ""
        self.show_help = False
        self.show_examples = False

        # Status bar message
        self.status_text = tr(self.lang, "ready")
        self.status_color = theme.TEXT

        # UI hit targets rebuilt on draw
        self.buttons: dict[str, Button] = {}
        self.palette_rects: list[tuple[pygame.Rect, int]] = []
        self.example_rects: list[tuple[pygame.Rect, int]] = []
        self.help_close_rect = pygame.Rect(0, 0, 0, 0)
        self.help_card_rect = pygame.Rect(0, 0, 0, 0)

        if self.storage.has_code(0):
            self.editor.set_text(self.storage.get_slot(0)["code"])
            self.current_label = f"{tr(self.lang, 'slot')} 1"
        else:
            self.load_example(0, run_now=True, silent=True)

    def _set_status(self, text: str, color: tuple[int, int, int] = theme.TEXT) -> None:
        self.status_text = text
        self.status_color = color

    def load_example(self, idx: int, run_now: bool = True, silent: bool = False) -> None:
        ex = EXAMPLES[idx % len(EXAMPLES)]
        self.editor.set_text(ex["code"])
        name = ex["name_hu"] if self.lang == "hu" else ex["name_en"]
        self.current_label = name
        self.show_examples = False
        if not silent:
            self.audio.play("click")
            self._set_status(tr(self.lang, "example_loaded", name=name), theme.TEXT)
        if run_now:
            self.run_program(instant=silent)

    def run_program(self, instant: bool = False) -> None:
        code = self.editor.get_text()
        self.editor.error_line = None
        try:
            steps = compile_program(code)
        except LogoError as err:
            self.editor.error_line = err.line
            self.is_executing = False
            self.pending_steps = []
            self._set_status(tr(self.lang, "error_prefix", line=err.line, msg=err.message), theme.WRONG)
            self.audio.play("error")
            return

        self.canvas.reset()
        self.pending_steps = steps
        self.step_idx = 0

        spf = 0 if instant else SPEED_STEPS_PER_FRAME[self.speed_idx]
        if spf == 0:
            for st in steps:
                self.canvas.apply_step(st)
            self.step_idx = len(steps)
            self.is_executing = False
            if not instant:
                self.audio.play("done")
            self._set_status(tr(self.lang, "done_steps", n=len(steps)), theme.GOOD)
        else:
            self.is_executing = True
            self.audio.play("run")
            self._set_status(tr(self.lang, "running"), theme.TEXT)

    def stop_program(self) -> None:
        if self.is_executing:
            self.is_executing = False
            self._set_status(tr(self.lang, "stopped"), theme.WARN)
            self.audio.play("click")

    def clear_canvas(self) -> None:
        self.is_executing = False
        self.pending_steps = []
        self.canvas.reset()
        self._set_status(tr(self.lang, "cleared"), theme.TEXT)
        self.audio.play("click")

    def select_slot(self, idx: int) -> None:
        self.active_slot = idx
        if self.storage.has_code(idx):
            self.editor.set_text(self.storage.get_slot(idx)["code"])
            self.current_label = f"{tr(self.lang, 'slot')} {idx + 1}"
            self._set_status(tr(self.lang, "slot_loaded", n=idx + 1), theme.TEXT)
            self.run_program(instant=False)
        else:
            self._set_status(tr(self.lang, "slot_empty", n=idx + 1), theme.TEXT_SOFT)
            self.audio.play("click")

    def save_to_active_slot(self) -> None:
        self.storage.set_slot(self.active_slot, self.editor.get_text())
        self.current_label = f"{tr(self.lang, 'slot')} {self.active_slot + 1}"
        self._set_status(tr(self.lang, "slot_saved", n=self.active_slot + 1), theme.GOOD)
        self.audio.play("save")

    def _pump_while_dialog_open(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.VIDEORESIZE:
                nw = max(theme.MIN_WIDTH, ev.w)
                nh = max(theme.MIN_HEIGHT, ev.h)
                self.screen = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
        self.draw()
        pygame.display.flip()
        self.clock.tick(20)

    def _begin_native_dialog(self) -> None:
        pygame.event.set_grab(False)
        pygame.event.pump()
        self.draw()
        pygame.display.flip()

    def _end_native_dialog(self) -> None:
        pygame.event.clear([
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
            pygame.KEYDOWN,
            pygame.TEXTINPUT,
        ])

    def _run_pending_dialog(self) -> None:
        if not self._pending_dialog:
            return
        # Wait until the mouse button is physically released so X11 releases its implicit pointer grab
        if any(pygame.mouse.get_pressed()):
            return
        action = self._pending_dialog
        self._pending_dialog = None
        if action == "save_file":
            self.save_to_file()
        elif action == "load_file":
            self.load_from_file()
        elif action == "save_png":
            self.save_png()

    def save_to_file(self) -> None:
        self._begin_native_dialog()
        try:
            path = ask_save_code_file(self.lang, on_wait=self._pump_while_dialog_open)
        finally:
            self._end_native_dialog()
        if not path:
            self._set_status(tr(self.lang, "dialog_cancelled"), theme.TEXT_SOFT)
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.editor.get_text())
            self._set_status(tr(self.lang, "file_saved", name=os.path.basename(path)), theme.GOOD)
            self.audio.play("save")
        except Exception as exc:
            self._set_status(tr(self.lang, "dialog_error", err=str(exc)), theme.WRONG)
            self.audio.play("error")

    def load_from_file(self) -> None:
        self._begin_native_dialog()
        try:
            path = ask_open_code_file(self.lang, on_wait=self._pump_while_dialog_open)
        finally:
            self._end_native_dialog()
        if not path:
            self._set_status(tr(self.lang, "dialog_cancelled"), theme.TEXT_SOFT)
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                code = fh.read()
            self.editor.set_text(code)
            self.current_label = os.path.basename(path)
            self._set_status(tr(self.lang, "file_loaded", name=os.path.basename(path)), theme.GOOD)
            self.audio.play("save")
        except Exception as exc:
            self._set_status(tr(self.lang, "dialog_error", err=str(exc)), theme.WRONG)
            self.audio.play("error")

    def save_png(self) -> None:
        self._begin_native_dialog()
        try:
            path = ask_save_png_file(self.lang, on_wait=self._pump_while_dialog_open)
        finally:
            self._end_native_dialog()
        if not path:
            self._set_status(tr(self.lang, "dialog_cancelled"), theme.TEXT_SOFT)
            return
        try:
            saved = self.canvas.export_png(path)
            self._set_status(tr(self.lang, "png_saved", name=os.path.basename(saved)), theme.GOOD)
            self.audio.play("save")
        except Exception as exc:
            self._set_status(tr(self.lang, "dialog_error", err=str(exc)), theme.WRONG)
            self.audio.play("error")

    def _cycle_speed(self) -> None:
        self.speed_idx = (self.speed_idx + 1) % len(SPEED_STEPS_PER_FRAME)
        self.storage.settings["speed_idx"] = self.speed_idx
        self.storage.save_settings()
        self.audio.play("click")

    def _toggle_grid(self) -> None:
        self.show_grid = not self.show_grid
        self.storage.settings["grid"] = self.show_grid
        self.storage.save_settings()
        self.audio.play("click")

    def _toggle_lang(self) -> None:
        self.lang = "en" if self.lang == "hu" else "hu"
        self.storage.settings["lang"] = self.lang
        self.storage.save_settings()
        self._set_status(tr(self.lang, "ready"), theme.TEXT)
        self.audio.play("click")

    def _toggle_music(self) -> None:
        on = self.audio.toggle_music()
        self.storage.settings["music"] = on
        self.storage.save_settings()
        self._set_status(tr(self.lang, "music_on" if on else "music_off"), theme.TEXT)

    def _toggle_sfx(self) -> None:
        on = self.audio.toggle_sfx()
        self.storage.settings["sfx"] = on
        self.storage.save_settings()
        self._set_status(tr(self.lang, "sfx_on" if on else "sfx_off"), theme.TEXT)

    def _insert_palette_color(self, idx: int) -> None:
        hu_name, en_name, _rgb = theme.PALETTE_LIST[idx]
        cmd = f"SZÍN {hu_name}\n" if self.lang == "hu" else f"COLOR {en_name}\n"
        self.editor.focused = True
        self.editor.insert_text(cmd)
        self._set_status(tr(self.lang, "color_inserted", name=hu_name if self.lang == "hu" else en_name), theme.TEXT)
        self.audio.play("click")

    def step_animation(self) -> None:
        if not self.is_executing:
            return
        spf = SPEED_STEPS_PER_FRAME[self.speed_idx]
        if spf <= 0:
            spf = len(self.pending_steps) - self.step_idx
        count = 0
        while self.step_idx < len(self.pending_steps) and count < spf:
            st = self.pending_steps[self.step_idx]
            self.canvas.apply_step(st)
            self.step_idx += 1
            if st.kind == "speed" and st.speed > 0:
                spf = max(1, st.speed * 2)
            count += 1
        if self.step_idx >= len(self.pending_steps):
            self.is_executing = False
            self.audio.play("done")
            self._set_status(tr(self.lang, "done_steps", n=len(self.pending_steps)), theme.GOOD)

    def _layout_ui(self) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        w, h = self.screen.get_size()
        self.buttons.clear()
        self.palette_rects.clear()

        x = 14 + 36 + 118
        y1 = 9
        bh = 34

        def add_btn(key: str, label: str, width: int, pal, active=False, dot=False, enabled=True):
            nonlocal x
            b = Button(pygame.Rect(x, y1, width, bh), label, pal, active=active, dot=dot, enabled=enabled)
            self.buttons[key] = b
            x += width + 7

        add_btn("run", tr(self.lang, "run"), 92, theme.BTN_MINT)
        add_btn("stop", tr(self.lang, "stop"), 74, theme.BTN_PINK, enabled=self.is_executing)
        add_btn("clear", tr(self.lang, "clear"), 74, theme.BTN_ORANGE)
        add_btn("speed", tr(self.lang, f"speed_{self.speed_idx}"), 92, theme.BTN_BLUE)
        add_btn("grid", tr(self.lang, "grid"), 66, theme.BTN_TEAL, active=self.show_grid)
        add_btn("examples", tr(self.lang, "examples"), 88, theme.BTN_PURPLE, active=self.show_examples)
        add_btn("help", tr(self.lang, "help"), 66, theme.BTN_YELLOW, active=self.show_help)

        rx = w - 14
        for key, lbl, bw, pal, act in [
            ("sfx", "S", 34, theme.BTN_TEAL if self.audio.sfx_on else theme.BTN_GREY, self.audio.sfx_on),
            ("music", "M", 34, theme.BTN_PURPLE if self.audio.music_on else theme.BTN_GREY, self.audio.music_on),
            ("lang", self.lang.upper(), 44, theme.BTN_BLUE, False),
        ]:
            rx -= bw
            self.buttons[key] = Button(pygame.Rect(rx, y1, bw, bh), lbl, pal, active=act)
            rx -= 7

        pad = 14
        gap = 16
        left_w = max(430, min(580, int((w - 2 * pad - gap) * 0.45)))
        right_x = pad + left_w + gap
        right_w = w - right_x - pad

        y2 = 53
        sh = 30
        sx = pad + 42
        for i in range(NUM_SLOTS):
            self.buttons[f"slot_{i}"] = Button(
                pygame.Rect(sx, y2, 32, sh),
                str(i + 1),
                theme.BTN_BLUE if i == self.active_slot else theme.BTN_GREY,
                active=(i == self.active_slot),
                dot=self.storage.has_code(i),
            )
            sx += 36
        sx += 4
        self.buttons["save_slot"] = Button(pygame.Rect(sx, y2, 114, sh), tr(self.lang, "save_slot"), theme.BTN_MINT)
        sx += 120
        self.buttons["save_file"] = Button(pygame.Rect(sx, y2, 96, sh), tr(self.lang, "save_file"), theme.BTN_PURPLE)
        sx += 102
        self.buttons["load_file"] = Button(pygame.Rect(sx, y2, 102, sh), tr(self.lang, "load_file"), theme.BTN_YELLOW)

        png_w = 112
        self.buttons["save_png"] = Button(pygame.Rect(w - pad - png_w, y2, png_w, sh), tr(self.lang, "save_png"), theme.BTN_MINT)

        top_y = 92
        bot_y = h - 34
        panel_h = max(240, bot_y - top_y)

        palette_h = 54
        editor_rect = pygame.Rect(pad, top_y, left_w, panel_h - palette_h - 8)
        palette_rect = pygame.Rect(pad, editor_rect.bottom + 8, left_w, palette_h)

        side = max(220, min(right_w - 16, panel_h - 16))
        cx = right_x + (right_w - side) // 2
        cy = top_y + (panel_h - side) // 2
        canvas_rect = pygame.Rect(cx, cy, side, side)

        n_cols = len(theme.PALETTE_LIST)
        sw_gap = 4
        sw_w = max(16, (palette_rect.width - 16 - (n_cols - 1) * sw_gap) // n_cols)
        sw_x = palette_rect.left + 8
        sw_y = palette_rect.top + 24
        for idx in range(n_cols):
            self.palette_rects.append((pygame.Rect(sw_x, sw_y, sw_w, 22), idx))
            sw_x += sw_w + sw_gap

        return editor_rect, palette_rect, canvas_rect

    def draw(self) -> None:
        w, h = self.screen.get_size()
        _draw_bg_gradient(self.screen)
        editor_rect, palette_rect, canvas_rect = self._layout_ui()
        mpos = pygame.mouse.get_pos()

        self.screen.blit(self.mini_tux, (14, 10))
        title_s = self.f_title.render("TuxoLogo", True, theme.TEXT)
        self.screen.blit(title_s, (52, 8))

        slot_lbl = self.f_small.render(f"{tr(self.lang, 'slot')}:", True, theme.TEXT_SOFT)
        self.screen.blit(slot_lbl, (14, 59))

        if self.current_label:
            cur_s = self.f_small.render(self.current_label, True, theme.TEXT_SOFT)
            self.screen.blit(cur_s, (canvas_rect.left, 59))

        for btn in self.buttons.values():
            btn.draw(self.screen, self.f_btn, hover=btn.rect.collidepoint(mpos) and not self.show_help)

        self.editor.draw(self.screen, editor_rect)

        pygame.draw.rect(self.screen, theme.PANEL_BG, palette_rect, border_radius=10)
        pygame.draw.rect(self.screen, theme.PANEL_BORDER, palette_rect, width=2, border_radius=10)
        pal_lbl = self.f_small.render(tr(self.lang, "palette_label"), True, theme.TEXT_SOFT)
        self.screen.blit(pal_lbl, (palette_rect.left + 10, palette_rect.top + 3))
        hovered_col_name = ""
        for sw_rect, idx in self.palette_rects:
            hu_n, en_n, rgb = theme.PALETTE_LIST[idx]
            is_hov = sw_rect.collidepoint(mpos) and not self.show_help
            pygame.draw.rect(self.screen, rgb, sw_rect, border_radius=5)
            border_c = theme.TEXT if is_hov else (180, 174, 206)
            pygame.draw.rect(self.screen, border_c, sw_rect, width=2 if is_hov else 1, border_radius=5)
            if is_hov:
                hovered_col_name = hu_n if self.lang == "hu" else en_n
        if hovered_col_name:
            hn = self.f_small.render(hovered_col_name, True, theme.TEXT)
            self.screen.blit(hn, (palette_rect.right - hn.get_width() - 10, palette_rect.top + 3))

        card = canvas_rect.inflate(14, 14)
        pygame.draw.rect(self.screen, theme.SHADOW, card.move(2, 4), border_radius=14)
        pygame.draw.rect(self.screen, theme.PANEL_BG, card, border_radius=14)
        pygame.draw.rect(self.screen, theme.PANEL_BORDER, card, width=2, border_radius=14)
        self.canvas.render_to(self.screen, canvas_rect, show_grid=self.show_grid, grid_font=self.f_grid)
        pygame.draw.rect(self.screen, (206, 198, 232), canvas_rect, width=1)

        sb = pygame.Rect(0, h - 28, w, 28)
        pygame.draw.rect(self.screen, (245, 241, 255), sb)
        pygame.draw.line(self.screen, theme.PANEL_BORDER, (0, sb.top), (w, sb.top), 1)
        st_s = self.f_small.render(self.status_text, True, self.status_color)
        self.screen.blit(st_s, (14, sb.top + 5))

        pen_str = tr(self.lang, "pen_down" if self.canvas.pen_down else "pen_up")
        lc_str = tr(self.lang, "line_col", line=self.editor.cursor_row + 1, col=self.editor.cursor_col + 1)
        pose_str = f"Tuxo: ({self.canvas.x:.0f}, {self.canvas.y:.0f})  {self.canvas.heading:.0f}°  |  {pen_str}  |  {lc_str}"
        pose_s = self.f_small.render(pose_str, True, theme.TEXT_SOFT)
        px = w - pose_s.get_width() - 14
        self.screen.blit(pose_s, (px, sb.top + 5))
        sw = pygame.Rect(px - 26, sb.top + 6, 16, 16)
        pygame.draw.rect(self.screen, self.canvas.pen_color, sw, border_radius=4)
        pygame.draw.rect(self.screen, theme.TEXT, sw, width=1, border_radius=4)

        self.example_rects.clear()
        if self.show_examples and "examples" in self.buttons:
            eb = self.buttons["examples"].rect
            menu_w = 230
            item_h = 30
            menu_h = len(EXAMPLES) * item_h + 12
            menu_r = pygame.Rect(eb.left, eb.bottom + 4, menu_w, menu_h)
            pygame.draw.rect(self.screen, theme.SHADOW, menu_r.move(2, 4), border_radius=10)
            pygame.draw.rect(self.screen, theme.PANEL_BG, menu_r, border_radius=10)
            pygame.draw.rect(self.screen, theme.PANEL_BORDER, menu_r, width=2, border_radius=10)
            for i, ex in enumerate(EXAMPLES):
                ir = pygame.Rect(menu_r.left + 6, menu_r.top + 6 + i * item_h, menu_w - 12, item_h - 2)
                if ir.collidepoint(mpos):
                    pygame.draw.rect(self.screen, theme.EDITOR_SELECTION, ir, border_radius=6)
                lbl = ex["name_hu"] if self.lang == "hu" else ex["name_en"]
                ts = self.f_btn.render(f"{i + 1}. {lbl}", True, theme.TEXT)
                self.screen.blit(ts, (ir.left + 8, ir.top + 4))
                self.example_rects.append((ir, i))

        if self.show_help:
            self._draw_help_overlay(mpos)

    def _draw_help_overlay(self, mpos: tuple[int, int]) -> None:
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((34, 28, 60, 140))
        self.screen.blit(dim, (0, 0))

        cw = min(1140, w - 40)
        ch = min(610, h - 50)
        card = pygame.Rect((w - cw) // 2, (h - ch) // 2, cw, ch)
        self.help_card_rect = card
        pygame.draw.rect(self.screen, theme.PANEL_BG, card, border_radius=16)
        pygame.draw.rect(self.screen, theme.PANEL_BORDER, card, width=3, border_radius=16)

        hdr = self.f_title.render(tr(self.lang, "help_title"), True, theme.TEXT)
        self.screen.blit(hdr, (card.left + 24, card.top + 16))

        close_r = pygame.Rect(card.right - 160, card.top + 14, 140, 32)
        self.help_close_rect = close_r
        Button(close_r, tr(self.lang, "help_close"), theme.BTN_PINK).draw(
            self.screen, self.f_btn, hover=close_r.collidepoint(mpos)
        )

        sections = tr(self.lang, "help_sections")
        col_w = (cw - 60) // 2
        row_h = (ch - 86) // 2
        for idx, (sec_title, lines) in enumerate(sections):
            col = idx % 2
            row = idx // 2
            sx = card.left + 22 + col * (col_w + 16)
            sy = card.top + 62 + row * (row_h + 10)
            box = pygame.Rect(sx, sy, col_w, row_h - 4)
            pygame.draw.rect(self.screen, (248, 246, 255), box, border_radius=10)
            pygame.draw.rect(self.screen, theme.PANEL_BORDER, box, width=1, border_radius=10)
            st = self.f_help_h.render(sec_title, True, theme.SYN_CONTROL)
            self.screen.blit(st, (box.left + 12, box.top + 8))
            ly = box.top + 34
            for ln in lines:
                ls = self.f_mono.render(ln, True, theme.TEXT)
                self.screen.blit(ls, (box.left + 12, ly))
                ly += 21

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.VIDEORESIZE:
            nw = max(theme.MIN_WIDTH, event.w)
            nh = max(theme.MIN_HEIGHT, event.h)
            self.screen = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F1:
                self.show_help = not self.show_help
                self.show_examples = False
                self.audio.play("click")
                return
            if event.key == pygame.K_ESCAPE:
                if self.show_help:
                    self.show_help = False
                    return
                if self.show_examples:
                    self.show_examples = False
                    return
                if self.is_executing:
                    self.stop_program()
                    return
            if event.key == pygame.K_F5 or (
                event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and (event.mod & pygame.KMOD_CTRL)
            ):
                self.show_help = False
                self.show_examples = False
                self.run_program(instant=False)
                return

        if self.show_help:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.help_close_rect.collidepoint(event.pos) or not self.help_card_rect.collidepoint(event.pos):
                    self.show_help = False
                    self.audio.play("click")
            return

        if self.show_examples and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for r, idx in self.example_rects:
                if r.collidepoint(event.pos):
                    self.load_example(idx, run_now=True)
                    return
            if "examples" not in self.buttons or not self.buttons["examples"].rect.collidepoint(event.pos):
                self.show_examples = False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, btn in self.buttons.items():
                if btn.enabled and btn.rect.collidepoint(event.pos):
                    self._handle_button(key)
                    return
            for sw_rect, idx in self.palette_rects:
                if sw_rect.collidepoint(event.pos):
                    self._insert_palette_color(idx)
                    return

        self.editor.handle_event(event)

    def _handle_button(self, key: str) -> None:
        if key == "run":
            self.run_program(instant=False)
        elif key == "stop":
            self.stop_program()
        elif key == "clear":
            self.clear_canvas()
        elif key == "speed":
            self._cycle_speed()
        elif key == "grid":
            self._toggle_grid()
        elif key == "examples":
            self.show_examples = not self.show_examples
            self.audio.play("click")
        elif key == "help":
            self.show_help = not self.show_help
            self.show_examples = False
            self.audio.play("click")
        elif key == "lang":
            self._toggle_lang()
        elif key == "music":
            self._toggle_music()
        elif key == "sfx":
            self._toggle_sfx()
        elif key == "save_slot":
            self.save_to_active_slot()
        elif key in ("save_file", "load_file", "save_png"):
            self._pending_dialog = key
        elif key.startswith("slot_"):
            self.select_slot(int(key.split("_")[1]))

    def run_loop(self) -> None:
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            self._run_pending_dialog()
            self.step_animation()
            self.draw()
            pygame.display.flip()
            self.clock.tick(theme.FPS)
        pygame.quit()


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    mute = "--mute" in args
    app = TuxoLogoApp(mute=mute)
    app.run_loop()
