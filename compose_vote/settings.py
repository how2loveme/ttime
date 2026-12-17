import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# SQLite DB가 저장되는 단일 writable 디렉터리.
# 프로덕션에서는 Docker named volume(/data)을 마운트한다.
DATA_DIR = Path(os.environ.get('TTIME_DATA_DIR', BASE_DIR))

SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-me')
DEBUG = os.environ.get('DEBUG', '1') == '1'
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'drinks',
    'polls',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'polls.middleware.PollHostMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'compose_vote.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [],
    'APP_DIRS': True,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.debug',
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
    },
}]

WSGI_APPLICATION = 'compose_vote.wsgi.application'

DB_HOST = os.environ.get('POSTGRES_HOST', 'compose-vote-db')
DB_PORT = os.environ.get('POSTGRES_PORT', '5432')
DB_NAME = os.environ.get('POSTGRES_DB', 'compose_vote')
DB_USER = os.environ.get('POSTGRES_USER', 'vote_user')
DB_PASSWORD = os.environ.get('POSTGRES_PASSWORD', 'vote_password')

# 로컬 개발용 SQLite 설정 (프로덕션에서도 USE_SQLITE=1이면 volume의 SQLite 사용)
_use_sqlite = os.environ.get('USE_SQLITE', '1' if DEBUG else '0') == '1'
if _use_sqlite:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': DATA_DIR / 'db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': DB_NAME,
            'USER': DB_USER,
            'PASSWORD': DB_PASSWORD,
            'HOST': DB_HOST,
            'PORT': DB_PORT,
        }
    }

LANGUAGE_CODE = 'ko-kr'
TIME_ZONE = 'Asia/Seoul'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# polls 앱의 투표 항목 이미지 업로드
MEDIA_URL = '/media/'
MEDIA_ROOT = DATA_DIR / 'media'

# 이 호스트들(또는 vote2.* 호스트)로 접속하면 polls 앱으로 라우팅된다.
POLLS_HOSTS = [h.strip() for h in os.environ.get('POLLS_HOSTS', 'vote2.softworksapp.cloud').split(',') if h.strip()]

WHITENOISE_USE_FINDERS = True  # collectstatic 누락 파일도 dev 모드처럼 탐색

# 해시된 정적 파일명(base.<hash>.css) → 배포마다 URL이 바뀌어
# 브라우저/Cloudflare의 오래된 404·구버전 캐시 문제 방지
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# tls
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = False  # 리다이렉트는 Ingress에서 하므로 False
USE_X_FORWARDED_HOST = True
