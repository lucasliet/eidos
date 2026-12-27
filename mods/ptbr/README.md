# Pokémon Black PT-BR

This mod translates the game's message-bank lines into Brazilian Portuguese
without changing the ROM or the decompiled sources. It also translates the
port's own interface labels and the four Pokémon Musical titles.

The message files are committed here ready to use (no build step required to
load the mod): `a/0/0/2/*.msg` (system, menus, battle, items, Pokédex,
credits, Easy Chat), `a/0/0/3/*.msg` (every field/NPC dialogue bank) and
`a/1/1/1..4/1.msg` (Musical titles), plus `ui_text.txt` for the port's own
interface (declared by the `ui_text` line in `eidos_mod.txt`). The master
translation stores are versioned in the repository: `data/ptbr/translations.json`
(primary banks, `id` = `bank:index` -> text), `data/ptbr/translations_a2_extra.json`
(Pokédex/credits/Easy Chat), `data/ptbr/moves.json` (move names) and `data/ptbr/translations_field_a003.json`
(field dialogues).

After editing a store (or to rebuild `.msg` from it), regenerate the message
files deterministically from each PT-BR work workspace:

    python tools/ptbr/apply.py --work build-ptbr --mod mods/ptbr \
        --store-only --store data/ptbr/translations.json --keep-other-banks
    python tools/ptbr/move_names.py \
        --store data/ptbr/translations.json --mod mods/ptbr
    python tools/ptbr/verify_mod.py --mod mods/ptbr --work build-ptbr \
        --narc build-extract/rom/data/a/0/0/2

    python tools/ptbr/apply.py --work build-ptbr-a2-extra --mod mods/ptbr \
        --store-only --store data/ptbr/translations_a2_extra.json --keep-other-banks
    python tools/ptbr/verify_mod.py --mod mods/ptbr --work build-ptbr-a2-extra \
        --narc build-extract/rom/data/a/0/0/2

    python tools/ptbr/apply.py --work build-ptbr-f3 --mod mods/ptbr \
        --store-only --store data/ptbr/translations_field_a003.json --keep-other-banks
    python tools/ptbr/verify_mod.py --mod mods/ptbr --work build-ptbr-f3 \
        --narc build-extract/rom/data/a/0/0/3

    python tools/ptbr/build_ui_text.py --work build-ui-ptbr \
        --out mods/ptbr/ui_text.txt

To build the distributable ZIPs, run `tools/ptbr/package_mod.py`.

To try it, place this directory in the Black profile's `mods/` directory and
enable `PT-BR` in the title menu's Mod Manager. On a desktop, it can also be
loaded directly with `BW_MOD_ROOT=/path/to/mods/ptbr`.

Species, character and city/region names, abilities, and item names remain in
English. Move names are translated: 248 use the official Brazilian name from
Pokémon GO and 311 were written for this mod in the same style. Interface text,
battle messages, move and ability descriptions, story and NPC dialogue, trainer
class names, badge names, and country names are translated according to `tools/ptbr/GLOSSARY.md` (including
its binding final-consistency rules).

## Coverage

- `a/0/0/2`: 20,417 primary lines plus 3,775 extra lines (Pokedex descriptions
  fanned out over their repeated entries, species categories, form names,
  credit roles, and the general Easy Chat phrases), and the 559 move names in
  both banks that hold them (203 and, in capitals, 286), across 172 generated
  `.msg` banks.
- `a/0/0/3`: 6,700 of the field dialogue archive's lines translated, across
  367 `.msg` banks (the remaining banks are empty or control-only).
- `ui_text.txt`: all 1,843 interface labels.
- Every file is parsed and merged against the original NARC using eidos's own
  C `bw_msg_parse` and `bw_msg_merge` (`tools/ptbr/verify_mod.py`), and every
  UI row is resolved through the real `ui_tr`/`ui_trf` of the compiled
  `engine/ui/ui_lang.c` (`tools/ptbr/verify_ui_text.py`).
- All characters used have glyphs in the ROM's three main NFTR fonts
  (`tools/ptbr/audit_mod.py`).
- Intentionally left in English: species, people, city, ability, and item
  names; Xtransceiver chat word lists; internal sound/debug banks; cries and
  intentional foreign-language lines; and the Abyssal Ruins cipher puzzle.
