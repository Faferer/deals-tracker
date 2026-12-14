#!/bin/sh
set -eu

. /opt/admin/config.sh
cd /opt/services/deals

awk -v u="$NTFY_URL" 'BEGIN{FS=OFS="="} /^NTFY_URL=/{print "NTFY_URL=" u; next} {print}' .env > .env.tmp
mv .env.tmp .env

docker compose up -d --force-recreate
docker exec deals-api python -c "import os; print('ntfy_len', len(os.getenv('NTFY_URL','')))"
