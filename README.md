# Sweden Job Market Insights

A production-grade Modern Data Stack portfolio project demonstrating end-to-end data engineering: ingestion, transformation, AI enrichment, and BI delivery.

**Stack:** Python · Google BigQuery · dbt · Claude AI · Streamlit · GitHub Actions

## Architecture

```
JobTech API (Swedish public job search API)
      │
      ▼
Python Ingest (scripts/ingest_data.py)
  └─ Fetches live job postings across multiple search terms and loads
     them into BigQuery's `raw` dataset via the BigQuery Python client
      │
      ▼
BigQuery Raw Layer (raw dataset)
  └─ Immutable source table; no business logic applied
      │
      ▼
dbt Transformations (swedish_job_market/)
  ├─ Staging models  → clean, typed, renamed columns  (views, `staging` dataset)
  └─ Mart models     → skill-flagged job postings       (tables, `marts` dataset)
      │
      ▼
AI Enrichment (scripts/ai_enrichment.py)
  └─ Claude (claude-sonnet-4-6) generates per-record insights
     and writes them back to BigQuery as an enriched table
      │
      ▼
Streamlit (streamlit_app.py)
  └─ Connects directly to the BigQuery marts dataset
     to serve a live, interactive web dashboard
```

## Project Structure

```
Sweden-Job-Market-Insights/
├── swedish_job_market/
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/        # Staging layer (views)
│   │   └── marts/          # Business marts (tables)
│   └── macros/             # Reusable Jinja macros, incl. schema naming
├── scripts/
│   ├── ingest_data.py      # JobTech API → BigQuery raw loader
│   └── ai_enrichment.py    # LLM insight generation
├── streamlit_app.py        # Interactive web dashboard
├── .github/workflows/
│   └── daily_sync.yml      # Scheduled daily ingest + dbt run
├── data/                   # Local scratch data (git-ignored)
├── requirements.txt
├── gcp_key.json             # BigQuery service account key (git-ignored)
└── .env                     # Secrets (git-ignored)
```

## Deployment

The Streamlit dashboard is hosted on Streamlit Cloud and connects to BigQuery using a service account, configured as a `[gcp_service_account]` block in the app's Secrets settings. Locally, the same connection is made via a service account JSON key file referenced through environment variables.

Daily data refreshes are automated via GitHub Actions. A scheduled workflow runs the ingestion script and dbt transformations each day, keeping the BigQuery mart tables up to date so the dashboard always reflects the latest job market data without any manual intervention.

## Quick Start

```
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and fill in your credentials
cp .env.example .env   # edit .env with your BigQuery project ID and key path

# 3. Ingest the latest job postings from the JobTech API
python scripts/ingest_data.py

# 4. Run dbt transformations
cd swedish_job_market
dbt run

# 5. Generate AI insights
cd ..
python scripts/ai_enrichment.py

# 6. Run the dashboard locally
streamlit run streamlit_app.py
```
