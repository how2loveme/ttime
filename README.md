# ☕ 컴포즈 티타임 투표 시스템

컴포즈커피 신도림점 메뉴 기반 팀 음료 투표 앱입니다.

## 로컬 실행

```bash
# 1. 가상환경 & 의존성 (Python 3.14 + uv)
uv sync

# 2. DB 초기화 + 메뉴 크롤링
uv run python manage.py makemigrations
uv run python manage.py migrate
uv run uv run python manage.py crawl_menu --fallback   # 크롤링 실패 시 기본 데이터 사용

# 3. 관리자 계정 생성
uv run python manage.py createsuperuser

# 4. 서버 실행
uv run python manage.py runserver
```

## Docker 실행

```bash
docker-compose up -d
```
- 웹: http://localhost:8000
- 관리자: http://localhost:8000/admin

## 투표 세션 만들기

1. `/admin` 접속 → 로그인
2. **투표 세션** → **추가** 클릭
3. 제목, 티타임 날짜 입력 → 저장
4. 팀원들에게 `/vote/<id>/` URL 공유

## 크롤링 옵션

```bash
uv run python manage.py crawl_menu             # 홈페이지 크롤링 시도 후 fallback
uv run python manage.py crawl_menu --fallback  # fallback 데이터 바로 사용
uv run python manage.py crawl_menu --clear     # 기존 삭제 후 재저장
```

> **참고**: composecoffee.com이 SPA(React)로 구성된 경우
> requests 크롤링이 실패할 수 있습니다.
> 이 경우 `--fallback` 옵션으로 내장 메뉴를 사용하거나,
> Selenium/Playwright로 크롤러를 확장하세요.

> github ci로 배포환경 구성함 </br>
> Intel Mac Docker Desktop + self-hosted GitHub Actions runner + Cloudflare Tunnel

## 배포 (Docker Desktop + Cloudflare Tunnel)

`main` 브랜치에 push하면 GitHub-hosted Actions runner가 이미지를 빌드해 GHCR에 push하고,
Intel Mac의 self-hosted runner는 해당 이미지를 pull한 뒤 Docker Compose로 교체합니다.
Harbor와 Kubernetes는 사용하지 않으며, Mac은 앱 소스를 빌드하지 않습니다. 앱 데이터
(SQLite DB)는 Docker named volume `ttime-data`에 보존됩니다.

### Mac에서 한 번만 설정

1. Docker Desktop이 설치된 Intel Mac에서 배포용 디렉토리를 한 번 clone합니다.
   이 최초 clone은 self-hosted runner를 수동으로 등록하기 위한 것이고,
   이후 각 배포의 코드 checkout은 GitHub Actions가 수행합니다.

```bash
git clone --branch main https://github.com/how2loveme/ttime.git
cd ttime
```

2. GitHub 리포지토리 **Settings → Actions → Runners → New self-hosted runner**에서
   Linux/macOS runner를 선택하고 안내에 따라 러너를 설치·등록합니다. 등록 시
   label에 `ttime-production`을 추가합니다(`--labels ttime-production`).

   utils 리포와 같은 Mac에서 운영한다면 utils의 러너와 별도 디렉토리/별도
   등록으로 구성하세요. 러너는 리포지토리 단위로만 잡을 가져갑니다.

   등록 후 서비스로 등록해 재부팅/종료 후에도 자동 실행되게 합니다.

```bash
sudo ./svc.sh install
sudo ./svc.sh start
```

   이 runner는 Docker socket을 공유하므로 PR workflow를 이 label에 할당하지
   말고, `main` 브랜치는 보호하세요.

3. GitHub 리포지토리 **Settings → Secrets and variables → Actions**에 다음 값을 등록합니다.
   workflow가 매 배포 시 이를 `deploy/.env`로 생성합니다.

   - **Secrets**: `SECRET_KEY` (`python3 -c "import secrets; print(secrets.token_urlsafe(50))"`),
     `SUPERUSER_PASSWORD`(관리자 비밀번호 — 최초 부팅 시 superuser 자동 생성)
   - **Variables** (선택): `TTIME_PORT`(기본 `8001` — utils/aichat이 8000을 쓰므로 다르게), `TTIME_BACKUP_DIR`,
     `TTIME_DATA_VOLUME`(기본 `ttime-data`), `BACKUP_KEEP`(기본 `3`),
     `SUPERUSER_USERNAME`(기본 `friday`), `SUPERUSER_EMAIL`(기본 `friday@softworks.co.kr`)

4. Actions 탭에서 **Deploy ttime**을 수동 실행하거나 `main`에 push하여 첫 배포를 시작합니다.

5. Cloudflare Zero Trust의 해당 tunnel → **Public Hostname**에서 서비스 유형을 `HTTP`,
   URL을 `http://host.docker.internal:8001`으로 지정합니다. 포트는 `deploy/.env`의
   `TTIME_PORT`와 같아야 합니다. `cloudflared` 컨테이너는 이미 실행 중인 것을 그대로
   사용하며, 앱 컨테이너를 새로 터널에 연결할 필요가 없습니다.

### 운영 명령

```bash
# 상태 및 로그
docker compose --env-file deploy/.env -f docker-compose.prod.yml ps
docker compose --env-file deploy/.env -f docker-compose.prod.yml logs -f

# 데이터 volume 확인
docker volume inspect ttime-data

# 앱을 잠시 멈춘 일관된 SQLite 백업 (외장 디스크 등 Mac 밖 경로 권장)
./scripts/backup-ttime-volume.sh /Volumes/backup-disk/ttime

# 다운타임 없이 도는 시간별 hot backup (권장: launchd로 매시간 실행)
./scripts/backup-ttime-hourly.sh
```

`scripts/backup-ttime-hourly.sh`는 앱을 멈추지 않고 `ttime-data` 볼륨을
읽기 전용으로 마운트한 백업 컨테이너를 띄웁니다. SQLite는 backup API로
정합성 있는 스냅샷을 뜹니다. 백업은 `TTIME_BACKUP_DIR`(기본
`$HOME/backup/ttime`) 아래에 `YYYYMMDD-HHMMSS` 디렉터리로 쌓이며
`BACKUP_KEEP`(기본 3개)까지만 보관합니다. 로그는 같은 경로의 `backup.log`에 남습니다.

GitHub Actions 배포 워크플로가 배포 완료 후 이 스크립트를 자동으로 실행하고,
이미 백업이 실행 중이면 중복 실행하지 않습니다. 매시간 자동 실행이 필요하면 launchd로 등록합니다.
`scripts/com.ttime.backup.plist`의 스크립트 경로를 Intel Mac의 실제 checkout 경로로
바꾼 뒤:

```bash
cp scripts/com.ttime.backup.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.ttime.backup.plist
# 동작 확인: launchctl start com.ttime.backup
```

`docker compose down -v`는 production에서 실행하지 마세요. `-v`가 `ttime-data`를
삭제해 SQLite DB를 지웁니다.

### PostgreSQL 사용 (선택)

기본은 volume 안의 SQLite(`USE_SQLITE=1`)입니다. PostgreSQL을 쓰려면
`deploy/.env`에 `USE_SQLITE=0`과 `POSTGRES_*` 값을 추가하고 compose의
`environment`에서 `USE_SQLITE`를 `"0"`으로 바꾸세요.