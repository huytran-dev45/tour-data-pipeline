"""
MusicBrainz crawler — free, no API key required.
Rate limit: 1 req/sec enforced via sleep.

Docs: https://musicbrainz.org/doc/MusicBrainz_API
"""
import re
import time
from typing import List, Dict
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from crawlers.base import BaseCrawler

MB_HEADERS = {
    "User-Agent": "TourCrawler/1.0 (https://github.com/matt-tour-crawler)"
}


def _extract_city_from_name(event_name: str) -> str:
    """
    MusicBrainz event names follow the pattern:
    'Music of the Spheres World Tour: Sydney'
    Extract the city part after the colon.
    """
    if ":" in event_name:
        city_part = event_name.split(":", 1)[1].strip()
        return city_part.split(",")[0].strip()
    return ""


def _extract_venue_and_city(event: dict) -> tuple:
    """Extract venue name and city from event place relations."""
    for rel in event.get("relations", []):
        if rel.get("type") != "held at":
            continue
        place = rel.get("place", {})
        venue_name = place.get("name", "")
        address = place.get("address", "")
        city = ""
        if address:
            parts = [p.strip() for p in address.split(",") if p.strip()]
            # Country is last, city is the part before it (skip pure postal-code-only parts)
            for part in reversed(parts[:-1]):
                candidate = re.sub(r"^\d[\d\s\-]*\s+", "", part).strip()  # strip leading postal code
                if candidate and not re.match(r"^\d+$", candidate):
                    city = candidate
                    break
        return venue_name, city
    return "", ""


class MusicBrainzCrawler(BaseCrawler):
    """
    Fetch tour events from MusicBrainz API.
    No authentication needed. Returns venue + date with high accuracy.
    """

    source_name = "MusicBrainz"

    def fetch(self, artist: str) -> List[Dict]:
        print(f"  [FETCH] {self.source_name} ...")
        events = []
        offset = 0
        limit = 100

        while True:
            params = {
                "artist": config.MUSICBRAINZ_ARTIST_MBID,
                "fmt": "json",
                "limit": limit,
                "offset": offset,
                "inc": "place-rels",
            }
            resp = self.session.get(
                f"{config.MUSICBRAINZ_BASE_URL}/event",
                params=params,
                headers=MB_HEADERS,
                timeout=config.REQUEST_TIMEOUT,
            )
            if resp.status_code != 200:
                print(f"  [ERROR] {self.source_name}: HTTP {resp.status_code}")
                break

            data = resp.json()
            raw_events = data.get("events", [])
            total = data.get("event-count", 0)

            if not raw_events:
                break

            for e in raw_events:
                if e.get("cancelled"):
                    continue
                name = e.get("name", "")
                if "music of the spheres" not in name.lower():
                    continue

                date = e.get("life-span", {}).get("begin", "")
                if not date:
                    continue

                venue_name, city = _extract_venue_and_city(e)
                if not venue_name:
                    continue
                if not city:
                    city = _extract_city_from_name(name)
                if not city:
                    continue

                events.append(
                    self._make_event(
                        artist=artist,
                        tour=config.TOUR_NAME,
                        city=city,
                        venue=venue_name,
                        date=date,
                        source_url=f"https://musicbrainz.org/event/{e['id']}",
                    )
                )

            offset += limit
            if offset >= total:
                break

            time.sleep(1.1)  # respect 1 req/sec rate limit

        print(f"  [OK] {self.source_name}: {len(events)} events")
        return events
