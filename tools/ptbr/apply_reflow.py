#!/usr/bin/env python3
"""Ingest pending batch outputs, apply validated reflow over duplicate sources, and clean escapes."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from apply import validate_translation, write_json_atomic


def fix_double_backslashes(tr):
    return tr.replace("\\\\n", "\\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--reflow-dir", required=True)
    parser.add_argument("--reingest", action="store_true")
    parser.add_argument("--confirm-propagation", action="store_true")
    args = parser.parse_args()

    if not args.confirm_propagation:
        raise SystemExit(
            "refusing to propagate reflow over duplicate-source targets without "
            "--confirm-propagation (pass --reingest too if batch outputs must overwrite store first)"
        )

    work = Path(args.work).resolve()
    tools = Path(__file__).resolve().parent
    ingest_cmd = [
        sys.executable, str(tools / "apply.py"),
        "--work", str(work), "--mod", args.mod, "--allow-partial",
    ]
    if args.reingest:
        ingest_cmd.append("--reingest")
    subprocess.check_call(ingest_cmd, stdout=subprocess.DEVNULL)

    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    units = manifest["units"]
    keep = set(manifest.get("keep_english_banks", []))
    store_path = work / "translations.json"
    store = json.loads(store_path.read_text(encoding="utf-8"))
    reflow_map = json.loads((work / "reflow-map.json").read_text(encoding="utf-8"))

    candidates = {}
    stats = {"skipped_invalid": 0, "applied_primaries": 0}
    reflow_dir = Path(args.reflow_dir).resolve()
    for bdir in sorted(reflow_dir.glob("reflow_*")):
        out_file = bdir / "out_1.jsonl"
        if not out_file.is_file():
            continue
        prefer = bdir.name.endswith("_retry")
        rows = [json.loads(line) for line in out_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        seen_in_file = set()
        for row in rows:
            uid = row.get("id")
            tr = row.get("tr")
            if uid not in reflow_map or uid in seen_in_file:
                continue
            seen_in_file.add(uid)
            if not isinstance(tr, str):
                stats["skipped_invalid"] += 1
                continue
            en = units[uid]["en"]
            if units[uid]["bank"] == 38:
                continue
            cleaned = fix_double_backslashes(tr)
            if "\\\\" in cleaned or validate_translation(en, cleaned) is not None:
                stats["skipped_invalid"] += 1
                continue
            if uid not in candidates or prefer or candidates[uid][0] != "retry":
                candidates[uid] = (("retry" if prefer else "base"), cleaned)

    for uid, (_, tr) in candidates.items():
        applied = False
        for target_uid in reflow_map[uid]:
            if target_uid not in units or units[target_uid]["bank"] in keep:
                continue
            if validate_translation(units[target_uid]["en"], tr) is None:
                store[target_uid] = tr
                applied = True
        if applied:
            stats["applied_primaries"] += 1

    fixed_bs = 0
    for uid, tr in list(store.items()):
        if uid not in units or units[uid]["bank"] in keep:
            continue
        cleaned = fix_double_backslashes(tr)
        if cleaned != tr and "\\\\" not in cleaned and validate_translation(units[uid]["en"], cleaned) is None:
            store[uid] = cleaned
            fixed_bs += 1

    write_json_atomic(store_path, store)

    stats["fixed_double_backslash"] = fixed_bs
    stats["double_backslash_remaining"] = sum("\\\\" in tr for tr in store.values())
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
