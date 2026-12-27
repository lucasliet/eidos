#!/usr/bin/env python3
"""Audit font glyph coverage, residual English, and line widths of a PT-BR mod."""

import argparse
import ctypes
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".toolchain" / "src" / "aletheia" / "tools" / "assets"))
sys.path.insert(0, str(ROOT / "tools" / "ptbr"))

import font  # noqa: E402
import narc  # noqa: E402
import text as bank_text  # noqa: E402
import verify_mod as vm  # noqa: E402
from apply import CONTROL_RE  # noqa: E402


def decode_units(units):
    chars = []
    i = 0
    while i < len(units):
        u = units[i]
        if u == 0xFFFE:
            chars.append("\n")
            i += 1
        elif u == 0xF000:
            argc = units[i + 2]
            i += 3 + argc
        elif u == 0xFFFF:
            break
        else:
            chars.append(chr(u))
            i += 1
    return "".join(chars)


def in_cmaps(cmaps, code):
    return any(cm.lookup(code) is not None for cm in cmaps)


def count_missing_glyphs(unit_lists, main_cmaps):
    missing = {}
    for units in unit_lists:
        i = 0
        while i < len(units):
            u = units[i]
            if u == 0xFFFE:
                i += 1
                continue
            if u == 0xF000:
                argc = units[i + 2]
                i += 3 + argc
                continue
            if u == 0xFFFF:
                break
            if not all(in_cmaps(cmaps, u) for cmaps in main_cmaps):
                key = f"U+{u:04X}"
                missing[key] = missing.get(key, 0) + 1
            i += 1
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--rom", default="build-extract/rom")
    parser.add_argument("--archive")
    args = parser.parse_args()

    rom = Path(args.rom)
    work = Path(args.work)
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    archive_rel = args.archive or manifest.get("archive", "a/0/0/2")
    archive_parts = archive_rel.split("/")
    if (len(archive_parts) != 4 or archive_parts[0] != "a"
            or not all(p.isdecimal() for p in archive_parts[1:])):
        raise SystemExit(f"invalid --archive path: {archive_rel}")
    mod_banks = Path(args.mod).joinpath(*archive_parts)

    _, fonts, _ = font.load_fonts(str(rom / "data/a/0/2/3"))
    main_cmaps = [fonts[i].cmap_chunks for i in (0, 1, 2)]
    archive = narc.parse_file(str(rom / "data" / archive_rel))
    lib = vm.load_library(work)

    widths = {"tr_lines": 0, "tr_gt40": 0, "tr_gt42": 0, "tr_gt46": 0,
              "en_lines": 0, "en_gt40": 0, "en_gt42": 0, "en_gt46": 0}
    missing_glyphs = {}
    mod_uids = set()

    for path in sorted(mod_banks.glob("*.msg"), key=lambda p: int(p.stem)):
        bank = int(path.stem)
        orig = bank_text.MessageFile(archive.read(bank))
        parsed = vm.MsgLines()
        err = ctypes.create_string_buffer(256)
        data = path.read_bytes()
        rc = lib.bw_msg_parse(data, len(data), ctypes.byref(parsed), err, len(err))
        if rc != 0:
            raise SystemExit(f"{path}: parse failed: {err.value.decode(errors='replace')}")

        for i in range(parsed.count):
            ln = parsed.lines[i]
            mod_uids.add(f"{bank}:{ln.index}")
            units = [ln.units[j] for j in range(ln.len)]
            for key, count in count_missing_glyphs([units], main_cmaps).items():
                missing_glyphs[key] = missing_glyphs.get(key, 0) + count
            visible = decode_units(units)
            for line in visible.split("\n"):
                if line.strip():
                    w = len(line)
                    widths["tr_lines"] += 1
                    widths["tr_gt40"] += w > 40
                    widths["tr_gt42"] += w > 42
                    widths["tr_gt46"] += w > 46
            if ln.index < orig.entry_count:
                en_text = decode_units(orig.decode(ln.index))
                for line in en_text.split("\n"):
                    if line.strip():
                        w = len(CONTROL_RE.sub("", line))
                        widths["en_lines"] += 1
                        widths["en_gt40"] += w > 40
                        widths["en_gt42"] += w > 42
                        widths["en_gt46"] += w > 46

    store = json.loads((work / "translations.json").read_text(encoding="utf-8"))
    unchanged = json.loads((work / "unchanged.json").read_text(encoding="utf-8"))

    report = {
        "msg_files": len(list(mod_banks.glob("*.msg"))),
        "overridden_entries_in_msg": len(mod_uids),
        "missing_font_glyphs": missing_glyphs,
        "unchanged_entries": len(unchanged),
        "store_missing_units": sum(1 for uid in manifest["units"] if uid not in store),
        "line_widths": widths,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if missing_glyphs:
        raise SystemExit("characters missing from NFTR fonts found")


if __name__ == "__main__":
    main()
