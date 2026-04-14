"""
DataProcessor - normalize, deduplicate, validate, merge sources, export.

Dedup key: (Artist, Venue_normalized, Date)
  - Same show confirmed by multiple sources → merged into one row,
    Sources column lists all URLs.
  - Truly duplicate rows (same source, same data) → removed.

Column schema (all capitalized):
  Artist | Tour | City | Venue | Date | Sources | Source Count |
  Status | Notes | Reviewed By | Reviewed At
"""

import re
import os
import pandas as pd
from datetime import datetime
from typing import List, Dict


VENUE_ALIASES = {
    "wembley stadium": "Wembley Stadium",
    "madison square garden": "Madison Square Garden",
    "msg": "Madison Square Garden",
    "o2 arena": "The O2 Arena",
    "the o2": "The O2 Arena",
}

CITY_ALIASES = {
    "new york": "New York, United States",
    "new york city": "New York, United States",
    "nyc": "New York, United States",
    "los angeles": "Los Angeles, United States",
    "la": "Los Angeles, United States",
    "london": "London, United Kingdom",
}


def _normalize_string(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def _normalize_venue(name: str) -> str:
    key = _normalize_string(name)
    return VENUE_ALIASES.get(key, name.strip())


def _normalize_city(city: str) -> str:
    key = city.lower().strip().split(",")[0].strip()
    return CITY_ALIASES.get(key, city.strip())


def _validate_date(date_str: str) -> bool:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _dedup_key(row: Dict) -> str:
    artist = _normalize_string(row.get("Artist", ""))
    venue = _normalize_string(row.get("Venue", ""))
    city_raw = row.get("City", "").split(",")[0].strip()
    city = _normalize_string(city_raw)
    date = row.get("Date", "").strip()
    return f"{artist}|{city}|{venue}|{date}"


class DataProcessor:
    def normalize(self, events: List[Dict]) -> List[Dict]:
        """Normalize city and venue names."""
        for e in events:
            e["City"] = _normalize_city(e.get("City", ""))
            e["Venue"] = _normalize_venue(e.get("Venue", ""))
            e["Artist"] = e.get("Artist", "").strip()
            e["Tour"] = e.get("Tour", "").strip()
            e["Date"] = e.get("Date", "").strip()
        return events

    def validate(self, events: List[Dict]) -> List[Dict]:
        """
        Keep only events that pass all checks:
        - Required fields present and non-empty
        - Valid ISO 8601 date
        - No attendance-style venue data
        """
        valid = []
        skipped = 0
        required = ["Artist", "Tour", "City", "Venue", "Date", "Sources"]

        for e in events:
            if any(not e.get(f, "").strip() for f in required):
                skipped += 1
                continue
            if not _validate_date(e["Date"]):
                skipped += 1
                continue
            if len(e["Venue"]) > 200 or len(e["City"]) > 100:
                skipped += 1
                continue
            if re.search(r"\d[\d,]+\s*/\s*[\d,]+", e["Venue"]):
                skipped += 1
                continue
            valid.append(e)

        if skipped:
            print(f"  [VALIDATE] Dropped {skipped} invalid records.")
        return valid

    def deduplicate(self, events: List[Dict]) -> List[Dict]:
        """
        Merge records with same (Artist, City_prefix, Venue_normalized, Date).
        Sources are aggregated - cross-source confirmation tracked via Source Count.
        """
        merged: Dict[str, Dict] = {}

        for e in events:
            key = _dedup_key(e)
            if key not in merged:
                merged[key] = dict(e)
            else:
                existing_sources = set(merged[key]["Sources"].split(", "))
                new_sources = set(e["Sources"].split(", "))
                all_sources = existing_sources | new_sources
                merged[key]["Sources"] = ", ".join(sorted(all_sources))

        before = len(events)
        after = len(merged)
        print(f"  [DEDUP] {before} records → {after} unique events ({before - after} duplicates removed)")
        return list(merged.values())

    def source_count(self, events: List[Dict]) -> List[Dict]:
        """Add Source Count and operator workflow columns."""
        for e in events:
            sources = [s.strip() for s in e["Sources"].split(",") if s.strip()]
            e["Source Count"] = len(sources)
            # Operator workflow columns - pre-filled for Google Sheet
            e.setdefault("Status", "Pending Review")
            e.setdefault("Notes", "")
            e.setdefault("Reviewed By", "")
            e.setdefault("Reviewed At", "")
        return events

    def export_csv(self, events: List[Dict], filepath: str) -> None:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        columns = [
            "Artist", "Tour", "City", "Venue", "Date",
            "Sources", "Source Count",
            "Status", "Notes", "Reviewed By", "Reviewed At",
        ]
        df = pd.DataFrame(events, columns=columns)
        df.sort_values(["Date", "City"], inplace=True)
        df.to_csv(filepath, index=False, encoding="utf-8")
        print(f"\n  [EXPORT] {len(df)} events saved → {filepath}")
