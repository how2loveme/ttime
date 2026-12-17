from django.conf import settings


class PollHostMiddleware:
    """vote2.softworksapp.cloud(또는 vote2.* 호스트) 요청을 polls 앱으로 라우팅한다."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0]
        hosts = getattr(settings, 'POLLS_HOSTS', [])
        if host in hosts or host.startswith('vote2.'):
            request.urlconf = 'polls.urls'
        return self.get_response(request)
