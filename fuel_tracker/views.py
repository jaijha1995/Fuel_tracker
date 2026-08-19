import logging
import hashlib
from django.shortcuts import render
from django.views.generic import TemplateView
from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics

from fuel_tracker.models import FuelStation
from fuel_tracker.serializers import (
    RouteRequestSerializer,
    RouteResponseSerializer,
    FuelStationSerializer
)
from fuel_tracker.services.geocoding import geocode_location
from fuel_tracker.services.routing import fetch_route
from fuel_tracker.services.optimizer import optimize_fuel_stops

logger = logging.getLogger(__name__)


class HomeView(TemplateView):
    template_name = 'fuel_tracker/index.html'


class HealthCheckView(APIView):
    def get(self, request):
        station_count = FuelStation.objects.count()
        return Response({
            "status": "healthy",
            "service": "Fuel Route Optimizer API",
            "version": "1.0.0",
            "fuel_stations_loaded": station_count,
            "ready": station_count > 0
        }, status=status.HTTP_200_OK)


class FuelStationListView(generics.ListAPIView):
    serializer_class = FuelStationSerializer

    def get_queryset(self):
        qs = FuelStation.objects.all()
        state = self.request.query_params.get('state')
        city = self.request.query_params.get('city')
        max_price = self.request.query_params.get('max_price')

        if state:
            qs = qs.filter(state__iexact=state.strip())
        if city:
            qs = qs.filter(city__icontains=city.strip())
        if max_price:
            try:
                qs = qs.filter(price__lte=float(max_price))
            except ValueError:
                pass

        limit = self.request.query_params.get('limit', 50)
        try:
            limit = min(int(limit), 200)
        except ValueError:
            limit = 50

        return qs[:limit]


class RouteOptimizerView(APIView):
    def get(self, request):
        data = {
            'start': request.query_params.get('start'),
            'finish': request.query_params.get('finish'),
            'max_range': request.query_params.get('max_range', 500.0),
            'mpg': request.query_params.get('mpg', 10.0)
        }
        return self._process_route(data)

    def post(self, request):
        return self._process_route(request.data)

    def _process_route(self, raw_data):
        serializer = RouteRequestSerializer(data=raw_data)
        if not serializer.is_valid():
            return Response({
                "error": "Invalid input parameters",
                "details": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        start_query = serializer.validated_data['start']
        finish_query = serializer.validated_data['finish']
        max_range = serializer.validated_data.get('max_range', 500.0)
        mpg = serializer.validated_data.get('mpg', 10.0)

        cache_key = f"api_route_{hashlib.md5(f'{start_query}_{finish_query}_{max_range}_{mpg}'.lower().encode()).hexdigest()}"
        cached_result = cache.get(cache_key)
        if cached_result:
            return Response(cached_result, status=status.HTTP_200_OK)

        try:
            start_lat, start_lon = geocode_location(start_query)
            finish_lat, finish_lon = geocode_location(finish_query)
        except Exception as e:
            return Response({
                "error": "Failed to geocode location",
                "message": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            route_data = fetch_route(start_lat, start_lon, finish_lat, finish_lon)
        except Exception as e:
            logger.error(f"Routing error: {e}")
            return Response({
                "error": "Failed to compute driving route",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            opt_result = optimize_fuel_stops(
                total_distance_miles=route_data['distance_miles'],
                coordinates=route_data['coordinates'],
                max_range=max_range,
                mpg=mpg
            )
        except Exception as e:
            logger.error(f"Optimization error: {e}")
            return Response({
                "error": "Failed to optimize fuel stops",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        response_data = {
            "start_location": {
                "query": start_query,
                "latitude": round(start_lat, 6),
                "longitude": round(start_lon, 6)
            },
            "finish_location": {
                "query": finish_query,
                "latitude": round(finish_lat, 6),
                "longitude": round(finish_lon, 6)
            },
            "total_distance_miles": opt_result['trip_distance_miles'],
            "total_duration": route_data['duration_formatted'],
            "total_duration_seconds": route_data['duration_seconds'],
            "vehicle_range_miles": max_range,
            "fuel_efficiency_mpg": mpg,
            "total_stops": opt_result['total_stops'],
            "total_fuel_cost": opt_result['total_fuel_cost'],
            "total_gallons_filled": opt_result['total_gallons_filled'],
            "total_gallons_consumed": opt_result['total_gallons_consumed'],
            "average_price_per_gallon": opt_result['average_price_per_gallon'],
            "remaining_range_at_destination": opt_result['remaining_range_at_destination'],
            "fuel_stops": opt_result['stops'],
            "route_geojson": route_data['geojson']
        }

        cache.set(cache_key, response_data, timeout=86400)

        return Response(response_data, status=status.HTTP_200_OK)
