from django.urls import path
from . import api_views

urlpatterns = [
    path('daily/', api_views.api_daily, name='api_daily_root'),
    path('daily/<str:quest_id>/claim/', api_views.api_claim_quest, name='api_claim_quest_root'),
]
