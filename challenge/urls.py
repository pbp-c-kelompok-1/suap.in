from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from . import api_views, mobile_api, views

app_name = 'challenge'

urlpatterns = [
    # --- Halaman dan aksi web ---
    path('', views.challenge_list_view, name='list'),
    path('report/', views.weekly_report_view, name='report'),
    path('claim-freeze/', views.claim_freeze_view, name='claim_freeze'),
    path('claim-quest/', views.claim_quest_view, name='claim_quest'),
    path('notifications/read/', views.notifications_read_view, name='notif_read'),
    path('notifications/dismiss/', views.notification_dismiss_view, name='notif_dismiss'),
    path('profile/save/', views.save_profile_view, name='save_profile'),
    path('duels/<uuid:pk>/decline/', views.decline_duel_view, name='challenge_decline'),

    # --- API challenge (JSON) ---
    path('api/daily/', api_views.api_daily, name='api_daily'),
    path('api/daily/<str:quest_id>/claim/', api_views.api_claim_quest, name='api_claim_quest'),
    path('daily/', api_views.api_daily, name='api_daily_alias'),
    path('daily/<str:quest_id>/claim/', api_views.api_claim_quest, name='api_claim_quest_alias'),
    path('api/data/', views.api_challenge_data, name='api_data'),
    path('api/stats/', views.api_stats_view, name='api_stats'),

    # --- Endpoint khusus aplikasi mobile (Flutter) ---
    path('m/data/', mobile_api.mobile_data, name='mobile_data'),
    path('m/claim-quest/', csrf_exempt(views.claim_quest_view), name='mobile_claim_quest'),
    path('m/claim-freeze/', csrf_exempt(views.claim_freeze_view), name='mobile_claim_freeze'),
    path('m/notifications/read/', csrf_exempt(views.notifications_read_view), name='mobile_notif_read'),
    path('m/notifications/dismiss/', csrf_exempt(views.notification_dismiss_view), name='mobile_notif_dismiss'),
    path('m/profile/save/', csrf_exempt(views.save_profile_view), name='mobile_save_profile'),
    path('m/duels/<uuid:pk>/decline/', csrf_exempt(views.decline_duel_view), name='mobile_decline_duel'),
]