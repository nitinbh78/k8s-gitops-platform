from django.urls import include, path

from jobs import views

urlpatterns = [
    path("healthz", views.healthz),
    path("readyz", views.readyz),
    path("api/jobs", views.create_job),
    path("api/jobs/<str:job_id>", views.job_status),
    path("", include("django_prometheus.urls")),  # exposes /metrics
]
