# Stage 1 - Submitted Solution

**Artist:** Coldplay  
**Tour:** Music of the Spheres World Tour  
**Submitted by:** Huy Tran

---

## Part A - Pipeline Summary

**Sources used:**
- **Wikipedia** - scraped tour leg tables (year in section header, day+month in cells, `rowspan` handled, footnote markers stripped)
- **MusicBrainz** - free open API, no auth needed. Returns structured events with venue name, city, coordinates
- **Ticketmaster** - Discovery API (free key). Upcoming confirmed dates with ticket links

**Results:**
- **334 unique events** after deduplication
- **61 events cross-verified** by 2+ independent sources
- Date range: 2022-03-18 → 2025-09-12
- Geography: 40+ countries across 6 continents

**Process:**
1. Fetch from each source independently
2. Normalize: strip footnote markers `[i]`, ISO date format, city/venue name aliases
3. Validate: required fields non-empty, valid date, reject attendance/totals rows
4. Deduplicate on `(artist, city_prefix, venue_normalized, date)` - same event from multiple sources merged into one row, all source URLs listed
5. Export sorted CSV with `Source Count` column (2+ = cross-verified, highest confidence)

**Output:** `output/coldplay_tour_events.csv`

| Column | Description |
|--------|-------------|
| Artist | Artist name |
| Tour | Tour name |
| City | City, Country |
| Venue | Venue name (normalized) |
| Date | YYYY-MM-DD |
| Sources | Comma-separated source URLs |
| Source Count | Number of distinct sources (2+ = cross-verified) |
| Status | `Pending Review` / `Approved` / `Rejected` |
| Notes | Operator notes |
| Reviewed By | Who reviewed |
| Reviewed At | Timestamp of review |

---

## Automation & Operator Review (n8n + Google Sheets)

A lightweight n8n workflow handles scheduling, pipeline trigger, and Google Sheets sync:

- **Trigger:** manual or weekly schedule
- **Run pipeline** → fetch + normalize + dedup → write CSV
- **Push to Google Sheet** ([Tour Review Dashboard](https://docs.google.com/spreadsheets/d/1DOpzX-hrDO_w4ECjGJxAbs-9bG3ezi0RRpJ7SVQ2ap0)) for operator review

**Review / Approve flow:**
1. Pipeline runs → events land in Google Sheet with `Status = Pending Review`
2. Operator opens the sheet, reviews each row - updates `Status` to `Approved` or `Rejected`, adds notes if needed
3. Approved events are ready to publish; rejected ones are excluded from downstream use
4. All changes are logged with `Reviewed By` + `Reviewed At` timestamp

No developer needed at any step - the sheet is the operator interface.

**Why this stack:**
Chosen for speed of demo - Python for data logic, n8n to wire it together without boilerplate, Google Sheets as an instant operator UI with zero setup.

**When to upgrade:**
- Replace Google Sheets with **PostgreSQL** once data volume or query complexity grows
- Add **Slack / email notifications** via n8n when a pipeline run completes or a new batch needs review
- Add a **dashboard** (Metabase, Retool, or custom) for better data visualization and filtering
- Add **role-based access** once multiple team members are reviewing data

---

## Part B - System Design

**Concerts** - new tours appear weekly with no fixed calendar:  
Weekly cron scans news feeds, Spotify artist pages, social signals → LLM extracts candidate tour announcements (artist, rough dates, region) → human reviews a short queue and approves → on approval, expansion job triggers automatically to pull full event list from ticket APIs + verify across 2+ sources.

**Sports** - leagues with fixed annual schedules:  
Annual seed import from official league APIs (ESPN, UEFA, etc.) → no LLM needed, data is already structured → weekly diff job checks for fixture changes (postponements, venue swaps) → only changed records are updated.

**Cultural** - known recurring events, infrequent changes:  
Maintain an event registry with official source URLs → monthly re-check via lightweight scraper → flag records where date, venue, or status changed → human confirms or auto-updates based on source authority score.

**AI: YES** → unstructured text (press releases, social posts, news) to extract artist/tour/dates; fuzzy deduplication across sources with different name formatting.  
**AI: NO** → structured API responses; date formatting; URL validation; scheduling logic; anything deterministic.

---

## Part C - Backend / Operator Thinking

Each discovered tour enters a simple status workflow: `detected → pending_review → approved → expanding → live`.

A lightweight operator interface (e.g. Google Sheet or internal dashboard) shows the pending queue. Operators click **Approve** or **Reject** - no code involved.

Approval fires a webhook → backend expansion job runs automatically, pulls full event list, validates, stores.

Operators can edit any event field via a form - changes saved with timestamp + author log. Re-validation runs on save.

**Publish** is a status toggle, not a deploy. Toggling to `live` updates a flag in DB; the website reads from a cached API layer (e.g. Redis TTL). No developer needed.

All actions are logged. Rollback = flip status back to `approved`.

---

## Run

```bash
cd scripts
pip install -r requirements.txt
cp .env.example .env    # add TICKETMASTER_API_KEY (optional)
python pipeline.py
```

Output: `output/coldplay_tour_events.csv`
