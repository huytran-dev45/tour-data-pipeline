import os
from dotenv import load_dotenv

load_dotenv()

TICKETMASTER_API_KEY = os.getenv("TICKETMASTER_API_KEY", "")

TICKETMASTER_BASE_URL = "https://app.ticketmaster.com/discovery/v2"
MUSICBRAINZ_BASE_URL = "https://musicbrainz.org/ws/2"

ARTIST = "Coldplay"
TOUR_NAME = "Music of the Spheres World Tour"
WIKIPEDIA_URL = "https://en.wikipedia.org/wiki/Music_of_the_Spheres_World_Tour"
MUSICBRAINZ_ARTIST_MBID = "cc197bad-dc9c-440d-a5b5-d52ba2e14234"

OUTPUT_DIR = "../output"
OUTPUT_FILE = f"{OUTPUT_DIR}/coldplay_tour_events.csv"

REQUEST_TIMEOUT = 15
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}
