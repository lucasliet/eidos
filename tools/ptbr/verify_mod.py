#!/usr/bin/env python3
"""Verify generated .msg files with eidos's own parser and merge code."""

import argparse
import ctypes
import json
from pathlib import Path
import re
import subprocess
import sys

CONTROL_RE = re.compile(
    r"\{F000:[0-9A-F]{4}:(?:[0-9A-F]{4}(?:,[0-9A-F]{4})*)?\}"
    r"|\{U\+[0-9A-Fa-f]{1,4}\}"
)
MSG_CONTROL_RE = re.compile(
    r"\{[0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{1,4}(?:,[0-9A-Fa-f]{1,4})*)?\}"
)


class MsgLine(ctypes.Structure):
    _fields_ = [
        ("index", ctypes.c_uint),
        ("units", ctypes.POINTER(ctypes.c_uint16)),
        ("len", ctypes.c_uint),
    ]


class MsgLines(ctypes.Structure):
    _fields_ = [
        ("lines", ctypes.POINTER(MsgLine)),
        ("count", ctypes.c_uint),
        ("cap", ctypes.c_uint),
    ]


def reference_units(text):
    units = []
    index = 0
    while index < len(text):
        if text[index] == "\\":
            if index + 1 >= len(text):
                raise AssertionError("trailing backslash")
            code = text[index + 1]
            if code == "n":
                units.append(0xFFFE)
            elif code in ("\\", "{", "}"):
                units.append(ord(code))
            else:
                raise AssertionError(f"unknown escape \\{code}")
            index += 2
            continue
        if text[index] == "{":
            control = CONTROL_RE.match(text, index) or MSG_CONTROL_RE.match(text, index)
            if control is None:
                units.append(ord("{"))
                index += 1
                continue
            token = control.group(0)
            if token.startswith("{U+"):
                units.append(int(token[3:-1], 16))
            else:
                body = token[1:-1]
                if body.startswith("F000:"):
                    body = body[5:]
                kind_text, _, args_text = body.partition(":")
                kind = int(kind_text, 16)
                args = [int(part, 16) for part in args_text.split(",") if part]
                units.extend((0xF000, kind, len(args), *args))
            index = control.end()
            continue
        codepoint = ord(text[index])
        if codepoint <= 0xFFFF:
            units.append(codepoint)
        else:
            codepoint -= 0x10000
            units.extend((0xD800 + (codepoint >> 10), 0xDC00 + (codepoint & 0x3FF)))
        index += 1
    return units


def expected_from_line(raw):
    line = raw.rstrip("\r\n")
    stripped = line.lstrip(" \t")
    if not stripped or line.startswith("#"):
        return None
    index_text, sep, text = line.partition("=")
    if not (sep and index_text.strip().isdigit()):
        raise SystemExit(f"invalid line: {raw!r}")
    if text.startswith(" "):
        text = text[1:]
    return int(index_text.strip()), reference_units(text)


def load_library(work):
    out_dir = work / ".verify"
    out_dir.mkdir(parents=True, exist_ok=True)
    library_path = out_dir / "libvfs_msg.so"
    root = Path(__file__).resolve().parents[2]
    subprocess.check_call([
        "cc", "-shared", "-fPIC", f"-I{root / 'sdk'}",
        str(root / "sdk" / "vfs_msg.c"), "-o", str(library_path),
    ])
    lib = ctypes.CDLL(str(library_path))
    lib.bw_msg_parse.argtypes = [
        ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(MsgLines),
        ctypes.c_char_p, ctypes.c_size_t,
    ]
    lib.bw_msg_parse.restype = ctypes.c_int
    lib.bw_msg_lines_free.argtypes = [ctypes.POINTER(MsgLines)]
    lib.bw_msg_merge.argtypes = [
        ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint,
        ctypes.POINTER(ctypes.POINTER(MsgLines)), ctypes.c_uint,
        ctypes.POINTER(ctypes.POINTER(ctypes.c_uint8)), ctypes.POINTER(ctypes.c_uint),
    ]
    lib.bw_msg_merge.restype = ctypes.c_int
    lib.bw_msg_free.argtypes = [ctypes.c_void_p]
    return lib


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--narc", required=True)
    parser.add_argument("--archive")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / ".toolchain" / "src" / "aletheia" / "tools" / "assets"))
    import narc
    import text as bank_text

    mod = Path(args.mod).resolve()
    work = Path(args.work).resolve()
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    archive_rel = args.archive or manifest.get("archive", "a/0/0/2")
    archive_parts = archive_rel.split("/")
    if (len(archive_parts) != 4 or archive_parts[0] != "a"
            or not all(p.isdecimal() for p in archive_parts[1:])):
        raise SystemExit(f"invalid --archive path: {archive_rel}")
    lib = load_library(work)
    archive = narc.parse_file(args.narc)

    files = sorted(mod.joinpath(*archive_parts).glob("*.msg"))
    if not files:
        raise SystemExit("no .msg files to verify")

    total_entries = 0
    total_original_checked = 0
    for path in files:
        bank = int(path.stem)
        raw_lines = path.read_text(encoding="utf-8").split("\n")
        expected = [expected_from_line(line) for line in raw_lines]
        expected = [item for item in expected if item is not None]

        parsed = MsgLines()
        error = ctypes.create_string_buffer(256)
        data = path.read_bytes()
        rc = lib.bw_msg_parse(data, len(data), ctypes.byref(parsed), error, len(error))
        require(rc == 0, f"{path}: parser failed: {error.value.decode(errors='replace')}")
        require(parsed.count == len(expected), f"{path}: entry count mismatch")
        for index in range(parsed.count):
            actual = parsed.lines[index]
            exp_index, exp_units = expected[index]
            require(actual.index == exp_index, f"{path}: index {actual.index} != {exp_index}")
            got = [actual.units[i] for i in range(actual.len)]
            require(got == exp_units, f"{path}:{exp_index}: decoded units differ")

        raw_bank = archive.read(bank)
        original = bank_text.MessageFile(raw_bank)
        bank_array = (ctypes.c_uint8 * len(raw_bank)).from_buffer_copy(raw_bank)
        mods_array = (ctypes.POINTER(MsgLines) * 1)(ctypes.pointer(parsed))
        merged_ptr = ctypes.POINTER(ctypes.c_uint8)()
        merged_size = ctypes.c_uint(0)
        rc = lib.bw_msg_merge(
            bank_array, len(raw_bank), mods_array, 1,
            ctypes.byref(merged_ptr), ctypes.byref(merged_size),
        )
        require(rc == 0, f"{path}: merge failed")
        merged = bank_text.MessageFile(
            ctypes.string_at(merged_ptr, merged_size.value)
        )
        for index, exp_units in expected:
            decoded = merged.decode(index)
            require(decoded == exp_units + [0xFFFF], f"{path}:{index}: merged string differs")
        changed_indices = {index for index, _ in expected}
        for index in range(original.entry_count):
            if index in changed_indices:
                continue
            require(merged.decode(index) == original.decode(index), (
                f"{path}:{index}: untouched source string changed"
            ))
            total_original_checked += 1
        lib.bw_msg_free(merged_ptr)
        lib.bw_msg_lines_free(ctypes.byref(parsed))
        total_entries += len(expected)

    print(
        f"verified {len(files)} message files, {total_entries} translated entries, "
        f"and {total_original_checked} original entries with C merge"
    )


if __name__ == "__main__":
    main()
