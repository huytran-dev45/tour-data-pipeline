from abc import ABC, abstractmethod
from typing import List, Dict
import requests
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


class BaseCrawler(ABC):
    """Base class for all source crawlers."""

    source_name: str = ""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(config.REQUEST_HEADERS)

    def get(self, url: str, params: dict = None) -> requests.Response:
        try:
            response = self.session.get(
                url, params=params, timeout=config.REQUEST_TIMEOUT
            )
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            print(f"  [ERROR] {self.source_name}: {e}")
            return None

    @abstractmethod
    def fetch(self, artist: str) -> List[Dict]:
        """Fetch raw events and return list of normalized dicts."""
        pass

    def _make_event(
        self,
        artist: str,
        tour: str,
        city: str,
        venue: str,
        date: str,
        source_url: str,
    ) -> Dict:
        return {
            "Artist": artist.strip(),
            "Tour": tour.strip(),
            "City": city.strip(),
            "Venue": venue.strip(),
            "Date": date.strip(),
            "Sources": source_url.strip(),
        }
