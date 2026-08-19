import math
from typing import List, Dict, Any, Tuple
from collections import defaultdict

from fuel_tracker.models import FuelStation
from fuel_tracker.services.routing import haversine_distance

MAX_VEHICLE_RANGE_MILES = 500.0
MILES_PER_GALLON = 10.0
TANK_CAPACITY_GALLONS = 50.0
CORRIDOR_MAX_DISTANCE_MILES = 15.0

_SPATIAL_GRID = defaultdict(list)
_GRID_INITIALIZED = False
GRID_CELL_SIZE = 0.5


def _ensure_spatial_grid():
    global _SPATIAL_GRID, _GRID_INITIALIZED
    if _GRID_INITIALIZED and len(_SPATIAL_GRID) > 0:
        return

    _SPATIAL_GRID.clear()
    stations = FuelStation.objects.all().only(
        'id', 'opis_id', 'name', 'address', 'city', 'state', 'price', 'latitude', 'longitude'
    )
    for st in stations:
        cell_x = int(math.floor(st.longitude / GRID_CELL_SIZE))
        cell_y = int(math.floor(st.latitude / GRID_CELL_SIZE))
        _SPATIAL_GRID[(cell_x, cell_y)].append(st)

    if len(_SPATIAL_GRID) > 0:
        _GRID_INITIALIZED = True


def compute_route_cumulative_distances(coordinates: List[List[float]]) -> Tuple[List[float], float]:
    if not coordinates:
        return [0.0], 0.0

    cum_distances = [0.0]
    total_dist = 0.0

    for i in range(1, len(coordinates)):
        lon1, lat1 = coordinates[i - 1]
        lon2, lat2 = coordinates[i]
        segment_dist = haversine_distance(lat1, lon1, lat2, lon2)
        total_dist += segment_dist
        cum_distances.append(total_dist)

    return cum_distances, total_dist


