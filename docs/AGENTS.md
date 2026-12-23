# AGENTS.md — documentation workflow

Rules for `docs/`. Project rules are in the root `AGENTS.md`; this file covers
only how the documentation is organised and maintained.

## What lives in `docs/`

- `docs/` holds **only the current** architecture and reference, as represented
  in the codebase. No history of past decisions and no plans for the future.
- New work → a card in `docs/todo/`. Completed work → the same card in `docs/done/`.
- Unresolved facts, codes, formulas, sources, terms of use → `open_questions.md`
  (`Q…`). Known accepted limitations → `open_questions.md` under Technical debt (`TD…`).
- `index.md` is the router: it lists the current docs, `todo/index.md` and `done/`.

## Cards

- One card per file, one increment per card; a complex feature is split into
  several cards.
- Brief and exhaustive: what the increment is, what verifies it. No prose
  explaining the whole system — link to the current docs and to `Q…`/`TD…` ids.
- Template:

```markdown
# <Title>

Depends on: <cards | open questions | —>
Open questions: <Q… | —>

## What
2–5 lines.

## Done when
- observable, verifiable criteria (test, command, `just check`).
```

- Priority exists **only** in `todo/index.md`, as an ordered list (highest
  priority first), one line per card: link + short description. Every file in
  `todo/` must appear in the index exactly once; do not keep priority in the
  card itself.
- Files are named with a short kebab-case slug: `todo/<slug>.md` → `done/<slug>.md`.

## Lifecycle

1. Before implementing a feature, create its card in `todo/` and add it to
   `todo/index.md` in the agreed priority position.
2. Implement the task; it is done only when `just check` passes.
3. Move the card to `done/` (same slug), remove it from `todo/index.md`, and
   add at the top of the card:
   `Done: YYYY-MM-DD (commit <hash>)` and a 1–3 line outcome.
   Keep the original `What` / `Done when` as written: `done/` is history.
4. Update the current docs (`docs/*.md`) if behaviour or structure changed, and
   `README.md` if the organisation, commands or state changed.
5. Repeat.

## Rules for current docs

- Write only what exists in the codebase. If a sentence would be false after
  deleting the code, it belongs in `docs/`; if it would be true only later, it
  belongs in `todo/`; if it is about a change, it belongs in a card.
- Describe each concept in **one** file and link to it from the others; do not
  repeat the same rules, values or tables.
- Do not guess codes or formulas: unresolved points go in `open_questions.md`
  and are linked from cards.
- `xml_validation.md` is aggregate facts about the real data: regenerate it when
  the parser or schema changes.
- Language: English. `deploy/caddy/index.html` stays in Italian (user-facing).
- No dates of past runs, no "phase", "objective", "trial", "planned", "out of
  scope" phrasing in `docs/*.md`; snapshot dates and dataset counts that are
  explicitly labelled as examples are the only data values allowed.
