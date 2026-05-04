import base64
import os
from datetime import date, timedelta

import altair as alt
import pandas as pd
import snowflake.connector
import streamlit as st
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from dotenv import load_dotenv

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="Swedish Job Market Intelligence", layout="wide")
st.title("🇸🇪 Swedish Job Market: Skill & Market Insights")


# ── Snowflake connection ──────────────────────────────────────────────────────
@st.cache_resource
def get_snowflake_connection():
    pem_bytes = base64.b64decode(os.environ["SNOWFLAKE_PRIVATE_KEY_B64"])
    p_key = serialization.load_pem_private_key(
        pem_bytes,
        password=None,
        backend=default_backend(),
    )
    pkb = p_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        private_key=pkb,
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "JOB_MARKET_DB"),
        schema="ANALYTICS_MARTS",
    )


# ── Data ──────────────────────────────────────────────────────────────────────
conn = get_snowflake_connection()
df = pd.read_sql("SELECT * FROM FCT_JOB_SKILLS", conn)

# Normalise city names to merge case duplicates (e.g. 'SOLNA' → 'Solna')
df["CITY"] = df["CITY"].str.title()

df["PUBLISHED_DATE"] = pd.to_datetime(df["PUBLISHED_DATE"])

SKILL_COLS = sorted([c for c in df.columns if c.startswith("HAS_")])
SKILL_LABELS = {c: c.replace("HAS_", "").replace("_", " ").title() for c in SKILL_COLS}
LABEL_TO_COL = {v: k for k, v in SKILL_LABELS.items()}

# ── Sidebar filters ───────────────────────────────────────────────────────────
st.sidebar.header("Market Filters")

# City filter
selected_cities = st.sidebar.multiselect(
    "Filter by City",
    options=sorted(df["CITY"].unique()),
    default=sorted(df["CITY"].unique()),
)

# Date range filter
min_date = df["PUBLISHED_DATE"].dt.date.min()
max_date = df["PUBLISHED_DATE"].dt.date.max()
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
filtered_df = df[df["CITY"].isin(selected_cities)]

# Date range — guard against the widget returning a single date mid-selection
if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    start_date, end_date = date_range
    filtered_df = filtered_df[
        (filtered_df["PUBLISHED_DATE"].dt.date >= start_date)
        & (filtered_df["PUBLISHED_DATE"].dt.date <= end_date)
    ]

# Skills (OR): keep rows where at least one selected skill is True
if selected_skill_labels:
    selected_cols = [LABEL_TO_COL[label] for label in selected_skill_labels]
    filtered_df = filtered_df[filtered_df[selected_cols].any(axis=1)]

if remote_only:
    filtered_df = filtered_df[filtered_df["IS_REMOTE"] == True]

# ── Empty-state guard ─────────────────────────────────────────────────────────
if filtered_df.empty:
    st.warning("No jobs match the current filters. Try widening your selection.")
    st.stop()

# ── Key Metrics ───────────────────────────────────────────────────────────────
cutoff_48h = date.today() - timedelta(days=2)
new_jobs_48h = (filtered_df["PUBLISHED_DATE"].dt.date >= cutoff_48h).sum()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Jobs Found", len(filtered_df))
m2.metric("Remote Opportunities", int(filtered_df["IS_REMOTE"].sum()))
m3.metric("Senior Roles", int(filtered_df["IS_SENIOR"].sum()))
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
    top_employers = filtered_df["EMPLOYER_NAME"].value_counts().head(10)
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
    filtered_df[["HEADLINE", "EMPLOYER_NAME", "CITY", "PUBLISHED_DATE", "RELEVANCE"]]
    .sort_values("PUBLISHED_DATE", ascending=False)
    .head(15),
    use_container_width=True,
)
