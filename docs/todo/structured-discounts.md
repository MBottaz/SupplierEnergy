# Store structured discount blocks

Depends on: —
Open questions: TD6

## What
`Sconto/*` paths are flattened into `extra_json`: multiple `<Sconto>` blocks and
their `<PrezziSconto>` children become independent lists whose lengths differ,
so fields cannot be paired safely. Parse each discount block into its own
`sconto` row and each price into a `sconto_prezzo` child row, preserving block
boundaries and tolerance for unknown paths.

## Done when
- Parser exposes one `Sconto` object per XML block with its `PrezziSconto` list;
  unknown fields inside a block stay in that block's `extra_json`.
- Schema and loader persist `sconto` and `sconto_prezzo` with the offer foreign
  key/cascade; reloading an offer replaces old discount rows; `sconto_presente`
  is derived from the table.
- Tests cover multiple blocks, multiple price tiers, unknown paths, idempotent
  reload and cascade; docs/metadata list the new tables; TD6 is removed from
  `docs/open_questions.md`; `just check` passes.
