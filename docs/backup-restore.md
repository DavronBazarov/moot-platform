# Backup and restore

TZ §20 requires: daily automated PostgreSQL backups (at least 30 daily copies retained), a weekly
full copy, daily incremental backup of private files, and a quarterly restore test. This is
implemented by `deploy/backup.sh`.

## What `deploy/backup.sh` does

```bash
deploy/backup.sh
```

The script (`set -euo pipefail`) assumes it is run on the host where `docker-compose.prod.yml` is
deployed, and operates against `$PROJECT_DIR/backups` (override with `BACKUP_DIR`):

1. **Daily database dump** — `docker compose -f docker-compose.prod.yml exec -T db pg_dump -U
   $POSTGRES_USER $POSTGRES_DB`, gzipped to `backups/daily/moot-<timestamp>.sql.gz`.
2. **Weekly full copy** — on Sundays (`date +%u` = `7`), the same dump is additionally copied to
   `backups/weekly/`.
3. **Private files incremental backup** — a throwaway `alpine` container mounts the
   `moot-platform_private_media` Docker volume read-only and `rsync -a --delete`s it into
   `backups/files/private_media/` on the host. This is where memoranda, judge documents, and
   generated certificate PDFs live (`PRIVATE_MEDIA_ROOT`), so this step is what TZ §20.2 means by
   "certificates and memoranda are included in the backup."
4. **Retention** — daily dumps older than 30 days are deleted; weekly dumps older than 182 days
   (~26 weeks) are deleted. The `private_media` rsync mirror only ever reflects the current state
   (it is not itself versioned/retained — see the restore-test note below on why a *point-in-time*
   files backup matters less here than the SQL dumps).

Note: the private-media volume name (`moot-platform_private_media`) is derived from the Docker
Compose **project name**, which defaults to the directory name (`moot-platform`). If you deploy from
a directory with a different name, or override the project name (`COMPOSE_PROJECT_NAME`/`-p`), edit
the volume name in `deploy/backup.sh` accordingly — otherwise the private-files backup step will
silently fail to find the volume.

## Cron setup

Run daily, e.g. at 02:30 (the script's own header comment documents this exact line):

```cron
30 2 * * * /home/dev1/moot-platform/deploy/backup.sh >> /var/log/moot-backup.log 2>&1
```

Install it for the deploying user with `crontab -e`, and confirm the log file's directory is
writable by that user. Rotate `/var/log/moot-backup.log` with `logrotate` if it grows unbounded.

Per TZ §20.4, consider running the script manually for an extra out-of-band snapshot around major
deadlines and the live final rounds, in addition to the nightly cron job.

## Restore procedure

Run these steps on the target host (production, after a real incident, or a disposable test
environment for the quarterly drill below). They assume the stack is already deployed via
`docker-compose.prod.yml` with an empty or disposable database.

1. **Stop write traffic** (optional but safer — prevents new writes during restore):
   ```bash
   docker compose -f docker-compose.prod.yml stop web worker beat
   ```
2. **Restore the database** from the chosen dump (`backups/daily/moot-<timestamp>.sql.gz` or a
   weekly one):
   ```bash
   gunzip -c backups/daily/moot-<timestamp>.sql.gz \
     | docker compose -f docker-compose.prod.yml exec -T db psql -U "$POSTGRES_USER" "$POSTGRES_DB"
   ```
   If restoring into a *fresh* database (not overwriting a live one), first drop and recreate it, or
   restore into a new database name and repoint `DATABASE_URL` — `pg_dump`'s default plain-SQL output
   will otherwise error on objects that already exist.
3. **Restore private files** — copy the backed-up `private_media` tree back into the live Docker
   volume:
   ```bash
   docker run --rm \
     -v moot-platform_private_media:/dst \
     -v "$PWD/backups/files/private_media":/src:ro \
     alpine sh -c "apk add -q rsync && rsync -a --delete /src/ /dst/"
   ```
4. **Restart the stack**:
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```
5. **Verify** — log in as an administrator, open `/management/`, confirm season/team/judge counts
   look right, open a memorandum detail page to confirm the private file downloads, and check
   `/certificates/verify/` against a known certificate serial number.

## Quarterly restore-test procedure (TZ §20.3)

At least once per quarter, prove the backups actually work by restoring them somewhere other than
production:

1. Stand up a disposable copy of the stack (a separate `docker compose -p moot-restore-test -f
   docker-compose.prod.yml up -d` on a test host or VM, with its own `.env` — never point a restore
   test at the live database).
2. Pick the most recent daily dump and the current `private_media` backup.
3. Follow the **Restore procedure** above against that disposable stack.
4. Confirm success: administrator login works, season/team/judge/memorandum counts match what is
   expected, a sample memorandum PDF downloads and opens, a sample certificate verifies at
   `/certificates/verify/`, and `python manage.py migrate --check` (or just observing the `web`
   healthcheck go green) shows no pending/broken migrations.
5. Record the date, dump used, and outcome (pass/fail + any issues found) somewhere durable — e.g.
   an entry in the organizing committee's internal runbook or ticket tracker. This written record is
   what makes the quarterly test auditable, not just performed.
6. Tear down the disposable stack and delete its volumes (`docker compose -p moot-restore-test down
   -v`) once done.
