from django.urls import path
from . import views

urlpatterns = [
    path('', views.upload_climate_data, name='upload_climate_data'),
    path('records/', views.climate_records, name='climate_records'),
    path('import-sample/', views.import_sample_dataset, name='import_sample_dataset'),

    # Export Climate Data
    path('export/', views.export_climate_data, name='export_climate_data'),
]