from django.conf import settings
from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.static import serve

from drinks.models import TeamMember
from .models import Poll, PollOption, PollVote

ADMIN_PASSWORD = 'softworks'  # 투표 세션 삭제 비밀번호

STATUS_FILTERS = {
    'active': ('진행중', lambda p: p.status == 'open'),
    'waiting': ('대기중', lambda p: p.status == 'scheduled'),
    'ended': ('종료됨', lambda p: p.status == 'ended'),
}


def _get_poll_or_404(pk):
    return get_object_or_404(Poll.objects.prefetch_related('options'), pk=pk)


def options_editable(poll):
    """항목 추가/수정/삭제 가능 여부: 시작 전에는 항상, 진행 중에는 allow_edit_options일 때만."""
    if poll.status == 'ended':
        return False
    return poll.status == 'scheduled' or poll.allow_edit_options


def _time_label(poll):
    """RoomCard의 'n일 후 종료/시작' 라벨과 동일한 텍스트."""
    now = timezone.now()
    if poll.status == 'open' and poll.end_at:
        diff = poll.end_at - now
        if diff.total_seconds() <= 0:
            return None
        return _format_diff(diff, '종료')
    if poll.status == 'scheduled':
        diff = poll.start_at - now
        if diff.total_seconds() <= 0:
            return None
        return _format_diff(diff, '시작')
    return None


