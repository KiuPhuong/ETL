# config.py
import os

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'customer_geodb',
    'user': 'postgres',  # Thay bằng user của bạn
    'password': 'your_password'  # Thay bằng password của bạn
}

# Geocoding API configuration
# Option 1: Google Maps API (cần API key)
GOOGLE_API_KEY = 'YOUR_GOOGLE_API_KEY'

# Option 2: Nominatim (OpenStreetMap - free, không cần key)
NOMINATIM_USER_AGENT = 'your_app_name'  # Đặt tên app của bạn