#!/usr/bin/env python3
"""Check that every line of the PT-BR mod fits the window the game prints it in.

Widths are the game's: the fonts and the pen's steps come from the ROM
(text_width.py).  The window of a line comes from, in this order:

  table    windows.tsv, windows read from the game's code
  field    the field scripts' message commands (field_windows.py)
  english  no window is known: the widest English line of the bank, labels and
           messages apart.  The box may be wider, so this only warns.

An error is a line that is cut in most games: too wide with words of a usual
length in its slots, or too many lines for a page.  A warning is a line that is
too wide only with the longest words, or that passes the English one.  A line no
wider than its own English text is never reported.

Exit status: 0 no errors, 1 errors, 2 the ROM's data or aletheia is missing.
"""

import argparse
from collections import Counter, namedtuple
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from field_windows import BALLOON, Window, field_windows  # noqa: E402
from text_width import FontSet, SlotWidths, measure_lines  # noqa: E402

NAMES = "a/0/0/2"
FIELD = "a/0/0/3"
ARCHIVES = (NAMES, FIELD, "a/1/1/1", "a/1/1/2", "a/1/1/3", "a/1/1/4")
SCREEN = 256
LETTER_GAP = 1      # the last letter's step ends in a blank column
LABEL_WIDTH = 100   # a one-line English text up to here is a label, not a message
MISSING_DATA = 2

Finding = namedtuple("Finding", "level archive bank index method reason text")


def parse_ids(text):
    """The numbers of a list of ids and ranges ("1,4-6"); None for "*"."""
    if text == "*":
        return None
    ids = set()
    for part in text.split(","):
        first, _, last = part.partition("-")
        ids.update(range(int(first), int(last or first) + 1))
    return ids


def load_windows(path):
    """[(archive, banks, ids or None, Window)] of windows.tsv."""
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 7:
            raise ValueError(f"{path}:{number}: {len(fields)} fields, expected 7")
        archive, banks, ids, width, rows_shown, font_id, source = fields
        window = Window(int(width), int(rows_shown), int(font_id), source)
        rows.append((archive, parse_ids(banks), parse_ids(ids), window))
    return rows


def table_window(rows, archive, bank, index):
    for row_archive, banks, ids, window in rows:
        if row_archive == archive and bank in banks and (ids is None or index in ids):
            return window
    return None


def widest(lines):
    return max(line.worst for line in lines)


def page_rows(lines):
    return max(line.row for line in lines) + 1


def is_label(lines):
    return len(lines) == 1 and widest(lines) <= LABEL_WIDTH


class Checker:
    """Holds the lines of one mod against the windows."""

    def __init__(self, fonts, slots, table, field):
        self.fonts = fonts
        self.slots = slots
        self.table = table
        self.field = field

    def measure(self, units, font_id=0):
        return measure_lines(units, font_id, self.fonts, self.slots)

    def windows(self, archive, bank, index):
        """(method, the windows that show a line)"""
        window = table_window(self.table, archive, bank, index)
        if window:
            return "table", [window]
        if archive == FIELD:
            return "field", sorted(self.field.get((bank, index), {BALLOON}))
        return "english", []

    def check_bank(self, archive, bank, original, translated):
        """The findings of one bank: `original` and `translated` are {index: units}."""
        english = {index: self.measure(units) for index, units in original.items()}
        limits = {
            label: max((widest(lines) for lines in english.values() if is_label(lines) == label),
                       default=SCREEN)
            for label in (True, False)
        }
        findings = []
        for index, units in translated.items():
            source = original.get(index, units)
            method, windows = self.windows(archive, bank, index)
            if any(window.width == 0 for window in windows):
                continue
            problem = None
            for window in windows:
                problem = self.window_problem(units, source, window)
                if problem:
                    break
            if method == "english":
                problem = self.english_problem(units, english.get(index), limits)
            if problem:
                level, reason, text = problem
                findings.append(Finding(level, archive, bank, index, method, reason, text))
        return findings

    def window_problem(self, units, source, window):
        lines = self.measure(units, window.font)
        source_lines = self.measure(source, window.font)
        limit = max(window.width + LETTER_GAP, widest(source_lines))
        line = max(lines, key=lambda each: (each.usual, each.worst))
        if line.usual > limit:
            return "error", f"{line.usual} px in {window.width}", line.text
        rows = page_rows(lines)
        if window.rows and rows > max(window.rows, page_rows(source_lines)):
            return "error", f"{rows} lines on a page of {window.rows}", lines[0].text
        line = max(lines, key=lambda each: each.worst)
        if line.worst > limit:
            return "warning", f"up to {line.worst} px in {window.width}", line.text
        return None

    def english_problem(self, units, source_lines, limits):
        lines = self.measure(units)
        line = max(lines, key=lambda each: each.worst)
        if line.usual > SCREEN + LETTER_GAP:
            return "error", f"{line.usual} px, wider than the screen", line.text
        if not source_lines:
            return None
        limit = max(limits[is_label(source_lines)], widest(source_lines))
        if line.worst > limit:
            return "warning", f"{line.worst} px, English has up to {limit}", line.text
        if page_rows(lines) > page_rows(source_lines):
            return ("warning", f"{page_rows(lines)} lines on a page, English has "
                    f"{page_rows(source_lines)}", lines[0].text)
        return None


