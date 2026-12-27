#!/usr/bin/env python3
"""Validate a mod's ui_text file against eidos's own C loader and font cmap."""

import argparse
import ctypes
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "ptbr"))
from apply import HTML_RE, FORBIDDEN_TEXT  # noqa: E402

CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029\ud800-\udfff]")


def c_cell_dup(raw):
    """Mirror ui_lang.c cell_dup: trim space/tab at ends, unescape \\n, \\= and \\\\."""
    s = raw.strip(" \t")
    out = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] in ("n", "=", "\\"):
            ch = s[i + 1]
            out.append("\n" if ch == "n" else ch)
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def ui_escape_field(text, escape_equals):
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "=" and escape_equals:
            out.append("\\=")
        else:
            out.append(ch)
    return "".join(out)


def next_convs(text):
    """Mirror ui_lang.c next_conv kind strings (length prefix + conversion letter)."""
    convs = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] != "%":
            i += 1
            continue
        i += 1
        if i < n and text[i] == "%":
            i += 1
            continue
        while i < n and text[i] in "-+ #0123456789.":
            i += 1
        kind = []
        while i < n and text[i] in "hlzjt" and len(kind) < 2:
            kind.append(text[i])
            i += 1
        if i < n:
            kind.append(text[i])
            i += 1
        convs.append("".join(kind))
    return convs


def worker_tr_to_c(tr):
    if not isinstance(tr, str):
        return None, "translation must be a JSON string"
    if "\n" in tr or "\r" in tr:
        return None, "contains raw newline; use literal \\n sequence"
    i = 0
    while i < len(tr):
        if tr[i] == "\\":
            if i + 1 >= len(tr) or tr[i + 1] != "n":
                return None, "backslash in tr must be part of \\n line-break marker"
            i += 2
        else:
            i += 1
    return tr.replace("\\n", "\n"), None


def validate_ui_tr(en, tr_json, main_cmaps=None, font_counter=None):
    tr_c, err = worker_tr_to_c(tr_json)
    if err:
        return err
    if not tr_c.strip():
        return "empty translation"
    if CONTROL_RE.search(tr_c):
        return "contains control character"
    if len(tr_c) > 2000:
        return "longer than 2000 characters"
    if HTML_RE.search(tr_c):
        return "contains HTML"
    for token in FORBIDDEN_TEXT:
        if token in tr_c:
            return f"contains forbidden token {token}"
    if next_convs(en) != next_convs(tr_c):
        return f"percent conversions differ from English ({next_convs(en)} != {next_convs(tr_c)})"
    if main_cmaps is not None and font_counter is not None:
        units = [0xFFFE if c == "\n" else ord(c) for c in tr_c] + [0xFFFF]
        if font_counter([units], main_cmaps):
            return "contains characters missing from NFTR fonts"
    return None


def load_font_cmaps(rom_dir):
    sys.path.insert(0, str(ROOT / ".toolchain" / "src" / "aletheia" / "tools" / "assets"))
    import font
    _, fonts, _ = font.load_fonts(str(Path(rom_dir) / "data" / "a" / "0" / "2" / "3"))
    return [fonts[i].cmap_chunks for i in (0, 1, 2)]


def font_count_missing(unit_lists, main_cmaps):
    from audit_mod import count_missing_glyphs
    return count_missing_glyphs(unit_lists, main_cmaps)


def load_c_lib(work):
    out_dir = Path(work) / ".verify"
    out_dir.mkdir(parents=True, exist_ok=True)
    library_path = out_dir / "libui_lang_verify.so"
    subprocess.check_call([
        "cc", "-shared", "-fPIC",
        f"-I{ROOT / 'sdk'}", f"-I{ROOT / 'engine' / 'ui'}",
        str(ROOT / "engine" / "ui" / "ui_lang.c"), "-o", str(library_path),
    ])
    lib = ctypes.CDLL(str(library_path))
    lib.ui_lang_set.argtypes = [ctypes.c_int]
    lib.ui_lang_mod_add.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.c_size_t]
    lib.ui_lang_mod_add.restype = ctypes.c_int
    lib.ui_tr.argtypes = [ctypes.c_char_p]
    lib.ui_tr.restype = ctypes.c_char_p
    lib.ui_trf.argtypes = [ctypes.c_char_p]
    lib.ui_trf.restype = ctypes.c_char_p
    return lib


