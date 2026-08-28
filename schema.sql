-- ============================================================
-- Schema: Bảng khách hàng có tọa độ không gian (PostGIS)
-- Chạy: psql -U postgres -d crm_db -f schema.sql
-- ============================================================

-- Bật extension PostGIS (chỉ cần chạy 1 lần / database)
CREATE EXTENSION IF NOT EXISTS postgis;

-- Bảng chính lưu khách hàng + tọa độ
CREATE TABLE IF NOT EXISTS customers_geo (
    customer_id     TEXT PRIMARY KEY,
    name            TEXT,
    address         TEXT,
    latitude        DOUBLE PRECISION,
    longitude       DOUBLE PRECISION,
    geocode_status  TEXT,                 -- SUCCESS | FAILED
    geom            GEOMETRY(Point, 4326), -- SRID 4326 = WGS84 (chuẩn GPS)
    updated_at      TIMESTAMPTZ DEFAULT now()
);

-- Index không gian (GiST) - bắt buộc để các truy vấn ST_DWithin, ST_Contains... chạy nhanh
CREATE INDEX IF NOT EXISTS idx_customers_geo_geom
    ON customers_geo USING GIST (geom);

-- Index phụ trợ cho lọc theo trạng thái geocode
CREATE INDEX IF NOT EXISTS idx_customers_geo_status
    ON customers_geo (geocode_status);