def _format_diff(delta, suffix):
    total_min = int(delta.total_seconds() // 60)
    days, rem = divmod(total_min, 1440)
    hours, mins = divmod(rem, 60)
    if days > 0:
        text = f'{days}일 후 {suffix}'
    elif hours > 0:
        text = f'{hours}시간 후 {suffix}'
    else:
        text = f'{mins}분 후 {suffix}'
    return {'text': text, 'urgent': delta.total_seconds() < 3600 and suffix == '종료'}


def index(request):
    status = request.GET.get('status', '')
    polls = list(Poll.objects.prefetch_related('options').all())
    for p in polls:
        p.time_label = _time_label(p)

    if status in STATUS_FILTERS:
        _, pred = STATUS_FILTERS[status]
        polls = [p for p in polls if pred(p)]
    else:
        status = ''

    return render(request, 'polls/index.html', {
        'polls': polls,
        'status': status,
        'filters': [('전체', ''), ('진행중', 'active'), ('대기중', 'waiting'), ('종료됨', 'ended')],
    })


def poll_new(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        creator_name = request.POST.get('creator_name', '').strip()
        start_at = request.POST.get('start_at')
        end_at = request.POST.get('end_at') or None
        description = request.POST.get('description', '').strip()
        allow_edit_options = request.POST.get('allow_edit_options') == 'on'

        if not title or not creator_name or not start_at:
            messages.error(request, '제목, 만든 사람, 시작 일시는 필수입니다.')
        else:
            try:
                start_dt = parse_datetime(start_at)
                end_dt = parse_datetime(end_at) if end_at else None
                if not start_dt or (end_at and not end_dt):
                    raise ValueError
                if timezone.is_naive(start_dt):
                    start_dt = timezone.make_aware(start_dt)
                if end_dt and timezone.is_naive(end_dt):
                    end_dt = timezone.make_aware(end_dt)
                poll = Poll.objects.create(
                    title=title, description=description, creator_name=creator_name,
                    start_at=start_dt, end_at=end_dt, allow_edit_options=allow_edit_options,
                )
                return redirect('poll_manage', pk=poll.pk)
            except (ValueError, TypeError):
                messages.error(request, '날짜 형식이 올바르지 않습니다.')

    return render(request, 'polls/poll_new.html', {
        'team_members': TeamMember.objects.filter(is_active=True),
    })


def poll_detail(request, pk):
    poll = _get_poll_or_404(pk)
    if poll.status == 'ended':
        return redirect('poll_results', pk=poll.pk)

    member_id = request.session.get(f'poll_member_{pk}')
    member = TeamMember.objects.filter(pk=member_id, is_active=True).first() if member_id else None
    my_vote = member.poll_votes.filter(poll=poll).select_related('option').first() if member else None

    voted_member_ids = set(poll.votes.values_list('member_id', flat=True))

    # 우측 사이드바 실시간 결과
    counts = {
        row['option_id']: row['count']
        for row in poll.votes.values('option_id').annotate(count=Count('id'))
    }
    voters_by_option = {}
    for v in poll.votes.select_related('member', 'option'):
        voters_by_option.setdefault(v.option_id, []).append(v.member.name)
    total = sum(counts.values())
    max_count = max(counts.values(), default=0)
    result_rows = []
    for opt in poll.options.all():
        cnt = counts.get(opt.id, 0)
        result_rows.append({
            'option': opt,
            'count': cnt,
            'percent': round(cnt / total * 100) if total else 0,
            'is_top': max_count > 0 and cnt == max_count,
            'is_mine': bool(my_vote and my_vote.option_id == opt.id),
            'voters': voters_by_option.get(opt.id, []),
        })
    result_rows.sort(key=lambda r: -r['count'])

    voted_count = len(voted_member_ids)
    team_status = [
        {'name': m.name, 'voted': m.id in voted_member_ids}
        for m in TeamMember.objects.filter(is_active=True)
    ]

    return render(request, 'polls/poll_detail.html', {
        'poll': poll,
        'options': poll.options.all(),
        'team_members': TeamMember.objects.filter(is_active=True),
        'member': member,
        'my_vote': my_vote,
        'can_vote': poll.status == 'open' and poll.options.exists(),
        'result_rows': result_rows,
        'total_votes': total,
        'voted_count': voted_count,
        'team_status': team_status,
    })


def poll_vote(request, pk):
    poll = _get_poll_or_404(pk)
    if poll.status != 'open':
        messages.warning(request, '지금은 투표할 수 없는 시간입니다.')
        return redirect('poll_detail', pk=poll.pk)

    if request.method != 'POST':
        return redirect('poll_detail', pk=poll.pk)

    member_id = request.POST.get('member_id')
    option_id = request.POST.get('option_id')

    member = TeamMember.objects.filter(pk=member_id, is_active=True).first()
    if not member:
        messages.error(request, '팀원을 선택해주세요.')
        return redirect('poll_detail', pk=poll.pk)

    option = PollOption.objects.filter(pk=option_id, poll=poll).first()
    if not option:
        messages.error(request, '항목을 선택해주세요.')
        return redirect('poll_detail', pk=poll.pk)

    PollVote.objects.update_or_create(poll=poll, member=member, defaults={'option': option})
    request.session[f'poll_member_{pk}'] = member.id
    messages.success(request, f'[{member.name}] 님, "{option.label}"(으)로 투표했습니다.')
    return redirect('poll_results', pk=poll.pk)


def poll_results(request, pk):
    poll = _get_poll_or_404(pk)
    vote_counts = (
        poll.votes.values('option__id', 'option__label', 'option__link', 'option__image')
        .annotate(count=Count('id'))
        .order_by('-count', 'option__order', 'option__id')
    )
    total = poll.total_votes
    results = []
    for item in vote_counts:
        results.append({
            'option_id': item['option__id'],
            'label': item['option__label'],
            'link': item['option__link'],
            'image': item['option__image'],
            'count': item['count'],
            'percent': round(item['count'] / total * 100) if total else 0,
        })

    all_votes = poll.votes.select_related('member', 'option').order_by('member__name')
    return render(request, 'polls/poll_results.html', {
        'poll': poll,
        'results': results,
        'all_votes': all_votes,
        'total': total,
        'editable': options_editable(poll),
    })


def poll_manage(request, pk):
    poll = _get_poll_or_404(pk)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'edit_poll':
            title = request.POST.get('title', '').strip()
            creator_name = request.POST.get('creator_name', '').strip()
            start_at = request.POST.get('start_at')
            end_at = request.POST.get('end_at') or None
            if title and creator_name and start_at:
                try:
                    start_dt = parse_datetime(start_at)
                    end_dt = parse_datetime(end_at) if end_at else None
                    if not start_dt or (end_at and not end_dt):
                        raise ValueError
                    if timezone.is_naive(start_dt):
                        start_dt = timezone.make_aware(start_dt)
                    if end_dt and timezone.is_naive(end_dt):
                        end_dt = timezone.make_aware(end_dt)
                    poll.title = title
                    poll.description = request.POST.get('description', '').strip()
                    poll.creator_name = creator_name
                    poll.start_at = start_dt
                    poll.end_at = end_dt
                    poll.allow_edit_options = request.POST.get('allow_edit_options') == 'on'
                    poll.save()
                    messages.success(request, '투표 정보가 수정되었습니다.')
                except (ValueError, TypeError):
                    messages.error(request, '날짜 형식이 올바르지 않습니다.')
            else:
                messages.error(request, '제목, 만든 사람, 시작 일시는 필수입니다.')

        elif action == 'add_option':
            label = request.POST.get('label', '').strip()
            if label:
                order = (poll.options.order_by('-order').values_list('order', flat=True).first() or 0) + 1
                PollOption.objects.create(
                    poll=poll, label=label,
                    link=request.POST.get('link', '').strip(),
                    image=request.FILES.get('image'),
                    order=order,
                )
                messages.success(request, f'"{label}" 항목이 추가되었습니다.')
            else:
                messages.error(request, '항목명을 입력해주세요.')

        elif action == 'update_option':
            option = PollOption.objects.filter(pk=request.POST.get('option_id'), poll=poll).first()
            if option:
                option.label = request.POST.get('label', option.label).strip() or option.label
                option.link = request.POST.get('link', '').strip()
                try:
                    option.order = int(request.POST.get('order', option.order))
                except (TypeError, ValueError):
                    pass
                if 'image' in request.FILES and request.FILES['image']:
                    option.image = request.FILES['image']
                option.save()
                messages.success(request, f'"{option.label}" 항목이 수정되었습니다.')

        elif action == 'delete_option':
            option = PollOption.objects.filter(pk=request.POST.get('option_id'), poll=poll).first()
            if option:
                option.delete()
                messages.success(request, f'"{option.label}" 항목이 삭제되었습니다.')

        elif action == 'close_poll':
            poll.is_closed = True
            poll.save(update_fields=['is_closed'])
            messages.success(request, '투표가 종료되었습니다.')

        elif action == 'reopen_poll':
            poll.is_closed = False
            poll.save(update_fields=['is_closed'])
            messages.success(request, '투표가 다시 열렸습니다.')

        elif action == 'delete_poll':
            password = request.POST.get('password', '')
            if password != ADMIN_PASSWORD:
                messages.error(request, '비밀번호가 올바르지 않습니다.')
            else:
                poll.delete()
                messages.success(request, f'"{poll.title}" 투표가 삭제되었습니다.')
                return redirect('poll_index')

        return redirect('poll_manage', pk=poll.pk)

    return render(request, 'polls/poll_manage.html', {
        'poll': poll,
        'options': poll.options.all(),
        'editable': options_editable(poll),
        'manage_url': request.build_absolute_uri(),
        'team_members': TeamMember.objects.filter(is_active=True),
        'member_names': set(TeamMember.objects.filter(is_active=True).values_list('name', flat=True)),
    })


def poll_control(request, pk):
    """비밀번호로 투표 임의 종료/재개. 결과 페이지의 관리자 영역에서 사용."""
    poll = _get_poll_or_404(pk)
    if request.method != 'POST':
        return redirect('poll_results', pk=poll.pk)

    if request.POST.get('password') != ADMIN_PASSWORD:
        messages.error(request, '비밀번호가 올바르지 않습니다.')
        return redirect('poll_results', pk=poll.pk)

    action = request.POST.get('action')
    if action == 'close':
        poll.is_closed = True
        poll.save(update_fields=['is_closed'])
        messages.success(request, '투표가 종료되었습니다.')
    elif action == 'reopen':
        poll.is_closed = False
        poll.save(update_fields=['is_closed'])
        messages.success(request, '투표가 다시 열렸습니다.')
    return redirect('poll_results', pk=poll.pk)


def serve_media(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)