class Game:
    """The ROM's extracted data, read with aletheia's asset tools."""

    def __init__(self, rom, tools):
        sys.path.insert(0, str(tools))
        import font
        import narc
        import text
        self.narc = narc
        self.text = text
        self.data = rom / "data"
        self.archives = {}
        self.fonts = FontSet(font.load_fonts(str(self.data / "a/0/2/3"))[1])

    def archive(self, name):
        if name not in self.archives:
            self.archives[name] = self.narc.parse_file(str(self.data / name))
        return self.archives[name]

    def bank(self, archive, bank):
        """{index: units} of a message bank."""
        messages = self.text.MessageFile(self.archive(archive).read(bank))
        return {index: messages.decode(index) or [] for index in range(messages.entry_count)}

    def field_windows(self):
        scripts = self.archive("a/0/5/7")
        return field_windows(self.archive("a/0/1/2").read(0),
                             {index: scripts.read(index) for index in range(scripts.file_count)})


def read_mod_bank(path):
    """{index: units} of a .msg file."""
    from verify_mod import expected_from_line
    lines = (expected_from_line(line) for line in path.read_text(encoding="utf-8").split("\n"))
    return {line[0]: line[1] for line in lines if line}


def mod_banks(mod, archive):
    """{bank: path} of the .msg files a mod has for an archive."""
    return {int(path.stem): path for path in sorted((mod / archive).glob("*.msg"))}


def check_mod(mod, game):
    """(messages checked, findings) of a whole mod."""
    names = mod_banks(mod, NAMES)

    def names_in_force(bank):
        lines = game.bank(NAMES, bank)
        if bank in names:
            lines.update(read_mod_bank(names[bank]))
        return lines.values()

    checker = Checker(game.fonts, SlotWidths(game.fonts, names_in_force),
                      load_windows(HERE / "windows.tsv"), game.field_windows())
    count, findings = 0, []
    for archive in ARCHIVES:
        for bank, path in sorted(mod_banks(mod, archive).items()):
            translated = read_mod_bank(path)
            count += len(translated)
            findings += checker.check_bank(archive, bank, game.bank(archive, bank), translated)
    return count, findings


def report(count, findings, show_warnings):
    levels = Counter(finding.level for finding in findings)
    for finding in findings:
        if finding.level == "error" or show_warnings:
            print(f"{finding.level}: {finding.archive} {finding.bank}:{finding.index} "
                  f"[{finding.method}] {finding.reason}: {finding.text}")
    print(f"{count} messages, {levels['error']} errors, {levels['warning']} warnings")
    return 1 if levels["error"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mod", type=Path, default=ROOT / "mods/ptbr")
    parser.add_argument("--rom", type=Path, default=ROOT / "build-extract/rom",
                        help="what eidos_extract --any wrote")
    parser.add_argument("--tools", type=Path,
                        default=ROOT / ".toolchain/src/aletheia/tools/assets",
                        help="aletheia's tools/assets")
    parser.add_argument("--warnings", action="store_true", help="list the warnings too")
    args = parser.parse_args()
    for needed in (args.rom / "data/a/0/2/3", args.tools / "font.py"):
        if not needed.exists():
            print(f"check_width: not checked, {needed} is missing (see --rom and --tools)",
                  file=sys.stderr)
            return MISSING_DATA
    return report(*check_mod(args.mod, Game(args.rom, args.tools)), args.warnings)


if __name__ == "__main__":
    sys.exit(main())
