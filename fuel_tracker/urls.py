from django.urls import path
from fuel_tracker.views import (
    HomeView,
    RouteOptimizerView,
    FuelStationListView,
    HealthCheckView
)

app_name = 'fuel_tracker'

urlpatterns = [
    path('', HomeView.as_view(), name='home'),
    path('api/route/', RouteOptimizerView.as_view(), name='route_optimizer'),
    path('api/stations/', FuelStationListView.as_view(), name='station_list'),
    path('api/health/', HealthCheckView.as_view(), name='health_check'),
]
