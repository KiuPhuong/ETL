# geocoding.py
import requests
import time
import logging
from typing import Tuple, Optional
from config import GOOGLE_API_KEY, NOMINATIM_USER_AGENT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Geocoder:
    def __init__(self, service='nominatim'):
        self.service = service
        self.session = requests.Session()
        
    def geocode(self, address: str) -> Tuple[Optional[float], Optional[float], str]:
        """
        Geocode địa chỉ, trả về (lat, lon, status)
        Status: 'success', 'failed', 'not_found'
        """
        if self.service == 'google':
            return self._geocode_google(address)
        elif self.service == 'nominatim':
            return self._geocode_nominatim(address)
        else:
            raise ValueError(f"Unsupported service: {self.service}")
    
    def _geocode_google(self, address: str) -> Tuple[Optional[float], Optional[float], str]:
        """Sử dụng Google Maps Geocoding API"""
        try:
            url = 'https://maps.googleapis.com/maps/api/geocode/json'
            params = {
                'address': address,
                'key': GOOGLE_API_KEY
            }
            
            response = self.session.get(url, params=params, timeout=10)
            data = response.json()
            
            if data['status'] == 'OK':
                location = data['results'][0]['geometry']['location']
                return location['lat'], location['lng'], 'success'
            elif data['status'] == 'ZERO_RESULTS':
                return None, None, 'not_found'
            else:
                logger.error(f"Google API error: {data['status']}")
                return None, None, 'failed'
                
        except Exception as e:
            logger.error(f"Google geocoding error: {str(e)}")
            return None, None, 'failed'
    
    def _geocode_nominatim(self, address: str) -> Tuple[Optional[float], Optional[float], str]:
        """Sử dụng Nominatim (OpenStreetMap) - Miễn phí"""
        try:
            url = 'https://nominatim.openstreetmap.org/search'
            params = {
                'q': address,
                'format': 'json',
                'limit': 1
            }
            headers = {
                'User-Agent': NOMINATIM_USER_AGENT
            }
            
            response = self.session.get(url, params=params, headers=headers, timeout=10)
            data = response.json()
            
            if data and len(data) > 0:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                return lat, lon, 'success'
            else:
                return None, None, 'not_found'
                
        except Exception as e:
            logger.error(f"Nominatim geocoding error: {str(e)}")
            return None, None, 'failed'
        finally:
            # Respect Nominatim usage policy
            time.sleep(1)