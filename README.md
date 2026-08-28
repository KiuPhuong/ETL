# ETL Pipeline: Excel → Geocoding → PostgreSQL/PostGIS

Pipeline đơn giản mô phỏng quy trình xử lý dữ liệu địa chỉ khách hàng từ hệ thống
CRM/Billing: đọc file Excel, geocode địa chỉ ra tọa độ (lat/long), rồi nạp vào
bảng không gian (spatial table) trong PostgreSQL/PostGIS để phục vụ các truy vấn
theo vị trí (tìm khách hàng gần nhất, trong bán kính X km, v.v.)

## Kiến trúc

```
sample_customers.xlsx
        │
        ▼
   [EXTRACT]  pandas.read_excel()
        │
        ▼
  [TRANSFORM] Geocoding API (Nominatim / Google Maps) → lat, long
        │
        ▼
    [LOAD]    PostgreSQL/PostGIS (upsert bảng customers_geo, index GiST)
```

## Cấu trúc thư mục

```
etl_pipeline/
├── generate_sample_data.py   # Tạo file Excel dữ liệu khách hàng giả lập
├── etl_pipeline.py            # Script ETL chính (Extract -> Transform -> Load)
├── schema.sql                 # DDL tạo bảng PostGIS (chạy độc lập nếu cần)
├── query_examples.sql         # Các truy vấn không gian mẫu (ST_DWithin, KNN, GeoJSON)
├── docker-compose.yml         # Dựng nhanh PostgreSQL + PostGIS bằng Docker
├── requirements.txt
├── .env.example
└── README.md
```

## 1. Cài đặt

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Dựng PostgreSQL/PostGIS (nếu chưa có sẵn database)

```bash
docker compose up -d
```

Kiểm tra container đã chạy:

```bash
docker compose ps
```

## 3. Cấu hình

```bash
cp .env.example .env
# Sửa .env: DATABASE_URL, GEOCODE_PROVIDER (nominatim mặc định, không cần API key)
```

> **Lưu ý về Nominatim**: đây là dịch vụ miễn phí của OpenStreetMap, giới hạn
> **1 request/giây**. Script đã tự động `sleep(1.1s)` giữa các lần gọi và có
> retry 3 lần. Với > vài trăm địa chỉ, nên cân nhắc dùng Google Maps Geocoding
> API (có phí, nhưng nhanh và chính xác hơn với địa chỉ Việt Nam) hoặc self-host
> Nominatim.

## 4. Tạo dữ liệu mẫu (nếu chưa có file Excel thật)

```bash
python generate_sample_data.py
```

Sinh ra `sample_customers.xlsx` với 15 khách hàng mẫu (bao gồm 1 địa chỉ cố tình
sai để demo trường hợp `geocode_status = FAILED`).

**Định dạng file Excel đầu vào yêu cầu 3 cột bắt buộc:**

| customer_id | name | address |
|---|---|---|
| CUS001 | Nguyễn Văn An | 72 Lê Thánh Tôn, Quận 1, TP.HCM |

## 5. Chạy pipeline

```bash
python etl_pipeline.py
```

Script sẽ:
1. Đọc `sample_customers.xlsx`
2. Geocode từng địa chỉ (log tiến trình từng dòng)
3. Tự động tạo extension PostGIS + bảng `customers_geo` + index GiST nếu chưa có
4. Upsert dữ liệu vào PostgreSQL (chạy lại pipeline nhiều lần không bị trùng dòng)
5. Xuất file `customers_geocoded.xlsx` chứa kết quả lat/long/status

## 6. Kiểm tra kết quả trong PostgreSQL

```bash
docker compose exec postgis psql -U postgres -d crm_db
```

```sql
SELECT customer_id, name, latitude, longitude, geocode_status FROM customers_geo LIMIT 10;
```

Xem thêm các truy vấn không gian nâng cao (tìm khách hàng trong bán kính, KNN,
xuất GeoJSON) trong `query_examples.sql`.

## Ghi chú mở rộng

- **Đổi sang Google Geocoding API**: đặt `GEOCODE_PROVIDER=google` và
  `GOOGLE_API_KEY=<key>` trong `.env`. Google trả kết quả chính xác hơn với địa
  chỉ Việt Nam nhưng tính phí theo request.
- **Xử lý lại các dòng FAILED**: lọc `geocode_status = 'FAILED'` trong
  `customers_geocoded.xlsx`, sửa địa chỉ, rồi chạy lại pipeline (upsert sẽ tự
  cập nhật đè lên bản ghi cũ theo `customer_id`).
- **Chạy định kỳ**: có thể lên lịch bằng `cron` hoặc Airflow nếu cần chạy ETL
  tự động mỗi ngày/giờ khi CRM export file mới.
- **Batching geocode**: nếu dữ liệu lớn (>10.000 dòng), nên cache kết quả
  geocode theo địa chỉ đã chuẩn hóa để tránh gọi API trùng lặp.
