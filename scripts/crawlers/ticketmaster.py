from typing import List, Dict
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from crawlers.base import BaseCrawler


class TicketmasterCrawler(BaseCrawler):
    """
    Crawl events from Ticketmaster Discovery API.
    Free API key: https://developer.ticketmaster.com/
    """

    source_name = "Ticketmaster"

    def fetch(self, artist: str) -> List[Dict]:
        if not config.TICKETMASTER_API_KEY:
            print(f"  [SKIP] {self.source_name}: No API key set.")
            return []

        print(f"  [FETCH] {self.source_name} ...")
        events = []
        page = 0

        while True:
            params = {
                "apikey": config.TICKETMASTER_API_KEY,
                "keyword": artist,
                "classificationName": "music",
                "size": 50,
                "page": page,
            }
            resp = self.get(f"{config.TICKETMASTER_BASE_URL}/events.json", params)
            if not resp:
                break

            data = resp.json()
            embedded = data.get("_embedded", {})
            raw_events = embedded.get("events", [])
            if not raw_events:
                break

            for e in raw_events:
                event_name = e.get("name", "")
                # Only keep events related to the specified artist/tour
                if artist.lower() not in event_name.lower():
                    continue

                date_info = e.get("dates", {}).get("start", {})
                date = date_info.get("localDate", "")

                venues = e.get("_embedded", {}).get("venues", [{}])
                venue_info = venues[0] if venues else {}
                venue_name = venue_info.get("name", "")
                city = venue_info.get("city", {}).get("name", "")
                country = venue_info.get("country", {}).get("name", "")
                full_city = f"{city}, {country}" if country else city

                source_url = e.get("url", config.TICKETMASTER_BASE_URL)

                if venue_name and city and date:
                    events.append(
                        self._make_event(
                            artist=artist,
                            tour=config.TOUR_NAME,
                            city=full_city,
                            venue=venue_name,
                            date=date,
                            source_url=source_url,
                        )
                    )

            total_pages = data.get("page", {}).get("totalPages", 1)
            page += 1
            if page >= total_pages or page >= 5:
                break

        print(f"  [OK] {self.source_name}: {len(events)} events")
        return events
