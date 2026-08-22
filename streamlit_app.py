import os
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account
from dotenv import load_dotenv

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="Swedish Job Market Intelligence", layout="wide")
st.title("🇸🇪 Swedish Job Market: Skill & Market Insights")

# ── BigQuery connection ───────────────────────────────────────────────────────
@st.cache_resource
def get_bigquery_client() -> bigquery.Client:
    # On Streamlit Cloud: reads the [gcp_service_account] block you'll paste
    # into the app's Secrets settings.
    # Locally: falls back to a service-account JSON file on disk via .env.
    if "gcp_service_account" in st.secrets:
        credentials = service_account.Credentials.from_service_account_info(
            st.secrets["gcp_service_account"]
        )
        project = st.secrets["gcp_service_account"]["project_id"]
    else:
        key_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
        credentials = service_account.Credentials.from_service_account_file(key_path)
        project = os.environ["BQ_PROJECT"]

    return bigquery.Client(credentials=credentials, project=project)


# ── Data ──────────────────────────────────────────────────────────────────────
client = get_bigquery_client()
marts_dataset = os.environ.get("BQ_MARTS_DATASET", "marts")
df = client.query(f"SELECT * FROM `{client.project}.{marts_dataset}.fct_job_skills`").to_dataframe()

# Normalise city names to merge case duplicates (e.g. 'SOLNA' → 'Solna')
df["city"] = df["city"].str.title()
df["published_date"] = pd.to_datetime(df["published_date"])

SKILL_COLS = sorted([c for c in df.columns if c.startswith("has_")])
SKILL_LABELS = {c: c.replace("has_", "").replace("_", " ").title() for c in SKILL_COLS}
LABEL_TO_COL = {v: k for k, v in SKILL_LABELS.items()}

# ── Sidebar filters ───────────────────────────────────────────────────────────
st.sidebar.header("Market Filters")

# City filter
selected_cities = st.sidebar.multiselect(
    "Filter by City",
    options=sorted(df["city"].unique()),
    default=sorted(df["city"].unique()),
)

# Date range filter
min_date = df["published_date"].dt.date.min()
max_date = df["published_date"].dt.date.max()
date_range = st.sidebar.date_input(
    "Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

# Skill filter (OR logic)
selected_skill_labels = st.sidebar.multiselect(
    "Filter by Skills",
    options=sorted(SKILL_LABELS.values()),
)

# Remote toggle
remote_only = st.sidebar.toggle("Show Remote Jobs Only")

# ── Apply filters ─────────────────────────────────────────────────────────────
filtered_df = df[df["city"].isin(selected_cities)]

if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    start_date, end_date = date_range
    filtered_df = filtered_df[
        (filtered_df["published_date"].dt.date >= start_date)
        & (filtered_df["published_date"].dt.date <= end_date)
    ]

if selected_skill_labels:
    selected_cols = [LABEL_TO_COL[label] for label in selected_skill_labels]
    filtered_df = filtered_df[filtered_df[selected_cols].any(axis=1)]

if remote_only:
    filtered_df = filtered_df[filtered_df["is_remote"] == True]

# ── Empty-state guard ─────────────────────────────────────────────────────────
if filtered_df.empty:
    st.warning("No jobs match the current filters. Try widening your selection.")
    st.stop()

# ── Key Metrics ───────────────────────────────────────────────────────────────
cutoff_48h = date.today() - timedelta(days=2)
new_jobs_48h = (filtered_df["published_date"].dt.date >= cutoff_48h).sum()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Jobs Found", len(filtered_df))
m2.metric("Remote Opportunities", int(filtered_df["is_remote"].sum()))
m3.metric("Senior Roles", int(filtered_df["is_senior"].sum()))
m4.metric("New Jobs (Last 48 h)", int(new_jobs_48h))

# ── Bar charts ────────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.subheader("Top Skills in Demand")
    skill_counts = filtered_df[SKILL_COLS].sum().sort_values(ascending=False)
    skill_counts.index = [SKILL_LABELS[c] for c in skill_counts.index]
    st.bar_chart(skill_counts)

with col2:
    st.subheader("Top Hiring Companies")
    top_employers = filtered_df["employer_name"].value_counts().head(10)
    st.bar_chart(top_employers)

# ── Correlation Matrix ────────────────────────────────────────────────────────
st.subheader("Tech Stack Correlation Matrix")
st.caption("How often skills appear together in the same job posting (Pearson r).")

corr_df = (
    filtered_df[SKILL_COLS]
    .astype(int)
    .corr()
    .reset_index()
    .melt("index")
    .rename(columns={"index": "skill_x", "variable": "skill_y", "value": "correlation"})
)

corr_df["skill_x"] = corr_df["skill_x"].map(SKILL_LABELS)
corr_df["skill_y"] = corr_df["skill_y"].map(SKILL_LABELS)

base = alt.Chart(corr_df).encode(
    x=alt.X("skill_x:O", title=None, axis=alt.Axis(labelAngle=-45)),
    y=alt.Y("skill_y:O", title=None),
)

heatmap = base.mark_rect().encode(
    color=alt.Color(
        "correlation:Q",
        scale=alt.Scale(scheme="blues", domain=[0, 1]),
        legend=alt.Legend(title="r"),
    ),
    tooltip=[
        alt.Tooltip("skill_x:O", title="Skill A"),
        alt.Tooltip("skill_y:O", title="Skill B"),
        alt.Tooltip("correlation:Q", title="r", format=".2f"),
    ],
)

text_layer = base.mark_text(fontSize=9).encode(
    text=alt.Text("correlation:Q", format=".2f"),
    color=alt.condition(
        alt.datum.correlation > 0.55,
        alt.value("white"),
        alt.value("black"),
    ),
)

st.altair_chart(
    (heatmap + text_layer).properties(height=480),
    use_container_width=True,
)

# ── Latest Job Postings ───────────────────────────────────────────────────────
st.subheader("Latest Job Postings")
st.dataframe(
    filtered_df[["headline", "employer_name", "city", "published_date", "relevance"]]
    .sort_values("published_date", ascending=False)
    .head(15),
    use_container_width=True,
)
