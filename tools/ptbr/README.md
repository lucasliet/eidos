# Deterministic PT-BR pipeline

The pipeline translates the 288 message banks decoded from a user-supplied
Pokémon Black ROM. ROMs, extracted assets, source dumps, and worker output stay
in ignored `build*` directories. Only the generated `.msg` translations and
these tools belong to Git.

1. Extract the ROM with `eidos_extract --any` and decode/revalidate all banks:

   ```bash
   python .toolchain/src/aletheia/tools/assets/text.py dump-all \
       build-extract/rom/data/a/0/0/2 -o build-extract/text-en
   python .toolchain/src/aletheia/tools/assets/text.py roundtrip-all \
       build-extract/rom/data/a/0/0/2
   ```

2. Create the manifest and 40-entry batches:

   ```bash
   uv run --no-project python tools/ptbr/prepare.py \
       --source build-extract/text-en --work build-ptbr
   ```

3. Give each batch directory to a native AI worker with
   `tools/ptbr/INSTRUCTIONS.md`. Workers write only `out_1.jsonl` and `DONE`.
   They never edit the repository.

4. Validate and apply completed work:

   ```bash
   uv run --no-project python tools/ptbr/apply.py \
       --work build-ptbr --mod mods/ptbr --allow-partial
   ```

   `--allow-partial` writes the currently translated lines. Omit it to require
   every entry. `translations.json` is the persistent, idempotent store used
   on later runs. `coverage.json` records missing entries by bank and
   `unchanged.json` lists entries that still equal the source for manual
   review.

`mopup.py --work build-ptbr --count 15` creates up to 15 non-destructive
follow-up batches from untranslated, unclaimed units and marks them
`CLAIMED`. After workers finish, apply the new output and delete only the
`CLAIMED` files of that wave. Failed or partial workers leave no repository
edits and their untranslated IDs are offered again. `schedule.py` combines
`DONE` reaping, C verification, `STARTED` assignment tracking, and wave filling.

After all target units are translated, run `review_prepare.py --work build-ptbr`
to create `review_*` batches for terminology mismatches, unchanged English
phrases, and repeated sources with different translations. Give review workers
`INSTRUCTIONS_REVIEW.md`. Rerun review passes until remaining unchanged strings
are only deliberate names, proper terms, punctuation, controls, or onomatopoeia.

The applicator validates IDs, duplicate output, control codes, line breaks,
invalid UTF-8, forbidden punctuation, and raw newlines. It writes `.msg` files
in bank/index order with LF endings and does not include source English text
in the mod. The decoder's `{F000:KIND:args}` notation is converted to the
loader's `{KIND:args}` notation; `verify_mod.py` checks the result with the C
loader itself. Validation rejects literal backslashes outside `\n` line-break
markers and BE00/BE01 page-tag clusters or positions that do not match the
English source.

## Rebuilding `mods/ptbr` from the versioned stores

Persistent PT-BR stores live in `data/ptbr/` and are applied without batch
ingestion (`--store-only`) and without deleting other banks (`--keep-other-banks`):

1. Main `a/0/0/2` store:

   ```bash
   uv run --no-project python tools/ptbr/apply.py \
       --store-only --store data/ptbr/translations.json \
       --work build-ptbr --archive a/0/0/2 --mod mods/ptbr --keep-other-banks
   ```

2. Extra `a/0/0/2` banks (Pokédex, categories, forms, credits, Easy Chat) from
   `translations_a2_extra.json`, using `build-ptbr-a2-extra`:

   ```bash
   uv run --no-project python tools/ptbr/apply.py \
       --store-only --store data/ptbr/translations_a2_extra.json \
       --work build-ptbr-a2-extra --archive a/0/0/2 --mod mods/ptbr --keep-other-banks
   ```

   Keep the two `a/0/0/2` stores on their own `--work` manifests and pass
   `--keep-other-banks` on both so neither overwrites the other's banks.

3. Field `a/0/0/3` store on `build-ptbr-f3` (never touches `a/0/0/2` or the
   Musical `a/1/1/1`–`a/1/1/4` banks):

   ```bash
   uv run --no-project python tools/ptbr/apply.py \
       --store-only --store data/ptbr/translations_field_a003.json \
       --work build-ptbr-f3 --archive a/0/0/3 --mod mods/ptbr --keep-other-banks
   ```

4. Move names, from `data/ptbr/moves.json`:

   ```bash
   uv run --no-project python tools/ptbr/move_names.py \
       --store data/ptbr/translations.json --mod mods/ptbr
   ```

   The table maps each move index to its name and source (`go`: official name
   from Pokémon GO; `mod`: written for this mod; `game`: the unused entry 0).
   The script writes banks 203 (names), 286 (names in capitals) and 13 ("X used
   Move!"), and copies bank 13 into the main store so step 1 gives the same
   file. Banks 203 and 286 are outside the `build-ptbr` manifest: run this step
   after step 1. To rename a move, edit the table, run the script, then update
   the sentences that mention the old name in the stores.

Note: `apply.py` re-saves the file passed to `--store` (`ensure_ascii=False`,
`indent=2`) and refreshes `coverage.json`/`unchanged.json` under `--work`. Pass a
temporary copy via `--store` if you want to leave the tracked store file and
work ledger untouched during a build. Never pass `--allow-partial` for full
store rebuilds; all three stores must report `missing: 0`.

For interface labels (`mods/ptbr/ui_text.txt`), build from UI batches plus the
versioned overlay store `data/ptbr/ui_text.json` (applied automatically as the
final overlay when present, or selectable with `--store`):

```bash
uv run --no-project python tools/ptbr/build_ui_text.py \
    --work build-ui-ptbr --out mods/ptbr/ui_text.txt
uv run --no-project python tools/ptbr/verify_ui_text.py \
    --ui-text mods/ptbr/ui_text.txt --work build-ui-ptbr
```

## Checking that the text fits

```bash
uv run --no-project python tools/ptbr/check_width.py            # errors
uv run --no-project python tools/ptbr/check_width.py --warnings # and warnings
uv run --no-project python tools/ptbr/test_check_width.py       # its tests
```

Run it after every rebuild; `package_mod.py` runs it too and refuses a mod with
errors. It needs `build-extract/rom` (step 1) and aletheia's tools, or
`--rom`/`--tools`; without them it exits 2 and the package is made unchecked.

It measures every line of the mod's `.msg` files in pixels, with the ROM's fonts
and the pen steps of the game's print system, against the window that shows it:

| Method | Window | Reports |
|---|---|---|
| `table` | `windows.tsv`, read from the game's code, with the source of each | errors and warnings |
| `field` | the command that prints the line in the field scripts; the message box when no script names the line | errors and warnings |
| `english` | unknown: the widest English line of the bank | a warning, an error only past the screen's 256 px |

An **error** is cut in most games: too wide with names of a usual length in its
slots, or too many lines for the page. A **warning** is too wide only with the
longest names, or passes the English. A line no wider than its own English is
never reported. When a warning turns out to be a real cut, add the window to
`windows.tsv`. `ui_text.txt` is not checked: the engine's own screens fit their
labels themselves.
