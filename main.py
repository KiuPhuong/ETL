# main.py
from etl_pipeline import ETLPipeline
from geocoding import Geocoder
from config import DB_CONFIG

def main():
    # Khởi tạo geocoder (chọn 'google' hoặc 'nominatim')
    geocoder = Geocoder(service='nominatim')  # Miễn phí, không cần API key
    
    # Khởi tạo pipeline
    pipeline = ETLPipeline(DB_CONFIG, geocoder)
    
    # Chạy pipeline
    pipeline.run(
        excel_path='customers.xlsx',
        table_name='customers'
    )

if __name__ == "__main__":
    main()