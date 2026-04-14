from typing import List, Dict, Optional
from bs4 import BeautifulSoup, Tag
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from crawlers.base import BaseCrawler


def _cell_text(cell: Tag) -> str:
    """
    Get clean text from a table cell.
    Removes <sup> footnote markers (e.g. [i], [ii], [a], [1]) before extracting text.
    """
    for sup in cell.find_all("sup"):
        sup.decompose()
    text = cell.get_text(" ", strip=True)
    # Also clean any remaining bracket footnotes like "[ i ]" or "[note 1]"
    text = re.sub(r"\[\s*[a-zA-Z0-9 ]+\s*\]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _expand_rowspan(table: Tag) -> List[List[str]]:
    """
    Convert an HTML table with rowspan/colspan into a flat 2D list.
    Spanned cells are duplicated so every row has the same number of columns.
    This fixes the Wikipedia bug where Country uses rowspan across many rows.
    """
    rows = table.find_all("tr")
    grid: List[List[Optional[str]]] = []
    spans: Dict[int, List] = {}  # col_idx → [text, remaining_rows]

    for row in rows:
        cells = row.find_all(["th", "td"])
        grid_row: List[Optional[str]] = []
        col = 0
        cell_iter = iter(cells)

        max_col = max(
            (len(r) for r in grid),
            default=sum(int(c.get("colspan", 1)) for c in cells),
        )
        max_col = max(max_col, sum(int(c.get("colspan", 1)) for c in cells))

        while col <= max_col:
            if col in spans and spans[col][1] > 0:
                grid_row.append(spans[col][0])
                spans[col][1] -= 1
                col += 1
                continue

            try:
                cell = next(cell_iter)
            except StopIteration:
                break

            text = _cell_text(cell)
            rowspan = int(cell.get("rowspan", 1))
            colspan = int(cell.get("colspan", 1))

            for offset in range(colspan):
                grid_row.append(text)
                if rowspan > 1:
                    spans[col + offset] = [text, rowspan - 1]

            col += colspan

        if grid_row:
            grid.append(grid_row)

    return grid


def _parse_iso_date(day: str, month_word: str, year: str) -> str:
    MONTHS = {
        "january": "01", "february": "02", "march": "03", "april": "04",
        "may": "05", "june": "06", "july": "07", "august": "08",
        "september": "09", "october": "10", "november": "11", "december": "12",
    }
    month = MONTHS.get(month_word.lower())
    if not month:
        return ""
    return f"{year}-{month}-{day.zfill(2)}"


def _looks_like_opening_act(text: str) -> bool:
    """
    Heuristic: opening act cells typically list multiple artist names
    separated by spaces/dots/commas, and don't look like a venue.
    """
    venue_keywords = [
        "stadium", "arena", "park", "field", "centre", "center", "dome",
        "ground", "circuit", "track", "bowl", "estadi", "estadio", "estádio",
        "velodrome", "hippodrome", "theatre", "theater", "hall",
    ]
    text_lower = text.lower()
    if any(k in text_lower for k in venue_keywords):
        return False
    # If it contains no venue keyword and has multiple capitalized words
    # (typical of artist name lists), treat as opening act
    words = text.split()
    if len(words) >= 3 and not any(k in text_lower for k in venue_keywords):
        cap_words = sum(1 for w in words if w and w[0].isupper())
        if cap_words >= 2:
            return True
    return False


class WikipediaCrawler(BaseCrawler):
    """
    Scrape tour dates from Wikipedia.
    Uses a rowspan-aware HTML table parser so Country cells that span
    multiple rows (common in Wikipedia tour tables) are handled correctly.
    """

    source_name = "Wikipedia"

    def fetch(self, artist: str) -> List[Dict]:
        print(f"  [FETCH] {self.source_name} ...")
        resp = self.get(config.WIKIPEDIA_URL)
        if not resp:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        events = []

        for table in soup.find_all("table", class_="wikitable"):
            rows = table.find_all("tr")
            if not rows:
                continue

            # Parse header to find column indices
            header_cells = rows[0].find_all(["th", "td"])
            headers = [c.get_text(" ", strip=True).lower() for c in header_cells]

            # Identify column indices
            date_col = next((i for i, h in enumerate(headers) if "date" in h), None)
            city_col = next((i for i, h in enumerate(headers) if h.strip() in ("city", "location")), None)
            country_col = next((i for i, h in enumerate(headers) if "country" in h), None)
            venue_col = next((i for i, h in enumerate(headers) if "venue" in h), None)

            if date_col is None or city_col is None or venue_col is None:
                continue

            # Extract year from header like "Date (2024)"
            year_match = re.search(r"\((\d{4})\)", headers[date_col])
            if not year_match:
                continue
            year = year_match.group(1)

            # Expand table with rowspan/colspan support
            grid = _expand_rowspan(table)
            if not grid:
                continue

            for grid_row in grid[1:]:  # skip header row
                max_col = max(c for c in [date_col, city_col, country_col, venue_col] if c is not None)
                if len(grid_row) <= max_col:
                    continue

                def cell(idx):
                    return grid_row[idx].strip() if idx is not None and idx < len(grid_row) else ""

                # Parse date: "14 April" or "14 April[a]"
                raw_date = cell(date_col)
                raw_date = re.sub(r"\[.*?\]", "", raw_date).strip()
                # Handle date ranges - take first date
                raw_date = raw_date.split("–")[0].split("-")[0].strip()

                day_month = re.match(r"(\d{1,2})\s+([A-Za-z]+)", raw_date)
                if not day_month:
                    continue
                date = _parse_iso_date(day_month.group(1), day_month.group(2), year)
                if not date:
                    continue

                city = cell(city_col)
                country = cell(country_col) if country_col is not None else ""
                venue = cell(venue_col)

                # Skip rows where venue looks like an opening act list
                if not venue or _looks_like_opening_act(venue):
                    continue

                # Skip attendance-style data
                if re.search(r"\d[\d,]+\s*/", venue):
                    continue

                # Skip overly long entries (likely table notes)
                if len(venue) > 150:
                    continue

                full_city = f"{city}, {country}" if country else city

                events.append(
                    self._make_event(
                        artist=artist,
                        tour=config.TOUR_NAME,
                        city=full_city,
                        venue=venue,
                        date=date,
                        source_url=config.WIKIPEDIA_URL,
                    )
                )

        print(f"  [OK] {self.source_name}: {len(events)} events")
        return events
