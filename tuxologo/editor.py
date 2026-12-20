"""Multiline Logo code editor with syntax highlighting, selection, undo/redo, clipboard, and IBus-safe UTF-8."""
from __future__ import annotations

import re
import shutil
import subprocess
import time

import pygame

from .interpreter import BUILTIN_FUNCS, COMMAND_ALIASES, CONTROL_KEYWORDS, LOGIC_WORDS, _canon
from . import theme

_TOKEN_RE = re.compile(
    r"(;.*$|//.*$|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|#.*$|"
    r'"[^"\n]*"?|:[^\s\[\](),;]+|'
    r"\b\d+(?:\.\d+)?\b|"
    r"[\[\]()]|"
    r"==|!=|<=|>=|<>|[+\-*/%^=<>]|"
    r"[^\s\[\](),;+\-*/%^=<>]+)"
)


def _clipboard_get() -> str:
    for cmd in (["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"]):
        if shutil.which(cmd[0]):
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
                if out.returncode == 0:
                    return out.stdout
            except Exception:
                pass
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        txt = r.clipboard_get()
        r.destroy()
        return txt
    except Exception:
        pass
    try:
        raw = pygame.scrap.get(pygame.SCRAP_TEXT)
        if raw:
            return raw.decode("utf-8", errors="ignore").rstrip("\x00")
    except Exception:
        pass
    return ""


