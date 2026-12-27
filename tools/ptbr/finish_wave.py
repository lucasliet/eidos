#!/usr/bin/env python3
"""Apply finished worker output, verify C merges, and start the next wave."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--narc", required=True)
    parser.add_argument("--release", action="append", default=[])
    parser.add_argument("--next", type=int, default=0)
    args = parser.parse_args()

    work = Path(args.work).resolve()
    mod = Path(args.mod).resolve()
    root = Path(__file__).resolve().parents[2]
    tools = root / "tools" / "ptbr"

    for bid in args.release:
        (work / "batches" / bid / "CLAIMED").unlink(missing_ok=True)

    subprocess.check_call([
        sys.executable, str(tools / "apply.py"),
        "--work", str(work), "--mod", str(mod), "--allow-partial",
    ])
    subprocess.check_call([
        sys.executable, str(tools / "verify_mod.py"),
        "--mod", str(mod), "--work", str(work), "--narc", args.narc,
    ])

    if args.next:
        created = json.loads(subprocess.check_output([
            sys.executable, str(tools / "mopup.py"),
            "--work", str(work), "--count", str(args.next),
        ]))
        (work / "next-wave.json").write_text(
            json.dumps(created, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(created, ensure_ascii=False))


if __name__ == "__main__":
    main()
