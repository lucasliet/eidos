#!/usr/bin/env python3
"""Pixel widths of the game's text, measured the way its print system draws it.

PRINTSYS_PrintStep (aletheia, src/game/arm9/printsys.c) moves the pen by the
third metric byte of each glyph record and by nothing else, so a line is as
wide as the sum of those bytes.  The position tags move the pen: BD04 adds to
it, BD05 sets it, BD02 centres and BD03 right-aligns what follows.
"""

from collections import namedtuple
from statistics import median

NEWLINE = 0xFFFE
END = 0xFFFF
TAG = 0xF000
TAG_CENTRE = 0xBD02
TAG_RIGHT = 0xBD03
TAG_MOVE = 0xBD04
TAG_PLACE = 0xBD05
TAG_SCROLL = 0xBE00
TAG_CLEAR = 0xBE01

LETTER = ord("M")

# A word slot's longest text.  "bank" is a member of a/0/0/2 whose longest line
# is the worst case, "letters" that many capital letters (a name the player types).
SLOT_WORDS = {
    0x0100: ("letters", 7),    # the player's name
    0x0101: ("bank", 70),      # a species
    0x0102: ("letters", 10),   # a nickname
    0x0103: ("bank", 199),     # a type
    0x0105: ("bank", 89),      # a place
    0x0106: ("bank", 182),     # an ability
    0x0107: ("bank", 203),     # a move
    0x0108: ("bank", 54),      # an item
    0x0109: ("bank", 54),
    0x010A: ("bank", 24),      # a Bag pocket
    0x010B: ("letters", 8),    # a box's name
    0x010E: ("bank", 191),     # a trainer's class
    0x0110: ("bank", 160),     # a Pass Power
    0x0124: ("bank", 231),     # a country
}
UNKNOWN_SLOT = ("letters", 8)
USUAL_LETTERS = 5

Line = namedtuple("Line", "text worst usual page row")


class FontSet:
    """The advance of every character in the game's message fonts."""

    def __init__(self, fonts):
        self.fonts = fonts
        self.cache = {}

    def advance(self, font_id, code):
        key = (font_id, code)
        if key not in self.cache:
            font = self.fonts[font_id]
            index = font.code_to_index(code)
            self.cache[key] = font.glyph_metrics(index if index is not None else 0)[2]
        return self.cache[key]

    def text(self, font_id, units):
        return sum(self.advance(font_id, unit) for unit in units)


def split_units(units):
    """The characters and tags of a string: (code, None) or (kind, arguments)."""
    index = 0
    while index < len(units) and units[index] != END:
        if units[index] == TAG:
            count = units[index + 2]
            yield units[index + 1], units[index + 3:index + 3 + count]
            index += 3 + count
        else:
            yield units[index], None
            index += 1


def literals(units):
    return [code for code, args in split_units(units) if args is None and code != NEWLINE]


class SlotWidths:
    """(worst, usual) width of each word slot, from the name banks the mod leaves in force."""

    def __init__(self, fonts, read_bank):
        self.fonts = fonts
        self.read_bank = read_bank
        self.cache = {}

    def widths(self, font_id, kind):
        key = (font_id, kind)
        if key not in self.cache:
            self.cache[key] = self._measure(font_id, kind)
        return self.cache[key]

    def _measure(self, font_id, kind):
        if kind >> 8 == 2:
            digits = ((kind & 0xFF) + 1) * self.fonts.advance(font_id, ord("0"))
            return digits, digits
        source, value = SLOT_WORDS.get(kind, UNKNOWN_SLOT)
        letter = self.fonts.advance(font_id, LETTER)
        if source == "letters":
            return value * letter, min(value, USUAL_LETTERS) * letter
        names = [self.fonts.text(font_id, literals(units)) for units in self.read_bank(value)]
        names = [width for width in names if width]
        return (max(names), int(median(names))) if names else (0, 0)


def is_slot(kind):
    return kind >> 8 in (1, 2)


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


class Pen:
    """Where the pen stands on a line, and the farthest it has been: (worst, usual)."""

    def __init__(self):
        self.at = [0, 0]
        self.far = [0, 0]

    def move(self, worst, usual, ink):
        self.at = [self.at[0] + worst, self.at[1] + usual]
        if ink:
            self.far = [max(pair) for pair in zip(self.far, self.at)]

    def place(self, x):
        self.at = [x, x]


def measure_lines(units, font_id, fonts, slots):
    """Every line of a string, with its width in pixels.

    `worst` counts each word slot at its longest text and `usual` at a middling
    one: a line whose `usual` width does not fit is cut in most games.  Spaces
    at the end draw nothing, so they do not count.  A page ends at BE01, which
    clears the window; BE00 scrolls one line, so the row stays the window's last.
    """
    lines = []
    text, pen, page, row, pause = [], Pen(), 0, 0, None
    for code, args in split_units(units):
        if args is None and code == NEWLINE:
            lines.append(Line("".join(text), pen.far[0], pen.far[1], page, row))
            text, pen = [], Pen()
            if pause == TAG_CLEAR:
                page, row = page + 1, 0
            elif pause != TAG_SCROLL:
                row += 1
            pause = None
        elif args is None:
            text.append(chr(code))
            step = fonts.advance(font_id, code)
            pen.move(step, step, chr(code) not in " \u3000")
        elif code in (TAG_SCROLL, TAG_CLEAR):
            pause = code
        elif code in (TAG_CENTRE, TAG_RIGHT, TAG_PLACE):
            pen.place(args[0] if code == TAG_PLACE else 0)
        elif code == TAG_MOVE:
            pen.move(signed(args[0]), signed(args[0]), False)
        elif is_slot(code):
            text.append("{%04X}" % code)
            pen.move(*slots.widths(font_id, code), True)
    lines.append(Line("".join(text), pen.far[0], pen.far[1], page, row))
    return lines
