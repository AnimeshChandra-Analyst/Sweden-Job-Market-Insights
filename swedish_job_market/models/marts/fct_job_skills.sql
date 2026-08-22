{{ config(materialized='table') }}

with base as (
    select
        *,
        lower(description) as description_lower
    from {{ ref('stg_job_ads') }}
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
        description_lower like '%python%'                                                    as has_python,
        description_lower like '%sql%'                                                        as has_sql,
        (description_lower like '%aws%' or description_lower like '%amazon web services%')     as has_aws,
        description_lower like '%azure%'                                                       as has_azure,
        description_lower like '%power bi%'                                                    as has_power_bi,
        description_lower like '%tableau%'                                                     as has_tableau,
        description_lower like '%excel%'                                                       as has_excel,
        description_lower like '%dbt%'                                                         as has_dbt,
        description_lower like '%snowflake%'                                                   as has_snowflake,
        (description_lower like '%bigquery%' or description_lower like '%google bigquery%')    as has_bigquery,
        description_lower like '%power query%'                                                 as has_power_query,
        (description_lower like '%automation%' or description_lower like '%automatisering%')   as has_automation,
        (description_lower like '%data visualization%' or description_lower like '%data visualisation%' or description_lower like '%datavisualisering%') as has_data_visualization,
        (description_lower like '%report%' or description_lower like '%rapportering%')         as has_reports,

        -- Insight flags
        (description_lower like '%remote%' or description_lower like '%distans%' or description_lower like '%hemifrån%') as is_remote,
        (description_lower like '%senior%' or description_lower like '%lead%' or description_lower like '%erfaren%')      as is_senior,
        (description_lower like '%junior%' or description_lower like '%entry%' or description_lower like '%trainee%')     as is_junior

    from base
)

select * from skills
