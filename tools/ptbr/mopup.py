#!/usr/bin/env python3
"""Create non-destructive follow-up batches for untranslated, unclaimed units."""

import argparse
import json
from pathlib import Path
import re

from apply import write_json_atomic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--count", type=int, default=15)
    args = parser.parse_args()

    work = Path(args.work).resolve()
    manifest_path = work / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    store = json.loads((work / "translations.json").read_text(encoding="utf-8"))
    units = manifest["units"]

    claimed = set()
    for bid in manifest["batches"]:
        bid_dir = work / "batches" / bid
        if (bid_dir / "CLAIMED").exists():
            claimed.update(manifest["batches"][bid]["ids"])

    missing = [uid for uid, unit in units.items() if uid not in store and uid not in claimed]
    missing.sort(key=lambda uid: (units[uid]["bank"], units[uid]["index"]))

    numbers = []
    for name in manifest["batches"]:
        match = re.fullmatch(r"mop_(\d+)", name)
        if match:
            numbers.append(int(match.group(1)))
    next_number = max(numbers, default=0) + 1
    batch_size = manifest.get("batch_size", 40)

    created = []
    position = 0
    while position < len(missing) and len(created) < args.count:
        chunk = missing[position:position + batch_size]
        position += len(chunk)
        bid = f"mop_{next_number:04d}"
        next_number += 1
        batch_dir = work / "batches" / bid
        batch_dir.mkdir()
        with (batch_dir / "input.jsonl").open("w", encoding="utf-8") as handle:
            for uid in chunk:
                handle.write(json.dumps(
                    {"id": uid, "en": units[uid]["en"]}, ensure_ascii=False
                ) + "\n")
        (batch_dir / "CLAIMED").write_text("in-progress\n", encoding="utf-8")
        manifest["batches"][bid] = {
            "dir": str(batch_dir),
            "ids": chunk,
            "parts": [{"file": "out_1.jsonl", "from": 0, "to": len(chunk) - 1}],
        }
        created.append({"bid": bid, "dir": str(batch_dir), "count": len(chunk)})

    write_json_atomic(manifest_path, manifest)
    print(json.dumps(created, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
