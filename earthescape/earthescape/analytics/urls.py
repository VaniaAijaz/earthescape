
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    path('analytics/', views.data_analytics, name='data_analytics'),

    path('prediction/', views.temperature_prediction, name='temperature_prediction'),

    path('alerts/', views.climate_alerts, name='climate_alerts'),

    path('feedback/', views.feedback_support, name='feedback_support'),

    path('manage-feedback/', views.manage_feedback, name='manage_feedback'),

    path('manage-feedback/delete/<str:feedback_id>/', views.delete_feedback, name='delete_feedback'),
]