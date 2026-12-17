from django.contrib import admin

from .models import Poll, PollOption, PollVote


class PollOptionInline(admin.TabularInline):
    model = PollOption
    extra = 1


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ('title', 'creator_name', 'start_at', 'end_at', 'status', 'is_closed')
    list_filter = ('is_closed', 'allow_edit_options')
    inlines = [PollOptionInline]

    @admin.display(description='상태')
    def status(self, obj):
        return obj.status


admin.site.register(PollOption)
admin.site.register(PollVote)