def find_candidate_stations_along_route(
    coordinates: List[List[float]],
    cum_distances: List[float],
    corridor_miles: float = CORRIDOR_MAX_DISTANCE_MILES
) -> List[Dict[str, Any]]:
    if not coordinates:
        return []

    _ensure_spatial_grid()

    active_cells = set()
    for lon, lat in coordinates:
        cx = int(math.floor(lon / GRID_CELL_SIZE))
        cy = int(math.floor(lat / GRID_CELL_SIZE))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                active_cells.add((cx + dx, cy + dy))

    nearby_stations = []
    seen_ids = set()
    for cell in active_cells:
        for st in _SPATIAL_GRID.get(cell, []):
            if st.id not in seen_ids:
                seen_ids.add(st.id)
                nearby_stations.append(st)

    if not nearby_stations:
        lats = [c[1] for c in coordinates]
        lons = [c[0] for c in coordinates]
        padding = corridor_miles / 50.0
        nearby_stations = list(FuelStation.objects.filter(
            latitude__gte=min(lats) - padding,
            latitude__lte=max(lats) + padding,
            longitude__gte=min(lons) - padding,
            longitude__lte=max(lons) + padding
        ))

    step = max(1, len(coordinates) // 100)
    subsampled = [(coordinates[i][1], coordinates[i][0], cum_distances[i]) for i in range(0, len(coordinates), step)]
    if len(subsampled) == 0 or subsampled[-1][2] != cum_distances[-1]:
        subsampled.append((coordinates[-1][1], coordinates[-1][0], cum_distances[-1]))

    candidates = []
    for station in nearby_stations:
        st_lat, st_lon = station.latitude, station.longitude
        min_dist = float('inf')
        best_cum = 0.0

        for r_lat, r_lon, cum in subsampled:
            if abs(st_lat - r_lat) > 0.3 or abs(st_lon - r_lon) > 0.3:
                continue
            dist = haversine_distance(st_lat, st_lon, r_lat, r_lon)
            if dist < min_dist:
                min_dist = dist
                best_cum = cum

        if min_dist <= corridor_miles:
            candidates.append({
                'station': station,
                'cum_dist': best_cum,
                'dist_to_route': round(min_dist, 2),
                'price': station.price
            })

    candidates.sort(key=lambda x: x['cum_dist'])
    return candidates


def optimize_fuel_stops(
    total_distance_miles: float,
    coordinates: List[List[float]],
    max_range: float = MAX_VEHICLE_RANGE_MILES,
    mpg: float = MILES_PER_GALLON
) -> Dict[str, Any]:
    cum_distances, total_poly_dist = compute_route_cumulative_distances(coordinates)
    trip_distance = total_distance_miles if total_distance_miles > 0 else total_poly_dist

    if trip_distance <= max_range:
        total_gallons_consumed = trip_distance / mpg
        return {
            "total_stops": 0,
            "stops": [],
            "total_fuel_cost": 0.0,
            "total_gallons_filled": 0.0,
            "total_gallons_consumed": round(total_gallons_consumed, 2),
            "average_price_per_gallon": 0.0,
            "trip_distance_miles": round(trip_distance, 2),
            "remaining_range_at_destination": round(max_range - trip_distance, 1)
        }

    candidates = find_candidate_stations_along_route(coordinates, cum_distances)

    selected_stops = []
    current_pos = 0.0
    total_cost = 0.0
    total_gallons_filled = 0.0
    safety_buffer = 20.0

    stop_index = 1
    while current_pos + (max_range - safety_buffer) < trip_distance:
        reachable_limit = current_pos + max_range
        min_search_dist = current_pos + 250.0
        max_search_dist = current_pos + (max_range - safety_buffer)

        window_candidates = [
            c for c in candidates
            if min_search_dist <= c['cum_dist'] <= max_search_dist
        ]

        if not window_candidates:
            window_candidates = [
                c for c in candidates
                if (current_pos + 50.0) <= c['cum_dist'] <= reachable_limit
            ]

        if not window_candidates:
            backup = [c for c in candidates if current_pos < c['cum_dist'] <= reachable_limit]
            if backup:
                window_candidates = [max(backup, key=lambda x: x['cum_dist'])]

        if not window_candidates:
            est_stop_pos = min(current_pos + 450.0, trip_distance)
            gallons_to_fill = (est_stop_pos - current_pos) / mpg
            cost = gallons_to_fill * 3.25

            idx = min(len(coordinates)-1, int(len(coordinates) * (est_stop_pos / max(trip_distance, 1))))
            selected_stops.append({
                "stop_number": stop_index,
                "opis_id": 0,
                "truckstop_name": "Highway Fuel Stop",
                "address": "Interstate Service Corridor",
                "city": "Route Stop",
                "state": "US",
                "retail_price": 3.250,
                "latitude": round(coordinates[idx][1], 5),
                "longitude": round(coordinates[idx][0], 5),
                "distance_along_route_miles": round(est_stop_pos, 1),
                "distance_from_previous_stop_miles": round(est_stop_pos - current_pos, 1),
                "gallons_filled": round(gallons_to_fill, 2),
                "stop_cost": round(cost, 2)
            })
            total_cost += cost
            total_gallons_filled += gallons_to_fill
            current_pos = est_stop_pos
            stop_index += 1
            continue

        best_candidate = min(window_candidates, key=lambda x: x['price'])
        station = best_candidate['station']
        stop_dist = best_candidate['cum_dist']

        distance_driven = stop_dist - current_pos
        gallons_needed = distance_driven / mpg
        stop_cost = gallons_needed * station.price

        selected_stops.append({
            "stop_number": stop_index,
            "opis_id": station.opis_id,
            "truckstop_name": station.name,
            "address": station.address,
            "city": station.city,
            "state": station.state,
            "retail_price": round(station.price, 3),
            "latitude": round(station.latitude, 6),
            "longitude": round(station.longitude, 6),
            "distance_along_route_miles": round(stop_dist, 1),
            "distance_from_previous_stop_miles": round(distance_driven, 1),
            "gallons_filled": round(gallons_needed, 2),
            "stop_cost": round(stop_cost, 2)
        })

        total_cost += stop_cost
        total_gallons_filled += gallons_needed
        current_pos = stop_dist
        stop_index += 1

    final_leg_distance = trip_distance - current_pos
    final_fuel_consumed = final_leg_distance / mpg
    total_gallons_consumed = total_gallons_filled + final_fuel_consumed
    remaining_range = max_range - final_leg_distance
    avg_price = (total_cost / total_gallons_filled) if total_gallons_filled > 0 else 0.0

    return {
        "total_stops": len(selected_stops),
        "stops": selected_stops,
        "total_fuel_cost": round(total_cost, 2),
        "total_gallons_filled": round(total_gallons_filled, 2),
        "total_gallons_consumed": round(total_gallons_consumed, 2),
        "average_price_per_gallon": round(avg_price, 3),
        "trip_distance_miles": round(trip_distance, 2),
        "remaining_range_at_destination": round(remaining_range, 1)
    }
