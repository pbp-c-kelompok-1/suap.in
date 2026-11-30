from django.urls import path
from . import views, api_views

app_name = 'authentication'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('verify-otp/', views.verify_otp_view, name='verify_otp'),
    path('reset-password/', views.reset_password_view, name='reset_password'),
    path('password-changed/', views.password_changed_view, name='password_changed'),
    path('profile/<str:username>/', views.profile_view, name='profile'),
    path('api/login/', api_views.api_login, name='api_login'),
    path('api/register/', api_views.api_register, name='api_register'),
    path('api/logout/', api_views.api_logout, name='api_logout'),
    path('api/profile/', api_views.api_profile, name='api_profile_me'),
    path('api/profile/<str:username>/', api_views.api_profile, name='api_profile'),
]
