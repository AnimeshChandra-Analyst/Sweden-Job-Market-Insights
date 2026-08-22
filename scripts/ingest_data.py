import os
import time
import requests
import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://jobsearch.api.jobtechdev.se/search"

SEARCH_TERMS = [
    "Data Analyst",
    "Data Engineer",
    "BI Developer",
    "Business Intelligence Analyst",
    "Business Analyst",
    "Market Analyst",
    "Market Intelligence Analyst",
]


def fetch_jobs(search_term: str, limit: int = 50) -> list[dict]:
    resp = requests.get(API_URL, params={"q": search_term, "limit": limit}, timeout=30)
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    print(f"  '{search_term}': {len(hits)} ads fetched")
    return hits


def flatten_hit(hit: dict, search_term: str, ingested_at: str) -> dict:
    # NOTE: columns are lowercase here (not uppercase like the old Snowflake
    # version). Snowflake auto-uppercases unquoted identifiers, BigQuery
    # doesn't -- it just stores whatever case you give it. Lowercase is the
    # BigQuery convention and matches what the dbt models expect.
    return {
        "id": hit.get("id", ""),
        "headline": hit.get("headline", ""),
        "employer_name": (hit.get("employer") or {}).get("name", ""),
        "work_place_city": (hit.get("workplace_address") or {}).get("city", ""),
        "description_text": (hit.get("description") or {}).get("text", ""),
        "published_at": hit.get("publication_date", ""),
        "application_deadline": hit.get("application_deadline", ""),
        "ad_url": hit.get("webpage_url", ""),
        "relevance": hit.get("relevance", None),
        "search_term": search_term,
        "ingested_at": ingested_at,
    }


def get_bigquery_client() -> bigquery.Client:
    """
    Locally: GOOGLE_APPLICATION_CREDENTIALS in your .env should point to the
    path of the service-account JSON key file you downloaded from GCP.
    In GitHub Actions: the workflow writes that same JSON to a file on disk
    and points this env var at it the same way -- nothing else changes.
    """
    key_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
    credentials = service_account.Credentials.from_service_account_file(key_path)
    return bigquery.Client(credentials=credentials, project=os.environ["BQ_PROJECT"])


def run_ingestion() -> None:
    ingested_at = datetime.now(timezone.utc).isoformat()
    all_rows: list[dict] = []

    print("Fetching job ads from JobTech API...")
    for term in SEARCH_TERMS:
        hits = fetch_jobs(term)
        for hit in hits:
            all_rows.append(flatten_hit(hit, term, ingested_at))
        time.sleep(0.5)  # polite rate limiting

    df = pd.DataFrame(all_rows)
    before = len(df)
    df = df.drop_duplicates(subset="id", keep="first").reset_index(drop=True)
    print(f"\nDeduplication: {before} rows -> {len(df)} unique ads")

    print("\nConnecting to BigQuery...")
    client = get_bigquery_client()
    dataset = os.environ.get("BQ_RAW_DATASET", "raw")
    table_id = f"{client.project}.{dataset}.raw_job_ads"

    # write_disposition="WRITE_TRUNCATE" replaces the table's contents each
    # run -- this is the BigQuery equivalent of overwrite=True in write_pandas.
    job_config = bigquery.LoadJobConfig(
        write_disposition="WRITE_TRUNCATE",
        autodetect=True,
    )
    load_job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
    load_job.result()  # blocks until the load finishes, and raises if it failed

    print(f"Loaded {len(df)} rows into {table_id}")


if __name__ == "__main__":
    run_ingestion()
