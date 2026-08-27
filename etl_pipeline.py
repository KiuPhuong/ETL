# etl_pipeline.py
import pandas as pd
import psycopg2
from psycopg2 import sql
from geoalchemy2 import Geometry, WKTElement
from sqlalchemy import create_engine
from sqlalchemy.types import String, Float, Integer
import logging
from datetime import datetime
from typing import Dict, List
from config import DB_CONFIG
from geocoding import Geocoder

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ETLPipeline:
    def __init__(self, db_config: Dict, geocoder: Geocoder):
        self.db_config = db_config
        self.geocoder = geocoder
        self.conn = None
        self.cursor = None
        
    def connect_db(self):
        """Kết nối đến PostgreSQL"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            logger.info("Connected to PostgreSQL successfully")
        except Exception as e:
            logger.error(f"Database connection error: {str(e)}")
            raise
    
    def close_db(self):
        """Đóng kết nối PostgreSQL"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        logger.info("Database connection closed")
    
    def extract(self, excel_path: str) -> pd.DataFrame:
        """
        Extract: Đọc dữ liệu từ file Excel
        """
        try:
            df = pd.read_excel(excel_path)
            logger.info(f"Extracted {len(df)} records from {excel_path}")
            return df
        except Exception as e:
            logger.error(f"Extract error: {str(e)}")
            raise
    
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transform: Xử lý và chuẩn hóa dữ liệu
        """
        # Tạo địa chỉ đầy đủ để geocode
        df['full_address'] = df.apply(
            lambda row: f"{row['address']}, {row['city']}, {row['country']}", 
            axis=1
        )
        
        # Thêm cột cho kết quả geocode
        df['latitude'] = None
        df['longitude'] = None
        df['geocode_status'] = 'pending'
        
        # Xóa dữ liệu trùng lặp (nếu có)
        df = df.drop_duplicates(subset=['customer_code'])
        
        return df
    
    def geocode_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Geocode tất cả địa chỉ trong DataFrame
        """
        total = len(df)
        success = 0
        failed = 0
        not_found = 0
        
        logger.info(f"Starting geocoding for {total} addresses...")
        
        for idx, row in df.iterrows():
            address = row['full_address']
            lat, lon, status = self.geocoder.geocode(address)
            
            df.at[idx, 'latitude'] = lat
            df.at[idx, 'longitude'] = lon
            df.at[idx, 'geocode_status'] = status
            
            if status == 'success':
                success += 1
                logger.info(f"✓ Geocoded: {address[:50]}... -> ({lat:.6f}, {lon:.6f})")
            elif status == 'not_found':
                not_found += 1
                logger.warning(f"✗ Not found: {address[:50]}...")
            else:
                failed += 1
                logger.error(f"✗ Failed: {address[:50]}...")
            
            # Log progress
            if (idx + 1) % 10 == 0:
                logger.info(f"Progress: {idx + 1}/{total} addresses processed")
        
        logger.info(f"Geocoding completed: {success} success, {not_found} not found, {failed} failed")
        return df
    
    def load(self, df: pd.DataFrame, table_name: str = 'customers'):
        """
        Load: Đẩy dữ liệu vào PostgreSQL
        """
        try:
            # Tạo kết nối SQLAlchemy để dùng GeoAlchemy
            connection_string = (
                f"postgresql://{self.db_config['user']}:{self.db_config['password']}"
                f"@{self.db_config['host']}:{self.db_config['port']}/{self.db_config['database']}"
            )
            engine = create_engine(connection_string)
            
            # Tạo cột geom từ latitude và longitude
            def create_geom(row):
                if pd.notna(row['latitude']) and pd.notna(row['longitude']):
                    return WKTElement(f'POINT({row["longitude"]} {row["latitude"]})', srid=4326)
                return None
            
            df['geom'] = df.apply(create_geom, axis=1)
            
            # Chọn các cột cần insert
            columns = [
                'customer_code', 'full_name', 'address', 'city', 'country',
                'postal_code', 'latitude', 'longitude', 'geom', 'geocode_status'
            ]
            df_to_insert = df[columns]
            
            # Insert vào database
            df_to_insert.to_sql(
                table_name,
                engine,
                if_exists='append',  # Thêm vào, không xóa dữ liệu cũ
                index=False,
                dtype={
                    'customer_code': String(50),
                    'full_name': String(200),
                    'address': String,
                    'city': String(100),
                    'country': String(100),
                    'postal_code': String(20),
                    'latitude': Float,
                    'longitude': Float,
                    'geom': Geometry('POINT', srid=4326),
                    'geocode_status': String(20)
                }
            )
            
            logger.info(f"Loaded {len(df_to_insert)} records into {table_name}")
            
        except Exception as e:
            logger.error(f"Load error: {str(e)}")
            raise
    
    def run(self, excel_path: str, table_name: str = 'customers'):
        """
        Chạy toàn bộ ETL pipeline
        """
        try:
            logger.info("="*60)
            logger.info("Starting ETL Pipeline")
            logger.info("="*60)
            
            # Extract
            df = self.extract(excel_path)
            
            # Transform
            df = self.transform(df)
            
            # Geocode
            df = self.geocode_batch(df)
            
            # Load
            self.connect_db()
            self.load(df, table_name)
            
            # Tạo báo cáo
            self.generate_report(df)
            
            logger.info("="*60)
            logger.info("ETL Pipeline completed successfully!")
            logger.info("="*60)
            
        except Exception as e:
            logger.error(f"ETL Pipeline failed: {str(e)}")
            raise
        finally:
            self.close_db()
    
    def generate_report(self, df: pd.DataFrame):
        """Tạo báo cáo tóm tắt"""
        total = len(df)
        success = len(df[df['geocode_status'] == 'success'])
        not_found = len(df[df['geocode_status'] == 'not_found'])
        failed = len(df[df['geocode_status'] == 'failed'])
        
        report = f"""
        📊 ETL Pipeline Report
        ======================
        Total records: {total}
        Geocoded successfully: {success} ({success/total*100:.1f}%)
        Not found: {not_found} ({not_found/total*100:.1f}%)
        Failed: {failed} ({failed/total*100:.1f}%)
        """
        logger.info(report)