import os
import time
import requests
import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://jobsearch.api.jobtechdev.se/search"

# Only keep postings published within this many days. This is what actually
# keeps the dashboard "recent" -- the API itself does NOT filter or sort by
# date by default, it ranks by relevance to the search term, so without this
# a 5-month-old posting can rank just as high as one from today. Tune this
# number if you want a wider or narrower window.
MAX_AGE_DAYS = 30

# How many pages of up to 50 results to pull per search term before giving
# up. This exists so a popular term (e.g. "Data Engineer") isn't silently
# capped at just the top 50 most *relevant* results -- we look further into
# the list so genuinely recent postings that rank lower on relevance still
# get a chance to be seen, before the recency filter below decides what
# actually stays.
MAX_PAGES = 3
PAGE_SIZE = 50

SEARCH_TERMS = [
    "Data Analyst",
    "Data Engineer",
    "Analytics Engineer",
    "BI Analyst",
    "BI Developer",
    "Market Intelligence Analyst",
    "Marketing Analyst",
    "Commercial Analyst",
    "Digital Analyst",
    "Data Scientist",
    "Product Analyst",
    "Consumer Analyst",
    "Junior Data Analyst",
]


def fetch_jobs(search_term: str) -> list[dict]:
    all_hits: list[dict] = []
    offset = 0

    for page in range(MAX_PAGES):
        resp = requests.get(
            API_URL,
            params={"q": search_term, "limit": PAGE_SIZE, "offset": offset},
            timeout=30,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])

        if not hits:
            break

        all_hits.extend(hits)

        if len(hits) < PAGE_SIZE:
            # Fewer results than we asked for means we've reached the end
            break

        offset += PAGE_SIZE
        time.sleep(0.3)  # polite rate limiting between pages

    print(f"  '{search_term}': {len(all_hits)} ads fetched (before recency filter)")
    return all_hits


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

    # Drop anything older than MAX_AGE_DAYS. The API's own relevance-based
    # ranking has no concept of "recent" -- this is the step that actually
    # enforces it, based on the real published date rather than trusting
    # search rank.
    published_parsed = pd.to_datetime(df["published_at"], errors="coerce", utc=True)
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    before_recency = len(df)
    df = df[published_parsed >= cutoff].reset_index(drop=True)
    print(f"Recency filter (last {MAX_AGE_DAYS} days): {before_recency} rows -> {len(df)} rows")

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
