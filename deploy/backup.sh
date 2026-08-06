#!/usr/bin/env bash
# TZ §20: kundalik PostgreSQL backup (30 kun) + haftalik to'liq nusxa +
# maxfiy fayllar incremental backup. Cron misol (har kuni 02:30):
#   30 2 * * * /home/dev1/moot-platform/deploy/backup.sh >> /var/log/moot-backup.log 2>&1

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_DIR/backups}"
COMPOSE="docker compose -f $PROJECT_DIR/docker-compose.prod.yml"
STAMP="$(date +%Y%m%d-%H%M%S)"
DOW="$(date +%u)"

mkdir -p "$BACKUP_DIR/daily" "$BACKUP_DIR/weekly" "$BACKUP_DIR/files"

# 1) Kundalik dump
$COMPOSE exec -T db pg_dump -U "${POSTGRES_USER:-moot}" "${POSTGRES_DB:-moot}" \
  | gzip > "$BACKUP_DIR/daily/moot-$STAMP.sql.gz"

# 2) Haftalik to'liq nusxa (yakshanba)
if [ "$DOW" = "7" ]; then
  cp "$BACKUP_DIR/daily/moot-$STAMP.sql.gz" "$BACKUP_DIR/weekly/"
fi

# 3) Maxfiy fayllar incremental (memorandum, hujjat, sertifikatlar)
docker run --rm \
  -v moot-platform_private_media:/src:ro \
  -v "$BACKUP_DIR/files":/dst \
  alpine sh -c "apk add -q rsync && rsync -a --delete /src/ /dst/private_media/"

# 4) Retensiya: kundalik 30 kun, haftalik 26 hafta
find "$BACKUP_DIR/daily" -name "*.sql.gz" -mtime +30 -delete
find "$BACKUP_DIR/weekly" -name "*.sql.gz" -mtime +182 -delete

echo "[$(date -Is)] backup OK: moot-$STAMP.sql.gz"
