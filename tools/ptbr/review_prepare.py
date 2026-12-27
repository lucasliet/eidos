#!/usr/bin/env python3
"""Build non-destructive review batches for terminology and consistency."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

TERMS = (
    ("Team Plasma", "Equipe Plasma"),
    ("Battle Subway", "Metrô de Batalha"),
    ("Battle Box", "Caixa de Batalha"),
    ("Battle Video", "Vídeo de Batalha"),
    ("Battle Competition", "Competição de Batalha"),
    ("Random Matchup", "Partida Aleatória"),
    ("Link Battle", "Batalha Link"),
    ("Touch Screen", "Tela de Toque"),
    ("Wonder Launcher", "Lançador Wonder"),
    ("Pokémon Center", "Centro Pokémon"),
    ("Poké Mart", "Loja Pokémon"),
    ("Elite Four", "Elite dos Quatro"),
    ("Day-Care", "Creche Pokémon"),
)
ALLOWED_IDENTICAL = {
    "OK!", "OK", "PP", "Mail", "Pokémon", "Normal", "Professor", "Pop",
    "Rock", "Jazz", "Rap", "Drama", "Romance", "Suspense", "MUSICAL", "ITEM",
}
TYPES = {
    0: "Normal", 1: "Lutador", 2: "Voador", 3: "Veneno", 4: "Terra",
    5: "Pedra", 6: "Inseto", 7: "Fantasma", 8: "Aço", 9: "Fogo",
    10: "Água", 11: "Planta", 12: "Elétrico", 13: "Psíquico", 14: "Gelo",
    15: "Dragão", 16: "Sombrio",
}
HAS_WORD = re.compile(r"[A-Za-zÀ-ÿ]{3,}")


def contains_term(text, term):
    pattern = r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def contains_target(text, target):
    return target.lower() in text.lower()


def next_number(manifest, prefix):
    numbers = []
    for name in manifest["batches"]:
        match = re.fullmatch(rf"{prefix}_(\d+)", name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--max-batches", type=int, default=0)
    parser.add_argument("--units-from-batches", action="append", default=[],
                        help="force-review every translated unit of these worker batches")
    args = parser.parse_args()

    work = Path(args.work).resolve()
    manifest_path = work / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    store = json.loads((work / "translations.json").read_text(encoding="utf-8"))
    units = manifest["units"]

    forced = set()
    for batch_name in args.units_from_batches:
        batch = manifest["batches"].get(batch_name)
        if batch is None:
            raise SystemExit(f"unknown batch: {batch_name}")
        forced.update(batch["ids"])

    reasons = defaultdict(list)
    for uid in sorted(forced, key=lambda u: (units[u]["bank"], units[u]["index"])):
        reasons[uid].append("quality review of a worker's output")

    variants_by_source = defaultdict(set)
    for uid, tr in store.items():
        variants_by_source[units[uid]["en"]].add(tr)

    for uid, tr in store.items():
        en = units[uid]["en"]
        for source_term, target in TERMS:
            if contains_term(en, source_term) and not contains_target(tr, target):
                reasons[uid].append(f"term {source_term} -> {target}")

        bank = units[uid]["bank"]
        index = units[uid]["index"]
        if bank == 199 and index in TYPES and tr != TYPES[index]:
            reasons[uid].append(f"type -> {TYPES[index]}")

        if en == tr and en not in ALLOWED_IDENTICAL:
            if " " in en and HAS_WORD.search(en) and not en.startswith("{F000:"):
                reasons[uid].append("English-looking text left unchanged")

    groups = {}
    group_number = 0
    for source, translations in variants_by_source.items():
        ids = [uid for uid, tr in store.items() if units[uid]["en"] == source]
        if len(ids) > 1 and len(translations) > 1 and HAS_WORD.search(source):
            group_number += 1
            variants = sorted(translations)
            for uid in ids:
                reasons[uid].append("harmonize repeated source with variants")
                groups[uid] = {"group": group_number, "variants": variants}

    candidates = sorted(
        reasons,
        key=lambda uid: (units[uid]["bank"], units[uid]["index"]),
    )
    batches_dir = work / "batches"
    next_id = next_number(manifest, "review")
    created = []
    batch_size = manifest.get("batch_size", 40)

    for position in range(0, len(candidates), batch_size):
        if args.max_batches and len(created) >= args.max_batches:
            break
        chunk = candidates[position:position + batch_size]
        bid = f"review_{next_id:04d}"
        next_id += 1
        batch_dir = batches_dir / bid
        batch_dir.mkdir()
        with (batch_dir / "input.jsonl").open("w", encoding="utf-8") as handle:
            for uid in chunk:
                row = {
                    "id": uid,
                    "en": units[uid]["en"],
                    "current": store[uid],
                    "reasons": reasons[uid],
                }
                if uid in groups:
                    row.update(groups[uid])
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        (batch_dir / "CLAIMED").write_text("in-progress\n", encoding="utf-8")
        manifest["batches"][bid] = {
            "dir": str(batch_dir),
            "ids": chunk,
            "review": True,
            "parts": [{"file": "out_1.jsonl", "from": 0, "to": len(chunk) - 1}],
        }
        created.append({"bid": bid, "dir": str(batch_dir), "count": len(chunk)})

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "candidates": len(candidates),
        "created": len(created),
        "batches": created,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
