#!/bin/sh
set -e

python manage.py migrate --noinput

# SUPERUSER_USERNAME/SUPERUSER_PASSWORD가 모두 설정되어 있고 해당 유저가
# 없을 때만 superuser를 만든다. 이미 있으면 아무것도 하지 않는다.
python - <<'EOF'
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "compose_vote.settings")

import django

django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()
username = os.environ.get("SUPERUSER_USERNAME")
password = os.environ.get("SUPERUSER_PASSWORD")
if username and password and not User.objects.filter(username=username).exists():
    User.objects.create_superuser(
        username=username,
        email=os.environ.get("SUPERUSER_EMAIL", ""),
        password=password,
    )
    print(f"superuser created: {username}")
EOF

# SQLite 단일 writer라 worker 1개, 스레드로 처리
exec gunicorn compose_vote.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 1 \
    --threads 8 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --capture-output
