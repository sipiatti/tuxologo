"""Logo-like language lexer, parser, evaluator, and DrawStep compiler.

Supports Hungarian (accented and unaccented) and English commands, variables,
arithmetic/boolean expressions, loops (REPEAT/FOR/WHILE), conditionals,
procedures with recursion, arcs, circles, polygons, rays, and flood fill.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any

from .theme import NAMED_COLORS, parse_color_value, strip_accents

MAX_STEPS = 200_000
MAX_RECURSION = 64


class LogoError(Exception):
    """Syntax or runtime error with 1-based line number."""

    def __init__(self, message: str, line: int = 1):
        super().__init__(message)
        self.message = message
        self.line = max(1, int(line))


@dataclass(slots=True)
class DrawStep:
    """Single atomic drawing or turtle-state operation produced by execution."""

    kind: str  # "line", "move", "turn", "clear", "clean", "bg", "dot", "fill", "pen", "color", "width", "visible", "speed"
    line: int = 1
    x1: float = 0.0
    y1: float = 0.0
    x2: float = 0.0
    y2: float = 0.0
    heading: float = 0.0
    color: tuple[int, int, int] = (28, 30, 44)
    width: int = 2
    radius: float = 4.0
    flag: bool = True
    speed: int = 0


@dataclass(slots=True)
class Token:
    kind: str  # WORD, NUMBER, STRING, HEXCOLOR, COLONWORD, LBRACK, RBRACK, LPAREN, RPAREN, OP, NEWLINE, EOF
    value: str
    line: int
    space_before: bool = False
    space_after: bool = False


def _canon(word: str) -> str:
    return strip_accents(word).upper()


# Canonical command mapping (accent-stripped uppercase -> canonical opcode)
COMMAND_ALIASES: dict[str, str] = {
    # Movement
    "ELORE": "FD", "E": "FD", "FORWARD": "FD", "FD": "FD",
    "HATRA": "BK", "H": "BK", "BACK": "BK", "BK": "BK",
    "JOBBRA": "RT", "J": "RT", "RIGHT": "RT", "RT": "RT",
    "BALRA": "LT", "B": "LT", "LEFT": "LT", "LT": "LT",
    "UGRAS": "GOTO", "GOTO": "GOTO", "SETXY": "GOTO", "SETPOS": "GOTO",
    "IRANY": "SETH", "SETH": "SETH", "SETHEADING": "SETH",
    "HAZA": "HOME", "HOME": "HOME",
    # Pen & colors
    "TOLLFEL": "PU", "TF": "PU", "PENUP": "PU", "PU": "PU",
    "TOLLLE": "PD", "TL": "PD", "PENDOWN": "PD", "PD": "PD",
    "SZIN": "COLOR", "COLOR": "COLOR", "SETCOLOR": "COLOR", "SETPENCOLOR": "COLOR",
    "HATTER": "BG", "BG": "BG", "SETBG": "BG", "BACKGROUND": "BG",
    "VASTAGSAG": "WIDTH", "TOLLVASTAGSAG": "WIDTH", "WIDTH": "WIDTH", "PENSIZE": "WIDTH", "SETWIDTH": "WIDTH",
    "TOROL": "CLEAR", "CS": "CLEAR", "CLEAR": "CLEAR", "CLEARSCREEN": "CLEAR",
    "TISZTIT": "CLEAN", "CLEAN": "CLEAN",
    # Shapes & fill
    "KOR": "CIRCLE", "CIRCLE": "CIRCLE",
    "KORIV": "ARC", "ARC": "ARC",
    "SOKSZOG": "POLYGON", "POLYGON": "POLYGON",
    "CSILLAG": "STAR", "STAR": "STAR",
    "SUGAR": "RAYS", "SUGARAK": "RAYS", "RAYS": "RAYS",
    "PONT": "DOT", "DOT": "DOT",
    "KITOLT": "FILL", "FILL": "FILL",
    # Loops & control
    "ISMET": "REPEAT", "REPEAT": "REPEAT",
    "CIKLUS": "FOR", "FOR": "FOR",
    "AMIG": "WHILE", "WHILE": "WHILE",
    "HA": "IF", "IF": "IF",
    "IFELSE": "IFELSE",
    "KULONBEN": "ELSE", "ELSE": "ELSE",
    # Variables & procedures
    "LEGYEN": "SET", "SET": "SET", "MAKE": "SET",
    "ELJARAS": "DEF", "DEF": "DEF",
    "TO": "TO", "TANULD": "TO",
    "END": "END", "VEGE": "END",
    # Turtle visibility & speed
    "ELREJT": "HT", "HT": "HT", "HIDETURTLE": "HT",
    "MUTAT": "ST", "ST": "ST", "SHOWTURTLE": "ST",
    "SEBESSEG": "SPEED", "SPEED": "SPEED",
}

CONTROL_KEYWORDS = {"REPEAT", "FOR", "WHILE", "IF", "IFELSE", "ELSE", "DEF", "TO", "END", "SET"}

BUILTIN_FUNCS = {
    "SIN", "COS", "TAN", "SQRT", "GYOK", "ABS", "ROUND", "KEREKIT",
    "INT", "FLOOR", "CEIL", "MIN", "MAX", "RANDOM", "VELETLEN",
}

LOGIC_WORDS = {"ES": "AND", "AND": "AND", "VAGY": "OR", "OR": "OR", "NEM": "NOT", "NOT": "NOT"}


def tokenize(source: str) -> list[Token]:
    """Tokenize Logo source code into a flat list of Tokens."""
    tokens: list[Token] = []
    n = len(source)
    i = 0
    line = 1

    while i < n:
        ch = source[i]

        # Newline
        if ch == "\n":
            tokens.append(Token("NEWLINE", "\n", line))
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue

        space_before = i == 0 or source[i - 1] in " \t\r\n([,"

        # Comments: ; or // or # (when not #RRGGBB / #RGB)
        if ch == ";" or (ch == "/" and i + 1 < n and source[i + 1] == "/"):
            while i < n and source[i] != "\n":
                i += 1
            continue

        if ch == "#":
            j = i + 1
            while j < n and source[j] in "0123456789abcdefABCDEF":
                j += 1
            hex_len = j - (i + 1)
            if hex_len in (3, 6) and (j >= n or not (source[j].isalnum() or source[j] == "_")):
                space_after = j >= n or source[j] in " \t\r\n]),"
                tokens.append(Token("HEXCOLOR", source[i:j], line, space_before, space_after))
                i = j
                continue
            while i < n and source[i] != "\n":
                i += 1
            continue

        # Brackets & parens
        if ch == "[":
            tokens.append(Token("LBRACK", "[", line, space_before, True))
            i += 1
            continue
        if ch == "]":
            tokens.append(Token("RBRACK", "]", line, True, True))
            i += 1
            continue
        if ch == "(":
            tokens.append(Token("LPAREN", "(", line, space_before, True))
            i += 1
            continue
        if ch == ")":
            tokens.append(Token("RPAREN", ")", line, True, True))
            i += 1
            continue
        if ch == ",":
            tokens.append(Token("COMMA", ",", line, space_before, True))
            i += 1
            continue

        # Quoted string or Logo "word
        if ch == '"':
            j = i + 1
            closing = source.find('"', j)
            nl = source.find("\n", j)
            if closing != -1 and (nl == -1 or closing < nl):
                val = source[j:closing]
                j = closing + 1
                space_after = j >= n or source[j] in " \t\r\n]),"
                tokens.append(Token("STRING", val, line, space_before, space_after))
                i = j
                continue
            while j < n and source[j] not in " \t\r\n[](),;":
                j += 1
            val = source[i + 1 : j]
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("STRING", val, line, space_before, space_after))
            i = j
            continue

        # :variable
        if ch == ":":
            j = i + 1
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            if j == i + 1:
                raise LogoError("Hiányzó változónév a ':' után / Missing variable name after ':'", line)
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("COLONWORD", source[i + 1 : j], line, space_before, space_after))
            i = j
            continue

        # Multi-char operators
        if i + 1 < n and source[i : i + 2] in ("==", "!=", "<=", ">=", "<>", "**"):
            op = source[i : i + 2]
            if op == "**":
                op = "^"
            elif op == "<>":
                op = "!="
            j = i + 2
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("OP", op, line, space_before, space_after))
            i = j
            continue

        # Single-char operators
        if ch in "+-*/%^=<>":
            j = i + 1
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("OP", ch, line, space_before, space_after))
            i = j
            continue

        # Number
        if ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            j = i
            seen_dot = False
            while j < n and (source[j].isdigit() or (source[j] == "." and not seen_dot)):
                if source[j] == ".":
                    seen_dot = True
                j += 1
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("NUMBER", source[i:j], line, space_before, space_after))
            i = j
            continue

        # Identifier / keyword (Unicode letters supported, including Hungarian accents)
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            space_after = j >= n or source[j] in " \t\r\n]),"
            tokens.append(Token("WORD", source[i:j], line, space_before, space_after))
            i = j
            continue

        raise LogoError(f"Váratlan karakter / Unexpected character: {ch!r}", line)

    tokens.append(Token("EOF", "", line))
    return tokens


# --- AST nodes ---

@dataclass
class Program:
    stmts: list[Any]


@dataclass
class NumberLit:
    value: float
    line: int


@dataclass
class StringLit:
    value: str
    line: int


@dataclass
class VarRef:
    name: str
    line: int


@dataclass
class UnaryOp:
    op: str
    expr: Any
    line: int


@dataclass
class BinOp:
    op: str
    left: Any
    right: Any
    line: int


@dataclass
class FuncCall:
    name: str
    args: list[Any]
    line: int


@dataclass
class CmdStmt:
    op: str
    args: list[Any]
    line: int


@dataclass
class ColorStmt:
    op: str  # "COLOR", "BG", "FILL"
    mode: str  # "expr", "rgb", "none"
    args: list[Any]
    line: int


@dataclass
class AssignStmt:
    name: str
    expr: Any
    line: int


@dataclass
class RepeatStmt:
    count: Any
    body: list[Any]
    line: int


@dataclass
class ForStmt:
    var: str
    start: Any
    end: Any
    step: Any | None
    body: list[Any]
    line: int


@dataclass
class WhileStmt:
    cond: Any
    body: list[Any]
    line: int


@dataclass
class IfStmt:
    cond: Any
    then_body: list[Any]
    else_body: list[Any] | None
    line: int


@dataclass
class ProcDef:
    name: str
    params: list[str]
    body: list[Any]
    line: int


@dataclass
class ProcCallStmt:
    name: str
    args: list[Any]
    line: int


class Parser:
    """Recursive-descent parser for TuxoLogo."""

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.proc_arities: dict[str, int] = {}
        self._prescan_procs()

    def _prescan_procs(self) -> None:
        """Scan procedure definitions first so calls can appear before or inside recursion."""
        i = 0
        n = len(self.tokens)
        while i < n:
            tok = self.tokens[i]
            if tok.kind == "WORD":
                op = COMMAND_ALIASES.get(_canon(tok.value))
                if op == "DEF" and i + 1 < n and self.tokens[i + 1].kind == "WORD":
                    pname = _canon(self.tokens[i + 1].value)
                    j = i + 2
                    while j < n and self.tokens[j].kind == "NEWLINE":
                        j += 1
                    params = 0
                    if j < n and self.tokens[j].kind == "LBRACK":
                        j += 1
                        while j < n and self.tokens[j].kind != "RBRACK":
                            if self.tokens[j].kind in ("WORD", "COLONWORD"):
                                params += 1
                            j += 1
                    self.proc_arities[pname] = params
                elif op == "TO" and i + 1 < n and self.tokens[i + 1].kind == "WORD":
                    pname = _canon(self.tokens[i + 1].value)
                    j = i + 2
                    params = 0
                    while j < n and self.tokens[j].kind in ("COLONWORD",):
                        params += 1
                        j += 1
                    self.proc_arities[pname] = params
            i += 1

    def peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def advance(self) -> Token:
        tok = self.peek()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def skip_newlines(self) -> None:
        while self.peek().kind == "NEWLINE":
            self.advance()

    def expect(self, kind: str, msg: str) -> Token:
        tok = self.peek()
        if tok.kind != kind:
            raise LogoError(msg, tok.line)
        return self.advance()

    def parse(self) -> Program:
        stmts = self.parse_block_until({"EOF"})
        return Program(stmts)

    def parse_block_until(self, stop_kinds: set[str], stop_ops: set[str] | None = None) -> list[Any]:
        stmts: list[Any] = []
        while True:
            self.skip_newlines()
            tok = self.peek()
            if tok.kind in stop_kinds:
                break
            if stop_ops and tok.kind == "WORD" and COMMAND_ALIASES.get(_canon(tok.value)) in stop_ops:
                break
            stmts.append(self.parse_stmt())
        return stmts

    def parse_bracket_block(self) -> list[Any]:
        self.skip_newlines()
        self.expect("LBRACK", "Várt '[' a blokk elején / Expected '[' to start block")
        stmts = self.parse_block_until({"RBRACK", "EOF"})
        self.expect("RBRACK", "Hiányzó ']' a blokk végén / Missing ']' at end of block")
        return stmts

    def parse_stmt(self) -> Any:
        tok = self.peek()
        if tok.kind != "WORD":
            raise LogoError(f"Váratlan elem / Unexpected token: {tok.value!r}", tok.line)

        # Check assignment: name = expr
        if self.peek(1).kind == "OP" and self.peek(1).value == "=":
            name_tok = self.advance()
            self.advance()  # '='
            expr = self.parse_expr()
            return AssignStmt(_canon(name_tok.value), expr, name_tok.line)

        word = self.advance()
        cname = _canon(word.value)
        op = COMMAND_ALIASES.get(cname)

        if op is None:
            if cname in self.proc_arities:
                arity = self.proc_arities[cname]
                args = [self.parse_arg_expr() for _ in range(arity)]
                return ProcCallStmt(cname, args, word.line)
            raise LogoError(f"Ismeretlen parancs / Unknown command: {word.value}", word.line)

        # Zero-arg commands
        if op in ("HOME", "PU", "PD", "CLEAR", "CLEAN", "HT", "ST"):
            return CmdStmt(op, [], word.line)

        # 1-arg commands
        if op in ("FD", "BK", "RT", "LT", "SETH", "WIDTH", "CIRCLE", "SPEED"):
            return CmdStmt(op, [self.parse_arg_expr()], word.line)

        # 2-arg commands
        if op in ("GOTO", "ARC", "POLYGON", "STAR", "RAYS"):
            a1 = self.parse_arg_expr()
            a2 = self.parse_arg_expr()
            return CmdStmt(op, [a1, a2], word.line)

        # Optional 1-arg DOT
        if op == "DOT":
            if self._has_same_line_expr(word.line):
                return CmdStmt("DOT", [self.parse_arg_expr()], word.line)
            return CmdStmt("DOT", [], word.line)

        # Color commands: COLOR, BG, FILL
        if op in ("COLOR", "BG", "FILL"):
            return self._parse_color_stmt(op, word.line)

        # Variable set: LEGYEN name expr / SET name expr / MAKE "name expr
        if op == "SET":
            ntok = self.peek()
            if ntok.kind in ("WORD", "STRING", "COLONWORD"):
                self.advance()
                vname = _canon(ntok.value)
                if self.peek().kind == "OP" and self.peek().value == "=":
                    self.advance()
                expr = self.parse_expr()
                return AssignStmt(vname, expr, word.line)
            raise LogoError("Várt változónév / Expected variable name", ntok.line)

        # REPEAT n [ ... ]
        if op == "REPEAT":
            cnt = self.parse_arg_expr()
            body = self.parse_bracket_block()
            return RepeatStmt(cnt, body, word.line)

        # FOR var start end [step] [ ... ]
        if op == "FOR":
            vtok = self.peek()
            if vtok.kind not in ("WORD", "COLONWORD"):
                raise LogoError("Várt ciklusváltozó név / Expected loop variable name", vtok.line)
            self.advance()
            start = self.parse_arg_expr()
            end = self.parse_arg_expr()
            step = None
            self.skip_newlines()
            if self.peek().kind != "LBRACK":
                step = self.parse_arg_expr()
            body = self.parse_bracket_block()
            return ForStmt(_canon(vtok.value), start, end, step, body, word.line)

        # WHILE cond [ ... ]
        if op == "WHILE":
            cond = self.parse_expr()
            body = self.parse_bracket_block()
            return WhileStmt(cond, body, word.line)

        # IF cond [ ... ] [ELSE [ ... ]]
        if op == "IF":
            cond = self.parse_expr()
            then_body = self.parse_bracket_block()
            else_body = None
            saved = self.pos
            self.skip_newlines()
            nxt = self.peek()
            if nxt.kind == "WORD" and COMMAND_ALIASES.get(_canon(nxt.value)) == "ELSE":
                self.advance()
                else_body = self.parse_bracket_block()
            else:
                self.pos = saved
            return IfStmt(cond, then_body, else_body, word.line)

        # IFELSE cond [ ... ] [ ... ]
        if op == "IFELSE":
            cond = self.parse_expr()
            then_body = self.parse_bracket_block()
            else_body = self.parse_bracket_block()
            return IfStmt(cond, then_body, else_body, word.line)

        # DEF name [p1 p2] [ ... ]
        if op == "DEF":
            ntok = self.expect("WORD", "Várt eljárásnév / Expected procedure name")
            pname = _canon(ntok.value)
            self.skip_newlines()
            params: list[str] = []
            if self.peek().kind == "LBRACK":
                saved = self.pos
                self.advance()
                cand_params: list[str] = []
                valid_param_list = True
                while self.peek().kind not in ("RBRACK", "EOF"):
                    pt = self.advance()
                    if pt.kind in ("WORD", "COLONWORD"):
                        cand_params.append(_canon(pt.value))
                    elif pt.kind in ("COMMA", "NEWLINE"):
                        continue
                    else:
                        valid_param_list = False
                        break
                if valid_param_list and self.peek().kind == "RBRACK":
                    self.advance()
                    self.skip_newlines()
                    if self.peek().kind == "LBRACK":
                        params = cand_params
                    else:
                        self.pos = saved
                else:
                    self.pos = saved
            self.proc_arities[pname] = len(params)
            body = self.parse_bracket_block()
            return ProcDef(pname, params, body, word.line)

        # TO name :p1 :p2 ... END
        if op == "TO":
            ntok = self.expect("WORD", "Várt eljárásnév / Expected procedure name")
            pname = _canon(ntok.value)
            params = []
            while self.peek().kind == "COLONWORD":
                params.append(_canon(self.advance().value))
            self.proc_arities[pname] = len(params)
            body = self.parse_block_until({"EOF"}, stop_ops={"END"})
            end_tok = self.peek()
            if end_tok.kind != "WORD" or COMMAND_ALIASES.get(_canon(end_tok.value)) != "END":
                raise LogoError("Hiányzó VÉGE / END az eljárás végén", word.line)
            self.advance()
            return ProcDef(pname, params, body, word.line)

        raise LogoError(f"Nem várt kulcsszó / Unexpected keyword: {word.value}", word.line)

    def _has_same_line_expr(self, line: int) -> bool:
        tok = self.peek()
        if tok.line != line or tok.kind in ("NEWLINE", "EOF", "RBRACK"):
            return False
        if tok.kind in ("NUMBER", "LPAREN", "COLONWORD"):
            return True
        if tok.kind == "OP" and tok.value in ("-", "+"):
            return True
        if tok.kind == "WORD":
            cname = _canon(tok.value)
            if cname in COMMAND_ALIASES or cname in self.proc_arities:
                return False
            return True
        return False

    def _parse_color_stmt(self, op: str, line: int) -> ColorStmt:
        tok = self.peek()
        if op == "FILL":
            if tok.line != line or tok.kind in ("NEWLINE", "EOF", "RBRACK"):
                return ColorStmt(op, "none", [], line)
            if tok.kind == "WORD":
                cname = _canon(tok.value)
                if cname != "RGB" and cname not in NAMED_COLORS and tok.value.lower() not in NAMED_COLORS:
                    if cname in COMMAND_ALIASES or cname in self.proc_arities:
                        return ColorStmt(op, "none", [], line)

        # RGB r g b
        if tok.kind == "WORD" and _canon(tok.value) == "RGB":
            self.advance()
            return ColorStmt(op, "rgb", [self.parse_arg_expr(), self.parse_arg_expr(), self.parse_arg_expr()], line)

        # #RRGGBB
        if tok.kind == "HEXCOLOR":
            self.advance()
            return ColorStmt(op, "expr", [StringLit(tok.value, tok.line)], line)

        # Named color literal directly
        if tok.kind == "WORD" and (tok.value.lower() in NAMED_COLORS or strip_accents(tok.value.lower()) in NAMED_COLORS):
            self.advance()
            return ColorStmt(op, "expr", [StringLit(tok.value, tok.line)], line)

        # Expression (string, variable, palette index, or 3 numbers r g b)
        first = self.parse_arg_expr()
        if self._has_same_line_expr(line):
            saved = self.pos
            try:
                second = self.parse_arg_expr()
                if self._has_same_line_expr(line):
                    third = self.parse_arg_expr()
                    return ColorStmt(op, "rgb", [first, second, third], line)
            except LogoError:
                pass
            self.pos = saved
        return ColorStmt(op, "expr", [first], line)

    # --- Expressions ---
    # arg_expr stops before a whitespace-separated unary negative literal (e.g. GOTO -100 -50)

    def parse_arg_expr(self) -> Any:
        return self._parse_or(in_arg=True)

    def parse_expr(self) -> Any:
        return self._parse_or(in_arg=False)

    def _parse_or(self, in_arg: bool) -> Any:
        node = self._parse_and(in_arg)
        while self.peek().kind == "WORD" and LOGIC_WORDS.get(_canon(self.peek().value)) == "OR":
            tok = self.advance()
            right = self._parse_and(in_arg)
            node = BinOp("OR", node, right, tok.line)
        return node

    def _parse_and(self, in_arg: bool) -> Any:
        node = self._parse_not(in_arg)
        while self.peek().kind == "WORD" and LOGIC_WORDS.get(_canon(self.peek().value)) == "AND":
            tok = self.advance()
            right = self._parse_not(in_arg)
            node = BinOp("AND", node, right, tok.line)
        return node

    def _parse_not(self, in_arg: bool) -> Any:
        if self.peek().kind == "WORD" and LOGIC_WORDS.get(_canon(self.peek().value)) == "NOT":
            tok = self.advance()
            return UnaryOp("NOT", self._parse_not(in_arg), tok.line)
        return self._parse_cmp(in_arg)

    def _parse_cmp(self, in_arg: bool) -> Any:
        node = self._parse_add(in_arg)
        while self.peek().kind == "OP" and self.peek().value in ("==", "=", "!=", "<", "<=", ">", ">="):
            tok = self.advance()
            op = "==" if tok.value == "=" else tok.value
            right = self._parse_add(in_arg)
            node = BinOp(op, node, right, tok.line)
        return node

    def _parse_add(self, in_arg: bool) -> Any:
        node = self._parse_mul(in_arg)
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            tok = self.peek()
            # In command arguments, a -5 (space before '-', attached to '5') is TWO args, not a - 5!
            if in_arg and tok.value == "-" and tok.space_before and not tok.space_after:
                break
            self.advance()
            right = self._parse_mul(in_arg)
            node = BinOp(tok.value, node, right, tok.line)
        return node

    def _parse_mul(self, in_arg: bool) -> Any:
        node = self._parse_pow(in_arg)
        while self.peek().kind == "OP" and self.peek().value in ("*", "/", "%"):
            tok = self.advance()
            right = self._parse_pow(in_arg)
            node = BinOp(tok.value, node, right, tok.line)
        return node

    def _parse_pow(self, in_arg: bool) -> Any:
        node = self._parse_unary(in_arg)
        if self.peek().kind == "OP" and self.peek().value == "^":
            tok = self.advance()
            right = self._parse_pow(in_arg)
            return BinOp("^", node, right, tok.line)
        return node

    def _parse_unary(self, in_arg: bool) -> Any:
        if self.peek().kind == "OP" and self.peek().value in ("-", "+"):
            tok = self.advance()
            expr = self._parse_unary(in_arg)
            return UnaryOp(tok.value, expr, tok.line)
        return self._parse_primary()

    def _parse_primary(self) -> Any:
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.advance()
            return NumberLit(float(tok.value), tok.line)
        if tok.kind in ("STRING", "HEXCOLOR"):
            self.advance()
            return StringLit(tok.value, tok.line)
        if tok.kind == "COLONWORD":
            self.advance()
            return VarRef(_canon(tok.value), tok.line)
        if tok.kind == "LPAREN":
            self.advance()
            expr = self.parse_expr()
            self.expect("RPAREN", "Hiányzó ')' / Missing ')'")
            return expr
        if tok.kind == "WORD":
            self.advance()
            cname = _canon(tok.value)
            if cname in BUILTIN_FUNCS:
                if self.peek().kind == "LPAREN":
                    self.advance()
                    args: list[Any] = []
                    if self.peek().kind != "RPAREN":
                        args.append(self.parse_expr())
                        while self.peek().kind == "COMMA":
                            self.advance()
                            args.append(self.parse_expr())
                    self.expect("RPAREN", "Hiányzó ')' a függvényhívásban / Missing ')' in function call")
                    return FuncCall(cname, args, tok.line)
                if cname in ("MIN", "MAX"):
                    return FuncCall(cname, [self.parse_arg_expr(), self.parse_arg_expr()], tok.line)
                return FuncCall(cname, [self.parse_arg_expr()], tok.line)
            return VarRef(cname, tok.line)

        raise LogoError(f"Várt kifejezés / Expected expression, got {tok.value!r}", tok.line)


# --- Evaluator ---

class Interpreter:
    """Executes a parsed TuxoLogo Program into a list of DrawSteps."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.steps: list[DrawStep] = []
        self.ops_count = 0
        self.procs: dict[str, ProcDef] = {}
        self.env_stack: list[dict[str, Any]] = [{}]
        self.repcount_stack: list[int] = []

        # Turtle state
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0  # degrees, 0 = up/north, clockwise positive
        self.pen_down = True
        self.color: tuple[int, int, int] = (28, 30, 44)
        self.bg_color: tuple[int, int, int] = (255, 255, 255)
        self.width = 2
        self.visible = True
        self.speed = 0

    def _tick(self, line: int) -> None:
        self.ops_count += 1
        if self.ops_count > MAX_STEPS:
            raise LogoError(
                f"Túl sok lépés (>{MAX_STEPS}) – végtelen ciklus? / Too many steps – infinite loop?",
                line,
            )

    def _get_var(self, name: str, line: int) -> Any:
        for scope in reversed(self.env_stack):
            if name in scope:
                return scope[name]
        if name == "PI":
            return math.pi
        if name in ("CIKLUS", "REPCOUNT"):
            if self.repcount_stack:
                return float(self.repcount_stack[-1])
            return 0.0
        if name in ("XCOR", "X"):
            return self.x
        if name in ("YCOR", "Y"):
            return self.y
        if name in ("HEADING", "IRANY_SZOG", "IRANYSZOG"):
            return self.heading
        if name in ("IGAZ", "TRUE"):
            return 1.0
        if name in ("HAMIS", "FALSE"):
            return 0.0
        if name.lower() in NAMED_COLORS:
            return name.lower()
        raise LogoError(f"Ismeretlen változó / Undefined variable: {name}", line)

    def _set_var(self, name: str, value: Any) -> None:
        for scope in reversed(self.env_stack):
            if name in scope:
                scope[name] = value
                return
        self.env_stack[-1][name] = value

    def _as_num(self, val: Any, line: int) -> float:
        if isinstance(val, (int, float)):
            if math.isnan(val) or math.isinf(val):
                raise LogoError("Érvénytelen számérték (NaN/Inf) / Invalid numeric value", line)
            return float(val)
        raise LogoError(f"Számot vártam / Expected number, got {val!r}", line)

    def _eval(self, node: Any) -> Any:
        if isinstance(node, NumberLit):
            return node.value
        if isinstance(node, StringLit):
            return node.value
        if isinstance(node, VarRef):
            return self._get_var(node.name, node.line)
        if isinstance(node, UnaryOp):
            v = self._as_num(self._eval(node.expr), node.line)
            if node.op == "-":
                return -v
            if node.op == "+":
                return v
            if node.op == "NOT":
                return 0.0 if v != 0.0 else 1.0
        if isinstance(node, BinOp):
            if node.op == "AND":
                l = self._as_num(self._eval(node.left), node.line)
                return 1.0 if (l != 0.0 and self._as_num(self._eval(node.right), node.line) != 0.0) else 0.0
            if node.op == "OR":
                l = self._as_num(self._eval(node.left), node.line)
                return 1.0 if (l != 0.0 or self._as_num(self._eval(node.right), node.line) != 0.0) else 0.0
            lv = self._eval(node.left)
            rv = self._eval(node.right)
            if node.op == "==":
                return 1.0 if lv == rv else 0.0
            if node.op == "!=":
                return 1.0 if lv != rv else 0.0
            l = self._as_num(lv, node.line)
            r = self._as_num(rv, node.line)
            if node.op == "+":
                return l + r
            if node.op == "-":
                return l - r
            if node.op == "*":
                return l * r
            if node.op == "/":
                if r == 0.0:
                    raise LogoError("Nullával való osztás / Division by zero", node.line)
                return l / r
            if node.op == "%":
                if r == 0.0:
                    raise LogoError("Nullával való maradékos osztás / Modulo by zero", node.line)
                return l % r
            if node.op == "^":
                try:
                    return math.pow(l, r)
                except (ValueError, OverflowError) as exc:
                    raise LogoError(f"Hatványozási hiba / Power error: {exc}", node.line) from exc
            if node.op == "<":
                return 1.0 if l < r else 0.0
            if node.op == "<=":
                return 1.0 if l <= r else 0.0
            if node.op == ">":
                return 1.0 if l > r else 0.0
            if node.op == ">=":
                return 1.0 if l >= r else 0.0
        if isinstance(node, FuncCall):
            args = [self._as_num(self._eval(a), node.line) for a in node.args]
            fn = node.name
            if fn == "SIN":
                return math.sin(math.radians(args[0]))
            if fn == "COS":
                return math.cos(math.radians(args[0]))
            if fn == "TAN":
                return math.tan(math.radians(args[0]))
            if fn in ("SQRT", "GYOK"):
                if args[0] < 0:
                    raise LogoError("Negatív szám négyzetgyöke / Square root of negative number", node.line)
                return math.sqrt(args[0])
            if fn == "ABS":
                return abs(args[0])
            if fn in ("ROUND", "KEREKIT"):
                return float(round(args[0]))
            if fn == "INT":
                return float(int(args[0]))
            if fn == "FLOOR":
                return float(math.floor(args[0]))
            if fn == "CEIL":
                return float(math.ceil(args[0]))
            if fn == "MIN":
                return min(args)
            if fn == "MAX":
                return max(args)
            if fn in ("RANDOM", "VELETLEN"):
                if len(args) == 1:
                    hi = int(args[0])
                    if hi <= 0:
                        return 0.0
                    return float(self.rng.randint(0, hi - 1))
                if len(args) >= 2:
                    lo, hi = int(args[0]), int(args[1])
                    if lo > hi:
                        lo, hi = hi, lo
                    return float(self.rng.randint(lo, hi))
        raise LogoError("Értékelhetetlen kifejezés / Cannot evaluate expression", getattr(node, "line", 1))

    def _move_to(self, nx: float, ny: float, line: int) -> None:
        ox, oy = self.x, self.y
        self.x, self.y = nx, ny
        if self.pen_down:
            self.steps.append(
                DrawStep("line", line, ox, oy, nx, ny, self.heading, self.color, self.width)
            )
        else:
            self.steps.append(
                DrawStep("move", line, ox, oy, nx, ny, self.heading, self.color, self.width)
            )

    def _forward(self, dist: float, line: int) -> None:
        rad = math.radians(self.heading)
        nx = self.x + math.sin(rad) * dist
        ny = self.y + math.cos(rad) * dist
        self._move_to(nx, ny, line)

    def _turn(self, delta: float, line: int) -> None:
        self.heading = (self.heading + delta) % 360.0
        self.steps.append(
            DrawStep("turn", line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width)
        )

    def _resolve_color_stmt(self, stmt: ColorStmt) -> tuple[int, int, int]:
        if stmt.mode == "none":
            return self.color
        if stmt.mode == "rgb":
            r = max(0, min(255, int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))))
            g = max(0, min(255, int(round(self._as_num(self._eval(stmt.args[1]), stmt.line)))))
            b = max(0, min(255, int(round(self._as_num(self._eval(stmt.args[2]), stmt.line)))))
            return (r, g, b)
        val = self._eval(stmt.args[0])
        rgb = parse_color_value(val)
        if rgb is None:
            raise LogoError(f"Ismeretlen szín / Unknown color: {val!r}", stmt.line)
        return rgb

    def run(self, program: Program) -> list[DrawStep]:
        self._exec_block(program.stmts)
        return self.steps

    def _exec_block(self, stmts: list[Any]) -> None:
        for stmt in stmts:
            self._exec_stmt(stmt)

    def _exec_stmt(self, stmt: Any) -> None:
        self._tick(stmt.line)

        if isinstance(stmt, ProcDef):
            self.procs[stmt.name] = stmt
            return

        if isinstance(stmt, AssignStmt):
            self._set_var(stmt.name, self._eval(stmt.expr))
            return

        if isinstance(stmt, RepeatStmt):
            count = int(round(self._as_num(self._eval(stmt.count), stmt.line)))
            if count < 0:
                raise LogoError("Az ISMÉT darabszáma nem lehet negatív / REPEAT count cannot be negative", stmt.line)
            for idx in range(1, count + 1):
                self._tick(stmt.line)
                self.repcount_stack.append(idx)
                try:
                    self._exec_block(stmt.body)
                finally:
                    self.repcount_stack.pop()
            return

        if isinstance(stmt, ForStmt):
            start = self._as_num(self._eval(stmt.start), stmt.line)
            end = self._as_num(self._eval(stmt.end), stmt.line)
            if stmt.step is not None:
                step = self._as_num(self._eval(stmt.step), stmt.line)
            else:
                step = 1.0 if start <= end else -1.0
            if step == 0.0:
                raise LogoError("A CIKLUS lépésköze nem lehet 0 / FOR step cannot be 0", stmt.line)
            cur = start
            eps = 1e-9
            while (step > 0 and cur <= end + eps) or (step < 0 and cur >= end - eps):
                self._tick(stmt.line)
                self._set_var(stmt.var, cur)
                self._exec_block(stmt.body)
                cur += step
            return

        if isinstance(stmt, WhileStmt):
            while self._as_num(self._eval(stmt.cond), stmt.line) != 0.0:
                self._tick(stmt.line)
                self._exec_block(stmt.body)
            return

        if isinstance(stmt, IfStmt):
            if self._as_num(self._eval(stmt.cond), stmt.line) != 0.0:
                self._exec_block(stmt.then_body)
            elif stmt.else_body is not None:
                self._exec_block(stmt.else_body)
            return

        if isinstance(stmt, ProcCallStmt):
            proc = self.procs.get(stmt.name)
            if proc is None:
                raise LogoError(f"Ismeretlen eljárás / Unknown procedure: {stmt.name}", stmt.line)
            if len(self.env_stack) > MAX_RECURSION:
                raise LogoError(
                    f"Túl mély rekurzió (>{MAX_RECURSION}) / Max recursion depth exceeded",
                    stmt.line,
                )
            vals = [self._eval(a) for a in stmt.args]
            frame = {p: v for p, v in zip(proc.params, vals)}
            self.env_stack.append(frame)
            try:
                self._exec_block(proc.body)
            finally:
                self.env_stack.pop()
            return

        if isinstance(stmt, ColorStmt):
            rgb = self._resolve_color_stmt(stmt)
            if stmt.op == "COLOR":
                self.color = rgb
                self.steps.append(DrawStep("color", stmt.line, self.x, self.y, self.x, self.y, self.heading, rgb, self.width))
            elif stmt.op == "BG":
                self.bg_color = rgb
                self.steps.append(DrawStep("bg", stmt.line, self.x, self.y, self.x, self.y, self.heading, rgb, self.width))
            elif stmt.op == "FILL":
                self.steps.append(DrawStep("fill", stmt.line, self.x, self.y, self.x, self.y, self.heading, rgb, self.width))
            return

        if isinstance(stmt, CmdStmt):
            op = stmt.op
            if op == "FD":
                self._forward(self._as_num(self._eval(stmt.args[0]), stmt.line), stmt.line)
            elif op == "BK":
                self._forward(-self._as_num(self._eval(stmt.args[0]), stmt.line), stmt.line)
            elif op == "RT":
                self._turn(self._as_num(self._eval(stmt.args[0]), stmt.line), stmt.line)
            elif op == "LT":
                self._turn(-self._as_num(self._eval(stmt.args[0]), stmt.line), stmt.line)
            elif op == "GOTO":
                nx = self._as_num(self._eval(stmt.args[0]), stmt.line)
                ny = self._as_num(self._eval(stmt.args[1]), stmt.line)
                self._move_to(nx, ny, stmt.line)
            elif op == "SETH":
                self.heading = self._as_num(self._eval(stmt.args[0]), stmt.line) % 360.0
                self.steps.append(DrawStep("turn", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width))
            elif op == "HOME":
                self._move_to(0.0, 0.0, stmt.line)
                self.heading = 0.0
                self.steps.append(DrawStep("turn", stmt.line, 0.0, 0.0, 0.0, 0.0, 0.0, self.color, self.width))
            elif op == "PU":
                self.pen_down = False
                self.steps.append(DrawStep("pen", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, flag=False))
            elif op == "PD":
                self.pen_down = True
                self.steps.append(DrawStep("pen", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, flag=True))
            elif op == "WIDTH":
                w = max(1, min(40, int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))))
                self.width = w
                self.steps.append(DrawStep("width", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, w))
            elif op == "CLEAR":
                self.x, self.y, self.heading = 0.0, 0.0, 0.0
                self.steps.append(DrawStep("clear", stmt.line, 0.0, 0.0, 0.0, 0.0, 0.0, self.bg_color, self.width))
            elif op == "CLEAN":
                self.steps.append(DrawStep("clean", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.bg_color, self.width))
            elif op == "HT":
                self.visible = False
                self.steps.append(DrawStep("visible", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, flag=False))
            elif op == "ST":
                self.visible = True
                self.steps.append(DrawStep("visible", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, flag=True))
            elif op == "SPEED":
                sp = max(0, min(10, int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))))
                self.speed = sp
                self.steps.append(DrawStep("speed", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, speed=sp))
            elif op == "DOT":
                r = self._as_num(self._eval(stmt.args[0]), stmt.line) if stmt.args else max(4.0, self.width * 2.0)
                r = max(1.0, min(200.0, abs(r)))
                self.steps.append(DrawStep("dot", stmt.line, self.x, self.y, self.x, self.y, self.heading, self.color, self.width, radius=r))
            elif op == "CIRCLE":
                r = abs(self._as_num(self._eval(stmt.args[0]), stmt.line))
                if r > 0:
                    cx, cy = self.x, self.y
                    segs = max(36, min(180, int(r * 1.4)))
                    prev_x = cx + r
                    prev_y = cy
                    for k in range(1, segs + 1):
                        ang = 2.0 * math.pi * k / segs
                        nx = cx + math.cos(ang) * r
                        ny = cy + math.sin(ang) * r
                        if self.pen_down:
                            self.steps.append(DrawStep("line", stmt.line, prev_x, prev_y, nx, ny, self.heading, self.color, self.width))
                        prev_x, prev_y = nx, ny
            elif op == "ARC":
                r = abs(self._as_num(self._eval(stmt.args[0]), stmt.line))
                angle = self._as_num(self._eval(stmt.args[1]), stmt.line)
                if r > 0 and angle != 0:
                    sign = 1.0 if angle > 0 else -1.0
                    segs = max(8, min(180, int(abs(angle) * max(r, 20.0) / 160.0) + 12))
                    h_rad = math.radians(self.heading)
                    perp = h_rad + sign * (math.pi / 2.0)
                    cx = self.x + math.sin(perp) * r
                    cy = self.y + math.cos(perp) * r
                    start_ang = math.atan2(self.x - cx, self.y - cy)
                    sweep_rad = math.radians(angle)
                    for k in range(1, segs + 1):
                        a = start_ang + sweep_rad * (k / segs)
                        nx = cx + math.sin(a) * r
                        ny = cy + math.cos(a) * r
                        self.heading = (self.heading + angle / segs) % 360.0
                        self._move_to(nx, ny, stmt.line)
            elif op == "POLYGON":
                sides = int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))
                side_len = self._as_num(self._eval(stmt.args[1]), stmt.line)
                if sides < 3:
                    raise LogoError("A SOKSZÖG oldalainak száma legalább 3 / POLYGON requires >= 3 sides", stmt.line)
                sx, sy, sh = self.x, self.y, self.heading
                turn_ang = 360.0 / sides
                for k in range(sides):
                    if k == sides - 1:
                        self._move_to(sx, sy, stmt.line)
                    else:
                        self._forward(side_len, stmt.line)
                    self._turn(turn_ang, stmt.line)
                self.x, self.y, self.heading = sx, sy, sh
            elif op == "STAR":
                pts = int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))
                length = self._as_num(self._eval(stmt.args[1]), stmt.line)
                if pts < 5:
                    raise LogoError("A CSILLAG legalább 5 ágú / STAR requires >= 5 points", stmt.line)
                if pts % 2 == 1:
                    turn_ang = 180.0 - 180.0 / pts
                    for _ in range(pts):
                        self._forward(length, stmt.line)
                        self._turn(turn_ang, stmt.line)
                else:
                    outer_r = abs(length) * 0.55
                    inner_r = outer_r * 0.42
                    cx, cy = self.x, self.y
                    verts = []
                    for k in range(pts * 2):
                        rad = math.radians(self.heading + k * (180.0 / pts))
                        rr = outer_r if k % 2 == 0 else inner_r
                        verts.append((cx + math.sin(rad) * rr, cy + math.cos(rad) * rr))
                    saved_pen = self.pen_down
                    self.pen_down = False
                    self._move_to(verts[0][0], verts[0][1], stmt.line)
                    self.pen_down = saved_pen
                    for vx, vy in verts[1:] + [verts[0]]:
                        self._move_to(vx, vy, stmt.line)
                    self.pen_down = False
                    self._move_to(cx, cy, stmt.line)
                    self.pen_down = saved_pen
            elif op == "RAYS":
                count = int(round(self._as_num(self._eval(stmt.args[0]), stmt.line)))
                length = self._as_num(self._eval(stmt.args[1]), stmt.line)
                if count < 1:
                    raise LogoError("A SUGARAK darabszáma legalább 1 / RAYS count must be >= 1", stmt.line)
                cx, cy, ch = self.x, self.y, self.heading
                step_ang = 360.0 / count
                for k in range(count):
                    self.heading = (ch + k * step_ang) % 360.0
                    self._forward(length, stmt.line)
                    saved_pen = self.pen_down
                    self.pen_down = False
                    self._move_to(cx, cy, stmt.line)
                    self.pen_down = saved_pen
                self.heading = ch
                self.steps.append(DrawStep("turn", stmt.line, cx, cy, cx, cy, ch, self.color, self.width))
            return


def compile_program(source: str, seed: int | None = None) -> list[DrawStep]:
    """Parse and execute Logo source code into DrawSteps."""
    tokens = tokenize(source)
    program = Parser(tokens).parse()
    interp = Interpreter(seed=seed)
    return interp.run(program)
