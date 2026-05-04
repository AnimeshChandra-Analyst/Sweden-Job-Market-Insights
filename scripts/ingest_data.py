import os
import time
import requests
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from datetime import datetime, timezone
from pathlib import Path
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
    return {
        "ID": hit.get("id", ""),
        "HEADLINE": hit.get("headline", ""),
        "EMPLOYER_NAME": (hit.get("employer") or {}).get("name", ""),
        "WORK_PLACE_CITY": (hit.get("workplace_address") or {}).get("city", ""),
        "DESCRIPTION_TEXT": (hit.get("description") or {}).get("text", ""),
        "PUBLISHED_AT": hit.get("publication_date", ""),
        "APPLICATION_DEADLINE": hit.get("application_deadline", ""),
        "AD_URL": hit.get("webpage_url", ""),
        "RELEVANCE": hit.get("relevance", None),
        "SEARCH_TERM": search_term,
        "INGESTED_AT": ingested_at,
    }


def _load_private_key():
    key_path = Path(__file__).parent.parent / "snowflake_key.p8"
    return load_pem_private_key(key_path.read_bytes(), password=None)


def get_snowflake_connection():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key=_load_private_key(),
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    )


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
    df = df.drop_duplicates(subset="ID", keep="first").reset_index(drop=True)
    print(f"\nDeduplication: {before} rows -> {len(df)} unique ads")

    print("\nConnecting to Snowflake...")
    conn = get_snowflake_connection()
    try:
        _, num_chunks, num_rows, _ = write_pandas(
            conn=conn,
            df=df,
            table_name="RAW_JOB_ADS",
            auto_create_table=True,
            overwrite=True,
        )
        print(f"Loaded {num_rows} rows into RAW_JOB_ADS ({num_chunks} chunk(s))")
    finally:
        conn.close()


if __name__ == "__main__":
    run_ingestion()
