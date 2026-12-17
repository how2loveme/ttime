import uuid

from django.db import models
from django.utils import timezone


class Poll(models.Model):
    title = models.CharField(max_length=200, verbose_name='투표 제목')
    description = models.TextField(blank=True, verbose_name='설명')
    creator_name = models.CharField(max_length=50, verbose_name='만든 사람')
    # 관리 페이지 접근용 토큰. 생성 시 1회 노출되며 URL에 포함된다.
    edit_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    start_at = models.DateTimeField(verbose_name='시작 일시')
    end_at = models.DateTimeField(null=True, blank=True, verbose_name='종료 일시')
    # 시작 후에도 항목 추가/수정/삭제를 허용할지 여부
    allow_edit_options = models.BooleanField(default=True, verbose_name='투표 중 항목 수정 허용')
    is_closed = models.BooleanField(default=False, verbose_name='수동 종료')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '범용 투표'
        verbose_name_plural = '범용 투표 목록'

    def __str__(self):
        return self.title

    @property
    def status(self):
        """'scheduled' | 'open' | 'ended'"""
        now = timezone.now()
        if self.is_closed or (self.end_at and now >= self.end_at):
            return 'ended'
        if now < self.start_at:
            return 'scheduled'
        return 'open'

    @property
    def total_votes(self):
        return self.votes.count()


class PollOption(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name='options', verbose_name='투표')
    label = models.CharField(max_length=200, verbose_name='항목명')
    link = models.URLField(blank=True, verbose_name='링크 URL')
    image = models.ImageField(upload_to='poll_options/', blank=True, verbose_name='사진')
    order = models.IntegerField(default=0, verbose_name='정렬순서')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['poll', 'order', 'id']
        verbose_name = '투표 항목'
        verbose_name_plural = '투표 항목 목록'

    def __str__(self):
        return f"{self.poll.title} - {self.label}"


class PollVote(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name='votes', verbose_name='투표')
    member = models.ForeignKey(
        'drinks.TeamMember', on_delete=models.CASCADE,
        related_name='poll_votes', verbose_name='투표자'
    )
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name='votes', verbose_name='선택 항목')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['poll', 'member']
        verbose_name = '투표 선택'
        verbose_name_plural = '투표 선택 목록'

    def __str__(self):
        return f"{self.member.name} → {self.option.label}"
