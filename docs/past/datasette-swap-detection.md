# Reload Datasette automatically after a DB swap

Done: 2026-12-31 (commit a4b4aae)
Outcome: `serve.py` supervises Datasette and restarts it on DB inode change; the
systemd unit has no post-run restart; TD2 is removed from
`docs/open_questions.md`.

Depends on: —
Open questions: TD2

## What
Datasette keeps the replaced SQLite inode open, so only the daily systemd unit
restarts it and a manual ETL leaves `/offerteEE` on the old snapshot. Add a
small supervisor in the Datasette container that restarts the Datasette child
when `offerte.db` is atomically replaced, so both scheduled and manual swaps are
served without operator action.

## Done when
- The container entrypoint supervises Datasette, detects a change of the DB file
  identity (device/inode) and restarts the child within the poll interval;
  SIGTERM/SIGINT stop the child cleanly and container exit status is preserved.
- A test with a fake `datasette` executable proves restart on atomic replace and
  clean shutdown; settings, read-only posture and healthcheck are unchanged.
- Systemd unit no longer needs a post-run restart; docs/README describe the
  automatic reload; TD2 is removed from `docs/open_questions.md`; `just check`
  passes.
