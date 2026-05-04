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
        published_at::date as published_date,
        -- Clean up the deadline date
        application_deadline::date as deadline,
        relevance,
        search_term,
        ad_url
    from source
    where headline is not null
      and trim(headline) <> ''
)

select * from staged


