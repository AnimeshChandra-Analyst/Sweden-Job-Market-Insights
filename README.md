# Snowflake dbt Pipeline

A production-grade Modern Data Stack portfolio project demonstrating end-to-end data engineering: ingestion, transformation, AI enrichment, and BI delivery.

**Stack:** Python · Snowflake · dbt · Claude AI · Streamlit · GitHub Actions

---

## Architecture

```
Local CSV Files
      │
      ▼
Python Ingest (scripts/ingest_data.py)
  └─ snowflake-connector-python loads raw CSVs into Snowflake RAW schema
      │
      ▼
Snowflake Raw Layer
  └─ Immutable source tables; no business logic applied
      │
      ▼
dbt Transformations (dbt_project/)
  ├─ Staging models  → clean, typed, renamed columns  (views)
  └─ Mart models     → business aggregations           (tables)
      │
      ▼
AI Enrichment (scripts/ai_enrichment.py)
  └─ Claude (claude-sonnet-4-6) generates per-record insights
     and writes them back to Snowflake as AI_ENRICHED_MART
      │
      ▼
Streamlit (streamlit_app.py)
  └─ Connects directly to Snowflake mart + enriched tables
     to serve a live, interactive web dashboard
```

---

## Project Structure

```
snowflake-dbt-pipeline/
├── dbt_project/
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/        # Staging layer (views)
│   │   └── marts/          # Business marts (tables)
│   ├── seeds/              # Static reference CSVs
│   └── macros/             # Reusable Jinja macros
├── scripts/
│   ├── ingest_data.py      # CSV → Snowflake raw loader
│   └── ai_enrichment.py    # LLM insight generation
├── streamlit_app.py        # Interactive web dashboard
├── data/                   # Local CSVs (git-ignored)
├── requirements.txt
└── .env                    # Secrets (git-ignored)
```

---

## Deployment

The Streamlit dashboard is hosted on **Streamlit Cloud** and connects to Snowflake using a private key stored as a base64-encoded secret (`SNOWFLAKE_PRIVATE_KEY_B64`). All other credentials (`SNOWFLAKE_USER`, `SNOWFLAKE_ACCOUNT`, etc.) are set as environment variables in the Streamlit Cloud project settings.

Daily data refreshes are automated via **GitHub Actions**. A scheduled workflow runs the ingestion script and dbt transformations each day, keeping the Snowflake mart tables up to date so the dashboard always reflects the latest job market data without any manual intervention.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and fill in your credentials
cp .env.example .env   # edit .env with your values

# 3. Ingest a CSV into Snowflake
python scripts/ingest_data.py data/your_file.csv RAW_TABLE_NAME

# 4. Run dbt transformations
cd dbt_project
dbt run

# 5. Generate AI insights
python scripts/ai_enrichment.py

# 6. Run the dashboard locally
streamlit run streamlit_app.py
```
