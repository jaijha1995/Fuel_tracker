import logging
import re
import urllib.parse
import urllib.request
import json
import time

logger = logging.getLogger(__name__)

US_STATE_COORDINATES = {
    'AL': (32.806671, -86.791130), 'AK': (61.370716, -152.404419), 'AZ': (33.729759, -111.431221),
    'AR': (34.969704, -92.373123), 'CA': (36.116203, -119.681564), 'CO': (39.059811, -105.311104),
    'CT': (41.597782, -72.755371), 'DE': (39.318523, -75.507141), 'FL': (27.766279, -81.686783),
    'GA': (33.040619, -83.643074), 'HI': (21.094318, -157.498337), 'ID': (44.240459, -114.478828),
    'IL': (40.349457, -88.986137), 'IN': (39.849426, -86.258278), 'IA': (42.011539, -93.210526),
    'KS': (38.526600, -96.726486), 'KY': (37.668140, -84.670067), 'LA': (31.169546, -91.867805),
    'ME': (44.693947, -69.381927), 'MD': (39.063946, -76.802101), 'MA': (42.230171, -71.530106),
    'MI': (43.326618, -84.536095), 'MN': (45.694454, -93.900192), 'MS': (32.741646, -89.678696),
    'MO': (38.456085, -92.288368), 'MT': (46.921925, -110.454353), 'NE': (41.125370, -98.268082),
    'NV': (38.313515, -117.055374), 'NH': (43.452492, -71.563896), 'NJ': (40.298904, -74.521011),
    'NM': (34.840515, -106.248482), 'NY': (42.165726, -74.948051), 'NC': (35.630066, -79.806419),
    'ND': (47.528912, -99.784012), 'OH': (40.388783, -82.764915), 'OK': (35.565342, -96.928917),
    'OR': (44.572021, -122.070938), 'PA': (40.590752, -77.209755), 'RI': (41.680893, -71.511780),
    'SC': (33.856892, -80.945007), 'SD': (44.299782, -99.438828), 'TN': (35.747845, -86.692345),
    'TX': (31.054487, -97.563461), 'UT': (40.150032, -111.862434), 'VT': (44.045876, -72.710686),
    'VA': (37.769337, -78.169968), 'WA': (47.400902, -121.490494), 'WV': (38.491226, -80.954453),
    'WI': (44.268543, -89.616508), 'WY': (42.755966, -107.302490), 'DC': (38.907192, -77.036871),
}

