"""Procedural top-down Tuxo penguin cursor and window icon."""
from __future__ import annotations

import pygame


def create_tuxo_cursor(size: int = 96) -> pygame.Surface:
    """Create a cute, crisp top-down Tuxo penguin facing UP (0 degrees).

    Features: glossy dark-navy body & outstretched flippers, white belly peeking
    at front/sides, pastel ice-blue scarf with fluttering tails, bright orange
    beak pointing clearly upward, cute eyes with specular highlights, and tiny
    orange webbed feet peeking behind.
    """
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    s = size / 96.0
    cx = size / 2.0
    cy = size / 2.0

    def p(x: float, y: float) -> tuple[int, int]:
        return (int(round(cx + x * s)), int(round(cy + y * s)))

    def r(v: float) -> int:
        return max(1, int(round(v * s)))

    # Soft drop shadow
    shadow = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (30, 34, 62, 46), pygame.Rect(p(-24, -18), (r(48), r(52))))
    surf.blit(shadow, (r(2), r(4)))

    # Little orange webbed feet peeking slightly behind
    foot_col = (248, 146, 46)
    foot_edge = (206, 98, 22)
    for sign in (-1, 1):
        pts = [p(sign * 7, 22), p(sign * 16, 31), p(sign * 6, 30)]
        pygame.draw.polygon(surf, foot_col, pts)
        pygame.draw.polygon(surf, foot_edge, pts, max(1, r(1.4)))

    # Outstretched flippers (left & right, slightly swept back)
    navy = (34, 44, 72)
    navy_dark = (22, 30, 52)
    navy_hi = (66, 82, 124)
    for sign in (-1, 1):
        flip = [
            p(sign * 16, -6),
            p(sign * 38, 4),
            p(sign * 34, 15),
            p(sign * 16, 12),
        ]
        pygame.draw.polygon(surf, navy, flip)
        pygame.draw.polygon(surf, navy_dark, flip, max(1, r(1.6)))

    # Main oval body (dark navy)
    body_rect = pygame.Rect(p(-21, -20), (r(42), r(46)))
    pygame.draw.ellipse(surf, navy, body_rect)
    pygame.draw.ellipse(surf, navy_dark, body_rect, max(1, r(1.8)))

    # White belly peeking at front/shoulders
    belly_rect = pygame.Rect(p(-15, -24), (r(30), r(24)))
    pygame.draw.ellipse(surf, (248, 251, 255), belly_rect)

    # Pastel ice-blue scarf around neck + fluttering tails behind
    scarf_col = (132, 208, 252)
    scarf_edge = (76, 158, 218)
    tail1 = [p(6, 10), p(14, 29), p(20, 26), p(12, 8)]
    tail2 = [p(1, 12), p(6, 26), p(11, 24), p(6, 10)]
    pygame.draw.polygon(surf, scarf_col, tail1)
    pygame.draw.polygon(surf, scarf_edge, tail1, max(1, r(1.2)))
    pygame.draw.polygon(surf, scarf_col, tail2)
    pygame.draw.polygon(surf, scarf_edge, tail2, max(1, r(1.2)))

    scarf_band = pygame.Rect(p(-18, -11), (r(36), r(20)))
    pygame.draw.ellipse(surf, scarf_col, scarf_band)
    pygame.draw.ellipse(surf, scarf_edge, scarf_band, max(1, r(1.5)))

    # Glossy dark-navy head
    head_rect = pygame.Rect(p(-16, -24), (r(32), r(30)))
    pygame.draw.ellipse(surf, navy, head_rect)
    pygame.draw.ellipse(surf, navy_dark, head_rect, max(1, r(1.6)))

    # Soft ice-blue specular sheen on top of head
    sheen_rect = pygame.Rect(p(-9, -18), (r(16), r(10)))
    pygame.draw.ellipse(surf, navy_hi, sheen_rect)

    # Bright orange beak pointing clearly UP (heading direction!)
    beak_pts = [p(-7, -21), p(0, -39), p(7, -21), p(0, -18)]
    pygame.draw.polygon(surf, (255, 148, 36), beak_pts)
    pygame.draw.polygon(surf, (214, 96, 18), beak_pts, max(1, r(1.6)))
    pygame.draw.polygon(surf, (255, 198, 92), [p(-3, -23), p(0, -34), p(2, -23)])

    # Cute forward-looking eyes
    for sign in (-1, 1):
        ex, ey = p(sign * 7.5, -18)
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), r(4.5))
        pygame.draw.circle(surf, (26, 30, 48), p(sign * 7.2, -19.5), r(2.4))
        pygame.draw.circle(surf, (255, 255, 255), p(sign * 6.4, -20.4), r(1.0))

    return surf


def create_app_icon() -> pygame.Surface:
    """Create a 64x64 rounded pastel window icon with top-down Tuxo."""
    icon = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(icon, (132, 208, 252), (2, 2, 60, 60), border_radius=16)
    pygame.draw.rect(icon, (76, 150, 214), (2, 2, 60, 60), width=3, border_radius=16)
    tux = create_tuxo_cursor(56)
    icon.blit(tux, (4, 4))
    return icon
