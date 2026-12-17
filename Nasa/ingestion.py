
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from logging.handlers import RotatingFileHandler
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (
    API_BASE_URL,NASA_API_KEY,PAGE_SIZE,TIMEOUT,
    MAX_RETRIES,RAW_DIR,STATE_DIR,LOG_DIR,CHECKPOINT_FILE,MANIFEST_FILE
)

# 1. LOGGING CONFIGURATION
logger = logging.getLogger("nasa_ingestion")
logger.setLevel(logging.INFO)

formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
file_handler = RotatingFileHandler(
    LOG_DIR / "ingestion.log",
    maxBytes=5 * 1024 * 1024,
    backupCount=3
)

console_handler = logging.StreamHandler()

file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

if not logger.handlers:
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


# 2. CREATE HTTP SESSION WITH RETRIES
def create_session():

    retry_strategy = Retry(
        total=MAX_RETRIES,connect=MAX_RETRIES,read=MAX_RETRIES,status=MAX_RETRIES,
        backoff_factor=1,status_forcelist=[429,500,502,503,504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
        raise_on_status=False
    )

    adapter = HTTPAdapter(
        max_retries=retry_strategy
    )

    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    session.headers.update({
        "Accept": "application/json",
        "User-Agent": "Mini-NASA-Data-Ingestion/1.0"
    })

    logger.info("HTTP session created")

    return session

# 3. SAVE JSON SAFELY
def save_json(data, file_path):

    file_path = Path(file_path)

    temp_path = file_path.with_suffix(
        file_path.suffix + ".tmp"
    )
    with open(temp_path, "w", encoding="utf-8") as file:

        json.dump(data,file,indent=4,ensure_ascii=False)

    os.replace(temp_path, file_path)

# 4. LOAD CHECKPOINT
def load_checkpoint():

    if CHECKPOINT_FILE.exists():

        with open(CHECKPOINT_FILE,"r",encoding="utf-8") as file:
            checkpoint = json.load(file)

        logger.info("Existing checkpoint found")

        return checkpoint

    logger.info("No checkpoint found")

    return None

# 5. SAVE CHECKPOINT
def save_checkpoint(checkpoint):


    save_json(checkpoint,CHECKPOINT_FILE)

    logger.info(
        "Checkpoint saved | Next page: %s",
        checkpoint["next_page"]
    )

# 6. FETCH ONE PAGE FROM NASA API
def fetch_page(session, page_number):

    params = {"api_key": NASA_API_KEY,
        "page": page_number,
        "size": PAGE_SIZE
    }

    logger.info(
        "Requesting NASA API | Page: %s",
        page_number
    )

    response = session.get(API_BASE_URL,params=params,timeout=TIMEOUT
    )

    response.raise_for_status()

    payload = response.json()

    # Validate response structure
    if not isinstance(payload, dict):

        raise ValueError(
            "API returned an invalid JSON structure"
        )

    if "near_earth_objects" not in payload:

        raise ValueError(
            "Missing near_earth_objects in API response"
        )

    if "page" not in payload:

        raise ValueError(
            "Missing pagination information"
        )

    api_page = payload["page"]

    if api_page["number"] != page_number:

        raise ValueError(
            "API returned an unexpected page number"
        )

    records = payload["near_earth_objects"]

    if not isinstance(records, list):

        raise ValueError(
            "near_earth_objects must be a list"
        )

    logger.info("Received %s records from page %s",len(records),page_number)

    return payload

# 7. LOAD OR CREATE MANIFEST
def load_manifest():

    if MANIFEST_FILE.exists():

        with open(MANIFEST_FILE,"r",encoding="utf-8") as file:
            return json.load(file)

    return {}

# 8. MAIN INGESTION FUNCTION
def run_ingestion():

    session = create_session()

    try:

        # Check whether a previous run exists
        checkpoint = load_checkpoint()

        if checkpoint and not checkpoint["completed"]:

            run_id = checkpoint["run_id"]

            next_page = checkpoint["next_page"]

            run_dir = RAW_DIR / run_id

            logger.info(
                "Resuming previous ingestion | Page: %s",
                next_page
            )

        else:

            # Start a new ingestion run
            run_id = datetime.now(
                timezone.utc
            ).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]

            run_dir = RAW_DIR / run_id

            run_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            next_page = 0

            checkpoint = {
                "run_id": run_id,
                "next_page": next_page,
                "records_saved": 0,
                "total_pages": None,
                "completed": False
            }

            save_checkpoint(checkpoint)

            logger.info(
                "New ingestion started | Run ID: %s",
                run_id
            )

        run_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        # Load existing manifest
        manifest = load_manifest()

        manifest.setdefault(run_id, {
            "started_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "status": "running",
            "pages": {}
        })

        run_manifest = manifest[run_id]

        run_manifest["status"] = "running"

        save_json(manifest, MANIFEST_FILE)

        # ------------------------------------------
        # PAGINATION LOOP
        # ------------------------------------------
        MAX_PAGES = 5
        payload = fetch_page(session, next_page)

        total_pages = payload["page"]["total_pages"]
        
        while next_page < total_pages and next_page < MAX_PAGES:

            # Fetch one page
            payload = fetch_page(
                session,
                next_page
            )

            records = payload["near_earth_objects"]

            page_info = payload["page"]

            total_pages = page_info["total_pages"]

            total_elements = page_info["total_elements"]

            # Store total page count in checkpoint
            checkpoint["total_pages"] = total_pages

            # Save raw API response
            page_file = run_dir / (
                f"page_{next_page:04d}.json"
            )

            save_json(
                payload,
                page_file
            )

            logger.info(
                "Raw data saved: %s",
                page_file.name
            )

            # Update manifest using page number as key
            run_manifest["pages"][str(next_page)] = {
                "file": page_file.name,
                "records": len(records),
                "saved_at": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            run_manifest["total_elements"] = total_elements

            # Move to next page
            next_page += 1

            # Update checkpoint
            checkpoint["next_page"] = next_page

            checkpoint["records_saved"] = sum(
                item["records"]
                for item in run_manifest["pages"].values()
            )

            checkpoint["total_pages"] = total_pages

            save_checkpoint(checkpoint)

            save_json(
                manifest,
                MANIFEST_FILE
            )

            # Check whether all pages are retrieved
            if next_page >= total_pages:

                break

        # INGESTION COMPLETED
        checkpoint["completed"] = True

        save_checkpoint(checkpoint)

        run_manifest["status"] = "completed"

        run_manifest["completed_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        run_manifest["records_saved"] = (
            checkpoint["records_saved"]
        )

        save_json(
            manifest,
            MANIFEST_FILE
        )

        logger.info(
            "INGESTION COMPLETED | Total records: %s",
            checkpoint["records_saved"]
        )

    except requests.exceptions.Timeout:

        logger.exception(
            "API request timed out"
        )

        raise

    except requests.exceptions.HTTPError:

        logger.exception(
            "HTTP error from NASA API"
        )

        raise

    except requests.exceptions.RequestException:

        logger.exception(
            "Network or request error"
        )

        raise

    except requests.exceptions.JSONDecodeError:

        logger.exception(
            "API returned invalid JSON"
        )

        raise

    except (ValueError, KeyError, TypeError):

        logger.exception(
            "Data validation or response structure error"
        )

        raise

    except Exception:

        logger.exception(
            "Unexpected ingestion failure"
        )

        raise

    finally:

        session.close()

        logger.info("HTTP session closed")


# 9. PROGRAM ENTRY POINT
if __name__ == "__main__":

    try:
        run_ingestion()
    except Exception:
        logger.error("Ingestion process failed")
        raise