KNOWN_CITIES = {
    ('NEW YORK', 'NY'): (40.712776, -74.005974),
    ('LOS ANGELES', 'CA'): (34.052235, -118.243683),
    ('CHICAGO', 'IL'): (41.878113, -87.629799),
    ('HOUSTON', 'TX'): (29.760427, -95.369804),
    ('PHOENIX', 'AZ'): (33.448376, -112.074036),
    ('PHILADELPHIA', 'PA'): (39.952583, -75.165222),
    ('SAN ANTONIO', 'TX'): (29.424122, -98.493629),
    ('SAN DIEGO', 'CA'): (32.715736, -117.161087),
    ('DALLAS', 'TX'): (32.776665, -96.796989),
    ('SAN JOSE', 'CA'): (37.338207, -121.886330),
    ('AUSTIN', 'TX'): (30.267153, -97.743057),
    ('JACKSONVILLE', 'FL'): (30.332184, -81.655651),
    ('FORT WORTH', 'TX'): (32.755489, -97.330765),
    ('COLUMBUS', 'OH'): (39.961178, -82.998795),
    ('INDIANAPOLIS', 'IN'): (39.768403, -86.158066),
    ('CHARLOTTE', 'NC'): (35.227085, -80.843124),
    ('SAN FRANCISCO', 'CA'): (37.774929, -122.419418),
    ('SEATTLE', 'WA'): (47.606209, -122.332069),
    ('DENVER', 'CO'): (39.739236, -104.990250),
    ('WASHINGTON', 'DC'): (38.907192, -77.036871),
    ('BOSTON', 'MA'): (42.360081, -71.058884),
    ('EL PASO', 'TX'): (31.761877, -106.485023),
    ('NASHVILLE', 'TN'): (36.162663, -86.781601),
    ('DETROIT', 'MI'): (42.331429, -83.045753),
    ('OKLAHOMA CITY', 'OK'): (35.467560, -97.516426),
    ('PORTLAND', 'OR'): (45.515232, -122.678385),
    ('LAS VEGAS', 'NV'): (36.169941, -115.139832),
    ('MEMPHIS', 'TN'): (35.149532, -90.048981),
    ('LOUISVILLE', 'KY'): (38.252666, -85.758456),
    ('BALTIMORE', 'MD'): (39.290386, -76.612190),
    ('MILWAUKEE', 'WI'): (43.038902, -87.906471),
    ('ALBUQUERQUE', 'NM'): (35.084385, -106.650421),
    ('TUCSON', 'AZ'): (32.222607, -110.974709),
    ('FRESNO', 'CA'): (36.746841, -119.772591),
    ('SACRAMENTO', 'CA'): (38.581572, -121.494400),
    ('KANSAS CITY', 'MO'): (39.099728, -94.578568),
    ('MESA', 'AZ'): (33.415184, -111.831474),
    ('ATLANTA', 'GA'): (33.748997, -84.387985),
    ('OMAHA', 'NE'): (41.256538, -95.934502),
    ('COLORADO SPRINGS', 'CO'): (38.833881, -104.821365),
    ('RALEIGH', 'NC'): (35.779590, -78.638176),
    ('MIAMI', 'FL'): (25.761681, -80.191788),
    ('LONG BEACH', 'CA'): (33.770050, -118.193741),
    ('VIRGINIA BEACH', 'VA'): (36.852926, -75.977985),
    ('OAKLAND', 'CA'): (37.804363, -122.271111),
    ('MINNEAPOLIS', 'MN'): (44.977753, -93.265011),
    ('TULSA', 'OK'): (36.153980, -95.992775),
    ('TAMPA', 'FL'): (27.950575, -82.457176),
    ('ARLINGTON', 'TX'): (32.735687, -97.108063),
    ('NEW ORLEANS', 'LA'): (29.951065, -90.071533),
    ('WICHITA', 'KS'): (37.687176, -97.330053),
    ('CLEVELAND', 'OH'): (41.499321, -81.694361),
    ('BAKERSFIELD', 'CA'): (35.373291, -119.018715),
    ('AURORA', 'CO'): (39.729431, -104.831917),
    ('ANAHEIM', 'CA'): (33.836594, -117.914301),
    ('HONOLULU', 'HI'): (21.306944, -157.858337),
    ('SANTA ANA', 'CA'): (33.745472, -117.867653),
    ('RIVERSIDE', 'CA'): (33.980602, -117.375496),
    ('CORPUS CHRISTI', 'TX'): (27.800583, -97.396378),
    ('LEXINGTON', 'KY'): (38.040585, -84.503716),
    ('STOCKTON', 'CA'): (37.957702, -121.290780),
    ('ST. LOUIS', 'MO'): (38.627003, -90.199402),
    ('SAINT LOUIS', 'MO'): (38.627003, -90.199402),
    ('CINCINNATI', 'OH'): (39.103119, -84.512016),
    ('PITTSBURGH', 'PA'): (40.440624, -79.995888),
    ('GREENSBORO', 'NC'): (36.072635, -79.791977),
    ('ANCHORAGE', 'AK'): (61.218056, -149.900284),
    ('PLANO', 'TX'): (33.019844, -96.698883),
    ('LINCOLN', 'NE'): (40.813618, -96.702599),
    ('ORLANDO', 'FL'): (28.538336, -81.379234),
    ('IRVINE', 'CA'): (33.684566, -117.826508),
    ('NEWARK', 'NJ'): (40.735657, -74.172367),
    ('TOLEDO', 'OH'): (41.652805, -83.537865),
    ('DURHAM', 'NC'): (35.994034, -78.898621),
    ('CHULA VISTA', 'CA'): (32.640053, -117.084198),
    ('FORT WAYNE', 'IN'): (41.079273, -85.139351),
    ('JERSEY CITY', 'NJ'): (40.717754, -74.043144),
    ('ST. PETERSBURG', 'FL'): (27.767601, -82.640297),
    ('LAREDO', 'TX'): (27.530567, -99.480324),
    ('MADISON', 'WI'): (43.073051, -89.401230),
    ('CHANDLER', 'AZ'): (33.306160, -111.841250),
    ('BUFFALO', 'NY'): (42.886448, -78.878372),
    ('LUBBOCK', 'TX'): (33.577862, -101.855164),
    ('SCOTTSDALE', 'AZ'): (33.494171, -111.926052),
    ('RENO', 'NV'): (39.529633, -119.813805),
    ('GLENDALE', 'AZ'): (33.538652, -112.185987),
    ('GILBERT', 'AZ'): (33.352825, -111.789024),
    ('WINSTON-SALEM', 'NC'): (36.099861, -80.244217),
    ('NORTH LAS VEGAS', 'NV'): (36.198859, -115.117501),
    ('NORFOLK', 'VA'): (36.850769, -76.285873),
    ('CHESAPEAKE', 'VA'): (36.768209, -76.287493),
    ('GARLAND', 'TX'): (32.912624, -96.638885),
    ('IRVING', 'TX'): (32.814018, -96.948891),
    ('HIALEAH', 'FL'): (25.857597, -80.278107),
    ('FREMONT', 'CA'): (37.548271, -121.988571),
    ('BOISE', 'ID'): (43.615021, -116.202316),
    ('RICHMOND', 'VA'): (37.540726, -77.436050),
    ('BATON ROUGE', 'LA'): (30.451468, -91.187149),
    ('SPOKANE', 'WA'): (47.658779, -117.426048),
    ('DES MOINES', 'IA'): (41.586834, -93.624962),
    ('TACOMA', 'WA'): (47.252876, -122.444290),
    ('SAN BERNARDINO', 'CA'): (34.108345, -117.289764),
    ('MODESTO', 'CA'): (37.639095, -120.996877),
    ('FONTANA', 'CA'): (34.092232, -117.435051),
    ('SANTA CLARITA', 'CA'): (34.391663, -118.542587),
    ('BIRMINGHAM', 'AL'): (33.518589, -86.810356),
    ('OXNARD', 'CA'): (34.197506, -119.177055),
    ('FAYETTEVILLE', 'NC'): (35.052666, -78.878357),
    ('ROCHESTER', 'NY'): (43.156578, -77.608849),
    ('BIG CABIN', 'OK'): (36.536762, -95.219969),
    ('TOMAH', 'WI'): (43.984964, -90.504297),
    ('GILA BEND', 'AZ'): (32.947822, -112.716828),
    ('FORT SMITH', 'AR'): (35.385925, -94.398547),
    ('COLUMBIA', 'NJ'): (40.925934, -75.093229),
    ('MOUNT JACKSON', 'VA'): (38.749557, -78.643351),
    ('JARRELL', 'TX'): (30.825184, -97.606399),
    ('SHORTER', 'AL'): (32.395143, -85.940242),
    ('SEYMOUR', 'IN'): (38.959220, -85.890256),
    ('COUNCIL BLUFFS', 'IA'): (41.261944, -95.860833),
    ('STERLING', 'ND'): (46.820268, -100.281804),
    ('MONTROSE', 'CO'): (38.478320, -107.876174),
    ('LAUREL', 'DE'): (38.556223, -75.571038),
    ('NEW CASTLE', 'DE'): (39.662054, -75.566311),
    ('ELLENTON', 'FL'): (27.522260, -82.527042),
    ('DUMONT', 'CO'): (39.765819, -105.602224),
    ('CRAWFORDVILLE', 'GA'): (33.554019, -82.895982),
    ('BRIDGEPORT', 'MI'): (43.357527, -83.879415),
    ('AMARILLO', 'TX'): (35.221996, -101.831299),
    ('FLAGSTAFF', 'AZ'): (35.198284, -111.651302),
    ('BARSTOW', 'CA'): (34.895798, -117.017281),
    ('NEEDLES', 'CA'): (34.848061, -114.614131),
    ('GALLUP', 'NM'): (35.528079, -108.742584),
    ('TUCUMCARI', 'NM'): (35.171725, -103.724968),
    ('CLINTON', 'OK'): (35.515886, -98.968147),
    ('SPRINGFIELD', 'MO'): (37.208957, -93.292297),
    ('EFFINGHAM', 'IL'): (39.120042, -88.543381),
    ('TERRE HAUTE', 'IN'): (39.466703, -87.413909),
    ('WHEELING', 'WV'): (40.063962, -80.720915),
    ('ALLENTOWN', 'PA'): (40.608430, -75.490183),
    ('SCRANTON', 'PA'): (41.408969, -75.662412),
    ('HARRISBURG', 'PA'): (40.273191, -76.886701),
}

