FROM python:3.14-slim

WORKDIR /app

# 회사 네트워크의 TLS 가로채기(CA) 인증서. 일반 환경에서는 비어 있어도 무해하다.
COPY deploy/ca-certificates/ /usr/local/share/ca-certificates/
RUN update-ca-certificates

# pip/requests는 certifi를 기본으로 쓰므로 시스템 번들을 명시한다.
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    UV_PYTHON_DOWNLOADS=never

RUN pip install --no-cache-dir uv

# 의존성 레이어 캐시: lock 파일이 바뀔 때만 재설치
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev

# venv의 python이 PATH에 잡히도록 한다.
ENV PATH="/app/.venv/bin:$PATH"

COPY . .

RUN python manage.py collectstatic --noinput

# SQLite DB가 저장되는 named volume 마운트 지점
ENV TTIME_DATA_DIR=/data \
    DEBUG=false
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
USER appuser

COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]
