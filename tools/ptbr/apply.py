#!/usr/bin/env python3
"""Validate worker JSONL and build a per-line .msg mod deterministically."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

CONTROL_RE = re.compile(
    r"\{F000:[0-9A-F]{4}:(?:[0-9A-F]{4}(?:,[0-9A-F]{4})*)?\}"
    r"|\{U\+[0-9A-Fa-f]{1,4}\}"
)
BE_TOKEN_RE = re.compile(
    r"\{F000:(BE0[012]):(?:[0-9A-Fa-f]{4}(?:,[0-9A-Fa-f]{4})*)?\}"
    r"|\{(BE0[012])(?::[0-9A-Fa-f]{1,4}(?:,[0-9A-Fa-f]{1,4})*)?\}",
    re.IGNORECASE,
)
BE_PAGE_TAG_RE = re.compile(r"\{F000:(BE0[01]):\}|\{(BE0[01])\}", re.IGNORECASE)
ENDS_BE01_RE = re.compile(r"(?:\{F000:BE01:\}|\{BE01\})$", re.IGNORECASE)
HTML_RE = re.compile(r"</?[A-Za-z][^>]*>")
FORBIDDEN_TEXT = ("¡", "¿", "—")


def literal_backslash_offset(text):
    idx = text.find("\\")
    while idx != -1:
        if not text.startswith("\\n", idx):
            return idx
        idx = text.find("\\", idx + 2)
    return -1


def be_adjacent_runs(text):
    runs = []
    cur = []
    prev_end = 0
    for match in BE_TOKEN_RE.finditer(text):
        if cur:
            between = text[prev_end:match.start()]
            cleaned = between.replace("\\n", "")
            if cleaned.strip(" \t") == "" and "{" not in between and "}" not in between and "\\" not in cleaned:
                cur.append(match.group(0))
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = [match.group(0)]
        else:
            cur = [match.group(0)]
        prev_end = match.end()
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def validate_be_placement(en, tr):
    en_max_run = max((len(run) for run in be_adjacent_runs(en)), default=1)
    for run in be_adjacent_runs(tr):
        if len(run) > en_max_run:
            return f"BE tag cluster of {len(run)} adjacent tokens not present in source ({' '.join(run)})"

    en_canonical = all(
        en[match.end():].startswith("\\n") or en[match.end():] == ""
        for match in BE_PAGE_TAG_RE.finditer(en)
    )
    en_ends_be01 = ENDS_BE01_RE.search(en) is not None
    for match in BE_PAGE_TAG_RE.finditer(tr):
        kind = (match.group(1) or match.group(2)).upper()
        after = tr[match.end():]
        if after == "":
            if kind == "BE01" and not en_ends_be01:
                return "translation ends with BE01 page-clear tag but source does not"
            if kind == "BE00" and en_canonical:
                return f"{kind} page tag at end of string without following \\n line break"
        elif en_canonical and not after.startswith("\\n"):
            offset = match.start()
            return f"{kind} tag not immediately followed by \\n line break at offset {offset} ({tr[max(0, offset - 10):match.end() + 10]!r})"
    return None


def controls(text):
    return Counter(match.group(0) for match in CONTROL_RE.finditer(text))


SPECIAL_UNITS = {0xF000, 0xFFFE, 0xFFFF}


def utf16_units(text):
    return sum(1 if ord(c) <= 0xFFFF else 2 for c in text)


def validate_translation(en, tr):
    if not isinstance(tr, str):
        return "translation must be a JSON string"
    if not tr.strip() and en.strip():
        return "empty translation for non-empty source"
    for ch in tr:
        cp = ord(ch)
        if cp < 0x20 or cp in (0x7F, 0x85, 0x2028, 0x2029) or cp in SPECIAL_UNITS:
            return f"contains forbidden control/special character U+{cp:04X}"
        if 0xD800 <= cp <= 0xDFFF:
            return "contains an unpaired surrogate"
    bad_bs = literal_backslash_offset(tr)
    if bad_bs != -1:
        snippet = tr[max(0, bad_bs - 10):bad_bs + 10]
        return f"contains literal backslash outside \\n line-break marker at offset {bad_bs} ({snippet!r})"
    for token in CONTROL_RE.findall(tr):
        if token.startswith("{U+"):
            if int(token[3:-1], 16) in SPECIAL_UNITS:
                return f"token {token} injects a special control unit"
    if utf16_units(tr) > 65534:
        return "longer than 65534 UTF-16 units"
    if controls(en) != controls(tr):
        return "control code multiset differs from source"
    if en.count("\\n") != tr.count("\\n"):
        return "line-break count differs from source"
    be_problem = validate_be_placement(en, tr)
    if be_problem:
        return be_problem
    if HTML_RE.search(tr):
        return "contains HTML"
    for token in FORBIDDEN_TEXT:
        if token in tr:
            return f"contains forbidden token {token}"
    return None


def to_msg_control(token):
    body = token[1:-1]
    if body.startswith("F000:"):
        kind_text, _, args_text = body[5:].partition(":")
        if args_text:
            return f"{{{kind_text}:{args_text}}}"
        return f"{{{kind_text}}}"
    return token


def escape_msg(text):
    out = []
    index = 0
    while index < len(text):
        if text.startswith("\\n", index):
            out.append("\\n")
            index += 2
            continue
        if text[index] == "\\":
            raise ValueError(f"literal backslash outside \\n line-break marker at offset {index}")
        if text[index] == "{":
            control = CONTROL_RE.match(text, index)
            if control is not None:
                out.append(to_msg_control(control.group(0)))
                index = control.end()
                continue
            out.append("\\{")
            index += 1
            continue
        if text[index] == "}":
            out.append("\\}")
            index += 1
            continue
        if text[index] == "♂":
            out.append("{U+246D}")
            index += 1
            continue
        if text[index] == "♀":
            out.append("{U+246E}")
            index += 1
            continue
        out.append(text[index])
        index += 1
    return "".join(out)


def read_jsonl(path):
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line_no, raw in enumerate(handle, 1):
            stripped = raw.strip()
            if not stripped or stripped in ("```", "```json"):
                continue
            try:
                row = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_no}: invalid JSON ({exc.msg})") from exc
            rows.append((line_no, row))
    return rows


def write_json_atomic(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--mod", required=True)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--store-only", action="store_true")
    parser.add_argument("--reingest", action="store_true")
    parser.add_argument("--store")
    parser.add_argument("--archive")
    parser.add_argument("--keep-other-banks", action="store_true")
    args = parser.parse_args()

    work = Path(args.work).resolve()
    mod = Path(args.mod).resolve()
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    archive_rel = args.archive or manifest.get("archive", "a/0/0/2")
    archive_parts = archive_rel.split("/")
    if (len(archive_parts) != 4 or archive_parts[0] != "a"
            or not all(p.isdecimal() for p in archive_parts[1:])):
        raise SystemExit(f"invalid --archive path: {archive_rel}")
    units = manifest["units"]
    store_path = Path(args.store).resolve() if args.store else work / "translations.json"
    store = json.loads(store_path.read_text(encoding="utf-8"))
    ledger_path = work / "applied_outputs.json"
    if not args.store_only and not args.reingest and not ledger_path.exists() and store:
        raise SystemExit(
            "refusing batch ingestion over an untracked non-empty store; "
            "use --store-only to keep store edits or --reingest to re-apply batch outputs"
        )
    ledger = {} if (args.store_only or args.reingest) else (
        json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {}
    )
    ledger_changed = False

    for bid, batch in ({} if args.store_only else manifest["batches"]).items():
        batch_dir = Path(batch["dir"])
        allowed = set(batch["ids"])
        errors = []
        processed_files = set()
        for out_file in sorted(batch_dir.glob("out_*.jsonl")):
            raw_bytes = out_file.read_bytes()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            ledger_key = str(out_file.resolve())
            if ledger.get(ledger_key) == digest:
                continue
            processed_files.add(out_file.name)
            try:
                rows = read_jsonl(out_file)
            except (OSError, ValueError) as exc:
                errors.append({"file": out_file.name, "error": str(exc)})
                continue
            for line_no, row in rows:
                label = f"{out_file.name}:{line_no}"
                if not isinstance(row, dict):
                    errors.append({"line": label, "error": "row must be an object"})
                    continue
                uid = row.get("id")
                tr = row.get("tr")
                if uid not in allowed:
                    errors.append({"line": label, "error": f"unexpected id {uid!r}"})
                    continue
                if uid in store and tr is None:
                    errors.append({"line": label, "error": "missing tr field"})
                    continue
                problem = validate_translation(units[uid]["en"], tr)
                if problem:
                    errors.append({"line": label, "id": uid, "error": problem})
                    continue
                store[uid] = tr
            ledger[ledger_key] = digest
            ledger_changed = True

        error_path = batch_dir / "errors.json"
        if processed_files:
            if error_path.exists():
                previous = json.loads(error_path.read_text(encoding="utf-8"))
                for item in previous:
                    fname = item.get("file") or str(item.get("line", "")).split(":", 1)[0]
                    if fname not in processed_files:
                        errors.append(item)
            if errors:
                write_json_atomic(error_path, errors)
            elif error_path.exists():
                error_path.unlink()

    if manifest.get("dedupe_en"):
        tr_by_en = {}
        for uid, tr in store.items():
            if uid in units and isinstance(tr, str) and units[uid]["en"] not in tr_by_en:
                if validate_translation(units[uid]["en"], tr) is None:
                    tr_by_en[units[uid]["en"]] = tr
        for uid, unit in units.items():
            if unit["en"] in tr_by_en:
                store[uid] = tr_by_en[unit["en"]]

    valid_store = {}
    keep_english = set(manifest.get("keep_english_banks", []))
    for uid, unit in units.items():
        if unit["bank"] in keep_english:
            valid_store[uid] = unit["en"]
    store_errors = []
    for uid, tr in store.items():
        if uid not in units or uid in valid_store:
            continue
        problem = validate_translation(units[uid]["en"], tr)
        if problem is None:
            valid_store[uid] = tr
        else:
            store_errors.append({"id": uid, "error": problem})
    if store_errors and args.store_only:
        for item in store_errors[:20]:
            print(f"store error: id={item['id']}: {item['error']}", file=sys.stderr)
        raise SystemExit(f"{len(store_errors)} invalid entries in store; refusing to write incomplete .msg files")
    write_json_atomic(store_path, valid_store)
    if not args.store_only and (ledger_changed or not ledger_path.exists()):
        write_json_atomic(ledger_path, ledger)

    mod_banks = mod.joinpath(*archive_parts)
    mod_banks.mkdir(parents=True, exist_ok=True)
    work_banks = {unit["bank"] for unit in units.values()}
    for old_file in mod_banks.glob("*.msg"):
        if args.keep_other_banks:
            if old_file.stem.isdecimal() and int(old_file.stem) in work_banks:
                old_file.unlink()
        else:
            old_file.unlink()

    by_bank = {}
    for uid, tr in valid_store.items():
        unit = units[uid]
        by_bank.setdefault(unit["bank"], []).append((unit["index"], unit["en"], tr))

    written_banks = 0
    for bank, entries in sorted(by_bank.items()):
        if all(tr == en for _, en, tr in entries):
            continue
        written_banks += 1
        entries.sort()
        content = "".join(f"{index} = {escape_msg(tr)}\n" for index, _, tr in entries)
        (mod_banks / f"{bank}.msg").write_text(content, encoding="utf-8", newline="\n")

    unchanged = [
        {"id": uid, "en": unit["en"]}
        for uid, unit in sorted(
            ((uid, units[uid]) for uid in valid_store),
            key=lambda pair: (pair[1]["bank"], pair[1]["index"]),
        )
        if unit["bank"] not in keep_english and unit["en"] == valid_store[uid]
    ]
    (work / "unchanged.json").write_text(
        json.dumps(unchanged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    bank_coverage = {}
    for bank_text, info in manifest["bank_counts"].items():
        bank = int(bank_text)
        translated = sum(1 for uid in valid_store if units[uid]["bank"] == bank)
        bank_coverage[bank_text] = {
            "target": info["target"],
            "translated": translated,
            "missing": info["target"] - translated,
        }
    total_target = sum(item["target"] for item in bank_coverage.values())
    coverage = {
        "target": total_target,
        "translated": sum(item["translated"] for item in bank_coverage.values()),
        "missing": sum(item["missing"] for item in bank_coverage.values()),
        "unchanged": len(unchanged),
        "mod_files": written_banks,
        "batches": bank_coverage,
    }
    (work / "coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {key: value for key, value in coverage.items() if key != "batches"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if coverage["missing"] and not args.allow_partial:
        raise SystemExit(f"{coverage['missing']} target entries are still untranslated")


if __name__ == "__main__":
    main()
