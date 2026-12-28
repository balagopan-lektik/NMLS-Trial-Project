import os
from typing import Any
import requests
from dotenv import load_dotenv

load_dotenv()

DATASET_ID = "gd_m6gjtfmeh43we6cqc"
API_URL = "https://api.brightdata.com/datasets/v3/scrape"


def fetch_url(url: str) -> dict[str, Any]:
    """Scrape a single URL using Bright Data's Fetch API."""
    api_key = os.getenv("BRIGHTDATA_API_KEY")
    if not api_key:
        raise ValueError("BRIGHTDATA_API_KEY is missing from your .env file.")

    payload = {
        "input": [{"url": url}],
        "limit_per_input": None,
    }

    response = requests.post(
        API_URL,
        params={
            "dataset_id": DATASET_ID,
            "notify": "false",
            "include_errors": "true",
        },
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    return response.json()