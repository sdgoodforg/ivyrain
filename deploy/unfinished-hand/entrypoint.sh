#!/bin/bash
set -euo pipefail
export PORT=7001

echo "[entrypoint] running migrations..."
ok=0
for i in $(seq 1 60); do
  if /usr/local/bin/cli migrate up; then
    ok=1
    break
  fi
  echo "[entrypoint] database not ready, retrying ($i/60)..."
  sleep 5
done
if [ "$ok" != "1" ]; then
  echo "[entrypoint] migration failed" >&2
  exit 1
fi
/usr/local/bin/cli seed
echo "[entrypoint] starting services"
# Wanderers and Scrapers (computer-played characters) share this container, so they dial localhost.
# Add WANDERERS_ENABLED=false / SCRAPERS_ENABLED=false to turn a cast off; no rebuild needed.
export WANDERERS_ENABLED="${WANDERERS_ENABLED:-true}"
export SCRAPERS_ENABLED="${SCRAPERS_ENABLED:-true}"
export WANDERERS_API_URL=http://127.0.0.1:7001
export WANDERERS_GAME_URL=ws://127.0.0.1:7000/play
export WANDERERS_ORIGIN="${PUBLIC_WEB_URL:-}"
export WANDERERS_CONTENT_PATH=/usr/local/share/game/content.bin
export WANDERERS_POOL_PATH=/usr/local/share/game/wanderers.json
export SCRAPERS_POOL_PATH=/usr/local/share/game/scrapers.json
exec supervisord -c /etc/supervisor/supervisord.conf
