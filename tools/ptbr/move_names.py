#!/usr/bin/env python3
"""Generate the move-name banks (13, 203, 286) from data/ptbr/moves.json."""

import argparse
import json
from pathlib import Path

from apply import escape_msg, write_json_atomic

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TABLE = ROOT / "data" / "ptbr" / "moves.json"
MOVE_COUNT = 560
MAX_NAME_LENGTH = 23
SOURCES = {"game", "go", "mod"}
USED_BANK = 13
NAME_BANK = 203
CAPITAL_BANK = 286
USED_TEMPLATES = (
    "{{F000:0101:0000}} usou\\n{name}!",
    "O {{F000:0101:0000}} selvagem usou\\n{name}!",
    "O {{F000:0101:0000}} inimigo usou\\n{name}!",
)


def find_name_problems(names):
    """Return the rule violations of a name list indexed by move number."""
    problems = []
    if len(names) != MOVE_COUNT:
        problems.append(f"expected {MOVE_COUNT} moves, got {len(names)}")
    first_index = {}
    for index, name in enumerate(names):
        if not name.strip() or name != name.strip():
            problems.append(f"move {index}: blank or padded name {name!r}")
        if len(name) > MAX_NAME_LENGTH:
            problems.append(
                f"move {index}: {name!r} has {len(name)} characters, limit is {MAX_NAME_LENGTH}"
            )
        kept = first_index.setdefault(name.casefold(), index)
        if kept != index:
            problems.append(f"move {index}: {name!r} repeats move {kept}")
    return problems


def load_moves(path=DEFAULT_TABLE):
    """Read the versioned table as a list of {name, source} indexed by move."""
    table = json.loads(Path(path).read_text(encoding="utf-8"))
    expected_keys = [str(index) for index in range(MOVE_COUNT)]
    if list(table) != expected_keys:
        raise SystemExit(f"{path}: keys must be 0 to {MOVE_COUNT - 1}, in order")
    moves = list(table.values())
    problems = find_name_problems([move["name"] for move in moves])
    problems += [
        f"move {index}: source {move['source']!r} is not one of {sorted(SOURCES)}"
        for index, move in enumerate(moves) if move["source"] not in SOURCES
    ]
    if problems:
        raise SystemExit(f"{path}: " + "; ".join(problems[:20]))
    return moves


def used_lines(names):
    """Return bank 13: three 'X used Move!' lines for each move."""
    lines = ["!"] * len(USED_TEMPLATES)
    for name in names[1:]:
        lines.extend(template.format(name=name) for template in USED_TEMPLATES)
    return lines


def build_banks(names):
    """Return the lines of every generated bank, keyed by bank number."""
    return {
        USED_BANK: used_lines(names),
        NAME_BANK: list(names),
        CAPITAL_BANK: [""] + [name.upper() for name in names[1:]],
    }


def sync_store(path, lines):
    """Copy the bank 13 lines into the main translation store."""
    store = json.loads(path.read_text(encoding="utf-8"))
    updated = store | {f"{USED_BANK}:{index}": text for index, text in enumerate(lines)}
    if updated != store:
        write_json_atomic(path, updated)


def write_banks(mod, banks):
    """Write one .msg file per generated bank with LF line endings."""
    target = mod / "a" / "0" / "0" / "2"
    target.mkdir(parents=True, exist_ok=True)
    for bank, lines in banks.items():
        content = "".join(f"{index} = {escape_msg(text)}\n" for index, text in enumerate(lines))
        (target / f"{bank}.msg").write_text(content, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, default=DEFAULT_TABLE)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--mod", type=Path, required=True)
    args = parser.parse_args()

    moves = load_moves(args.table)
    banks = build_banks([move["name"] for move in moves])
    sync_store(args.store, banks[USED_BANK])
    write_banks(args.mod, banks)
    counts = {source: sum(move["source"] == source for move in moves) for source in sorted(SOURCES)}
    print(json.dumps({"moves": len(moves), "sources": counts, "banks": sorted(banks)}))


if __name__ == "__main__":
    main()
