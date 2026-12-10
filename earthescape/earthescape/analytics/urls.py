
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    path('analytics/', views.data_analytics, name='data_analytics'),

    path('prediction/', views.temperature_prediction, name='temperature_prediction'),

    path('alerts/', views.climate_alerts, name='climate_alerts'),

    path('run-anomaly-detection/', views.run_anomaly_detection, name='run_anomaly_detection'),

    path('feedback/', views.feedback_support, name='feedback_support'),

    path('manage-feedback/', views.manage_feedback, name='manage_feedback'),

    path('manage-feedback/delete/<str:feedback_id>/', views.delete_feedback, name='delete_feedback'),

    path('manage-alerts/', views.manage_alerts, name='manage_alerts'),
    path('manage-alerts/delete/<str:alert_id>/', views.delete_alert, name='delete_alert'),
    path('alert-thresholds/', views.alert_thresholds, name='alert_thresholds'),
]
