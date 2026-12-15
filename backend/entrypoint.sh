#!/bin/sh
set -eu

# Celery workers share this image but must not run web-service initialization
# (migrations, static collection, or admin bootstrap) during every worker start.
if [ "${RUN_DJANGO_INIT:-true}" != "true" ]; then
    exec "$@"
fi

echo "Checking database connection..."
python - <<'PY'
import os
import sys
import time
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from django.db import connection

attempts = int(os.getenv("DB_WAIT_ATTEMPTS", "30"))
delay = float(os.getenv("DB_WAIT_DELAY", "2"))
for attempt in range(1, attempts + 1):
    try:
        connection.ensure_connection()
        print("Database connection established.")
        break
    except Exception as exc:
        if attempt == attempts:
            print(f"Database connection failed after {attempts} attempts: {exc}", file=sys.stderr)
            raise
        print(f"Database is not ready (attempt {attempt}/{attempts}); retrying...")
        time.sleep(delay)
PY

python manage.py ensure_pgvector
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py ensure_admin

exec "$@"
