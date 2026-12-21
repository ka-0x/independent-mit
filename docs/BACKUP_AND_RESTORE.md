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

**[AUTH REQUIRED]** for every command in this section.

Do not use `git checkout <commit>` to roll back: it destroys uncommitted work.
Preserve git state with a tag or branch instead (see
`docs/DEPLOYMENT_READINESS_STAGE1.md` section K.6).

```bash
# 1. Stop application traffic
dprod stop backend frontend

# 2. Confirm no active application sessions on PostgreSQL (block writes)

# 3. Restore the database and media from the verified pre-update backup
bash infrastructure/scripts/restore_production.sh \
  infrastructure/backups/production/imit-prod-BEFORE-UPDATE.tar.gz

# 4. Restore configuration if it changed
cp /secure/location/.env.production.before-update .env.production
chmod 600 .env.production

# 5. Switch to the preserved previous images (do NOT rebuild)
#    Use the rollback tag recorded before the update:
#    independent-mit-prod-backend:rollback-<UTC stamp>
#    independent-mit-prod-frontend:rollback-<UTC stamp>
dprod up -d backend frontend

dprod ps

# 6. Verify before reopening traffic
dprod exec backend python manage.py check
dprod exec backend python manage.py showmigrations catalog
curl -fsS https://YOUR_DOMAIN/api/health/
```

Run the read-only integrity queries from `docs/DEPLOYMENT_READINESS_STAGE1.md`
section E before reopening traffic. Reopen traffic only after all checks pass.

Do not rely on a migration downgrade as the primary recovery path. Restore from
the verified backup instead. Without a schema change, steps 1 and 5 may be enough,
but a verified backup must still exist before any update. Always take a backup
before an update.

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

---

## 8. Custom-format archive creation (reference)

Create a custom-format archive from a running PostgreSQL database:

```bash
# Inside or against the db container, custom format (-Fc):
docker compose exec -T db pg_dump -U imit -d independent_mit -Fc > /tmp/imit.dump
# or production:
dprod exec -T db pg_dump -U imit -d independent_mit -Fc > /tmp/imit.dump
```

Verify the archive before use:

```bash
file /tmp/imit.dump                       # "PostgreSQL custom database dump"
# pg_restore is not installed on the host in this environment; run it in a
# container or on a host that has PostgreSQL client tools:
docker run --rm -v /tmp:/tmp postgres:17-alpine pg_restore --list /tmp/imit.dump | head
```

## 9. Isolated custom-format restore test (2026-12-21)

A production-style custom-format restore was tested in isolation and succeeded.

- Source: `independent-mit-before-hydrant-sync.sql` (plain SQL, pre-sync).
- Archive: created with `pg_dump -Fc` (PostgreSQL custom dump v1.16-0).
- Archive size: 300,165 bytes. SHA-256:
  `ab8da6d1a57a9b9074944adfd1883eb74c0f0f2d8778751d3443e3d16263ea74`.
- Restore command (production style):
  `pg_restore -U imit -d <dst> --clean --if-exists --no-owner --exit-on-error`.
- Restore exit code: 0, no warnings.
- Verification: source and restored counts, duplicates, orphans, migration records,
  indexes (MD5 match), and constraints (779 each) all matched.
- Temporary container and volume were removed after the test.
- No active application database or container was touched.

A real production backup archive created by `backup_production.sh` has not yet
been tested; that remains outstanding until one exists.

---

## 10. Script testability note (2026-12-21)

The production backup and restore scripts were inspected but not executed against
any database or volume.

- `backup_production.sh` with a missing env file exits 1 with
  "ERROR: env file not found" (verified).
- `restore_production.sh` with no archive argument exits 1 with a usage message
  (verified).
- Full end-to-end execution is blocked because `COMPOSE_FILE` is hardcoded to
  `compose.production.yaml` (fixed project name `independent-mit-prod` and
  production volume names). There is no `IMIT_COMPOSE_FILE` override, so the
  scripts cannot be pointed at an isolated compose file without risking
  production-namespace pollution.
- Underlying commands (`pg_dump -Fc`, `pg_restore --clean --if-exists --no-owner
  --exit-on-error`) were verified end-to-end in an isolated PostgreSQL 17
  environment (see `docs/DEPLOYMENT_READINESS_STAGE1.md` section R).
- Recommended smallest safe correction: add an optional `IMIT_COMPOSE_FILE`
  environment variable defaulting to `compose.production.yaml`. Do not implement
  without approval.

---

## 11. IMIT_COMPOSE_FILE override

Both `backup_production.sh` and `restore_production.sh` support an optional
`IMIT_COMPOSE_FILE` environment variable. When unset, the default is
`compose.production.yaml` (existing behavior). When set, the supplied Compose
file is used. Absolute and project-root-relative paths are accepted.

Example (isolated test):

```bash
IMIT_ENV_FILE=/tmp/test/.env.test \
IMIT_COMPOSE_FILE=/tmp/test/compose.test.yaml \
IMIT_BACKUP_DIR=/tmp/test/backups \
bash infrastructure/scripts/backup_production.sh
```

## 12. End-to-end isolated test results (2026-12-21)

- Backup: exit 0. Archive 68,949 bytes, mode 600. Custom-format DB dump
  (v1.16-0). Manifest checksums verified against extracted files.
- Restore: exit 0. Counts, migrations, indexes, and media checksums matched
  source.
- Checksum-failure test: exit 1, "ERROR: database checksum mismatch."
- Missing-argument test: exit 1, usage message.
- All temporary containers, volumes, and directories removed. Active application
  untouched.
