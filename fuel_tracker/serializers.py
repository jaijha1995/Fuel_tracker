from rest_framework import serializers
from fuel_tracker.models import FuelStation


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(required=True)
    finish = serializers.CharField(required=True)
    max_range = serializers.FloatField(required=False, default=500.0)
    mpg = serializers.FloatField(required=False, default=10.0)


class FuelStopSerializer(serializers.Serializer):
    stop_number = serializers.IntegerField()
    opis_id = serializers.IntegerField()
    truckstop_name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    retail_price = serializers.FloatField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    distance_along_route_miles = serializers.FloatField()
    distance_from_previous_stop_miles = serializers.FloatField()
    gallons_filled = serializers.FloatField()
    stop_cost = serializers.FloatField()


class RouteResponseSerializer(serializers.Serializer):
    start_location = serializers.DictField()
    finish_location = serializers.DictField()
    total_distance_miles = serializers.FloatField()
    total_duration = serializers.CharField()
    total_duration_seconds = serializers.FloatField()
    vehicle_range_miles = serializers.FloatField()
    fuel_efficiency_mpg = serializers.FloatField()
    total_stops = serializers.IntegerField()
    total_fuel_cost = serializers.FloatField()
    total_gallons_filled = serializers.FloatField()
    total_gallons_consumed = serializers.FloatField()
    average_price_per_gallon = serializers.FloatField()
    remaining_range_at_destination = serializers.FloatField()
    fuel_stops = FuelStopSerializer(many=True)
    route_geojson = serializers.DictField()


class FuelStationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FuelStation
        fields = [
            'id', 'opis_id', 'name', 'address', 'city',
            'state', 'rack_id', 'price', 'latitude', 'longitude'
        ]
