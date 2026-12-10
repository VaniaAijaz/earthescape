from django.urls import path
from . import views

urlpatterns = [
    path('login/',    views.login_view,           name='login'),
    path('logout/',   views.logout_view,          name='logout'),
    path('register/', views.register_view,        name='register'),

    path('users/',                        views.user_management,       name='user_management'),
    path('users/toggle/<int:user_id>/',   views.toggle_analyst_status, name='toggle_analyst_status'),
    path('users/delete/<int:user_id>/',   views.delete_analyst,        name='delete_analyst'),
    path('users/toggle-user/<int:user_id>/', views.toggle_user_status, name='toggle_user_status'),
    path('users/delete-user/<int:user_id>/', views.delete_user,       name='delete_user'),
    path('admin-login/',                  views.admin_login_view,      name='admin_login'),
]