"""Pastel Tuxo family theme, layout constants, and Logo named colors."""
from __future__ import annotations

import os
import unicodedata

WIDTH, HEIGHT = 1280, 760
MIN_WIDTH, MIN_HEIGHT = 1024, 640
FPS = 60
CANVAS_SIZE = 680

# Pastel Tuxo UI palette
BG_TOP = (252, 243, 252)
BG_BOTTOM = (224, 241, 255)
PANEL_BG = (255, 255, 255)
PANEL_BORDER = (218, 206, 242)
SHADOW = (196, 182, 224)

TEXT = (60, 48, 98)
TEXT_SOFT = (122, 110, 156)
WHITE = (255, 255, 255)
GOOD = (46, 166, 108)
WRONG = (232, 68, 98)
WARN = (230, 148, 36)

# Editor colors
EDITOR_BG = (250, 251, 255)
EDITOR_GUTTER = (238, 234, 250)
EDITOR_GUTTER_TEXT = (140, 130, 172)
EDITOR_CURSOR = (66, 118, 228)
EDITOR_SELECTION = (196, 224, 255)
EDITOR_ACTIVE_LINE = (242, 246, 255)
EDITOR_ERROR_LINE = (255, 224, 230)
EDITOR_ERROR_BAR = (232, 68, 98)

# Syntax highlighting
SYN_DEFAULT = (58, 48, 92)
SYN_COMMENT = (146, 140, 170)
SYN_COMMAND = (44, 106, 212)
SYN_CONTROL = (164, 62, 198)
SYN_NUMBER = (216, 112, 24)
SYN_COLOR = (22, 150, 128)
SYN_VARIABLE = (214, 64, 116)
SYN_BRACKET = (78, 62, 138)
SYN_OPERATOR = (124, 96, 176)

# Button color pairs (face, edge/shadow)
BTN_MINT = ((102, 212, 156), (48, 156, 106))
BTN_PINK = ((255, 138, 168), (212, 86, 122))
BTN_BLUE = ((112, 182, 255), (62, 128, 212))
BTN_PURPLE = ((176, 142, 255), (124, 92, 212))
BTN_YELLOW = ((255, 210, 106), (218, 158, 38))
BTN_ORANGE = ((255, 172, 108), (218, 118, 56))
BTN_GREY = ((218, 212, 234), (172, 162, 200))
BTN_TEAL = ((94, 206, 210), (46, 152, 158))

# Logo palette (18 rich named colors, indexable 0..17)
PALETTE_LIST: list[tuple[str, str, tuple[int, int, int]]] = [
    ("fekete", "black", (28, 30, 44)),
    ("fehér", "white", (255, 255, 255)),
    ("piros", "red", (232, 66, 88)),
    ("kék", "blue", (58, 134, 236)),
    ("zöld", "green", (54, 178, 102)),
    ("sárga", "yellow", (248, 204, 48)),
    ("narancs", "orange", (246, 136, 46)),
    ("lila", "purple", (152, 92, 224)),
    ("rózsaszín", "pink", (246, 118, 176)),
    ("cián", "cyan", (44, 198, 220)),
    ("barna", "brown", (146, 92, 56)),
    ("szürke", "gray", (134, 138, 154)),
    ("jégkék", "ice", (152, 216, 252)),
    ("türkiz", "teal", (32, 162, 154)),
    ("arany", "gold", (236, 176, 36)),
    ("sötétkék", "navy", (36, 62, 128)),
    ("világoszöld", "lime", (134, 214, 72)),
    ("korall", "coral", (248, 116, 98)),
]


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


NAMED_COLORS: dict[str, tuple[int, int, int]] = {}
for _hu, _en, _rgb in PALETTE_LIST:
    NAMED_COLORS[_hu.lower()] = _rgb
    NAMED_COLORS[strip_accents(_hu).lower()] = _rgb
    NAMED_COLORS[_en.lower()] = _rgb
NAMED_COLORS["grey"] = NAMED_COLORS["gray"]
NAMED_COLORS["magenta"] = (224, 64, 176)
NAMED_COLORS["bíbor"] = (176, 38, 116)
NAMED_COLORS["bibor"] = (176, 38, 116)
NAMED_COLORS["világoskék"] = (128, 196, 255)
NAMED_COLORS["vilagoskek"] = (128, 196, 255)
NAMED_COLORS["sötétzöld"] = (32, 116, 66)
NAMED_COLORS["sotetzold"] = (32, 116, 66)


def parse_color_value(value) -> tuple[int, int, int] | None:
    """Resolve a color name, #RRGGBB hex string, or palette index into (r, g, b)."""
    if isinstance(value, (int, float)):
        idx = int(round(value)) % len(PALETTE_LIST)
        return PALETTE_LIST[idx][2]
    if isinstance(value, str):
        s = value.strip().lower()
        if s.startswith("#") and len(s) == 7:
            try:
                return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
            except ValueError:
                return None
        if s.startswith("#") and len(s) == 4:
            try:
                return (int(s[1] * 2, 16), int(s[2] * 2, 16), int(s[3] * 2, 16))
            except ValueError:
                return None
        if s in NAMED_COLORS:
            return NAMED_COLORS[s]
        s_plain = strip_accents(s)
        if s_plain in NAMED_COLORS:
            return NAMED_COLORS[s_plain]
    return None


def font_path(filename: str) -> str:
    return os.path.join(os.path.dirname(__file__), "assets", "fonts", filename)
