#!/bin/sh
# Container start-up: every step must succeed before the next one runs.
set -e

python -m app.wait_for_db          # 1. PostgreSQL is accepting connections
alembic upgrade head               # 2. create / upgrade the tables
if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  python -m app.seed               # 3. test clips, demo clip, demo boxes (idempotent)
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000   # 4. serve the API
