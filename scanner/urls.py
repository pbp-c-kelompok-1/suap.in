from django.urls import path
from . import views, api_views

app_name = 'scanner'

urlpatterns = [
    path('', views.scan_view, name='scan'),
    path('result/', views.result_view, name='result'),
    path('save/', views.save_log_view, name='save_log'),
    path('log/', views.daily_log_view, name='daily_log'),
    path('log/delete/<int:log_id>/', views.delete_log_view, name='delete_log'),
    path('api/status/', views.api_scan_status, name='api_status'),
    path('api/scan/', api_views.api_scan_image, name='api_scan_image'),
    path('api/items/', api_views.api_food_items, name='api_food_items'),
    path('api/logs/', api_views.api_food_logs, name='api_food_logs'),
    path('api/logs/<int:log_id>/delete/', api_views.api_delete_log, name='api_delete_log'),
    path('api/logs/<int:log_id>/update/', api_views.api_update_log, name='api_update_log'),
    path('api/budget/', api_views.api_carbon_budget, name='api_carbon_budget'),
    path('api/save/', api_views.api_save_log, name='api_save_log'),
]
