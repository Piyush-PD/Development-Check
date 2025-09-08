-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_aggregate_opps

{{ config(materialized='table', file_format='delta', partition_by=["created_date"], liquid_clustering_by=["account_id"]) }}

WITH leads AS (
    SELECT
        lead_date AS reporting_date,
        lead_source,
        sub_lead_source,
        publisher,
        is_brand,
        'n/a' AS opportunity_age,
        'n/a' AS opportunity_owner,
        utm_medium,
        utm_source,
        solution,
        COUNT(DISTINCT lead_id) AS leads
    FROM {{ source('dbt_everpro', 'roofsnap_sfdc_360_leads') }}
    WHERE order_lead_created_per_opportunity = 1
    GROUP BY
        lead_date, lead_source, sub_lead_source, publisher, is_brand, utm_medium, utm_source, solution
),

mqls AS (
    SELECT
        mql_date AS reporting_date,
        lead_source,
        sub_lead_source,
        publisher,
        is_brand,
        'n/a' AS opportunity_age,
        'n/a' AS opportunity_owner,
        utm_medium,
        utm_source,
        solution,
        COUNT(DISTINCT lead_id) AS mqls
    FROM dbt_everpro.roofsnap_sfdc_360_leads
    WHERE mql_date IS NOT NULL
      AND COALESCE(lead_status, 'null') <> 'Disqualified'
      AND order_lead_created_per_opportunity = 1
    GROUP BY
        mql_date, lead_source, sub_lead_source, publisher, is_brand, utm_medium, utm_source, solution
),

sals AS (
    SELECT
        o.sal_date AS reporting_date,
        lead_source,
        sub_lead_source,
        publisher,
        is_brand,
        opportunity_age,
        opportunity_owner,
        utm_medium,
        utm_source,
        solution,
        COUNT(DISTINCT o.opportunity_id) AS sals
    FROM dbt_everpro.roofsnap_sfdc_360_opportunities o
    WHERE type = 'New Business'
      AND opportunity_account_order = 1
    GROUP BY
        o.sal_date, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source, solution
),

sqls AS (
    SELECT
        o.sql_date AS reporting_date,
        lead_source,
        sub_lead_source,
        publisher,
        is_brand,
        opportunity_age,
        opportunity_owner,
        utm_medium,
        utm_source,
        solution,
        COUNT(DISTINCT o.opportunity_id) AS sqls
    FROM dbt_everpro.roofsnap_sfdc_360_opportunities o
    WHERE o.sql_date IS NOT NULL
      AND o.type = 'New Business'
      AND opportunity_account_order = 1
    GROUP BY
        o.sql_date, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source, solution
),

closed_wons AS (
    SELECT
        o.close_date AS reporting_date,
        o.lead_source,
        o.sub_lead_source,
        o.publisher,
        o.is_brand,
        opportunity_age,
        opportunity_owner,
        o.utm_medium,
        o.utm_source,
        o.solution,
        COUNT(DISTINCT o.opportunity_id) AS closed_wons,
        SUM(o.amount) AS closed_won_mrr,
        SUM(o.mrr) AS mrr_bookings
    FROM dbt_everpro.roofsnap_sfdc_360_opportunities o
    WHERE o.opportunity_status = 'Closed Won'
      AND o.type = 'New Business'
      AND o.close_date IS NOT NULL
      AND o.opportunity_account_order = 1
    GROUP BY
        o.close_date, o.lead_source, o.sub_lead_source, o.publisher, o.is_brand, opportunity_age, opportunity_owner, o.utm_medium, o.utm_source, o.solution
)

SELECT
    reporting_date,
    lead_source,
    sub_lead_source,
    publisher,
    is_brand,
    opportunity_age,
    opportunity_owner,
    utm_medium,
    utm_source,
    solution,
    COALESCE(SUM(leads), 0) AS leads,
    COALESCE(SUM(mqls), 0) AS mqls,
    COALESCE(SUM(sals), 0) AS sals,
    COALESCE(SUM(sqls), 0) AS sqls,
    COALESCE(SUM(closed_wons), 0) AS closed_wons,
    COALESCE(SUM(mrr_bookings), 0) AS mrr_bookings
FROM {{ ref('leads') }} FULL OUTER JOIN {{ ref('mqls') }} USING (reporting_date, solution, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source)
FULL OUTER JOIN {{ ref('sals') }} USING (reporting_date, solution, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source)
FULL OUTER JOIN {{ ref('sqls') }} USING (reporting_date, solution, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source)
FULL OUTER JOIN {{ ref('closed_wons') }} USING (reporting_date, solution, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source)
GROUP BY
    reporting_date, lead_source, sub_lead_source, publisher, is_brand, opportunity_age, opportunity_owner, utm_medium, utm_source, solution