def verify_with_c(lib, path):
    raw = Path(path).read_bytes()
    # Not the game's language column: mod lookups precede the table, so this
    # only picks which built-in column (0..3) would answer for non-mod rows.
    lib.ui_lang_set(2)
    added = lib.ui_lang_mod_add(1, raw, len(raw))

    rows = []
    for line in raw.decode("utf-8").split("\n"):
        line = line.rstrip("\r")
        if line == "" or line[0] == "#":
            continue
        eq = 0
        while eq < len(line) and not (line[eq] == "=" and (eq == 0 or line[eq - 1] != "\\")):
            eq += 1
        if eq == len(line):
            raise SystemExit(f"ui_text line without '=' : {line[:80]!r}")
        en = c_cell_dup(line[:eq])
        tr = c_cell_dup(line[eq + 1:])
        if not en or not tr:
            raise SystemExit(f"ui_text empty side on line: {line[:80]!r}")
        rows.append((en, tr))

    if added != len(rows):
        raise SystemExit(f"C ui_lang_mod_add accepted {added} of {len(rows)} rows")

    for en, tr in rows:
        eb = en.encode("utf-8")
        tb = tr.encode("utf-8")
        got = lib.ui_tr(eb)
        if got != tb:
            raise SystemExit(f"ui_tr mismatch for {en!r}: got {got!r} expected {tb!r}")
        got_f = lib.ui_trf(eb)
        if got_f != tb:
            raise SystemExit(f"ui_trf rejected translation for {en!r} (got English fallback or wrong value)")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ui-text", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--rom", default=str(ROOT / "build-extract" / "rom"))
    parser.add_argument("--template", default=str(ROOT / "sdk" / "api" / "v5" / "ui_text_template.txt"))
    args = parser.parse_args()

    # The template lists the labels the interface already translates into its
    # other languages; labels extracted from ui_tr call sites legitimately go
    # beyond it (e.g. "%s, %s" from recipe_mystery.c), so unknown keys are a
    # warning here, not an error.
    template = Path(args.template).read_text(encoding="utf-8")
    known_keys = set()
    for raw in template.splitlines():
        line = raw.rstrip("\r")
        if not line or line[0] == "#":
            continue
        eq = line.find("=")
        if eq > 0:
            known_keys.add(c_cell_dup(line[:eq]))

    raw_text = Path(args.ui_text).read_text(encoding="utf-8")
    unknown = []
    checked = 0
    cmaps = load_font_cmaps(args.rom)
    for raw in raw_text.splitlines():
        line = raw.rstrip("\r")
        if not line or line[0] == "#":
            continue
        eq = 0
        while eq < len(line) and not (line[eq] == "=" and (eq == 0 or line[eq - 1] != "\\")):
            eq += 1
        en = c_cell_dup(line[:eq])
        tr = c_cell_dup(line[eq + 1:])
        if en not in known_keys:
            unknown.append(en)
        tr_json = tr.replace("\n", "\\n")
        problem = validate_ui_tr(en, tr_json, cmaps, font_count_missing)
        if problem:
            raise SystemExit(f"validation failed for {en!r}: {problem}")
        checked += 1
    if unknown:
        print(f"warning: {len(unknown)} labels not in official template, e.g. {unknown[:5]}",
              file=sys.stderr)

    lib = load_c_lib(args.work)
    count = verify_with_c(lib, args.ui_text)
    print(json.dumps({
        "ui_text_labels_checked": checked,
        "c_rows_added": count,
        "verified_by_ui_tr_and_ui_trf": True,
        "missing_font_glyphs": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
