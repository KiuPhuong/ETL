"""
ETL Pipeline: Excel (khách hàng) -> Geocoding -> PostgreSQL/PostGIS
--------------------------------------------------------------------
Extract : Đọc danh sách khách hàng + địa chỉ từ file Excel
Transform: Gọi API Geocoding (Nominatim mặc định, hoặc Google Maps) để lấy lat/long
Load    : Upsert vào bảng spatial `customers_geo` trong PostgreSQL/PostGIS

Chạy:   python etl_pipeline.py
Cấu hình qua biến môi trường (xem file .env.example)
"""
import os
import time
import logging
from typing import Optional, Tuple

import pandas as pd
import requests
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("etl_pipeline")

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
EXCEL_PATH = os.getenv("EXCEL_PATH", "sample_customers.xlsx")
OUTPUT_PATH = os.getenv("OUTPUT_PATH", "customers_geocoded.xlsx")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/crm_db")

GEOCODE_PROVIDER = os.getenv("GEOCODE_PROVIDER", "nominatim")  # "nominatim" | "google"
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GOOGLE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
NOMINATIM_DELAY_SEC = 1.1  # Nominatim yêu cầu tối đa 1 request/giây/IP
MAX_RETRIES = 3


# ---------------------------------------------------------------------------
# EXTRACT
# ---------------------------------------------------------------------------
def extract(path: str) -> pd.DataFrame:
    logger.info("Đang đọc file Excel: %s", path)
    df = pd.read_excel(path, engine="openpyxl")

    required_cols = {"customer_id", "name", "address"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"File Excel thiếu cột bắt buộc: {missing}")

    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df["address"] = df["address"].astype(str).str.strip()
    df = df.dropna(subset=["address"])

    logger.info("Đọc được %d dòng dữ liệu khách hàng", len(df))
    return df


# ---------------------------------------------------------------------------
# TRANSFORM - Geocoding
# ---------------------------------------------------------------------------
def geocode_nominatim(address: str) -> Optional[Tuple[float, float]]:
    """Geocode dùng Nominatim (OpenStreetMap) - miễn phí, không cần API key."""
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": address, "format": "json", "limit": 1},
            headers={"User-Agent": "crm-etl-pipeline/1.0 (contact: ops@example.com)"},
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if not results:
            return None
        return float(results[0]["lat"]), float(results[0]["lon"])
    except (requests.RequestException, KeyError, ValueError, IndexError) as e:
        logger.warning("Lỗi geocode Nominatim cho '%s': %s", address, e)
        return None


def geocode_google(address: str) -> Optional[Tuple[float, float]]:
    """Geocode dùng Google Maps Geocoding API - cần GOOGLE_API_KEY, có phí."""
    if not GOOGLE_API_KEY:
        raise RuntimeError("Thiếu GOOGLE_API_KEY trong biến môi trường (.env)")
    try:
        resp = requests.get(
            GOOGLE_URL,
            params={"address": address, "key": GOOGLE_API_KEY, "region": "vn"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "OK" or not data.get("results"):
            logger.warning("Google geocode status=%s cho '%s'", data.get("status"), address)
            return None
        loc = data["results"][0]["geometry"]["location"]
        return loc["lat"], loc["lng"]
    except (requests.RequestException, KeyError, IndexError) as e:
        logger.warning("Lỗi geocode Google cho '%s': %s", address, e)
        return None


def geocode_with_retry(address: str) -> Optional[Tuple[float, float]]:
    geocode_fn = geocode_google if GEOCODE_PROVIDER == "google" else geocode_nominatim
    for attempt in range(1, MAX_RETRIES + 1):
        result = geocode_fn(address)
        if result is not None:
            return result
        if attempt < MAX_RETRIES:
            time.sleep(1.5 * attempt)  # backoff tăng dần
    return None


def transform(df: pd.DataFrame) -> pd.DataFrame:
    latitudes, longitudes, statuses = [], [], []

    for i, row in df.iterrows():
        address = row["address"]
        logger.info("[%d/%d] Geocoding: %s", i + 1, len(df), address)

        result = geocode_with_retry(address)
        if result:
            lat, lon = result
            latitudes.append(lat)
            longitudes.append(lon)
            statuses.append("SUCCESS")
        else:
            latitudes.append(None)
            longitudes.append(None)
            statuses.append("FAILED")

        # Tôn trọng rate-limit của Nominatim (1 request/giây)
        if GEOCODE_PROVIDER != "google":
            time.sleep(NOMINATIM_DELAY_SEC)

    df = df.copy()
    df["latitude"] = latitudes
    df["longitude"] = longitudes
    df["geocode_status"] = statuses

    success = statuses.count("SUCCESS")
    logger.info("Geocode hoàn tất: %d/%d thành công", success, len(df))
    return df


# ---------------------------------------------------------------------------
# LOAD - PostgreSQL / PostGIS
# ---------------------------------------------------------------------------
DDL_STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS postgis;",
    """
    CREATE TABLE IF NOT EXISTS customers_geo (
        customer_id     TEXT PRIMARY KEY,
        name            TEXT,
        address         TEXT,
        latitude        DOUBLE PRECISION,
        longitude       DOUBLE PRECISION,
        geocode_status  TEXT,
        geom            GEOMETRY(Point, 4326),
        updated_at      TIMESTAMPTZ DEFAULT now()
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_customers_geo_geom ON customers_geo USING GIST (geom);",
]

UPSERT_SQL = """
    INSERT INTO customers_geo
        (customer_id, name, address, latitude, longitude, geocode_status, geom, updated_at)
    VALUES
        (:customer_id, :name, :address, :latitude, :longitude, :status,
         CASE WHEN :latitude IS NOT NULL AND :longitude IS NOT NULL
              THEN ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)
              ELSE NULL END,
         now())
    ON CONFLICT (customer_id) DO UPDATE SET
        name           = EXCLUDED.name,
        address        = EXCLUDED.address,
        latitude       = EXCLUDED.latitude,
        longitude      = EXCLUDED.longitude,
        geocode_status = EXCLUDED.geocode_status,
        geom           = EXCLUDED.geom,
        updated_at     = now();
"""


def load(df: pd.DataFrame, db_url: str) -> None:
    logger.info("Đang kết nối PostgreSQL...")
    engine = create_engine(db_url)

    with engine.begin() as conn:
        for ddl in DDL_STATEMENTS:
            conn.execute(text(ddl))

        for _, row in df.iterrows():
            conn.execute(
                text(UPSERT_SQL),
                {
                    "customer_id": row["customer_id"],
                    "name": row["name"],
                    "address": row["address"],
                    "latitude": None if pd.isnull(row["latitude"]) else float(row["latitude"]),
                    "longitude": None if pd.isnull(row["longitude"]) else float(row["longitude"]),
                    "status": row["geocode_status"],
                },
            )

    logger.info("Đã nạp %d dòng vào bảng customers_geo (PostGIS)", len(df))


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def run_pipeline() -> pd.DataFrame:
    df = extract(EXCEL_PATH)
    df = transform(df)
    load(df, DATABASE_URL)

    df.to_excel(OUTPUT_PATH, index=False, engine="openpyxl")
    logger.info("Đã lưu kết quả geocode ra file: %s", OUTPUT_PATH)
    return df


if __name__ == "__main__":
    run_pipeline()