def _clipboard_set(text: str) -> None:
    for cmd in (["xclip", "-selection", "clipboard", "-i"], ["xsel", "--clipboard", "--input"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text, text=True, timeout=2, check=False)
                return
            except Exception:
                pass
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        r.clipboard_clear()
        r.clipboard_append(text)
        r.update()
        r.destroy()
        return
    except Exception:
        pass
    try:
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
    except Exception:
        pass


def _token_color(tok: str) -> tuple[int, int, int]:
    if tok.startswith(";") or tok.startswith("//"):
        return theme.SYN_COMMENT
    if tok.startswith("#"):
        if len(tok) in (4, 7) and all(c in "0123456789abcdefABCDEF" for c in tok[1:]):
            return theme.SYN_COLOR
        return theme.SYN_COMMENT
    if tok.startswith(":"):
        return theme.SYN_VARIABLE
    if tok.startswith('"'):
        return theme.SYN_COLOR
    if tok[0].isdigit():
        return theme.SYN_NUMBER
    if tok in "[]()":
        return theme.SYN_BRACKET
    if tok in ("==", "!=", "<=", ">=", "<>", "+", "-", "*", "/", "%", "^", "=", "<", ">"):
        return theme.SYN_OPERATOR
    low = tok.lower()
    if low in theme.NAMED_COLORS or theme.strip_accents(low) in theme.NAMED_COLORS:
        return theme.SYN_COLOR
    cname = _canon(tok)
    op = COMMAND_ALIASES.get(cname)
    if op in CONTROL_KEYWORDS or cname in LOGIC_WORDS:
        return theme.SYN_CONTROL
    if op is not None or cname in BUILTIN_FUNCS:
        return theme.SYN_COMMAND
    return theme.SYN_DEFAULT


class CodeEditor:
    """Multiline pygame code editor with line numbers, syntax colors, selection, and undo/redo."""

    def __init__(self, font_size: int = 16):
        self.font = pygame.font.SysFont("dejavusansmono,ubuntumono,liberationmono,monospace", font_size)
        self.line_h = self.font.get_linesize() + 3
        self.char_w = max(8, self.font.size("M")[0])
        self.gutter_w = 46
        self.pad_x = 10
        self.pad_y = 8

        self.lines: list[str] = [""]
        self.cursor_row = 0
        self.cursor_col = 0
        self.sel_anchor: tuple[int, int] | None = None
        self.scroll_y = 0
        self.scroll_x = 0
        self.focused = True
        self.dragging = False
        self.error_line: int | None = None  # 1-based

        self._undo_stack: list[tuple[list[str], int, int]] = []
        self._redo_stack: list[tuple[list[str], int, int]] = []
        self._blink_t0 = time.monotonic()
        self._last_textinput: tuple[str, float] = ("", 0.0)
        self.rect = pygame.Rect(0, 0, 400, 400)

    def get_text(self) -> str:
        return "\n".join(self.lines)

    def set_text(self, text: str, reset_undo: bool = True) -> None:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self.lines = text.split("\n") if text else [""]
        self.cursor_row = 0
        self.cursor_col = 0
        self.sel_anchor = None
        self.scroll_y = 0
        self.scroll_x = 0
        self.error_line = None
        if reset_undo:
            self._undo_stack.clear()
            self._redo_stack.clear()

    def _push_undo(self) -> None:
        self._undo_stack.append((self.lines.copy(), self.cursor_row, self.cursor_col))
        if len(self._undo_stack) > 120:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self) -> None:
        if not self._undo_stack:
            return
        self._redo_stack.append((self.lines.copy(), self.cursor_row, self.cursor_col))
        self.lines, self.cursor_row, self.cursor_col = self._undo_stack.pop()
        self.sel_anchor = None
        self._ensure_cursor_visible()

    def redo(self) -> None:
        if not self._redo_stack:
            return
        self._undo_stack.append((self.lines.copy(), self.cursor_row, self.cursor_col))
        self.lines, self.cursor_row, self.cursor_col = self._redo_stack.pop()
        self.sel_anchor = None
        self._ensure_cursor_visible()

    def _selection_range(self) -> tuple[tuple[int, int], tuple[int, int]] | None:
        if self.sel_anchor is None:
            return None
        a = self.sel_anchor
        b = (self.cursor_row, self.cursor_col)
        if a == b:
            return None
        return (a, b) if a < b else (b, a)

    def get_selected_text(self) -> str:
        rng = self._selection_range()
        if not rng:
            return ""
        (r1, c1), (r2, c2) = rng
        if r1 == r2:
            return self.lines[r1][c1:c2]
        parts = [self.lines[r1][c1:]]
        for r in range(r1 + 1, r2):
            parts.append(self.lines[r])
        parts.append(self.lines[r2][:c2])
        return "\n".join(parts)

    def _delete_selection(self) -> bool:
        rng = self._selection_range()
        if not rng:
            return False
        (r1, c1), (r2, c2) = rng
        prefix = self.lines[r1][:c1]
        suffix = self.lines[r2][c2:]
        self.lines[r1 : r2 + 1] = [prefix + suffix]
        self.cursor_row, self.cursor_col = r1, c1
        self.sel_anchor = None
        return True

    def insert_text(self, text: str) -> None:
        if not text:
            return
        self._push_undo()
        self._delete_selection()
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        parts = text.split("\n")
        cur = self.lines[self.cursor_row]
        before = cur[: self.cursor_col]
        after = cur[self.cursor_col :]
        if len(parts) == 1:
            self.lines[self.cursor_row] = before + parts[0] + after
            self.cursor_col += len(parts[0])
        else:
            new_lines = [before + parts[0]] + parts[1:-1] + [parts[-1] + after]
            self.lines[self.cursor_row : self.cursor_row + 1] = new_lines
            self.cursor_row += len(parts) - 1
            self.cursor_col = len(parts[-1])
        self.error_line = None
        self._blink_t0 = time.monotonic()
        self._ensure_cursor_visible()

    def _visible_rows(self) -> int:
        return max(1, (self.rect.height - 2 * self.pad_y) // self.line_h)

    def _ensure_cursor_visible(self) -> None:
        vis = self._visible_rows()
        if self.cursor_row < self.scroll_y:
            self.scroll_y = self.cursor_row
        elif self.cursor_row >= self.scroll_y + vis:
            self.scroll_y = self.cursor_row - vis + 1
        max_scroll = max(0, len(self.lines) - vis)
        self.scroll_y = max(0, min(self.scroll_y, max_scroll))

        # Horizontal scroll
        text_w = max(40, self.rect.width - self.gutter_w - 2 * self.pad_x)
        cur_px = self.font.size(self.lines[self.cursor_row][: self.cursor_col])[0]
        if cur_px < self.scroll_x:
            self.scroll_x = max(0, cur_px - 24)
        elif cur_px > self.scroll_x + text_w - 16:
            self.scroll_x = cur_px - text_w + 24

    def _pos_from_mouse(self, mx: int, my: int) -> tuple[int, int]:
        rel_y = my - self.rect.top - self.pad_y
        row = self.scroll_y + max(0, rel_y // self.line_h)
        row = max(0, min(row, len(self.lines) - 1))
        rel_x = mx - (self.rect.left + self.gutter_w + self.pad_x) + self.scroll_x
        line = self.lines[row]
        if rel_x <= 0:
            return (row, 0)
        best_col = len(line)
        for c in range(len(line) + 1):
            w = self.font.size(line[:c])[0]
            if w >= rel_x:
                if c > 0 and abs(self.font.size(line[: c - 1])[0] - rel_x) < abs(w - rel_x):
                    best_col = c - 1
                else:
                    best_col = c
                break
        return (row, best_col)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle mouse/keyboard events. Returns True if consumed."""
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                self.focused = True
                if event.button == 1:
                    row, col = self._pos_from_mouse(*event.pos)
                    if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                        if self.sel_anchor is None:
                            self.sel_anchor = (self.cursor_row, self.cursor_col)
                    else:
                        self.sel_anchor = (row, col)
                    self.cursor_row, self.cursor_col = row, col
                    self.dragging = True
                    self._blink_t0 = time.monotonic()
                    return True
                if event.button == 4:
                    self.scroll_y = max(0, self.scroll_y - 3)
                    return True
                if event.button == 5:
                    max_s = max(0, len(self.lines) - self._visible_rows())
                    self.scroll_y = min(max_s, self.scroll_y + 3)
                    return True
            else:
                if event.button == 1:
                    self.focused = False
                    self.dragging = False
                return False

        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            max_s = max(0, len(self.lines) - self._visible_rows())
            self.scroll_y = max(0, min(max_s, self.scroll_y - event.y * 3))
            return True

        if event.type == pygame.MOUSEMOTION and self.dragging:
            self.cursor_row, self.cursor_col = self._pos_from_mouse(*event.pos)
            self._ensure_cursor_visible()
            return True

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = False
                if self.sel_anchor == (self.cursor_row, self.cursor_col):
                    self.sel_anchor = None
                return True

        if not self.focused:
            return False

        # UTF-8 text input (handles Hungarian accents cleanly via SDL2 / IBus)
        if event.type == pygame.TEXTINPUT:
            txt = event.text
            if txt and not (pygame.key.get_mods() & pygame.KMOD_CTRL):
                now = time.monotonic()
                # Guard against rare IBus double-delivery within 8ms for same single char
                if txt == self._last_textinput[0] and (now - self._last_textinput[1]) < 0.008:
                    return True
                self._last_textinput = (txt, now)
                self.insert_text(txt)
                return True

        if event.type == pygame.KEYDOWN:
            mods = event.mod
            ctrl = bool(mods & pygame.KMOD_CTRL)
            shift = bool(mods & pygame.KMOD_SHIFT)
            k = event.key

            if ctrl:
                if k == pygame.K_a:
                    self.sel_anchor = (0, 0)
                    self.cursor_row = len(self.lines) - 1
                    self.cursor_col = len(self.lines[-1])
                    return True
                if k == pygame.K_c:
                    sel = self.get_selected_text()
                    if sel:
                        _clipboard_set(sel)
                    return True
                if k == pygame.K_x:
                    sel = self.get_selected_text()
                    if sel:
                        _clipboard_set(sel)
                        self._push_undo()
                        self._delete_selection()
                        self._ensure_cursor_visible()
                    return True
                if k == pygame.K_v:
                    clip = _clipboard_get()
                    if clip:
                        self.insert_text(clip)
                    return True
                if k == pygame.K_z:
                    if shift:
                        self.redo()
                    else:
                        self.undo()
                    return True
                if k == pygame.K_y:
                    self.redo()
                    return True
                return False

            if k == pygame.K_BACKSPACE:
                self._push_undo()
                if not self._delete_selection():
                    if self.cursor_col > 0:
                        ln = self.lines[self.cursor_row]
                        self.lines[self.cursor_row] = ln[: self.cursor_col - 1] + ln[self.cursor_col :]
                        self.cursor_col -= 1
                    elif self.cursor_row > 0:
                        prev_len = len(self.lines[self.cursor_row - 1])
                        self.lines[self.cursor_row - 1] += self.lines[self.cursor_row]
                        del self.lines[self.cursor_row]
                        self.cursor_row -= 1
                        self.cursor_col = prev_len
                self.error_line = None
                self._blink_t0 = time.monotonic()
                self._ensure_cursor_visible()
                return True

            if k == pygame.K_DELETE:
                self._push_undo()
                if not self._delete_selection():
                    ln = self.lines[self.cursor_row]
                    if self.cursor_col < len(ln):
                        self.lines[self.cursor_row] = ln[: self.cursor_col] + ln[self.cursor_col + 1 :]
                    elif self.cursor_row + 1 < len(self.lines):
                        self.lines[self.cursor_row] += self.lines[self.cursor_row + 1]
                        del self.lines[self.cursor_row + 1]
                self.error_line = None
                self._blink_t0 = time.monotonic()
                self._ensure_cursor_visible()
                return True

            if k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                cur_line = self.lines[self.cursor_row][: self.cursor_col]
                indent = len(cur_line) - len(cur_line.lstrip(" "))
                if cur_line.rstrip().endswith("["):
                    indent += 2
                self.insert_text("\n" + " " * indent)
                return True

            if k == pygame.K_TAB:
                self.insert_text("  ")
                return True

            # Navigation keys
            if k in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN,
                     pygame.K_HOME, pygame.K_END, pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                if shift:
                    if self.sel_anchor is None:
                        self.sel_anchor = (self.cursor_row, self.cursor_col)
                else:
                    self.sel_anchor = None

                if k == pygame.K_LEFT:
                    if self.cursor_col > 0:
                        self.cursor_col -= 1
                    elif self.cursor_row > 0:
                        self.cursor_row -= 1
                        self.cursor_col = len(self.lines[self.cursor_row])
                elif k == pygame.K_RIGHT:
                    if self.cursor_col < len(self.lines[self.cursor_row]):
                        self.cursor_col += 1
                    elif self.cursor_row + 1 < len(self.lines):
                        self.cursor_row += 1
                        self.cursor_col = 0
                elif k == pygame.K_UP:
                    if self.cursor_row > 0:
                        self.cursor_row -= 1
                        self.cursor_col = min(self.cursor_col, len(self.lines[self.cursor_row]))
                elif k == pygame.K_DOWN:
                    if self.cursor_row + 1 < len(self.lines):
                        self.cursor_row += 1
                        self.cursor_col = min(self.cursor_col, len(self.lines[self.cursor_row]))
                elif k == pygame.K_HOME:
                    self.cursor_col = 0
                elif k == pygame.K_END:
                    self.cursor_col = len(self.lines[self.cursor_row])
                elif k == pygame.K_PAGEUP:
                    self.cursor_row = max(0, self.cursor_row - self._visible_rows())
                    self.cursor_col = min(self.cursor_col, len(self.lines[self.cursor_row]))
                elif k == pygame.K_PAGEDOWN:
                    self.cursor_row = min(len(self.lines) - 1, self.cursor_row + self._visible_rows())
                    self.cursor_col = min(self.cursor_col, len(self.lines[self.cursor_row]))

                self._blink_t0 = time.monotonic()
                self._ensure_cursor_visible()
                return True

        return False

    def draw(self, surf: pygame.Surface, rect: pygame.Rect) -> None:
        self.rect = rect
        pygame.draw.rect(surf, theme.EDITOR_BG, rect, border_radius=12)
        gutter_rect = pygame.Rect(rect.left, rect.top, self.gutter_w, rect.height)
        pygame.draw.rect(surf, theme.EDITOR_GUTTER, gutter_rect, border_top_left_radius=12, border_bottom_left_radius=12)
        pygame.draw.line(surf, theme.PANEL_BORDER, (rect.left + self.gutter_w, rect.top), (rect.left + self.gutter_w, rect.bottom), 1)

        prev_clip = surf.get_clip()
        surf.set_clip(rect.inflate(-2, -2))

        vis = self._visible_rows() + 1
        end_row = min(len(self.lines), self.scroll_y + vis)
        sel = self._selection_range()
        text_left = rect.left + self.gutter_w + self.pad_x

        for row in range(self.scroll_y, end_row):
            y = rect.top + self.pad_y + (row - self.scroll_y) * self.line_h
            line = self.lines[row]

            # Highlight error line or active line
            if self.error_line == row + 1:
                pygame.draw.rect(surf, theme.EDITOR_ERROR_LINE, (rect.left + self.gutter_w + 1, y, rect.width - self.gutter_w - 2, self.line_h))
                pygame.draw.rect(surf, theme.EDITOR_ERROR_BAR, (rect.left, y, 4, self.line_h))
            elif self.focused and row == self.cursor_row:
                pygame.draw.rect(surf, theme.EDITOR_ACTIVE_LINE, (rect.left + self.gutter_w + 1, y, rect.width - self.gutter_w - 2, self.line_h))

            # Selection highlight
            if sel is not None:
                (r1, c1), (r2, c2) = sel
                if r1 <= row <= r2:
                    sc1 = c1 if row == r1 else 0
                    sc2 = c2 if row == r2 else len(line)
                    sx1 = text_left - self.scroll_x + self.font.size(line[:sc1])[0]
                    sx2 = text_left - self.scroll_x + self.font.size(line[:sc2])[0]
                    if row < r2:
                        sx2 += self.char_w // 2
                    if sx2 > sx1:
                        pygame.draw.rect(surf, theme.EDITOR_SELECTION, (sx1, y, sx2 - sx1, self.line_h))

            # Line number
            num_surf = self.font.render(str(row + 1), True, theme.EDITOR_GUTTER_TEXT)
            surf.blit(num_surf, (rect.left + self.gutter_w - num_surf.get_width() - 8, y + 1))

            # Syntax-highlighted line
            sub_clip = pygame.Rect(rect.left + self.gutter_w + 2, rect.top + 2, rect.width - self.gutter_w - 4, rect.height - 4)
            surf.set_clip(sub_clip)
            pos = 0
            x_cur = text_left - self.scroll_x
            for m in _TOKEN_RE.finditer(line):
                if m.start() > pos:
                    gap = line[pos : m.start()]
                    x_cur += self.font.size(gap)[0]
                tok = m.group(0)
                col = _token_color(tok)
                ts = self.font.render(tok, True, col)
                surf.blit(ts, (x_cur, y + 1))
                x_cur += ts.get_width()
                pos = m.end()
            surf.set_clip(rect.inflate(-2, -2))

        # Blinking cursor
        if self.focused and self.scroll_y <= self.cursor_row < end_row:
            if int((time.monotonic() - self._blink_t0) * 2.0) % 2 == 0:
                cy = rect.top + self.pad_y + (self.cursor_row - self.scroll_y) * self.line_h
                cx = text_left - self.scroll_x + self.font.size(self.lines[self.cursor_row][: self.cursor_col])[0]
                if cx >= rect.left + self.gutter_w + 2:
                    pygame.draw.line(surf, theme.EDITOR_CURSOR, (cx, cy + 1), (cx, cy + self.line_h - 2), 2)

        # Scrollbar indicator if needed
        if len(self.lines) > self._visible_rows():
            track_h = rect.height - 16
            thumb_h = max(24, int(track_h * self._visible_rows() / len(self.lines)))
            max_s = max(1, len(self.lines) - self._visible_rows())
            thumb_y = rect.top + 8 + int((track_h - thumb_h) * (self.scroll_y / max_s))
            pygame.draw.rect(surf, (198, 190, 224), (rect.right - 8, thumb_y, 5, thumb_h), border_radius=3)

        surf.set_clip(prev_clip)
        pygame.draw.rect(surf, theme.PANEL_BORDER, rect, width=2, border_radius=12)
