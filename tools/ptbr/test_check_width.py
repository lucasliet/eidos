#!/usr/bin/env python3
"""Tests of the text width checker, on made-up fonts and banks: no ROM needed."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "ptbr"))
import check_width
from check_width import Checker, FIELD, NAMES
from field_windows import BALLOON, SIGN, Window, printed_lines
from text_width import FontSet, SlotWidths
from verify_mod import reference_units

GLYPH_WIDTH = 6
NARROW = 3
SPECIES_BANK = 70


class FakeFont:
    """Every glyph steps 6 px; the space and the i step 3."""

    def code_to_index(self, code):
        return code

    def glyph_metrics(self, index):
        return (0, 0, NARROW if chr(index) in " i" else GLYPH_WIDTH)


def units(text):
    return reference_units(text)


def checker(table=(), field=None, species=("abc", "abcde", "abcdefghjk")):
    fonts = FontSet([FakeFont()])
    slots = SlotWidths(fonts, lambda bank: [units(name) for name in species])
    return Checker(fonts, slots, list(table), field or {})


def table_row(width, rows=2, bank=1):
    return NAMES, {bank}, None, Window(width, rows, 0, "test")


class MeasureTest(unittest.TestCase):
    def lines(self, text):
        return checker().measure(units(text))

    def test_width_is_the_sum_of_the_pen_steps(self):
        # When
        line, = self.lines("ai b")

        # Then
        self.assertEqual(line.worst, 2 * GLYPH_WIDTH + 2 * NARROW)

    def test_trailing_spaces_do_not_count(self):
        self.assertEqual(self.lines("ab  ")[0].worst, 2 * GLYPH_WIDTH)

    def test_slot_counts_the_longest_and_the_median_name(self):
        # When
        line, = self.lines("{0101:0000}!")

        # Then
        self.assertEqual((line.worst, line.usual), (11 * GLYPH_WIDTH, 6 * GLYPH_WIDTH))

    def test_position_tags_move_the_pen(self):
        # When
        placed, moved = self.lines("a{BD05:0078}b\\na{BD04:0010}b")

        # Then
        self.assertEqual(placed.worst, 0x78 + GLYPH_WIDTH)
        self.assertEqual(moved.worst, 2 * GLYPH_WIDTH + 0x10)

    def test_clear_starts_a_page_and_scroll_stays_on_the_last_row(self):
        # When
        lines = self.lines("a\\nb{BE00}\\nc{BE01}\\nd")

        # Then
        self.assertEqual([(line.page, line.row) for line in lines],
                         [(0, 0), (0, 1), (0, 1), (1, 0)])


class CheckerTest(unittest.TestCase):
    def levels(self, translated, original, archive=NAMES, bank=1, **setup):
        findings = checker(**setup).check_bank(
            archive, bank, {0: units(original)}, {0: units(translated)})
        return [(finding.level, finding.method) for finding in findings]

    def test_line_wider_than_its_window_is_an_error(self):
        self.assertEqual(self.levels("a" * 11, "a", table=[table_row(60)]), [("error", "table")])

    def test_line_that_fills_its_window_fits(self):
        self.assertEqual(self.levels("a" * 10, "a", table=[table_row(60)]), [])

    def test_line_too_wide_only_with_the_longest_name_is_a_warning(self):
        self.assertEqual(self.levels("{0101:0000}", "a", table=[table_row(54)]),
                         [("warning", "table")])

    def test_line_no_wider_than_the_english_is_not_reported(self):
        self.assertEqual(self.levels("b" * 20, "a" * 20, table=[table_row(60)]), [])

    def test_too_many_lines_on_a_page_is_an_error(self):
        self.assertEqual(self.levels("a\\nb\\nc", "a\\nb{BE01}\\nc", table=[table_row(60)]),
                         [("error", "table")])

    def test_field_line_is_held_against_its_narrowest_window(self):
        # Given
        text = "a" * 38

        # Then
        self.assertEqual(self.levels(text, "a", FIELD, field={(1, 0): {BALLOON}}), [])
        self.assertEqual(self.levels(text, "a", FIELD, field={(1, 0): {BALLOON, SIGN}}),
                         [("error", "field")])

    def test_field_line_no_script_names_uses_the_message_box(self):
        self.assertEqual(self.levels("a" * 39, "a", FIELD), [("error", "field")])

    def test_unknown_window_only_warns_past_the_english(self):
        self.assertEqual(self.levels("a" * 12, "a" * 10), [("warning", "english")])

    def test_line_wider_than_the_screen_is_an_error_without_a_window(self):
        self.assertEqual(self.levels("a" * 43, "a" * 20), [("error", "english")])

    def test_window_of_width_zero_is_not_checked(self):
        self.assertEqual(self.levels("a" * 90, "a", table=[table_row(0)]), [])


class WindowsTest(unittest.TestCase):
    def test_windows_table_reads(self):
        self.assertTrue(check_width.load_windows(check_width.HERE / "windows.tsv"))

    def test_table_with_a_missing_field_is_refused(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / "windows.tsv"
            table.write_text("a/0/0/2\t1\t*\t60\n")

            # When / Then
            with self.assertRaisesRegex(ValueError, "expected 7"):
                check_width.load_windows(table)

    def test_message_command_names_the_bank_or_uses_its_own(self):
        self.assertEqual(list(printed_lines("BgWinMsg", (5,), {7})), [(7, 5, SIGN)])
        self.assertEqual(list(printed_lines("BalloonWinMsg", (9, 4), {7})), [(9, 4, BALLOON)])
        self.assertEqual(list(printed_lines("BalloonWinMsg", (0x400, 4), {7})), [(7, 4, BALLOON)])

    def test_line_number_in_a_variable_is_skipped(self):
        self.assertEqual(list(printed_lines("BgWinMsg", (0x8000,), {7})), [])


class CommandTest(unittest.TestCase):
    def test_missing_rom_is_reported_with_its_own_status(self):
        # When
        run = subprocess.run([sys.executable, str(ROOT / "tools/ptbr/check_width.py"),
                              "--rom", "/nonexistent"], capture_output=True, text=True)

        # Then
        self.assertEqual(run.returncode, check_width.MISSING_DATA)
        self.assertIn("not checked", run.stderr)


if __name__ == "__main__":
    unittest.main()
