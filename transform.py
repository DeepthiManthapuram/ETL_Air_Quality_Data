

#transform.py


"""
Transform step for AtmosTrack Air Quality Monitoring ETL.

Reads all raw Open-Meteo Air Quality JSONs from data/raw/,
flattens hourly pollutant readings, creates derived features:

- AQI category based on PM2.5
- Severity Score (weighted pollutants)
- Risk classification
- Hour of the day

Outputs final CSV:
    data/staged/air_quality_transformed.csv
"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime
import pandas as pd


# ---------------------------
# Directory Setup
# ---------------------------
BASE_DIR = Path(__file__).resolve().parents[0]
RAW_DIR = BASE_DIR / "data" / "raw"
STAGED_DIR = BASE_DIR / "data" / "staged"
STAGED_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_CSV = STAGED_DIR / "air_quality_transformed.csv"


# ---------------------------------------------------------
# Helper: Flatten one raw JSON file into hourly rows
# ---------------------------------------------------------
def _flatten_city_json(path: Path, city_name: str) -> pd.DataFrame:
    """Convert Open-Meteo hourly JSON into tabular rows."""

    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    hourly = payload.get("hourly", {})

    times = hourly.get("time", [])

    pollutants = [
        "pm10",
        "pm2_5",
        "carbon_monoxide",
        "nitrogen_dioxide",
        "sulphur_dioxide",
        "ozone",
        "uv_index",
    ]

    rows = []
    for i, t in enumerate(times):
        row = {"city": city_name, "time": t}
        for p in pollutants:
            arr = hourly.get(p, [])
            row[p] = arr[i] if i < len(arr) else None
        rows.append(row)

    return pd.DataFrame(rows)


# ---------------------------------------------------------
# AQI Category based on PM2.5
# ---------------------------------------------------------
def _aqi_pm25_category(pm25):
    if pm25 is None or pd.isna(pm25):
        return "Unknown"
    v = float(pm25)
    if v <= 50:
        return "Good"
    elif v <= 100:
        return "Moderate"
    elif v <= 200:
        return "Unhealthy"
    elif v <= 300:
        return "Very Unhealthy"
    else:
        return "Hazardous"


# ---------------------------------------------------------
# Main Transform Function
# ---------------------------------------------------------
def transform_all_raw() -> str:
    """Transform all raw JSON files into a single flattened dataset."""

    raw_files = sorted(RAW_DIR.glob("*_raw_*.json"))
    if not raw_files:
        raise SystemExit("No raw JSON files found. Run extract.py first.")

    dfs = []

    for p in raw_files:
        # infer city name from filename prefix "<city>_raw_<timestamp>.json"
        city = p.name.split("_raw_")[0].replace("_", " ").title()
        print(f"🔁 Transforming {p.name} for city: {city}")

        df_city = _flatten_city_json(p, city)
        dfs.append(df_city)

    df = pd.concat(dfs, ignore_index=True)

    # -------------------------
    # Cleaning
    # -------------------------

    # Convert time
    df["time"] = pd.to_datetime(df["time"], errors="coerce")

    pollutant_cols = [
        "pm10",
        "pm2_5",
        "carbon_monoxide",
        "nitrogen_dioxide",
        "sulphur_dioxide",
        "ozone",
        "uv_index",
    ]

    # Convert pollutant values to numeric
    for col in pollutant_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Remove rows with all pollutant readings missing
    df = df.dropna(subset=pollutant_cols, how="all")

    # Drop rows where time is missing
    df = df.dropna(subset=["time"])

    # -------------------------
    # Feature Engineering
    # -------------------------

    # AQI category (PM2.5)
    df["aqi_pm25_category"] = df["pm2_5"].apply(_aqi_pm25_category)

    # Severity score
    df["severity_score"] = (
        df["pm2_5"].fillna(0) * 5
        + df["pm10"].fillna(0) * 3
        + df["nitrogen_dioxide"].fillna(0) * 4
        + df["sulphur_dioxide"].fillna(0) * 4
        + df["carbon_monoxide"].fillna(0) * 2
        + df["ozone"].fillna(0) * 3
    )

    # Risk classification
    def _risk_class(s):
        if pd.isna(s):
            return "Unknown"
        if s > 400:
            return "High Risk"
        elif s > 200:
            return "Moderate Risk"
        return "Low Risk"

    df["risk_class"] = df["severity_score"].apply(_risk_class)

    # Hour of day
    df["hour"] = df["time"].dt.hour

    # -------------------------
    # Save Output
    # -------------------------

    df = df.sort_values(["city", "time"]).reset_index(drop=True)
    df.to_csv(OUTPUT_CSV, index=False)

    print(f"✅ Transformed dataset saved to: {OUTPUT_CSV}")
    return str(OUTPUT_CSV)


# ---------------------------------------------------------
# CLI
# ---------------------------------------------------------
if __name__ == "__main__":
    transform_all_raw()

'''# transform.py
import json
from pathlib import Path
import pandas as pd
from datetime import datetime
from typing import List
 
BASE_DIR = Path(__file__).resolve().parents[0]
RAW_DIR = BASE_DIR / "data" / "raw"
STAGED_DIR = BASE_DIR / "data" / "staged"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
 
STAGED_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
 
def _flatten_weather_json(json_path: str) -> pd.DataFrame:
    """
    Convert Open-Meteo hourly JSON payload to a flat DataFrame:
    columns: time, temperature_2m, relativehumidity_2m, windspeed_10m
    """
    with open(json_path, "r") as f:
        payload = json.load(f)
 
    hourly = payload.get("hourly", {})
    # Expect arrays of equal length for 'time' and each metric
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    rh = hourly.get("relativehumidity_2m", [])
    wind = hourly.get("windspeed_10m", [])
 
    rows = []
    for i, t in enumerate(times):
        rows.append({
            "time": t,
            "temperature_2m": temps[i] if i < len(temps) else None,
            "relativehumidity_2m": rh[i] if i < len(rh) else None,
            "windspeed_10m": wind[i] if i < len(wind) else None
        })
 
    df = pd.DataFrame(rows)
    return df
 
def transform_data(raw_json_paths: List[str]) -> str:
    """
    Read one or more raw JSONs, flatten, clean, feature-engineer, and save staged CSV.
    Returns staged CSV path.
    """
    dfs = []
    for p in raw_json_paths:
        print(f"🔁 Transforming {p} ...")
        df = _flatten_weather_json(p)
        dfs.append(df)
 
    if not dfs:
        raise ValueError("No raw JSON files provided to transform")
 
    df = pd.concat(dfs, ignore_index=True)
 
    # --- Basic cleaning ---
    # Ensure time column is datetime
    df["time"] = pd.to_datetime(df["time"])
    # Rename columns to consistent snake_case
    df = df.rename(columns={
        "temperature_2m": "temperature_c",
        "relativehumidity_2m": "relative_humidity",
        "windspeed_10m": "wind_speed_kmh"
    })
 
    # Convert units if needed (Open-Meteo returns m/s for wind by default? It might return km/h depending on params.)
    # We'll assume values are provided consistently; leave as-is but coerce to numeric.
    for col in ["temperature_c", "relative_humidity", "wind_speed_kmh"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
 
    # --- Feature engineering ---
    df["date"] = df["time"].dt.date
    df["hour"] = df["time"].dt.hour
    # temp category
    df["temp_category"] = pd.cut(df["temperature_c"],
                                 bins=[-100, 0, 10, 20, 30, 100],
                                 labels=["very_cold", "cold", "mild", "warm", "hot"])
    # feels_like proxy: temp adjusted by humidity (simple proxy)
    df["feels_like_c"] = df["temperature_c"] - (df["relative_humidity"] / 100) * 2
 
    # --- Drop rows with all NaNs for sensors ---
    df = df.dropna(subset=["temperature_c", "relative_humidity", "wind_speed_kmh"], how="all")
 
    staged_path = STAGED_DIR / f"weather_staged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    df.to_csv(staged_path, index=False)
    print(f"✅ Transformed data saved at: {staged_path}")
    return str(staged_path)
 
if __name__ == "__main__":
    # Convenience: transform the latest raw file
    raw_files = sorted([str(p) for p in RAW_DIR.glob("weather_*.json")])
    if not raw_files:
        raise SystemExit("No raw weather JSON files found. Run extract.py first.")
    transform_data([raw_files[-1]])'''