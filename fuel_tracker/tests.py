from django.test import TestCase, Client
from django.urls import reverse
from rest_framework import status

from fuel_tracker.models import FuelStation
from fuel_tracker.services.geocoding import (
    geocode_location,
    parse_coordinates_input,
    haversine_distance
)
from fuel_tracker.services.routing import fetch_route, generate_fallback_route, format_duration
from fuel_tracker.services.optimizer import (
    optimize_fuel_stops,
    compute_route_cumulative_distances
)


class FuelTrackerTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        FuelStation.objects.create(
            opis_id=101,
            name="Ohio Turnpikes Fuel Hub",
            address="Exit 110 I-80",
            city="Sandusky",
            state="OH",
            price=2.95,
            latitude=41.4489,
            longitude=-82.7079
        )
        FuelStation.objects.create(
            opis_id=102,
            name="Midwest Oasis Travel Center",
            address="I-80 Exit 292",
            city="Davenport",
            state="IA",
            price=2.85,
            latitude=41.5236,
            longitude=-90.5776
        )
        FuelStation.objects.create(
            opis_id=103,
            name="Nebraska Plains Fuel Stop",
            address="I-80 Exit 222",
            city="Grand Island",
            state="NE",
            price=2.79,
            latitude=40.9264,
            longitude=-98.3420
        )
        FuelStation.objects.create(
            opis_id=104,
            name="Rocky Mountain Fuel Center",
            address="I-80 Exit 359",
            city="Cheyenne",
            state="WY",
            price=3.10,
            latitude=41.1399,
            longitude=-104.8202
        )
        FuelStation.objects.create(
            opis_id=105,
            name="Utah Great Basin Fuel Depot",
            address="I-80 Exit 115",
            city="Salt Lake City",
            state="UT",
            price=3.20,
            latitude=40.7608,
            longitude=-111.8910
        )
        FuelStation.objects.create(
            opis_id=106,
            name="Nevada High Desert Fuel Stop",
            address="I-15 Exit 45",
            city="Las Vegas",
            state="NV",
            price=3.45,
            latitude=36.1699,
            longitude=-115.1398
        )

    def test_fuel_station_model_str(self):
        station = FuelStation.objects.get(opis_id=101)
        self.assertIn("Ohio Turnpikes", str(station))
        self.assertIn("$2.950", str(station))

    def test_geocoding_coordinates_input(self):
        coords = parse_coordinates_input("34.0522, -118.2437")
        self.assertIsNotNone(coords)
        self.assertAlmostEqual(coords[0], 34.0522, places=3)
        self.assertAlmostEqual(coords[1], -118.2437, places=3)

    def test_geocoding_city_name(self):
        lat, lon = geocode_location("New York, NY")
        self.assertAlmostEqual(lat, 40.7127, places=2)
        self.assertAlmostEqual(lon, -74.0059, places=2)

    def test_haversine_distance(self):
        dist = haversine_distance(40.7128, -74.0060, 34.0522, -118.2437)
        self.assertGreater(dist, 2400)
        self.assertLess(dist, 2500)

    def test_routing_fallback_and_formatting(self):
        route = generate_fallback_route(40.7128, -74.0060, 34.0522, -118.2437)
        self.assertIn("distance_miles", route)
        self.assertGreater(route["distance_miles"], 2500)
        self.assertEqual(len(route["coordinates"]), 60)
        self.assertIn("duration_formatted", route)

    def test_optimizer_short_trip_no_stops(self):
        coords = [[-74.0, 40.7], [-75.0, 40.0], [-76.0, 39.5]]
        result = optimize_fuel_stops(total_distance_miles=200.0, coordinates=coords, max_range=500.0, mpg=10.0)
        self.assertEqual(result["total_stops"], 0)
        self.assertEqual(result["total_fuel_cost"], 0.0)
        self.assertEqual(result["total_gallons_consumed"], 20.0)
        self.assertEqual(result["remaining_range_at_destination"], 300.0)

    def test_optimizer_cross_country_trip(self):
        route = generate_fallback_route(40.7128, -74.0060, 34.0522, -118.2437, num_points=100)
        result = optimize_fuel_stops(
            total_distance_miles=route["distance_miles"],
            coordinates=route["coordinates"],
            max_range=500.0,
            mpg=10.0
        )
        self.assertGreaterEqual(result["total_stops"], 4)
        self.assertLessEqual(result["total_stops"], 8)
        self.assertGreater(result["total_fuel_cost"], 0.0)
        self.assertGreater(result["total_gallons_consumed"], 200.0)

        prev_pos = 0.0
        for stop in result["stops"]:
            leg = stop["distance_along_route_miles"] - prev_pos
            self.assertLessEqual(leg, 500.0)
            prev_pos = stop["distance_along_route_miles"]

    def test_api_health_check(self):
        response = self.client.get(reverse('fuel_tracker:health_check'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "healthy")

    def test_api_stations_list(self):
        response = self.client.get(reverse('fuel_tracker:station_list') + '?state=OH')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_api_route_optimizer_get(self):
        response = self.client.get(reverse('fuel_tracker:route_optimizer'), {
            'start': 'New York, NY',
            'finish': 'Los Angeles, CA'
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('total_distance_miles', response.data)
        self.assertIn('total_fuel_cost', response.data)
        self.assertIn('fuel_stops', response.data)
        self.assertIn('route_geojson', response.data)

    def test_api_route_optimizer_post(self):
        response = self.client.post(
            reverse('fuel_tracker:route_optimizer'),
            data={'start': 'Chicago, IL', 'finish': 'Dallas, TX'},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('total_distance_miles', response.data)

    def test_api_invalid_request(self):
        response = self.client.get(reverse('fuel_tracker:route_optimizer'))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
