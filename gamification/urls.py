from django.urls import path
from . import views, api_views
from django.urls import path, include
from . import views

app_name = 'gamification'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('streak/', views.streak_view, name='streak'),
    path('level/', views.level_view, name='level'),
    path('badges/', views.badges_view, name='badges'),
    path('badges/api/', views.get_badge_json, name='get_badges_json'),
    path('badges/create/', views.create_badge_ajax, name='create_badge'),
    path('badges/<slug:code>/delete/', views.delete_badge, name='delete_badge'),
    path('api/badges/', api_views.api_badges, name='api_badges'),
    path('api/badges/<slug:code>/delete/', api_views.api_badge_delete, name='api_badge_delete'),
    path('api/user/badges/', api_views.api_user_badges, name='api_user_badges'),
    path('api/user/game_profile/', api_views.api_game_profile, name='api_game_profile'),
    path('api/game_profile/', api_views.api_game_profile, name='api_game_profile_alias'),
    path('api/dashboard/', api_views.api_dashboard, name='api_dashboard'),
    path('badges/<slug:code>/delete/', views.delete_badge, name='delete_badge')
]

urlpatterns += [
    path("gamification/api/", include("gamification.api_urls")),
]
