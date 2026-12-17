from collections import defaultdict

from django.db import models
from django.db.models import Count

class CoffeeShop(models.Model):
    name = models.CharField(max_length=100, verbose_name='커피점 상호명')
    branch_name = models.CharField(max_length=100, blank=True, verbose_name='지점명')
    website_url = models.URLField(blank=True, verbose_name='웹사이트 URL')
    description = models.TextField(blank=True, verbose_name='설명')
    is_active = models.BooleanField(default=True, verbose_name='활성화')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'branch_name']
        verbose_name = '커피점'
        verbose_name_plural = '커피점 목록'

    def __str__(self):
        if self.branch_name:
            return f"{self.name} {self.branch_name}"
        return self.name

class Category(models.Model):
    coffee_shop = models.ForeignKey(CoffeeShop, on_delete=models.CASCADE, related_name='categories', verbose_name='커피점')
    name = models.CharField(max_length=100, verbose_name='카테고리명')
    order = models.IntegerField(default=0, verbose_name='정렬순서')

    class Meta:
        ordering = ['coffee_shop', 'order', 'name']
        verbose_name = '카테고리'
        verbose_name_plural = '카테고리 목록'
        unique_together = [['coffee_shop', 'name']]

    def __str__(self):
        return f"[{self.coffee_shop}] {self.name}"

class MenuItem(models.Model):
    coffee_shop = models.ForeignKey(CoffeeShop, on_delete=models.CASCADE, related_name='menu_items', verbose_name='커피점')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='items', verbose_name='카테고리')
    name = models.CharField(max_length=200, verbose_name='메뉴명')
    price = models.IntegerField(default=0, verbose_name='가격(원)')
    image_url = models.URLField(blank=True, verbose_name='이미지URL')
    description = models.TextField(blank=True, verbose_name='설명')
    is_available = models.BooleanField(default=True, verbose_name='판매중')
    is_drink = models.BooleanField(null=True, blank=True, verbose_name='음료 여부')
    # 새로 추가된 인기메뉴 필드
    is_popular = models.BooleanField(default=False, verbose_name='인기메뉴')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['coffee_shop', 'category__order', 'name']
        verbose_name = '메뉴'
        verbose_name_plural = '메뉴 목록'
        unique_together = [['coffee_shop', 'name']]

    def __str__(self):
        return f"[{self.coffee_shop}] {self.name}"

# --- 새로 추가된 팀원 모델 ---
class TeamMember(models.Model):
    name = models.CharField(max_length=50, verbose_name='이름')
    is_active = models.BooleanField(default=True, verbose_name='재직/참여중')

    class Meta:
        ordering = ['name']
        verbose_name = '팀원'
        verbose_name_plural = '팀원 목록'

    def __str__(self):
        return self.name

class VoteSession(models.Model):
    coffee_shop = models.ForeignKey(CoffeeShop, on_delete=models.CASCADE, related_name='vote_sessions', verbose_name='커피점')
    title = models.CharField(max_length=200, verbose_name='투표 제목')
    vote_date = models.DateField(verbose_name='티타임 날짜')
    is_active = models.BooleanField(default=True, verbose_name='투표 진행중')
    order_script = models.TextField(blank=True, verbose_name='전화주문 스크립트')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-vote_date']
        verbose_name = '투표 세션'
        verbose_name_plural = '투표 세션 목록'

    def __str__(self):
        return f"[{self.coffee_shop}] {self.title} ({self.vote_date})"

    def save(self, *args, **kwargs):
        # 세션 상태가 바뀌는 경우에만 전화주문 스크립트를 갱신한다.
        # 종료(False) 시 새로 생성하고, 재개(True) 시 삭제한다.
        if self.pk:
            was_active = VoteSession.objects.filter(
                pk=self.pk).values_list('is_active', flat=True).first()
            if was_active is not None and was_active != self.is_active:
                update_fields = kwargs.get('update_fields')
                fields = set(update_fields) if update_fields is not None else None
                if not self.is_active:
                    self.order_script = build_order_script(self)
                else:
                    self.order_script = ''
                if fields is not None:
                    fields.add('order_script')
                    kwargs['update_fields'] = fields
        super().save(*args, **kwargs)

    @property
    def total_votes(self):
        return self.votes.count()

