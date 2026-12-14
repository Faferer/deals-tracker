#!/bin/sh
set -eu

DATA_DIR="/mnt/backups/deals"
BACKUP_DIR="$DATA_DIR/backups"
mkdir -p "$BACKUP_DIR"

docker exec deals-api python -c "import sqlite3, datetime; s=sqlite3.connect('/data/deals.db'); d=sqlite3.connect('/data/backups/deals-'+datetime.date.today().isoformat()+'.db'); s.backup(d); d.close(); s.close()"

find "$BACKUP_DIR" -name 'deals-*.db' -type f -mtime +14 -delete
echo "$(date '+%F %T') backup ok: $BACKUP_DIR/deals-$(date '+%F').db"
