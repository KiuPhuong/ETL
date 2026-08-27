# spatial_queries.py
import psycopg2
from config import DB_CONFIG

def run_spatial_queries():
    """Thực hiện các truy vấn spatial với PostGIS"""
    
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    print("="*60)
    print("SPATIAL QUERIES WITH POSTGIS")
    print("="*60)
    
    # Query 1: Tìm khách hàng trong bán kính 10km từ một điểm
    print("\n1. Customers within 10km of a point:")
    query1 = """
    SELECT 
        customer_code,
        full_name,
        ST_Distance(
            geom,
            ST_SetSRID(ST_MakePoint(106.6297, 10.8231), 4326)
        ) as distance_meters
    FROM customers
    WHERE ST_DWithin(
        geom,
        ST_SetSRID(ST_MakePoint(106.6297, 10.8231), 4326),
        10000  -- 10km in meters
    )
    ORDER BY distance_meters;
    """
    cursor.execute(query1)
    for row in cursor.fetchall():
        print(f"  {row[0]} - {row[1]}: {row[2]:.0f}m")
    
    # Query 2: Thống kê khách hàng theo thành phố
    print("\n2. Customer statistics by city:")
    query2 = """
    SELECT 
        city,
        COUNT(*) as customer_count,
        COUNT(CASE WHEN geocode_status = 'success' THEN 1 END) as geocoded_count
    FROM customers
    GROUP BY city
    ORDER BY customer_count DESC;
    """
    cursor.execute(query2)
    for row in cursor.fetchall():
        print(f"  {row[0]}: {row[1]} customers ({row[2]} geocoded)")
    
    # Query 3: Tìm khách hàng gần nhất với một địa chỉ
    print("\n3. Nearest customers to '123 Lê Lợi, Quận 1, Vietnam':")
    query3 = """
    WITH target AS (
        SELECT ST_SetSRID(ST_MakePoint(106.7000, 10.7777), 4326) as geom
    )
    SELECT 
        customer_code,
        full_name,
        ST_Distance(c.geom, t.geom) as distance_meters
    FROM customers c, target t
    WHERE c.geocode_status = 'success'
    ORDER BY distance_meters
    LIMIT 5;
    """
    cursor.execute(query3)
    for row in cursor.fetchall():
        print(f"  {row[0]} - {row[1]}: {row[2]:.0f}m")
    
    cursor.close()
    conn.close()

if __name__ == "__main__":
    run_spatial_queries()