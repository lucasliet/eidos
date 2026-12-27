# Reflow and condensation instructions for PT-BR batches

Read `tools/ptbr/GLOSSARY.md` (including the binding section "Decisões de
harmonização (revisão final)"). Work only on `input.jsonl` in your assigned
batch directory. Do not edit repository files, tools, or other batches. Never
use external API calls or user API keys.

Goal: make Portuguese lines fit comfortably in the NDS text boxes and UI labels
without losing meaning, humor, tone, or required technical tokens.

Each row in `input.jsonl` has `id`, `en` (English source), and `current` (the
current PT-BR translation). Produce one output row per input row in `out_1.jsonl`:

```json
{"id":"5:316","tr":"Este Vídeo de Batalha\njá foi salvo."}
```

Rules:

1. **Visible width target:** measure line lengths after stripping `{...}`
   control tokens and treating `\n` as a line break. Target **≤ 40 characters
   per line** (hard goal: no line above **42** unless unavoidable). For
   single-line strings, condense the wording so the line fits ≤ 42 (target ≤ 40).
2. **Exact line-break count:** preserve the exact number of literal `\n`
   sequences present in `en`. Never add or remove line breaks — condense or move
   them instead. Never write raw newlines inside `tr`.
3. **Natural syntactic boundaries:** when you move `\n` positions, break only
   at natural boundaries — never separate an article or preposition from its
   noun (`o\nentregador`, `da\nEquipe` are forbidden), never separate a short
   subject from its verb.
4. **Condense without losing weight:** Portuguese runs 20–30% longer than
   English — remove filler, redundant adjectives, and wordy constructions
   ("de forma que você possa" -> "para", "foi capaz de fazer" -> "fez") while
   keeping the meaning and emotional punch. Do not use calques or false friends
   (`actually` -> `na verdade`, `realize` -> `perceber`).
5. **Controls and placeholders:** preserve every `{F000:...}` and `{U+...}`
   control (same multiset) and every glyph symbol like `♂`, `♀`, `⒆⒇`. Reorganize
   the Portuguese around placeholders so the order sounds natural in PT-BR —
   never keep an English-order `[placeholder] substantivo` construction when PT
   wants `substantivo [placeholder]`.
6. **Terminology and casing:** apply the glossary and binding harmonization
   rules strictly. Preserve uppercase style for labels that were uppercase in
   English. Do not use HTML, `¡`, `¿`, `—` (em dash), or `(a)` gender forms.
7. If `current` is already fine and within width, you may keep it, but you must
   return a row for every input `id` in the exact input order.

Write `out_1.jsonl` as one valid JSON object per line. Validate every row with
`apply.validate_translation` (import from `tools/ptbr/apply.py`, comparing
against `en` for controls and `\n` count) and check your line widths with a
small script before creating an empty `DONE` marker. Return the batch ID,
completed count, and the maximum visible line length of your final output.
