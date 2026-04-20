from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

RAW_ZONE    = DATA_DIR / "raw"
CURATED_ZONE = DATA_DIR / "curated"
ENRICHED_ZONE = DATA_DIR / "enriched"

STATE_FILE = BASE_DIR / "state.json"
QUALITY_REPORT_DIR = BASE_DIR / "reports"

FIRMS_VIIRS_URL = (
    "https://firms.modaps.eosdis.nasa.gov/data/active_fire/"
    "suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Global_24h.csv"
)
FIRMS_MODIS_URL = (
    "https://firms.modaps.eosdis.nasa.gov/data/active_fire/"
    "modis-c6.1/csv/MODIS_C6_1_Global_24h.csv"
)

REQUEST_TIMEOUT_SECONDS = 30

LAT_MIN, LAT_MAX = -90.0, 90.0
LON_MIN, LON_MAX = -180.0, 180.0
FRP_MAX_PLAUSIBLE = 180_000.0
CONFIDENCE_VALID = {"low", "nominal", "high", "l", "n", "h"}

REGIONS: dict[str, dict] = {
    "north_america": {"lat": (15.0, 75.0),  "lon": (-170.0, -50.0)},
    "south_america": {"lat": (-60.0, 15.0), "lon": (-82.0,  -34.0)},
    "europe":        {"lat": (35.0, 72.0),  "lon": (-25.0,   45.0)},
    "africa":        {"lat": (-35.0, 38.0), "lon": (-18.0,   52.0)},
    "asia":          {"lat": (0.0,  78.0),  "lon": (45.0,   145.0)},
    "oceania":       {"lat": (-50.0, 10.0), "lon": (110.0,  180.0)},
}

MAJOR_CITIES: list[dict] = [
    {"name": "Los Angeles",   "lat": 34.052,  "lon": -118.244},
    {"name": "São Paulo",     "lat": -23.550, "lon":  -46.633},
    {"name": "London",        "lat": 51.507,  "lon":   -0.128},
    {"name": "Lagos",         "lat":  6.524,  "lon":    3.379},
    {"name": "Delhi",         "lat": 28.704,  "lon":   77.102},
    {"name": "Beijing",       "lat": 39.906,  "lon":  116.391},
    {"name": "Sydney",        "lat": -33.869, "lon":  151.209},
    {"name": "Moscow",        "lat": 55.751,  "lon":   37.618},
    {"name": "Cairo",         "lat": 30.033,  "lon":   31.233},
    {"name": "Buenos Aires",  "lat": -34.604, "lon":  -58.382},
]

HIGH_CONFIDENCE_THRESHOLD = "high"
PROXIMITY_ALERT_KM = 100.0
