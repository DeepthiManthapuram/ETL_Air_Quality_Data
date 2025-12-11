# run_pipeline.py

import time
import sys
from pathlib import Path

# Import ETL functions
from extract import fetch_all_cities
from transform import transform_all_raw
from load import create_table_if_not_exists, load_to_supabase
from etl_analysis import run_analysis

BASE_DIR = Path(__file__).resolve().parents[0]
RAW_DIR = BASE_DIR / "data" / "raw"
STAGED_DIR = BASE_DIR / "data" / "staged"


def run_full_pipeline():
    print("\n==============================")
    print("🚀 Starting Combined ETL Pipeline")
    print("==============================")

    # ---------------------------------------------------
    # 1. EXTRACT
    # ---------------------------------------------------
    print("\n📤 STEP 1 — Extracting Air Quality Data...")
    extract_results = fetch_all_cities()
    print("✅ Extraction complete.")

    # Optional: show summary
    for r in extract_results:
        if r.get("success") == "true":
            print(f"  ✔ {r['city']} → {r['raw_path']}")
        else:
            print(f"  ❌ {r['city']} FAILED → {r.get('error')}")

    time.sleep(1)

    # ---------------------------------------------------
    # 2. TRANSFORM
    # ---------------------------------------------------
    print("\n🔧 STEP 2 — Transforming raw data...")
    staged_csv = transform_all_raw()
    print(f"✅ Transform complete. Output: {staged_csv}")

    time.sleep(1)

    # ---------------------------------------------------
    # 3. LOAD
    # ---------------------------------------------------
    print("\n📦 STEP 3 — Loading into Supabase...")
    create_table_if_not_exists()
    load_to_supabase(staged_csv, batch_size=200)
    print("✅ Load complete.")

    time.sleep(1)

    # ---------------------------------------------------
    # 4. ANALYSIS
    # ---------------------------------------------------
    print("\n📊 STEP 4 — Running Analysis...")
    run_analysis()
    print("✅ Analysis complete.")

    print("\n🎉 ALL DONE! Full ETL pipeline executed successfully.\n")


if __name__ == "__main__":
    run_full_pipeline()


'''# run_pipeline.py
import time
from extract import extract_weather_data
from transform import transform_data
from load import create_table_if_not_exists, load_to_supabase
from etl_analysis import run_analysis
 
def run_full_pipeline():
    # 1) Extract
    raw_file = extract_weather_data()
    time.sleep(1)
 
    # 2) Transform
    staged_csv = transform_data([raw_file])
 
    # 3) Load
    create_table_if_not_exists()
    load_to_supabase(staged_csv, batch_size=100)
 
    # 4) Analysis
    run_analysis()
 
if __name__ == "__main__":
    run_full_pipeline()'''
 