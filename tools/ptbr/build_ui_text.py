#!/usr/bin/env python3
"""Build and C-verify a mod's ui_text.txt from UI translation batches."""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "ptbr"))
import verify_ui_text as vt  # noqa: E402


DEFAULT_STORE = ROOT / "data" / "ptbr" / "ui_text.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--store", help="EN->PT JSON overlay store applied after UI batches (default: data/ptbr/ui_text.json when present)")
    args = parser.parse_args()

    work = Path(args.work).resolve()
    manifest = json.loads((work / "ui_manifest.json").read_text(encoding="utf-8"))
    en_by_id = manifest["en_by_id"]
    all_ids = manifest["order"]

    def fix_xescapes(s):
        # C literal extraction artifact: "\xC3\xA9" became "xC3xA9". Decode
        # chained xNN byte runs back to UTF-8 when they decode to non-ASCII.
        def repl(m):
            try:
                decoded = bytes.fromhex(re.sub(r"x", "", m.group(0))).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return m.group(0)
            return decoded if any(ord(c) > 127 for c in decoded) else m.group(0)
        return re.sub(r"(?:x[0-9A-Fa-f]{2})+", repl, s)

    en_by_id = {uid: fix_xescapes(en) for uid, en in en_by_id.items()}

    cmaps = vt.load_font_cmaps(ROOT / "build-extract" / "rom")
    store = {}
    errors = []
    for batch in manifest["batches"]:
        out_path = Path(batch["dir"]) / "out_1.jsonl"
        if not out_path.exists():
            continue
        for ln, raw in enumerate(out_path.read_text(encoding="utf-8").splitlines(), 1):
            s = raw.strip()
            if not s:
                continue
            try:
                row = json.loads(s)
            except Exception as e:
                errors.append(f"{out_path.name}:{ln} bad JSON: {e}")
                continue
            uid = row.get("id")
            if uid not in en_by_id:
                errors.append(f"{out_path.name}:{ln} unknown id {uid!r}")
                continue
            en = en_by_id[uid]
            tr = fix_xescapes(row.get("tr")) if isinstance(row.get("tr"), str) else row.get("tr")
            problem = vt.validate_ui_tr(en, tr, cmaps, vt.font_count_missing)
            if problem:
                errors.append(f"{uid}: {problem}")
                continue
            store[uid] = tr

    missing = [uid for uid in all_ids if uid not in store]
    if errors:
        for e in errors[:30]:
            print("ERROR:", e, file=sys.stderr)
        raise SystemExit(f"{len(errors)} invalid UI translation rows")
    if missing and not args.allow_partial:
        raise SystemExit(f"{len(missing)} UI labels still untranslated, e.g. {missing[:8]}")

    lines = [
        "# Brazilian Portuguese interface words for the PT-BR mod",
        "# (docs/mod-ui-text.md; generated deterministically by tools/ptbr/build_ui_text.py)",
        "",
    ]
    # The C loader indexes by the trimmed en (cell_dup): dedupe rows whose en
    # trim to the same key, preferring a row actually translated.
    effective = {}
    for uid in all_ids:
        if uid not in store:
            continue
        key = vt.c_cell_dup(en_by_id[uid])
        tr = store[uid].replace("\\n", "\n")
        kept = effective.get(key)
        if kept is None or (kept[1] == key and tr != key):
            effective[key] = (en_by_id[uid], tr)
    store_path = Path(args.store).resolve() if args.store else DEFAULT_STORE
    if args.store and not store_path.is_file():
        raise SystemExit(f"--store file not found: {store_path}")
    overlay_count = 0
    if store_path.is_file():
        overlay_map = json.loads(store_path.read_text(encoding="utf-8"))
        if not isinstance(overlay_map, dict):
            raise SystemExit(f"UI store must be a JSON object mapping EN to PT: {store_path}")
        overlay_errors = []
        pending = {}
        for en_overlay, tr_json in overlay_map.items():
            problem = vt.validate_ui_tr(en_overlay, tr_json, cmaps, vt.font_count_missing)
            if problem:
                overlay_errors.append(f"overlay {en_overlay!r}: {problem}")
                continue
            key = vt.c_cell_dup(en_overlay)
            orig_en = effective[key][0] if key in effective else en_overlay
            pending[key] = (orig_en, tr_json.replace("\\n", "\n"))
        if overlay_errors:
            for e in overlay_errors[:30]:
                print("ERROR:", e, file=sys.stderr)
            raise SystemExit(f"{len(overlay_errors)} invalid UI store overlay entries in {store_path}")
        effective.update(pending)
        overlay_count = len(pending)

    pairs = sorted(effective.values(), key=lambda pair: pair[0])
    for en, tr_c in pairs:
        lines.append(f"{vt.ui_escape_field(en, True)} = {vt.ui_escape_field(tr_c, False)}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(out_path)

    lib = vt.load_c_lib(work)
    added = vt.verify_with_c(lib, out_path)
    print(json.dumps({
        "written_labels": len(pairs),
        "missing_labels": len(missing),
        "c_accepted_rows": added,
        "c_ui_tr_and_ui_trf_exact_match": True,
        "missing_font_glyphs": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
