# Database

`research.db` is the local, authoritative historical store. It is excluded from
Git because it is a live binary database; the schema, migrations, memory
projections and JSON exports are tracked.

- `schema.sql` — current schema snapshot (version 1).
- `migrations/0001_initial.sql` — initial migration; do not edit after it has
  been applied. Add a new numbered migration for changes.
- `backups/` — verified online backups created by `python -m recorder backup`.

The database runs in WAL mode with foreign keys enabled. Events and memory
revisions are append-only. Do not edit the live database with ad-hoc SQL;
use the Recording Agent API or CLI.

Recovery:

1. Stop writers.
2. Replace `research.db` with a verified backup.
3. Run `python -m recorder check`.
4. Run `python -m recorder memory rebuild --yes`.
