import os
import json
import anthropic
import snowflake.connector
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def get_snowflake_connection():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
    )


def fetch_mart_data(query: str) -> pd.DataFrame:
    conn = get_snowflake_connection()
    try:
        return pd.read_sql(query, conn)
    finally:
        conn.close()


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
    enriched_df["AI_INSIGHT"] = [r.get("insight", "") for r in enriched]

    conn = get_snowflake_connection()
    try:
        from snowflake.connector.pandas_tools import write_pandas

        write_pandas(
            conn=conn,
            df=enriched_df,
            table_name=output_table.upper(),
            auto_create_table=True,
            overwrite=True,
        )
        print(f"Wrote enriched data to {output_table}")
    finally:
        conn.close()


if __name__ == "__main__":
    run_enrichment(
        query="SELECT * FROM MARTS.SAMPLE_MART LIMIT 100",
        context="Sales performance data summarized by region and product category.",
        output_table="AI_ENRICHED_MART",
    )
