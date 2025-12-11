

#extract.py

"""
Extract step for AtmosTrack Air Quality ETL (Open-Meteo Air Quality).

Saves raw JSON per city to: data/raw/<city>_raw_<timestamp>.json

Usage:
    python extract.py
    from extract import fetch_all_cities
    results = fetch_all_cities()
"""
from __future__ import annotations

import json
import os
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

# ---------------------------
# Config (override via .env)
# ---------------------------
BASE_DIR = Path(__file__).resolve().parents[0]
RAW_DIR = Path(os.getenv("RAW_DIR", BASE_DIR / "data" / "raw"))
RAW_DIR.mkdir(parents=True, exist_ok=True)

API_BASE = os.getenv("OPEN_METEO_AQ_BASE", "https://air-quality-api.open-meteo.com/v1/air-quality")

# Default cities & coords
CITIES = {
    "Delhi": (28.7041, 77.1025),
    "Mumbai": (19.0760, 72.8777),
    "Bengaluru": (12.9716, 77.5946),
    "Hyderabad": (17.3850, 78.4867),
    "Kolkata": (22.5726, 88.3639),
}

MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
TIMEOUT_SECONDS = int(os.getenv("TIMEOUT_SECONDS", "10"))
SLEEP_BETWEEN_CALLS = float(os.getenv("SLEEP_BETWEEN_CALLS", "0.5"))

# Logging (task requires logging of API errors)
logging.basicConfig(
    filename=os.getenv("EXTRACT_LOG", "extract_aq.log"),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


def _now_ts() -> str:
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def _save_raw(payload: object, city: str) -> str:
    ts = _now_ts()
    filename = f"{city.replace(' ', '_').lower()}_raw_{ts}.json"
    path = RAW_DIR / filename
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        # fallback to text file
        logging.exception("Failed to JSON-dump payload for %s: %s", city, e)
        path = RAW_DIR / f"{city.replace(' ', '_').lower()}_raw_{ts}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(repr(payload))
    return str(path.resolve())


def _fetch_city(city: str, lat: float, lon: float, max_retries: int = MAX_RETRIES) -> Dict[str, Optional[str]]:
    """
    Call Open-Meteo Air Quality hourly endpoint for one city with retry/backoff.
    Returns dict: {city, success (bool), raw_path or error}
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,ozone,sulphur_dioxide,uv_index"
    }

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            print(f"🔎 [{city}] Attempt {attempt} -> {API_BASE} params={params}")
            resp = requests.get(API_BASE, params=params, timeout=TIMEOUT_SECONDS)
            resp.raise_for_status()
            try:
                payload = resp.json()
            except ValueError:
                payload = {"raw_text": resp.text}

            path = _save_raw(payload, city)
            print(f"✅ [{city}] saved -> {path}")
            logging.info("Fetched %s successfully. Saved to %s", city, path)
            return {"city": city, "success": True, "raw_path": path, "error": None}

        except requests.RequestException as e:
            last_error = str(e)
            print(f"⚠️ [{city}] attempt {attempt} failed: {e}")
            logging.warning("Attempt %d failed for %s: %s", attempt, city, e)

        except Exception as e:
            last_error = str(e)
            print(f"⚠️ [{city}] unexpected error: {e}")
            logging.exception("Unexpected error for %s on attempt %d: %s", city, attempt, e)

        # exponential backoff
        if attempt < max_retries:
            backoff = 2 ** (attempt - 1)
            print(f"⏳ [{city}] retrying in {backoff}s ...")
            time.sleep(backoff)

    print(f"❌ [{city}] failed after {max_retries} attempts. Last error: {last_error}")
    logging.error("Failed to fetch %s after %d attempts. Last error: %s", city, max_retries, last_error)
    return {"city": city, "success": False, "raw_path": None, "error": last_error}


def fetch_all_cities(cities: Optional[dict] = None) -> List[Dict[str, Optional[str]]]:
    if cities is None:
        cities = CITIES
    results: List[Dict[str, Optional[str]]] = []
    for city, (lat, lon) in cities.items():
        res = _fetch_city(city, lat, lon)
        results.append(res)
        time.sleep(SLEEP_BETWEEN_CALLS)
    return results


if __name__ == "__main__":
    print("Starting AtmosTrack Open-Meteo AQ extraction")
    print("Cities:", list(CITIES.keys()))
    out = fetch_all_cities()
    print("Extraction finished. Summary:")
    for r in out:
        if r.get("success"):
            print(f" - {r['city']}: saved -> {r['raw_path']}")
        else:
            print(f" - {r['city']}: ERROR -> {r.get('error')}")



'''# extract.py
import json
from datetime import datetime
from pathlib import Path
import requests
from dotenv import load_dotenv
import os
 
load_dotenv()
 
BASE_DIR = Path(__file__).resolve().parents[0]
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
 
LAT = os.getenv("LAT", "17.3850")
LON = os.getenv("LON", "78.4867")
FORECAST_DAYS = int(os.getenv("FORECAST_DAYS", "1"))
 
def extract_weather_data(lat: str = LAT, lon: str = LON, days: int = FORECAST_DAYS):
    """
    Call Open-Meteo API and store raw JSON to data/raw/.
    Returns path to saved file.
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,relativehumidity_2m,windspeed_10m",
        "forecast_days": days,
        "timezone": "auto"
    }
 
    print(f"⏳ Requesting weather data for lat={lat}, lon={lon}, days={days} ...")
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
 
    filename = RAW_DIR / f"weather_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    filename.write_text(json.dumps(data, indent=2))
    print(f"✅ Extracted weather data and saved to: {filename}")
    return str(filename)
 
if __name__ == "__main__":
    extract_weather_data()
 '''