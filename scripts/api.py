"""
Minimal API — exposes pipeline trigger endpoint for n8n orchestration.

Endpoints:
  POST /pipeline/run   — run full pipeline, return summary + events
  GET  /health         — health check
"""

import os
import sys
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from crawlers import TicketmasterCrawler, MusicBrainzCrawler, WikipediaCrawler
from processor import DataProcessor

app = FastAPI(title="Tour Crawler API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/pipeline/run")
def run_pipeline():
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

    if not raw_events:
        return {"success": False, "error": "No data collected", "events": []}

    processor = DataProcessor()
    events = processor.normalize(raw_events)
    events = processor.validate(events)
    events = processor.deduplicate(events)
    events = processor.source_count(events)

    output_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        config.OUTPUT_FILE,
    )
    processor.export_csv(events, output_path)

    cross_verified = sum(1 for e in events if e.get("Source Count", 0) >= 2)

    return {
        "success": True,
        "total_events": len(events),
        "cross_verified": cross_verified,
        "sources": source_stats,
        "events": events,
    }


if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8002, reload=True)
