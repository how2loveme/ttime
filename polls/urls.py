from django.contrib import admin
from django.urls import path

from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='poll_index'),
    path('new/', views.poll_new, name='poll_new'),
    path('poll/<int:pk>/', views.poll_detail, name='poll_detail'),
    path('poll/<int:pk>/vote/', views.poll_vote, name='poll_vote'),
    path('poll/<int:pk>/results/', views.poll_results, name='poll_results'),
    path('poll/<int:pk>/manage/', views.poll_manage, name='poll_manage'),
    path('poll/<int:pk>/control/', views.poll_control, name='poll_control'),
    path('media/<path:path>', views.serve_media, name='serve_media'),
]
