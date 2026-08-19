# ⛽ Fuel Route Optimizer - Django Backend & Interactive Map

A high-performance Django REST API and Leaflet.js interactive map application that calculates the optimal driving route between any two USA locations, finds the most cost-effective fuel stops along the highway corridor from the **`fuel-prices-for-be-assessment.csv`** dataset, and computes total fuel expenditure based on a **500-mile vehicle range** and **10 MPG fuel economy**.

---

## 🌟 Features

- **Single Source of Truth**: Powered entirely by the provided `fuel-prices-for-be-assessment.csv` dataset (8,150+ US truck stop locations and live retail fuel prices).
- **Fast OSRM Highway Routing**: Fetches realistic road geometries, exact driving distances, and travel durations via OpenStreetMap OSRM with automatic fallback.
- **Smart Fuel Cost Optimization**:
  - Max vehicle range: **500 miles** (50-gallon tank).
  - Fuel economy: **10 Miles Per Gallon (MPG)**.
  - Truck starts with a full tank.
  - Corridor scanning algorithm searches candidate stations within 15 miles of highway polyline.
  - Greedy forward lookahead selects the **cheapest fuel station** in the reachable window (~300–480 miles) to minimize total fuel costs.
- **RESTful API**: Supports both `GET` and `POST` queries accepting city names (e.g. `New York, NY` to `Los Angeles, CA`) or direct coordinates (`40.7128,-74.0060`).
- **Interactive UI**: Dark-mode glassmorphic Leaflet map with route polyline, start/finish pins, numbered fuel stops with detailed popups, financial summary cards, and quick presets.

---

## 🚀 Quickstart Guide

### 1. Run Migrations
```bash
python manage.py migrate
```

### 2. Ingest Fuel Data from CSV
```bash
python manage.py load_fuel_data
```

### 3. Run Unit Tests
```bash
python manage.py test fuel_tracker
```

### 4. Start Development Server
```bash
python manage.py runserver
```
Visit the interactive map UI at: **`http://127.0.0.1:8000/`**

---

## 🐘 PostgreSQL / PostGIS Database Setup

You can run with SQLite (default) or connect to **PostgreSQL / PostGIS**:

### Option A: Using Docker (Recommended for quick PostGIS)
```bash
# Start PostGIS 16 container with 1 command
docker compose up -d
```

### Option B: Local PostgreSQL Installation
1. Open PostgreSQL prompt (`psql -U postgres`):
```sql
CREATE DATABASE fuel_tracker_db;
\c fuel_tracker_db;
CREATE EXTENSION postgis;
```

2. Install PostgreSQL python driver:
```bash
pip install psycopg2-binary
```

3. Set your environment variables in PowerShell:
```powershell
$env:DB_ENGINE="django.db.backends.postgresql"   # or "django.contrib.gis.db.backends.postgis"
$env:DB_NAME="fuel_tracker_db"
$env:DB_USER="postgres"
$env:DB_PASSWORD="your_password"
$env:DB_HOST="localhost"
$env:DB_PORT="5432"
```

4. Run migrations and load fuel data into PostgreSQL:
```bash
python manage.py migrate
python manage.py load_fuel_data
```

---

## 📡 API Reference

### `GET /api/route/`
**Query Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start` | String / Coords | Yes | Starting point (e.g., `New York, NY` or `40.7128,-74.0060`) |
| `finish` | String / Coords | Yes | Destination point (e.g., `Los Angeles, CA` or `34.0522,-118.2437`) |
| `max_range` | Float | No | Max vehicle range in miles (Default: `500.0`) |
| `mpg` | Float | No | Fuel economy in MPG (Default: `10.0`) |

**Example Request:**
```bash
curl -X GET "http://127.0.0.1:8000/api/route/?start=New+York,+NY&finish=Los+Angeles,+CA"
```

**Example Response:**
```json
{
  "start_location": {
    "query": "New York, NY",
    "latitude": 40.712776,
    "longitude": -74.005974
  },
  "finish_location": {
    "query": "Los Angeles, CA",
    "latitude": 34.052235,
    "longitude": -118.243683
  },
  "total_distance_miles": 2789.4,
  "total_duration": "41 hrs 22 mins",
  "total_duration_seconds": 148920.0,
  "vehicle_range_miles": 500.0,
  "fuel_efficiency_mpg": 10.0,
  "total_stops": 6,
  "total_fuel_cost": 765.42,
  "total_gallons_filled": 254.8,
  "total_gallons_consumed": 278.94,
  "average_price_per_gallon": 3.004,
  "remaining_range_at_destination": 258.6,
  "fuel_stops": [
    {
      "stop_number": 1,
      "opis_id": 105,
      "truckstop_name": "TA SAGINAW I 75 TRAVEL CENTER",
      "address": "I-75, EXIT 144-B",
      "city": "Bridgeport",
      "state": "MI",
      "retail_price": 2.899,
      "latitude": 43.357527,
      "longitude": -83.879415,
      "distance_along_route_miles": 420.5,
      "distance_from_previous_stop_miles": 420.5,
      "gallons_filled": 42.05,
      "stop_cost": 121.90
    }
  ],
  "route_geojson": {
    "type": "Feature",
    "properties": {
      "distance_miles": 2789.4,
      "duration": "41 hrs 22 mins"
    },
    "geometry": {
      "type": "LineString",
      "coordinates": [[-74.005974, 40.712776], ...]
    }
  }
}
```

---

## 🧪 Postman Collection
Import `postman_collection.json` into Postman to execute pre-configured test requests.
