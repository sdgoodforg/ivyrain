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
exec supervisord -c /etc/supervisor/supervisord.conf
