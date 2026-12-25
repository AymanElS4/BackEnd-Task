from django.urls import path

from .views import HealthCheckView, RoutePlanDetailView, RoutePlanView

urlpatterns = [
    path("route-plans/", RoutePlanView.as_view(), name="route-plans"),
    path(
        "route-plans/<int:plan_id>/",
        RoutePlanDetailView.as_view(),
        name="route-plan-detail",
    ),
    path("health/", HealthCheckView.as_view(), name="health"),
]
