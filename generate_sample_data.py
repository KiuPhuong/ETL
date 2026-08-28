"""
Tạo file Excel dữ liệu khách hàng mẫu, giả lập export từ hệ thống CRM/Billing.
Chạy: python generate_sample_data.py
Kết quả: sample_customers.xlsx
"""
import pandas as pd

data = [
    {"customer_id": "CUS001", "name": "Nguyễn Văn An",
     "address": "72 Lê Thánh Tôn, Bến Nghé, Quận 1, TP. Hồ Chí Minh"},
    {"customer_id": "CUS002", "name": "Trần Thị Bình",
     "address": "227 Nguyễn Văn Cừ, Quận 5, TP. Hồ Chí Minh"},
    {"customer_id": "CUS003", "name": "Lê Hoàng Cường",
     "address": "191 Bà Triệu, Hai Bà Trưng, Hà Nội"},
    {"customer_id": "CUS004", "name": "Phạm Thị Dung",
     "address": "56 Nguyễn Trãi, Quận 5, TP. Hồ Chí Minh"},
    {"customer_id": "CUS005", "name": "Hoàng Văn Em",
     "address": "1 Đại lộ Hòa Bình, Ninh Kiều, Cần Thơ"},
    {"customer_id": "CUS006", "name": "Vũ Thị Phương",
     "address": "84 Trần Hưng Đạo, Hoàn Kiếm, Hà Nội"},
    {"customer_id": "CUS007", "name": "Đặng Văn Giang",
     "address": "18 Trường Sơn, Phường 2, Quận Tân Bình, TP. Hồ Chí Minh"},
    {"customer_id": "CUS008", "name": "Bùi Thị Hoa",
     "address": "125 Nguyễn Huệ, Bến Nghé, Quận 1, TP. Hồ Chí Minh"},
    {"customer_id": "CUS009", "name": "Ngô Văn Inh",
     "address": "Số 1 Bạch Đằng, Hải Châu, Đà Nẵng"},
    {"customer_id": "CUS010", "name": "Đỗ Thị Kim",
     "address": "45 Điện Biên Phủ, Quận Bình Thạnh, TP. Hồ Chí Minh"},
    {"customer_id": "CUS011", "name": "Lý Văn Long",
     "address": "300 Nguyễn Tất Thành, Quận 4, TP. Hồ Chí Minh"},
    {"customer_id": "CUS012", "name": "Trương Thị Mai",
     "address": "10 Hùng Vương, Thành phố Huế"},
    {"customer_id": "CUS013", "name": "Phan Văn Nam",
     "address": "Địa chỉ không tồn tại XYZ 999999"},  # Cố tình để test case FAILED
    {"customer_id": "CUS014", "name": "Đinh Thị Oanh",
     "address": "88 Lê Duẩn, Quận 1, TP. Hồ Chí Minh"},
    {"customer_id": "CUS015", "name": "Chu Văn Phúc",
     "address": "22 Nguyễn Thị Minh Khai, Quận 3, TP. Hồ Chí Minh"},
]

df = pd.DataFrame(data)
df.to_excel("sample_customers.xlsx", index=False, engine="openpyxl")
print(f"Đã tạo sample_customers.xlsx với {len(df)} dòng dữ liệu")
