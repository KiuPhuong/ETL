-- ============================================================
-- Các truy vấn PostGIS mẫu trên bảng customers_geo
-- ============================================================

-- 1. Đếm số khách hàng geocode thành công / thất bại
SELECT geocode_status, COUNT(*) AS so_luong
FROM customers_geo
GROUP BY geocode_status;

-- 2. Liệt kê khách hàng geocode thất bại (cần xử lý địa chỉ thủ công)
SELECT customer_id, name, address
FROM customers_geo
WHERE geocode_status = 'FAILED';

-- 3. Tìm khách hàng trong bán kính 5km quanh một điểm
--    (ví dụ: điểm kho hàng tại 106.700424, 10.776889 - trung tâm Q1, TP.HCM)
--    ST_DWithin dùng geography để tính khoảng cách theo mét chính xác
SELECT
    customer_id,
    name,
    address,
    ROUND(
        ST_Distance(
            geom::geography,
            ST_SetSRID(ST_MakePoint(106.700424, 10.776889), 4326)::geography
        )::numeric, 0
    ) AS khoang_cach_met
FROM customers_geo
WHERE geom IS NOT NULL
  AND ST_DWithin(
        geom::geography,
        ST_SetSRID(ST_MakePoint(106.700424, 10.776889), 4326)::geography,
        5000  -- bán kính tính bằng mét
      )
ORDER BY khoang_cach_met ASC;

-- 4. Tìm 5 khách hàng gần nhất so với một điểm bất kỳ (k-nearest neighbor)
--    Toán tử <-> tận dụng index GiST, rất nhanh kể cả với dữ liệu lớn
SELECT customer_id, name, address
FROM customers_geo
WHERE geom IS NOT NULL
ORDER BY geom <-> ST_SetSRID(ST_MakePoint(106.700424, 10.776889), 4326)
LIMIT 5;

-- 5. Xuất dữ liệu dạng GeoJSON (để hiển thị lên bản đồ web, ví dụ Leaflet/Mapbox)
SELECT jsonb_build_object(
    'type', 'FeatureCollection',
    'features', jsonb_agg(
        jsonb_build_object(
            'type', 'Feature',
            'geometry', ST_AsGeoJSON(geom)::jsonb,
            'properties', jsonb_build_object(
                'customer_id', customer_id,
                'name', name,
                'address', address
            )
        )
    )
) AS geojson
FROM customers_geo
WHERE geom IS NOT NULL;
