#!/usr/bin/env python3
"""Prepare deterministic translation batches from decoded message banks."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply import validate_translation

BATCH_SIZE = 40

EXCLUDED_EASY_CHAT = {
    284, 286, 287, 285, 149, 150, 151, 152, 153, 154, 155, 148, 156,
}
EXCLUDED_POKEDEX = set(range(235, 276))
EXCLUDED_BANKS = EXCLUDED_EASY_CHAT | EXCLUDED_POKEDEX | {177}
KEEP_ENGLISH_BANKS = {
    54, 70, 89, 90, 91, 92, 182, 190, 203, 279, 280, 281,
    # Xtransceiver chat word lists: alphabetical A-Z name/word banks plus
    # the emoticon/Japanese/Korean bank; searchable text stays verbatim.
    *range(100, 127),
    # Internal sound/PV label banks: dmy placeholders, BGM/ME identifiers
    # and debug text that never reaches the player.
    174, 175, 176,
    # Empty padding bank.
    178,
}


def archive_parts(rel):
    parts = rel.split("/")
    if len(parts) != 4 or parts[0] != "a" or not all(p.isdecimal() for p in parts[1:]):
        raise SystemExit(f"expected an archive path like a/0/0/3, got {rel!r}")
    return parts


def parse_bank_list(text):
    out = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, _, hi = part.partition("-")
            if not (lo.isdecimal() and hi.isdecimal()):
                raise SystemExit(f"invalid --banks range: {part!r}")
            out.update(range(int(lo), int(hi) + 1))
        elif part.isdecimal():
            out.add(int(part))
        else:
            raise SystemExit(f"invalid --banks value: {part!r}")
    return out


def is_secondary_target(text):
    if text in ("", "<undecodable>", "No Answer"):
        return False
    visible = re.sub(r"\{[^{}]*\}", "", text)
    return any(ch.isascii() and ch.isalpha() for ch in visible)


def read_bank(path):
    entries = []
    with path.open(encoding="utf-8") as handle:
        for line_no, raw in enumerate(handle, 1):
            line = raw.rstrip("\n")
            if not line:
                continue
            index_text, sep, text = line.partition("\t")
            if not sep or not index_text.isdecimal():
                raise SystemExit(f"{path}:{line_no}: expected '<index>\\t<text>'")
            entries.append((int(index_text), text))
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--archive", default="a/0/0/2")
    parser.add_argument("--seed-store")
    parser.add_argument("--seed-manifest")
    parser.add_argument("--banks", help="comma-separated bank numbers/ranges to include explicitly")
    parser.add_argument("--dedupe", action="store_true",
                        help="batch only one representative UID per unique source text")
    args = parser.parse_args()
    bank_filter = parse_bank_list(args.banks) if args.banks else None

    archive_parts(args.archive)
    primary = args.archive == "a/0/0/2"
    excluded_banks = sorted(EXCLUDED_BANKS) if primary else []
    keep_english_banks = sorted(KEEP_ENGLISH_BANKS) if primary else []

    source = Path(args.source).resolve()
    work = Path(args.work).resolve()
    if not source.is_dir():
        raise SystemExit(f"source directory not found: {source}")
    if (work / "manifest.json").exists() or (work / "batches").exists():
        raise SystemExit(
            f"refusing to overwrite existing work directory: {work}; "
            "use it with apply.py or choose a new path"
        )

    seed_by_en = {}
    if args.seed_store:
        if not args.seed_manifest:
            raise SystemExit("--seed-store requires --seed-manifest")
        seed_store = json.loads(Path(args.seed_store).read_text(encoding="utf-8"))
        seed_manifest = json.loads(Path(args.seed_manifest).read_text(encoding="utf-8"))
        for old_uid, tr in seed_store.items():
            unit = seed_manifest.get("units", {}).get(old_uid)
            if unit is None or not isinstance(tr, str) or tr == unit["en"]:
                continue
            if unit["en"] not in seed_by_en and validate_translation(unit["en"], tr) is None:
                seed_by_en[unit["en"]] = tr

    base = work / "base"
    batches_dir = work / "batches"
    base.mkdir(parents=True)
    batches_dir.mkdir()

    manifest = {
        "version": 1,
        "archive": args.archive,
        "dedupe_en": bool(args.dedupe),
        "batch_size": BATCH_SIZE,
        "excluded_banks": excluded_banks,
        "keep_english_banks": keep_english_banks,
        "units": {},
        "batches": {},
        "bank_counts": {},
    }
    store = {}
    seeded_count = 0
    seen_en = set()

    for bank_path in sorted(source.glob("*.txt")):
        if not bank_path.stem.isdecimal():
            continue
        bank = int(bank_path.stem)
        if bank_filter is not None and bank not in bank_filter:
            continue
        entries = read_bank(bank_path)
        shutil.copy2(bank_path, base / bank_path.name)
        excluded = bank_filter is None and primary and (bank in excluded_banks or bank in keep_english_banks)
        if excluded:
            selected = []
        elif primary and bank_filter is None:
            selected = entries
        else:
            selected = [(i, t) for i, t in entries if is_secondary_target(t)]

        unseeded = []
        for index, text in selected:
            uid = f"{bank}:{index}"
            manifest["units"][uid] = {"bank": bank, "index": index, "en": text}
            seed = seed_by_en.get(text)
            if seed is not None and validate_translation(text, seed) is None:
                store[uid] = seed
                seeded_count += 1
                continue
            if args.dedupe:
                if text in seen_en:
                    continue
                seen_en.add(text)
            unseeded.append((index, text))

        manifest["bank_counts"][str(bank)] = {
            "total": len(entries),
            "target": len(selected),
            "excluded": bool(excluded),
        }

        for start in range(0, len(unseeded), BATCH_SIZE):
            chunk = unseeded[start:start + BATCH_SIZE]
            part = start // BATCH_SIZE + 1
            bid = f"b{bank:03d}_{part:04d}"
            batch_dir = batches_dir / bid
            batch_dir.mkdir()
            ids = []
            with (batch_dir / "input.jsonl").open("w", encoding="utf-8") as handle:
                for index, text in chunk:
                    uid = f"{bank}:{index}"
                    ids.append(uid)
                    handle.write(json.dumps(
                        {"id": uid, "en": text}, ensure_ascii=False
                    ) + "\n")
            manifest["batches"][bid] = {
                "dir": str(batch_dir),
                "ids": ids,
                "parts": [{"file": "out_1.jsonl", "from": 0, "to": len(ids) - 1}],
            }

    (work / "translations.json").write_text(
        json.dumps(store, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (work / "applied_outputs.json").write_text("{}\n", encoding="utf-8")
    (work / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    target = len(manifest["units"])
    batched_units = sum(len(b["ids"]) for b in manifest["batches"].values())
    print(json.dumps({
        "archive": args.archive,
        "units": target,
        "seeded": seeded_count,
        "batched_unique": batched_units,
        "to_translate": batched_units,
        "batches": len(manifest["batches"]),
        "work": os.fspath(work),
    }, indent=2))


if __name__ == "__main__":
    main()
