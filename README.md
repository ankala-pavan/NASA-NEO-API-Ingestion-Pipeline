# NASA-NEO-API-Ingestion-Pipeline

A Python-based data ingestion project that collects Near-Earth Object (NEO) data from NASA's public API and stores the raw responses locally in JSON format.

Automated execution using 
# Windows Task Scheduler.
## Features

- API data retrieval using Python Requests.
- Pagination to fetch data page by page.
- Request timeouts and automatic retries.
- API response validation.
- Raw JSON data storage.
- Checkpointing to resume interrupted ingestion.
- Logging for execution monitoring.
- Manifest tracking for ingested pages.
- Automated execution using Windows Task Scheduler.

## Tech Stack

- Python
- Requests
- NASA Open API
- JSON
- python-dotenv
- urllib3
- Windows Task Scheduler

## Pipeline Flow

```text
NASA API
   |
   v
Data Ingestion
   |
   v
Response Validation
   |
   v
Raw JSON Storage
   |
   v
Checkpoint & Manifest
   |
   v
Execution Logs
```

## Project Structure

```text
nasa-neo-ingestion/
├── config.py
├── ingestion.py
├── .env
├── requirements.txt
|__ .gitignore
|__ .env.example
```

## Setup

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Create a `.env` file and add your NASA API key:

```env
NASA_API_KEY=your_api_key
```

5. Run the pipeline:

```bash
python ingestion.py
```

## Automation

Windows Task Scheduler is used to execute the ingestion script automatically every two hours.

## Objective

To understand and implement the fundamentals of reliable data ingestion, API communication, error handling, checkpoint-based recovery, and scheduled pipeline execution.
