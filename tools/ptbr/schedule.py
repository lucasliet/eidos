#!/usr/bin/env python3
"""Coordinate non-overlapping PT-BR worker batches using disk markers."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--mod")
    parser.add_argument("--narc")
    parser.add_argument("--target", type=int, default=15)
    parser.add_argument(
        "--release", action="append", default=[],
        help="clear CLAIMED and STARTED markers of a batch; a new CLAIMED marker is needed before --assign",
    )
    parser.add_argument("--assign", action="append", default=[], help="bid:session_id exclusive claim")
    parser.add_argument("--expire-minutes", type=float, default=0.0, help="expire STARTED batches older than N minutes without DONE")
    args = parser.parse_args()

    if not args.release and not args.assign and (not args.mod or not args.narc):
        parser.error("--mod and --narc are required when reaping")

    work = Path(args.work).resolve()
    root = Path(__file__).resolve().parents[2]
    tools = root / "tools" / "ptbr"
    manifest_path = work / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    for bid in args.release:
        for marker in ("CLAIMED", "STARTED"):
            (work / "batches" / bid / marker).unlink(missing_ok=True)

    for assignment in args.assign:
        bid, session_id = assignment.split(":", 1)
        batch_dir = work / "batches" / bid
        if not (batch_dir / "CLAIMED").exists():
            raise SystemExit(f"refusing to assign unclaimed batch {bid}")
        started_path = batch_dir / "STARTED"
        tmp_path = batch_dir / f".started.{os.getpid()}.tmp"
        tmp_path.write_text(session_id + "\n", encoding="utf-8")
        try:
            os.link(str(tmp_path), str(started_path))
        except FileExistsError:
            tmp_path.unlink(missing_ok=True)
            existing = started_path.read_text(encoding="utf-8").strip()
            if not existing and not (batch_dir / "DONE").exists():
                raise SystemExit(f"refusing to assign {bid}: STARTED marker exists with empty owner; release first")
            if existing != session_id and not (batch_dir / "DONE").exists():
                raise SystemExit(
                    f"refusing to reassign {bid} from {existing} to {session_id}; release first"
                )
            started_path.write_text(session_id + "\n", encoding="utf-8")
        else:
            tmp_path.unlink(missing_ok=True)

    if not args.release and not args.assign:
        if args.expire_minutes > 0:
            import time
            cutoff = time.time() - args.expire_minutes * 60
            for bid in manifest["batches"]:
                batch_dir = work / "batches" / bid
                started_path = batch_dir / "STARTED"
                if (
                    (batch_dir / "CLAIMED").exists()
                    and started_path.exists()
                    and not (batch_dir / "DONE").exists()
                    and started_path.stat().st_mtime < cutoff
                ):
                    for marker in ("CLAIMED", "STARTED"):
                        (batch_dir / marker).unlink(missing_ok=True)

        reaped = []
        for bid, batch in manifest["batches"].items():
            batch_dir = work / "batches" / bid
            if (batch_dir / "CLAIMED").exists() and (batch_dir / "DONE").exists():
                reaped.append(bid)
        for bid in reaped:
            for marker in ("CLAIMED", "STARTED"):
                (work / "batches" / bid / marker).unlink(missing_ok=True)

        subprocess.check_call([
            sys.executable, str(tools / "apply.py"),
            "--work", str(work), "--mod", args.mod, "--allow-partial",
        ])
        subprocess.check_call([
            sys.executable, str(tools / "verify_mod.py"),
            "--mod", args.mod, "--work", str(work), "--narc", args.narc,
        ])

        claimed_count = sum(
            1 for bid in manifest["batches"]
            if (work / "batches" / bid / "CLAIMED").exists()
        )
        needed = max(0, args.target - claimed_count)
        if needed:
            subprocess.check_call([
                sys.executable, str(tools / "mopup.py"),
                "--work", str(work), "--count", str(needed),
            ])

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    pending = []
    for bid, batch in manifest["batches"].items():
        batch_dir = work / "batches" / bid
        if (batch_dir / "CLAIMED").exists() and not (batch_dir / "STARTED").exists():
            pending.append({"bid": bid, "dir": str(batch_dir), "count": len(batch["ids"])})
    print(json.dumps(pending, ensure_ascii=False))


if __name__ == "__main__":
    main()