_GEOCODE_CACHE = {}


def parse_coordinates_input(value):
    if isinstance(value, (list, tuple)) and len(value) == 2:
        try:
            lat = float(value[0])
            lon = float(value[1])
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return (lat, lon)
        except (ValueError, TypeError):
            pass

    if isinstance(value, str):
        match = re.match(r'^\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*$', value)
        if match:
            try:
                lat = float(match.group(1))
                lon = float(match.group(2))
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    return (lat, lon)
            except ValueError:
                pass

    return None


def clean_location_string(query: str):
    return re.sub(r'\s+', ' ', query.strip().upper())


def geocode_location(query, timeout=4.0):
    if not query:
        raise ValueError("Location query cannot be empty")

    coords = parse_coordinates_input(query)
    if coords:
        return coords

    query_str = str(query).strip()
    norm_key = clean_location_string(query_str)

    if norm_key in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[norm_key]

    parts = [p.strip() for p in query_str.split(',') if p.strip()]
    if len(parts) >= 2:
        city_name = parts[0].upper()
        state_name = parts[1].split()[0].upper()
        if (city_name, state_name) in KNOWN_CITIES:
            coords = KNOWN_CITIES[(city_name, state_name)]
            _GEOCODE_CACHE[norm_key] = coords
            return coords

    if norm_key in US_STATE_COORDINATES:
        coords = US_STATE_COORDINATES[norm_key]
        _GEOCODE_CACHE[norm_key] = coords
        return coords

    try:
        encoded_query = urllib.parse.quote(query_str)
        url = f"https://nominatim.openstreetmap.org/search?format=json&q={encoded_query}&countrycodes=us,ca&limit=1"
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'FuelTrackerRouteOptimizer/1.0 (academic-assessment)'
            }
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode('utf-8'))
            if data and len(data) > 0:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                _GEOCODE_CACHE[norm_key] = (lat, lon)
                return (lat, lon)
    except Exception as e:
        logger.warning(f"Nominatim geocoding failed for '{query_str}': {e}")

    for state_code, state_coords in US_STATE_COORDINATES.items():
        if re.search(r'\b' + re.escape(state_code) + r'\b', norm_key):
            _GEOCODE_CACHE[norm_key] = state_coords
            return state_coords

    fallback = (39.8283, -98.5795)
    _GEOCODE_CACHE[norm_key] = fallback
    return fallback
