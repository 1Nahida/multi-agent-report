#!/usr/bin/env bash
set -euo pipefail

# 仅 api 容器需要跑迁移，worker/beat 设 MIGRATE=false
if [ "${MIGRATE:-true}" = "true" ]; then
  echo "[entrypoint] waiting for database..."
  for i in $(seq 1 30); do
    if python -c "import socket,os;s=socket.socket();s.settimeout(2);s.connect((os.environ['DB_HOST'],int(os.environ.get('DB_PORT','3306'))))" 2>/dev/null; then
      echo "[entrypoint] database reachable"
      break
    fi
    echo "[entrypoint] waiting database ($i/30)..."; sleep 2
  done
  echo "[entrypoint] running migrations..."
  alembic upgrade head
fi

echo "[entrypoint] starting: $*"
exec "$@"
