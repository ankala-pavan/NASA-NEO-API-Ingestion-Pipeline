
import os
from pathlib import Path

from dotenv import load_dotenv


# Project directory
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env
load_dotenv(BASE_DIR / ".env")


# API configuration
API_BASE_URL = "https://api.nasa.gov/neo/rest/v1/neo/browse"

NASA_API_KEY = os.getenv("NASA_API_KEY")

if not NASA_API_KEY:
    raise ValueError(
        "NASA_API_KEY is missing. Add it to your .env file."
    )


# Pagination configuration
PAGE_SIZE = int(os.getenv("PAGE_SIZE", "20")) #python read env variable as string, convert to int.
# however if the env variable is not set, default to 20


# Request configuration
TIMEOUT_CONNECT = int(os.getenv("TIMEOUT_CONNECT", "5"))
TIMEOUT_READ = int(os.getenv("TIMEOUT_READ", "30"))

TIMEOUT = (TIMEOUT_CONNECT, TIMEOUT_READ)

MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))


# Storage directories
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
STATE_DIR = DATA_DIR / "state"
LOG_DIR = BASE_DIR / "logs"


# Create directories if they do not exist
for directory in [RAW_DIR, STATE_DIR, LOG_DIR]:
    directory.mkdir(parents=True, exist_ok=True)


# Checkpoint and manifest files
CHECKPOINT_FILE = STATE_DIR / "nasa_checkpoint.json"
MANIFEST_FILE = STATE_DIR / "nasa_manifest.json"
