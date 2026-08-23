{{ config(materialized='view') }}

with source as (
    select * from {{ source('raw', 'raw_job_ads') }}
),

staged as (
    select
        id,
        headline,
        employer_name,
        -- Keep your excellent cleaning logic for City
        coalesce(nullif(trim(work_place_city), ''), 'Unknown') as city,
        description_text as description,
        -- BigQuery needs a clean YYYY-MM-DD string to cast to DATE, but the
        -- API gives us a full timestamp like '2026-07-27T16:15:50'. Take just
        -- the first 10 characters (the date part), and use SAFE.CAST so a
        -- blank or malformed deadline becomes NULL instead of failing the
        -- whole build.
        safe_cast(substr(published_at, 1, 10) as date) as published_date,
        safe_cast(substr(application_deadline, 1, 10) as date) as deadline,
        relevance,
        search_term,
        ad_url
    from source
    where headline is not null
      and trim(headline) <> ''
      -- Keep only headlines matching the specific role types we actually
      -- want to track. Tune this list if you notice a relevant role type
      -- getting filtered out, or noise still slipping through.
      and (
        lower(headline) like '%analyst%'
        or lower(headline) like '%analytics%'
        or lower(headline) like '%data scientist%'
        or lower(headline) like '%data engineer%'
        or lower(headline) like '%bi developer%'
      )
)

select * from staged
