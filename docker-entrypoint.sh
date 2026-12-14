#!/bin/sh
set -e

python manage.py migrate --noinput

# SQLite 단일 writer라 worker 1개, 스레드로 처리
exec gunicorn compose_vote.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 1 \
    --threads 8 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --capture-output
