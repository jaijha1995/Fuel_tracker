import csv
import hashlib
import os
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand

from fuel_tracker.models import FuelStation
from fuel_tracker.services.geocoding import (
    US_STATE_COORDINATES,
    KNOWN_CITIES
)


class Command(BaseCommand):
    help = "Loads fuel stations directly from fuel-prices-for-be-assessment.csv into database"

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            default=None,
            help='Path to fuel-prices-for-be-assessment.csv file'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing stations before importing'
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of rows to import (optional)'
        )

    def handle(self, *args, **options):
        csv_path = options['file']
        if not csv_path:
            csv_path = settings.BASE_DIR / 'fuel-prices-for-be-assessment.csv'
        else:
            csv_path = Path(csv_path)

        if not os.path.exists(csv_path):
            self.stderr.write(self.style.ERROR(f"CSV file not found at: {csv_path}"))
            return

        if options['clear']:
            FuelStation.objects.all().delete()

        city_coord_cache = {}

        def get_coordinates_for_city_state(city: str, state: str, address: str) -> tuple:
            norm_city = city.strip().upper()
            norm_state = state.strip().upper()
            cache_key = (norm_city, norm_state)

            if cache_key in city_coord_cache:
                base_lat, base_lon = city_coord_cache[cache_key]
            elif cache_key in KNOWN_CITIES:
                base_lat, base_lon = KNOWN_CITIES[cache_key]
                city_coord_cache[cache_key] = (base_lat, base_lon)
            elif norm_state in US_STATE_COORDINATES:
                st_lat, st_lon = US_STATE_COORDINATES[norm_state]
                city_hash = int(hashlib.md5(norm_city.encode('utf-8')).hexdigest()[:6], 16)
                offset_lat = ((city_hash % 200) - 100) / 200.0 * 1.8
                offset_lon = (((city_hash >> 8) % 200) - 100) / 200.0 * 2.5
                base_lat, base_lon = st_lat + offset_lat, st_lon + offset_lon
                city_coord_cache[cache_key] = (base_lat, base_lon)
            else:
                base_lat, base_lon = (39.8283, -98.5795)
                city_coord_cache[cache_key] = (base_lat, base_lon)

            addr_hash = int(hashlib.md5(address.encode('utf-8')).hexdigest()[:4], 16)
            jitter_lat = ((addr_hash % 100) - 50) / 100.0 * 0.04
            jitter_lon = (((addr_hash >> 4) % 100) - 50) / 100.0 * 0.04

            return round(base_lat + jitter_lat, 6), round(base_lon + jitter_lon, 6)

        stations_to_create = []
        count = 0
        limit = options.get('limit')

        with open(csv_path, mode='r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    opis_id_raw = row.get('OPIS Truckstop ID') or '0'
                    opis_id = int(opis_id_raw) if opis_id_raw.isdigit() else 0
                    name = (row.get('Truckstop Name') or 'Fuel Station').strip()
                    address = (row.get('Address') or '').strip()
                    city = (row.get('City') or '').strip()
                    state = (row.get('State') or '').strip()
                    rack_id_raw = row.get('Rack ID') or ''
                    rack_id = int(rack_id_raw) if rack_id_raw.isdigit() else None
                    price_raw = row.get('Retail Price') or '3.0'
                    price = float(price_raw)

                    lat, lon = get_coordinates_for_city_state(city, state, address)

                    station = FuelStation(
                        opis_id=opis_id,
                        name=name,
                        address=address,
                        city=city,
                        state=state,
                        rack_id=rack_id,
                        price=price,
                        latitude=lat,
                        longitude=lon
                    )
                    stations_to_create.append(station)
                    count += 1

                    if limit and count >= limit:
                        break

                    if len(stations_to_create) >= 2000:
                        FuelStation.objects.bulk_create(stations_to_create)
                        stations_to_create = []

                except Exception:
                    continue

        if stations_to_create:
            FuelStation.objects.bulk_create(stations_to_create)

        total_db = FuelStation.objects.count()
        self.stdout.write(self.style.SUCCESS(f"Loaded {count} stations. Total in DB: {total_db}"))
