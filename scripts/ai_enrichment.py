import os
import json
import anthropic
import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def get_bigquery_client() -> bigquery.Client:
    key_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
    credentials = service_account.Credentials.from_service_account_file(key_path)
    return bigquery.Client(credentials=credentials, project=os.environ["BQ_PROJECT"])


def fetch_mart_data(query: str) -> pd.DataFrame:
    bq_client = get_bigquery_client()
    return bq_client.query(query).to_dataframe()


def enrich_with_llm(records: list[dict], context: str) -> list[dict]:
    """Send a batch of records to Claude for insight generation."""
    prompt = f"""You are a data analyst. Given the following dataset context and records,
provide a concise JSON array of insights — one object per record — with an "insight" key
containing a 1-2 sentence business observation.

Context: {context}

Records:
{json.dumps(records, indent=2, default=str)}

Return ONLY a valid JSON array, no markdown fencing."""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    return json.loads(message.content[0].text)


def run_enrichment(query: str, context: str, output_table: str) -> None:
    df = fetch_mart_data(query)
    records = df.to_dict(orient="records")

    print(f"Enriching {len(records)} records...")
    enriched = enrich_with_llm(records, context)

    enriched_df = df.copy()
    enriched_df["ai_insight"] = [r.get("insight", "") for r in enriched]

    bq_client = get_bigquery_client()
    dataset = os.environ.get("BQ_MARTS_DATASET", "marts")
    table_id = f"{bq_client.project}.{dataset}.{output_table.lower()}"

    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE", autodetect=True)
    load_job = bq_client.load_table_from_dataframe(enriched_df, table_id, job_config=job_config)
    load_job.result()

    print(f"Wrote enriched data to {table_id}")


if __name__ == "__main__":
    # This used to point at "MARTS.SAMPLE_MART", which doesn't exist anywhere
    # in your actual pipeline -- that looked like leftover starter code.
    # Pointed at your real mart instead:
    run_enrichment(
        query="SELECT * FROM `marts.fct_job_skills` LIMIT 100",
        context="Swedish job market postings summarized by skill and city.",
        output_table="ai_enriched_mart",
    )
