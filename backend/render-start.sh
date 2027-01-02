#!/bin/sh
set -eu
alembic upgrade head
python -m app.bootstrap
if [ -n "${FIXSURE_MAINTENANCE:-}" ]; then python -m app.one_time_reset; fi
python -m app.reconcile
if [ -n "${FIXSURE_DELIVERY_CHECK:-}" ]; then python -m app.check_delivery; fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --timeout-keep-alive 75
