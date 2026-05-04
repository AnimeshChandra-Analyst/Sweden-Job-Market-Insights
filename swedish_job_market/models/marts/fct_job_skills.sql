{{ config(materialized='table') }}

with base as (
    select * from {{ ref('stg_job_ads') }}
),

skills as (
    select
        id,
        headline,
        employer_name,
        city,
        published_date,
        deadline,
        relevance,
        search_term,

        -- Skill flags
        description ilike '%python%'                                                         as has_python,
        description ilike '%sql%'                                                            as has_sql,
        (description ilike '%aws%' or description ilike '%amazon web services%')            as has_aws,
        description ilike '%azure%'                                                          as has_azure,
        (description ilike '%power bi%')                                                     as has_power_bi,
        description ilike '%tableau%'                                                        as has_tableau,
        description ilike '%excel%'                                                          as has_excel,
        description ilike '%dbt%'                                                            as has_dbt,
        description ilike '%snowflake%'                                                      as has_snowflake,
        (description ilike '%bigquery%' or description ilike '%google bigquery%')           as has_bigquery,
        description ilike '%power query%'                                                    as has_power_query,
        (description ilike '%automation%' or description ilike '%automatisering%')          as has_automation,
        (description ilike '%data visualization%' or description ilike '%data visualisation%' or description ilike '%datavisualisering%') as has_data_visualization,
        (description ilike '%report%' or description ilike '%rapportering%')                as has_reports,

        -- Insight flags
        (description ilike '%remote%' or description ilike '%distans%' or description ilike '%hemifrån%') as is_remote,
        (description ilike '%senior%' or description ilike '%lead%' or description ilike '%erfaren%')      as is_senior,
        (description ilike '%junior%' or description ilike '%entry%' or description ilike '%trainee%')     as is_junior

    from base
)

select * from skills