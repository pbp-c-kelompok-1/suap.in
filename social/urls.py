from django.urls import path
from django.views.generic import RedirectView
from . import views, api_views

app_name = 'social'

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='social:leaderboard'), name='index'),
    path('leaderboard/', views.leaderboard_view, name='leaderboard'),
    path('campus-war/', views.campus_war_view, name='campus_war'),
    path('campus/choose/', views.choose_campus_view, name='choose_campus'),
    path('community/', views.community_map_view, name='community_map'),
    path('community/api/canteens/', views.api_canteens, name='api_canteens'),
    path('community/api/canteens/<int:pk>/posts/', views.api_canteen_posts, name='api_canteen_posts'),
    path('community/api/nearest/', views.api_nearest, name='api_nearest'),
    path('friends/', views.friends_view, name='friends'),
    path('friends/request/', views.friend_request_send, name='friend_request_send'),
    path('friends/<int:pk>/respond/', views.friend_request_respond, name='friend_request_respond'),
    path('friends/<int:pk>/delete/', views.friendship_delete, name='friendship_delete'),
    path('challenge/<int:pk>/', views.challenge_view, name='challenge'),
    path('api/leaderboard/', api_views.api_leaderboard, name='api_leaderboard'),
    path('api/campus-war/', api_views.api_campus_war, name='api_campus_war'),
    path('api/universities/', api_views.api_universities, name='api_universities'),
    path('api/campus/', api_views.api_choose_campus, name='api_choose_campus'),
    path('api/friends/', api_views.api_friends, name='api_friends'),
    path('api/friends/request/', api_views.api_friend_request, name='api_friend_request'),
    path('api/friends/<int:pk>/respond/', api_views.api_friend_respond, name='api_friend_respond'),
    path('api/friends/<int:pk>/delete/', api_views.api_friend_delete, name='api_friend_delete'),
]