class Vote(models.Model):
    session = models.ForeignKey(
        VoteSession, on_delete=models.CASCADE,
        related_name='votes', verbose_name='투표 세션'
    )
    # 기존 participant_name 대신 TeamMember 외래키 사용
    participant = models.ForeignKey(
        TeamMember, on_delete=models.CASCADE,
        related_name='votes', verbose_name='참여자'
    )
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.CASCADE,
        related_name='votes', verbose_name='선택 메뉴'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['session', 'participant']
        verbose_name = '투표'
        verbose_name_plural = '투표 목록'

    def __str__(self):
        return f"{self.participant.name} → {self.menu_item.name}"

class Comment(models.Model):
    session = models.ForeignKey(VoteSession, on_delete=models.CASCADE, related_name='comments', verbose_name='투표 세션')
    author = models.ForeignKey('TeamMember', on_delete=models.CASCADE, verbose_name='작성자')
    content = models.CharField(max_length=500, verbose_name='내용(옵션/댓글)')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = '댓글'
        verbose_name_plural = '댓글 목록'


def _collect_order_data(session):
    """주문 스크립트 생성용 데이터 수집. 투표가 없으면 None."""
    vote_counts = Vote.objects.filter(
        session=session,
        menu_item__coffee_shop=session.coffee_shop
    ).values('menu_item__id', 'menu_item__name').annotate(
        count=Count('id')).order_by('-count')
    if not vote_counts:
        return None

    votes = list(Vote.objects.filter(
        session=session,
        menu_item__coffee_shop=session.coffee_shop
    ).select_related('menu_item', 'participant'))
    votes_by_menu = defaultdict(list)
    voted_author_ids = set()
    for v in votes:
        votes_by_menu[v.menu_item_id].append(v)
        voted_author_ids.add(v.participant_id)

    comments_by_author = {}
    for c in Comment.objects.filter(session=session).select_related('author'):
        entry = comments_by_author.setdefault(
            c.author_id, {'name': c.author.name, 'texts': []})
        entry['texts'].append(c.content)

    items = []
    for item in vote_counts:
        menu_votes = sorted(
            votes_by_menu[item['menu_item__id']],
            key=lambda v: v.participant.name)
        items.append({
            'name': item['menu_item__name'],
            'count': item['count'],
            'voters': [{
                'name': v.participant.name,
                'options': comments_by_author.get(v.participant_id, {}).get('texts', []),
            } for v in menu_votes],
        })

    extra_comments = [
        {'name': c['name'], 'texts': c['texts']}
        for aid, c in comments_by_author.items() if aid not in voted_author_ids
    ]

    return {
        'coffee_shop': str(session.coffee_shop),
        'vote_date': str(session.vote_date),
        'items': items,
        'extra_comments': extra_comments,
        'total_drinks': sum(item['count'] for item in vote_counts),
    }


def _render_order_script_fallback(session, data):
    """AI 없이 만드는 결정론적 주문 스크립트."""
    lines = [
        f"안녕하세요, {data['coffee_shop']}에 전화주문 하겠습니다. ({data['vote_date']} 티타임)",
        "",
        "■ 음료 주문",
    ]
    for item in data['items']:
        lines.append(f"- {item['name']} ×{item['count']}")
        for voter in item['voters']:
            if voter['options']:
                lines.append(f"  · {voter['name']}: {' / '.join(voter['options'])}")

    if data['extra_comments']:
        lines += ["", "■ 기타 요청사항"]
        for c in data['extra_comments']:
            lines.append(f"- {c['name']}: {' / '.join(c['texts'])}")

    lines += ["", f"총 {data['total_drinks']}잔 주문입니다"]
    return "\n".join(lines)


def build_order_script(session):
    """전화주문용 스크립트 생성. AI(OpenRouter) 우선, 실패 시 결정론 포맷."""
    from .utils import generate_order_script
    data = _collect_order_data(session)
    if data is None:
        return ''
    return generate_order_script(data) or _render_order_script_fallback(session, data)