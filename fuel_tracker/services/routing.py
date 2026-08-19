import json
import logging
import math
import urllib.request
import urllib.parse
from django.core.cache import cache

logger = logging.getLogger(__name__)

METERS_TO_MILES = 0.000621371
EARTH_RADIUS_MILES = 3958.8


def haversine_distance(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (math.sin(delta_phi / 2.0) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def format_duration(seconds):
    total_minutes = int(round(seconds / 60.0))
    hours = total_minutes // 60
    minutes = total_minutes % 60
    if hours > 0:
        return f"{hours} hr{'s' if hours != 1 else ''} {minutes} min{'s' if minutes != 1 else ''}"
    return f"{minutes} mins"


def generate_fallback_route(start_lat, start_lon, finish_lat, finish_lon, num_points=60):
    direct_dist = haversine_distance(start_lat, start_lon, finish_lat, finish_lon)
    road_distance = direct_dist * 1.15
    duration_seconds = (road_distance / 65.0) * 3600.0

    coordinates = []
    for i in range(num_points):
        fraction = i / float(num_points - 1)
        lat = start_lat + fraction * (finish_lat - start_lat)
        lon = start_lon + fraction * (finish_lon - start_lon)
        coordinates.append([round(lon, 6), round(lat, 6)])

    return {
        "distance_miles": round(road_distance, 2),
        "duration_seconds": round(duration_seconds, 1),
        "duration_formatted": format_duration(duration_seconds),
        "coordinates": coordinates,
        "geojson": {
            "type": "Feature",
            "properties": {
                "distance_miles": round(road_distance, 2),
                "duration": format_duration(duration_seconds),
                "source": "interpolator"
            },
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            }
        }
    }


def fetch_route(start_lat, start_lon, finish_lat, finish_lon, timeout=1.5):
    cache_key = f"osrm_route_{round(start_lat, 4)}_{round(start_lon, 4)}_{round(finish_lat, 4)}_{round(finish_lon, 4)}"
    cached_route = cache.get(cache_key)
    if cached_route:
        return cached_route

    osrm_url = (
        f"http://router.project-osrm.org/route/v1/driving/"
        f"{start_lon:.6f},{start_lat:.6f};{finish_lon:.6f},{finish_lat:.6f}"
        f"?overview=full&geometries=geojson"
    )

    try:
        req = urllib.request.Request(
            osrm_url,
            headers={'User-Agent': 'FuelTrackerRouteOptimizer/1.0'}
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode('utf-8'))
            if data.get('code') == 'Ok' and data.get('routes'):
                route = data['routes'][0]
                distance_meters = route['distance']
                duration_seconds = route['duration']
                coordinates = route['geometry']['coordinates']

                distance_miles = distance_meters * METERS_TO_MILES

                res = {
                    "distance_miles": round(distance_miles, 2),
                    "duration_seconds": round(duration_seconds, 1),
                    "duration_formatted": format_duration(duration_seconds),
                    "coordinates": coordinates,
                    "geojson": {
                        "type": "Feature",
                        "properties": {
                            "distance_miles": round(distance_miles, 2),
                            "duration": format_duration(duration_seconds),
                            "source": "osrm"
                        },
                        "geometry": {
                            "type": "LineString",
                            "coordinates": coordinates
                        }
                    }
                }
                cache.set(cache_key, res, timeout=86400)
                return res
    except Exception as e:
        logger.warning(f"OSRM routing request failed: {e}")

    res = generate_fallback_route(start_lat, start_lon, finish_lat, finish_lon)
    cache.set(cache_key, res, timeout=86400)
    return res
