# Backups

This folder is the default destination for `bash infrastructure/scripts/backup.sh`.

- Backups are `imit-backup-YYYYmmdd-HHMMSS.tar.gz` archives with `payload/db.sqlite3`, `payload/media/` and a `manifest.txt` (creation time, database SHA-256, media file count).
- They are ignored by git and excluded from release archives.
- Restore with `bash infrastructure/scripts/restore.sh infrastructure/backups/<archive>` (servers must be stopped; the current database is kept as `db.sqlite3.before-restore-<stamp>`).
- PostgreSQL users: use `pg_dump`; see `docs/DEPLOYMENT_ARCHITECTURE.md`.
- Copy backups off the machine regularly; this folder is not a backup strategy by itself.
