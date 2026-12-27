# Review instructions for PT-BR consistency batches

Read `tools/ptbr/GLOSSARY.md`. Work only on `input.jsonl` in your assigned
batch directory. Do not edit repository files, tools, or other batches. Never
use external API calls or user API keys.

Each input row contains `id`, `en`, `current`, `reasons`, and sometimes
`variants` (other translations of the same source). Produce one corrected
entry per row with the same `id` and a final `tr` in `out_1.jsonl`:

```json
{"id":"5:184","tr":"METRÔ DE BATALHA"}
```

- Fix only what needs correction, but translate any English sentence that
  should not remain in English. Do not leave a sentence unchanged just to be
  conservative.
- Apply the glossary strictly. Proper species, people/city/region names,
  ability names, and item names remain in English. Move names follow
  `data/ptbr/moves.json`. Team Plasma is
  `Equipe Plasma`; Battle Subway is `Metrô de Batalha`; Touch Screen is
  `Tela de Toque`.
- Entries sharing `group` and similar `en` are variants of one phrase. Give
  them the same consistent terminology, changing only case, inflection, or
  grammar required by each specific string and its controls.
- Preserve every `{F000:...}` and `{U+...}` control and the exact number of
  literal `\n` sequences. `ã`, `õ`, `Ã`, and `Õ` are supported. Do not use raw
  newlines, HTML, `¡`, `¿`, or em dashes.
- Preserve capitalization style for labels that were uppercase in English,
  using natural Portuguese rather than artificial casing.

Write `out_1.jsonl` in the same order and with exactly the assigned IDs, one
valid JSON object per line. After checking it with `apply.validate_translation`,
create an empty `DONE` file. Return the batch ID, reviewed count, and remaining
doubts.

## Professional PT-BR localization quality (mandatory)

Review each row par a par (`en` vs `current` -> your `tr`). Do not only apply
the glossary mechanically: read the Portuguese as a native speaker and rewrite
anything that sounds like a translation. These rules come from the project's
studio localization skill:

- **Translate by sense, never word by word.** Fix calques and false friends:
  - `actually` -> `na verdade` (never `atualmente`)
  - `pretend` -> `fingir` (never `pretender`/`pretendo`/`pretende` when the English is *pretend*)
  - `eventually` -> `com o tempo` / `no fim` (never `eventualmente`)
  - `realize` -> `perceber` / `dar-se conta` (never `realizar` when it means "perceber")
  - `excited` -> `animado` / `empolgado` (never `excitado`)
  - `you got it` -> `deixa comigo` / `entendido`
  - `make up your mind` -> `se decida`
  - Also watch for other calques ("ter que" excessivo, "foi" para progressivo, ordem inglesa de sujeito/verbo).
- **Register, voice and era.** Formal characters / nobility / elders use formal
  address ("o senhor / a senhora") and no modern slang; young, urban characters
  speak natural Brazilian Portuguese ("você", natural pronoun placement such as
  "me dá isso" in casual speech). Match intensity and humor to the scene; adapt
  puns and idioms instead of literal translations that fall flat.
- **Condense naturally without losing weight.** Portuguese runs ~20–30% longer
  than English. Cut redundancy and keep the emotional punch, humor and intent.
  Do not apply rigid `.srt`-style limits, but avoid lines far longer than the
  English when they risk overflowing a fixed UI label.
- **Line breaks.** Keep the exact number of literal `\n` sequences from `en`
  (required by the validator), but you may move the position of `\n` inside the
  string so each line breaks at a natural syntactic boundary — never split a
  preposition from its noun or a short subject from its verb.
- **Placeholders and emphasis.** Preserve every `{F000:...}` and `{U+...}`
  control and its parameters; you may reorder them when Portuguese grammar
  requires (`"{1} received {2}"` -> `"{1} recebeu {2}"`, controls kept intact).
  Never invent HTML tags (`<i>`, `<b>` etc. are forbidden by the validator);
  keep existing emphasis/formatting controls instead.
- **Consistent plurals and abbreviations.** Keep translated terms consistent in
  singular/plural (`Atq. Esp.`, `Def. Esp.`, `bagas`/`baga`, `MT`/`MO`,
  `Insígnia`/`Insígnias`, `Código de Amigo`/`Códigos de Amigo`).
- **Intentional foreign speech and untranslatable strings.** Preserve intentional
  foreign-language dialogue (French, Italian, Spanish, Japanese, Korean) and
  non-verbal strings (onomatopoeia that is universal, `...`, controls-only lines).
  Do not translate proper species, character, ability, or item names that
  the glossary keeps in English.
- **Read-aloud test.** If a sentence sounds awkward or "cheira a tradução",
  rewrite it into idiomatic Brazilian Portuguese before marking the batch DONE.

