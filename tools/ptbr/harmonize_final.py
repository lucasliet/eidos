#!/usr/bin/env python3
"""Deterministic final PT-BR harmonization across all message banks."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from apply import CONTROL_RE, validate_translation, write_json_atomic

FLINCH_RE = re.compile(r"\bhesitar\b|\bhesite\b|\bhesita\b|\bvacilar\b|\bvacile\b")

AMBIGUOUS_SOURCES = {
    "Battle", "Chad", "Exercising", "Female", "Football", "L", "Male", "MOVE",
    "OK!", "Professor", "RANK", "RUNNING", "Trade", "a Preschooler",
    "a School Kid", "a ⒆⒇ Trainer",
}

BATTLE_LABELS = {
    "SINGLE BATTLE": "BATALHA INDIVIDUAL",
    "Single Battle": "Batalha Individual",
    "DOUBLE BATTLE": "BATALHA DUPLA",
    "Double Battle": "Batalha Dupla",
    "TRIPLE BATTLE": "BATALHA TRIPLA",
    "Triple Battle": "Batalha Tripla",
    "ROTATION BATTLE": "BATALHA ROTATIVA",
    "Rotation Battle": "Batalha Rotativa",
    "MULTI BATTLE": "BATALHA MÚLTIPLA",
    "Multi Battle": "Batalha Múltipla",
}

BANK79_PROPS = {
    "Trident": "Tridente",
    "Crown": "Coroa",
    "Cane": "Bengala",
    "Tiara": "Tiara",
    "Rose": "Rosa",
    "Monocle": "Monóculo",
    "Tie": "Gravata",
    "Wig": "Peruca",
    "Tambourine": "Pandeiro",
    "Fedora": "Fedora",
    "Microphone": "Microfone",
    "Maraca": "Maracá",
    "Trumpet": "Trompete",
    "Pennant": "Flâmula",
    "Racket": "Raquete",
    "Bouquet": "Buquê",
    "Shuriken": "Shuriken",
    "Candy": "Doce",
}

BREAK_TAIL_WORDS = {
    "o", "a", "os", "as", "um", "uma", "uns", "umas", "de", "do", "da", "dos",
    "das", "em", "no", "na", "nos", "nas", "com", "para", "por", "e", "que",
    "seu", "sua", "seus", "suas",
}


def is_control_only(text):
    body = CONTROL_RE.sub("", text.replace("\\n", ""))
    return bool(body.strip()) and re.fullmatch(r"[0-9\s/.,:;%-]+", body) is not None


def bad_break_count(text):
    lines = text.split("\\n")
    return sum(
        1
        for line in lines[:-1]
        if line.rstrip().split(" ")[-1].lower() in BREAK_TAIL_WORDS
    )


def max_line_length(text):
    stripped = CONTROL_RE.sub("", text)
    return max(len(line) for line in stripped.split("\\n"))


def rank_translation(en, tr, frequencies):
    en_width = max_line_length(en)
    excess = max(0, max_line_length(tr) - en_width)
    return (frequencies[tr], -bad_break_count(tr), -excess, -len(tr))


def pick_canonical(en, candidates):
    frequencies = Counter(candidates)
    distinct = sorted(set(candidates))
    return max(distinct, key=lambda tr: rank_translation(en, tr, frequencies))


def clean_single(en, tr, bank):
    out = tr
    low_en = en.lower()
    if "flinch" in low_en:
        out = "\\n".join(FLINCH_RE.sub("recuar", part) for part in out.split("\\n"))
    out = out.replace("Tag Log", "Registro de Tags")
    out = out.replace("Battle Subway", "Metrô de Batalha")
    out = out.replace("Team Plasma", "Equipe Plasma")
    out = out.replace("TMs e HMs", "MTs e MOs").replace("TMs & HMs", "MTs e MOs")
    out = out.replace("ocupado(a)", "ocupado")
    if "HP Restoring Power" in en:
        out = out.replace("HP Restoring Power", "Poder de Restaurar PS")
    if "union room" in low_en:
        out = out.replace("Sala da União", "Sala de União").replace("Sala União", "Sala de União")
    if en.strip() in BATTLE_LABELS and en == en.strip():
        out = BATTLE_LABELS[en]
    if bank == 234 and en in ("HT", "WT"):
        out = "ALT" if en == "HT" else "PES"
    if en == "Lv.":
        out = "Nv."
    if bank == 79 and en in BANK79_PROPS:
        out = BANK79_PROPS[en]
    return out


def harmonize(units, keep_banks, store):
    out = {uid: tr for uid, tr in store.items() if uid in units}
    changes = Counter()
    foreign_subdivisions = (set(range(212, 229)) - {214}) | {230}

    for uid, unit in units.items():
        bank = unit["bank"]
        if bank in keep_banks or uid not in out:
            continue
        en = unit["en"]
        tr = out.get(uid, en)
        if is_control_only(en):
            new_tr = en
            changes["control_order"] += new_tr != tr
        elif bank in foreign_subdivisions:
            new_tr = "Nenhum" if en == "None" else en
            changes["subdivisions"] += new_tr != tr
        else:
            new_tr = clean_single(en, tr, bank)
            changes["terms"] += new_tr != tr
        if validate_translation(en, new_tr) is None:
            out[uid] = new_tr

    groups = defaultdict(list)
    for uid, unit in units.items():
        if uid not in out or unit["bank"] in keep_banks or unit["bank"] in foreign_subdivisions:
            continue
        en = unit["en"]
        if en.strip() and en not in AMBIGUOUS_SOURCES:
            groups[en].append(uid)

    for en, uids in groups.items():
        candidates = [out[uid] for uid in uids]
        if len(set(candidates)) < 2:
            continue
        canonical = pick_canonical(en, candidates)
        if validate_translation(en, canonical) is not None:
            continue
        applied = sum(out[uid] != canonical for uid in uids)
        if applied:
            changes["unified_groups"] += 1
            changes["unified_entries"] += applied
            for uid in uids:
                out[uid] = canonical

    return out, dict(changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    work = Path(args.work).resolve()
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    store_path = work / "translations.json"
    store = json.loads(store_path.read_text(encoding="utf-8"))

    result, changes = harmonize(
        manifest["units"], set(manifest.get("keep_english_banks", [])), store
    )
    if not args.dry_run and result != store:
        write_json_atomic(store_path, result)
    print(json.dumps({"changed": bool(result != store), **changes}, indent=2))


if __name__ == "__main__":
    main()
