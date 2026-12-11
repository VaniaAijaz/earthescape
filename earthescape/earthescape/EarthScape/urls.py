from django.contrib import admin
from django.urls import path, include
from analytics import views as analytics_views
from django.views.generic import TemplateView

urlpatterns = [
    path('', TemplateView.as_view(template_name='landing.html'), name='landing'),

    path('admin/', analytics_views.admin_dashboard, name='admin_dashboard'),

    path('django-admin/', admin.site.urls),

    path('accounts/', include('accounts.urls')),

    path('upload/', include('climate_data.urls')),

    path('dashboard/', include('analytics.urls')),

    path('user/dashboard/', analytics_views.user_dashboard, name='user_dashboard'),
    path('user/dashboard/prediction/', analytics_views.user_prediction, name='user_prediction'),
]