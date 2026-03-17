from django.urls import path

from . import views

app_name = "analyzer"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("upload/", views.upload_csv, name="upload_csv"),
    path("api/charts/", views.api_charts, name="api_charts"),
    path("uploads/", views.upload_history, name="upload_history"),
]

