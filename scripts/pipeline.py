"""
Concert Tour Data Pipeline
==========================
Collects, normalizes, deduplicates, and validates concert tour data
from multiple sources (Ticketmaster, Bandsintown, Wikipedia).

Usage:
    python pipeline.py

Output:
    ../output/coldplay_tour_events.csv
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from crawlers import TicketmasterCrawler, MusicBrainzCrawler, WikipediaCrawler
from processor import DataProcessor


def run():
    print("=" * 55)
    print(f"  Tour: {config.TOUR_NAME}")
    print(f"  Artist: {config.ARTIST}")
    print("=" * 55)

    # ── Step 1: Collect from all sources ──────────────────────
    print("\n[1/4] Collecting from sources...")
    crawlers = [
        WikipediaCrawler(),
        MusicBrainzCrawler(),
        TicketmasterCrawler(),
    ]

    raw_events = []
    source_stats = {}
    for crawler in crawlers:
        events = crawler.fetch(config.ARTIST)
        source_stats[crawler.source_name] = len(events)
        raw_events.extend(events)

    print(f"\n  Total raw records: {len(raw_events)}")
    for src, count in source_stats.items():
        print(f"    - {src}: {count}")

    if not raw_events:
        print("\n[ABORT] No data collected. Check API keys and network.")
        sys.exit(1)

    # ── Step 2: Normalize ──────────────────────────────────────
    print("\n[2/4] Normalizing data...")
    processor = DataProcessor()
    events = processor.normalize(raw_events)

    # ── Step 3: Validate ──────────────────────────────────────
    print("\n[3/4] Validating records...")
    events = processor.validate(events)

    # ── Step 4: Deduplicate & merge sources ───────────────────
    print("\n[4/4] Deduplicating and merging sources...")
    events = processor.deduplicate(events)
    events = processor.source_count(events)

    # ── Export ────────────────────────────────────────────────
    output_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        config.OUTPUT_FILE
    )
    processor.export_csv(events, output_path)

    # ── Summary ───────────────────────────────────────────────
    multi_source = [e for e in events if e.get("Source Count", 0) >= 2]
    print("\n" + "=" * 55)
    print(f"  Final events:          {len(events)}")
    print(f"  Cross-verified (2+ sources): {len(multi_source)}")
    print(f"  Sources used:          {', '.join(source_stats.keys())}")
    print("=" * 55)


if __name__ == "__main__":
    run()
