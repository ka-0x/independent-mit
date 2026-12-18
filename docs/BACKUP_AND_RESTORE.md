# Backup and Restore (Production)

Production data lives in two Docker volumes:

| Volume | Content |
|--------|---------|
| `independent-mit-prod_imit_pgdata` | PostgreSQL 17 database |
| `independent-mit-prod_imit_media` | Uploaded course resources and submission files |

Both must be backed up together. A database backup alone is incomplete because
uploaded files live in the media volume.

The local development SQLite scripts (`backup.sh`, `restore.sh`) are unchanged
and still apply to local development only.

## 1. What the backup script does

`infrastructure/scripts/backup_production.sh`:

1. Runs `pg_dump -Fc` inside the running `db` container (consistent database dump).
2. Streams a `tar.gz` of `/app/backend/media` from a temporary backend container
   (read-only operation on data).
3. Writes `manifest.txt` with timestamp and SHA-256 checksums.
4. Saves one archive: `infrastructure/backups/production/imit-prod-<UTC stamp>.tar.gz`
   with mode `600`.

It does not stop containers and does not modify data.

## 2. Take a backup

```bash
# optional: alias from docs/PRODUCTION_DEPLOYMENT.md
alias dprod='docker compose --env-file .env.production -f compose.production.yaml'

bash infrastructure/scripts/backup_production.sh
```

Useful options:

```bash
# write to an encrypted/off-site mount
IMIT_BACKUP_DIR=/mnt/encrypted-backups bash infrastructure/scripts/backup_production.sh
```

Recommended schedule on the VPS (cron for the deploy user):

```cron
15 2 * * * cd /home/deploy/independent-mit && /usr/bin/env bash infrastructure/scripts/backup_production.sh >> /var/log/imit-backup.log 2>&1
```

Retention: keep at least 7 daily and 4 weekly archives. The script does not
delete old archives. Copy archives off the VPS regularly, for example with
`rsync` over SSH to encrypted storage or object storage.

## 3. Check a backup

```bash
tar -tzf infrastructure/backups/production/imit-prod-YYYYMMDD-HHMMSS.tar.gz
tar -xOzf infrastructure/backups/production/imit-prod-YYYYMMDD-HHMMSS.tar.gz manifest.txt
```

`restore_production.sh` also verifies the SHA-256 checksums before restoring.

Test a restore on a non-production copy at least once, so you know the
procedure works.

## 4. Restore

Restore replaces the database objects and media files inside the **existing**
volumes. It never deletes a volume or a container.

```bash
# 1. Stop the backend so no writes happen during restore
dprod stop backend

# 2. Restore (checksum check, pg_restore into existing DB, media unpack)
bash infrastructure/scripts/restore_production.sh \
  infrastructure/backups/production/imit-prod-YYYYMMDD-HHMMSS.tar.gz

# 3. Start the backend again and check health
dprod start backend
dprod ps
curl -fsS https://YOUR_DOMAIN/api/health/
```

The `db` service must be running during restore. If the whole stack is down:

```bash
dprod up -d db
# wait for healthy
dprod ps
```

Notes:
- `pg_restore --clean --if-exists` drops and recreates objects listed in the
  dump inside the existing database. The PostgreSQL data directory and volume
  are kept.
- Media files are replaced from `media.tar.gz` inside the existing volume.
- If `pg_restore` prints warnings, read them before starting the backend.
- For a full disaster recovery on a new VPS: deploy the stack with the same
  `.env.production` secrets and an empty production volume, run `dprod up -d db`,
  then run `restore_production.sh`. Do not copy the old volume over a new one.

## 5. Rollback after a bad deployment

```bash
# 1. Stop the application
dprod stop backend

# 2. Return to the previous application version
git checkout <previous-commit>
dprod build

# 3. Restore the backup taken before the update (required if migrations changed the schema)
bash infrastructure/scripts/restore_production.sh \
  infrastructure/backups/production/imit-prod-BEFORE-UPDATE.tar.gz

# 4. Start again
dprod up -d
dprod ps
```

Without a schema change, steps 2 and 4 are enough. Always take a backup before
an update.

## 6. Volume safety rules

- Do not run `docker compose ... down -v` for the production project.
- Do not delete `independent-mit-prod_imit_pgdata`, `independent-mit-prod_imit_media`,
  `independent-mit-prod_caddy_data` or `independent-mit-prod_caddy_config`.
- The development stack uses different volume names (`independent-mit_imit_*`).
  Production operations never touch the development volume.
- The release ZIP and its checksum are not part of backup or restore.

## 7. Manual commands (reference)

If you need to inspect the database without a script:

```bash
dprod exec db psql -U imit -d independent_mit
dprod exec db pg_dump -U imit -d independent_mit -Fc > /tmp/manual-imit.dump
```
