"""Drawing canvas with Logo coordinates, crisp line rendering, numpy flood fill, and PNG export."""
from __future__ import annotations

from collections import deque
import os

import numpy as np
import pygame

from .art import create_tuxo_cursor
from .interpreter import DrawStep
from .theme import CANVAS_SIZE


class DrawingCanvas:
    """Square drawing surface with center origin (0, 0), +Y up, and 0 deg = North."""

    def __init__(self, size: int = CANVAS_SIZE):
        self.size = size
        self.surface = pygame.Surface((size, size))
        self.bg_color: tuple[int, int, int] = (255, 255, 255)
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0
        self.pen_down = True
        self.pen_color: tuple[int, int, int] = (28, 30, 44)
        self.pen_width = 2
        self.turtle_visible = True
        self._cursor_hi = create_tuxo_cursor(96)
        self.reset()

    def reset(self, bg_color: tuple[int, int, int] = (255, 255, 255)) -> None:
        self.bg_color = bg_color
        self.surface.fill(bg_color)
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0
        self.pen_down = True
        self.pen_color = (28, 30, 44)
        self.pen_width = 2
        self.turtle_visible = True

    def clean(self) -> None:
        self.surface.fill(self.bg_color)

    def to_pixel(self, x: float, y: float) -> tuple[int, int]:
        half = self.size // 2
        return (int(round(half + x)), int(round(half - y)))

    def apply_step(self, step: DrawStep) -> None:
        k = step.kind
        if k == "line":
            p1 = self.to_pixel(step.x1, step.y1)
            p2 = self.to_pixel(step.x2, step.y2)
            w = max(1, int(step.width))
            pygame.draw.line(self.surface, step.color, p1, p2, w)
            if w > 2:
                rad = w // 2
                pygame.draw.circle(self.surface, step.color, p1, rad)
                pygame.draw.circle(self.surface, step.color, p2, rad)
            self.x, self.y, self.heading = step.x2, step.y2, step.heading
            self.pen_color = step.color
            self.pen_width = w
        elif k == "move":
            self.x, self.y, self.heading = step.x2, step.y2, step.heading
        elif k == "turn":
            self.x, self.y, self.heading = step.x2, step.y2, step.heading
        elif k == "pen":
            self.pen_down = step.flag
        elif k == "color":
            self.pen_color = step.color
        elif k == "width":
            self.pen_width = max(1, int(step.width))
        elif k == "visible":
            self.turtle_visible = step.flag
        elif k == "bg":
            self.bg_color = step.color
            self.surface.fill(self.bg_color)
        elif k == "clear":
            self.surface.fill(self.bg_color)
            self.x, self.y, self.heading = 0.0, 0.0, 0.0
        elif k == "clean":
            self.surface.fill(self.bg_color)
        elif k == "dot":
            p = self.to_pixel(step.x1, step.y1)
            pygame.draw.circle(self.surface, step.color, p, max(1, int(round(step.radius))))
        elif k == "fill":
            px, py = self.to_pixel(step.x1, step.y1)
            self.flood_fill(px, py, step.color)

    def flood_fill(self, start_x: int, start_y: int, fill_color: tuple[int, int, int]) -> bool:
        """Fast 4-connected scanline flood fill using numpy pixel array."""
        w, h = self.size, self.size
        if not (0 <= start_x < w and 0 <= start_y < h):
            return False

        arr = pygame.surfarray.pixels3d(self.surface)
        try:
            target = (int(arr[start_x, start_y, 0]), int(arr[start_x, start_y, 1]), int(arr[start_x, start_y, 2]))
            if target == fill_color:
                return False

            match = (
                (arr[:, :, 0] == target[0])
                & (arr[:, :, 1] == target[1])
                & (arr[:, :, 2] == target[2])
            ).T.copy()
            filled = np.zeros((h, w), dtype=bool)

            queue: deque[tuple[int, int]] = deque([(start_x, start_y)])
            while queue:
                x, y = queue.popleft()
                row_m = match[y]
                row_f = filled[y]
                if not row_m[x] or row_f[x]:
                    continue

                lx = x
                while lx > 0 and row_m[lx - 1] and not row_f[lx - 1]:
                    lx -= 1
                rx = x
                while rx + 1 < w and row_m[rx + 1] and not row_f[rx + 1]:
                    rx += 1

                row_f[lx : rx + 1] = True

                for ny in (y - 1, y + 1):
                    if 0 <= ny < h:
                        nm = match[ny]
                        nf = filled[ny]
                        in_span = False
                        for nx in range(lx, rx + 1):
                            if nm[nx] and not nf[nx]:
                                if not in_span:
                                    queue.append((nx, ny))
                                    in_span = True
                            else:
                                in_span = False

            mask_t = filled.T
            arr[mask_t, 0] = fill_color[0]
            arr[mask_t, 1] = fill_color[1]
            arr[mask_t, 2] = fill_color[2]
            return True
        finally:
            del arr

    def export_png(self, path: str) -> str:
        """Save the clean drawing canvas (without grid or Tuxo cursor) as PNG."""
        if not path.lower().endswith(".png"):
            path += ".png"
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        pygame.image.save(self.surface, path)
        return path

    def render_to(
        self,
        dest: pygame.Surface,
        rect: pygame.Rect,
        show_grid: bool = True,
        grid_font: pygame.font.Font | None = None,
    ) -> None:
        """Blit canvas scaled into rect, plus optional coordinate grid and Tuxo cursor."""
        if rect.width == self.size and rect.height == self.size:
            dest.blit(self.surface, rect.topleft)
            scale = 1.0
        else:
            scaled = pygame.transform.smoothscale(self.surface, (rect.width, rect.height))
            dest.blit(scaled, rect.topleft)
            scale = rect.width / self.size

        if show_grid:
            self._draw_grid(dest, rect, scale, grid_font)

        if self.turtle_visible:
            self._draw_turtle(dest, rect, scale)

    def _draw_grid(
        self,
        dest: pygame.Surface,
        rect: pygame.Rect,
        scale: float,
        font: pygame.font.Font | None,
    ) -> None:
        overlay = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        cx = rect.width / 2.0
        cy = rect.height / 2.0
        lum = 0.299 * self.bg_color[0] + 0.587 * self.bg_color[1] + 0.114 * self.bg_color[2]
        minor = (120, 140, 190, 42) if lum > 128 else (180, 205, 255, 42)
        axis = (90, 118, 196, 92) if lum > 128 else (170, 206, 255, 92)
        txt_col = (110, 122, 168, 150) if lum > 128 else (180, 200, 240, 160)

        step = 50
        max_coord = int(self.size // 2)
        for v in range(-max_coord, max_coord + 1, step):
            px = int(round(cx + v * scale))
            py = int(round(cy - v * scale))
            col = axis if v == 0 else minor
            if 0 <= px < rect.width:
                pygame.draw.line(overlay, col, (px, 0), (px, rect.height), 1)
            if 0 <= py < rect.height:
                pygame.draw.line(overlay, col, (0, py), (rect.width, py), 1)
            if font and v != 0 and v % 100 == 0:
                if 12 < px < rect.width - 28:
                    lbl = font.render(str(v), True, txt_col[:3])
                    lbl.set_alpha(txt_col[3])
                    overlay.blit(lbl, (px + 3, int(cy) + 2))
                if 12 < py < rect.height - 18:
                    lbl = font.render(str(v), True, txt_col[:3])
                    lbl.set_alpha(txt_col[3])
                    overlay.blit(lbl, (int(cx) + 4, py - 8))

        dest.blit(overlay, rect.topleft)

    def _draw_turtle(self, dest: pygame.Surface, rect: pygame.Rect, scale: float) -> None:
        px, py = self.to_pixel(self.x, self.y)
        sx = rect.left + int(round(px * scale))
        sy = rect.top + int(round(py * scale))
        target_scale = 0.46 * scale
        rotated = pygame.transform.rotozoom(self._cursor_hi, -self.heading, target_scale)
        rrect = rotated.get_rect(center=(sx, sy))
        prev_clip = dest.get_clip()
        dest.set_clip(rect)
        dest.blit(rotated, rrect)
        dest.set_clip(prev_clip)
