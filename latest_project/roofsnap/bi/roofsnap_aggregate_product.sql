-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_aggregate_product

{{ config(materialized='table', +file_format='delta', +partition_by=["created_date"], +liquid_clustering_by=["account_id"]) }}

WITH aggregated_data AS (
    SELECT
        COALESCE(l.lead_date, m.mql_date, o.sal_date, o.sql_date, o.close_date, o.initial_pay_as_you_go_date, a.account_created_date) AS reporting_date,
        COALESCE(l.lead_source, m.lead_source, o.lead_source) AS lead_source,
        COALESCE(l.sub_lead_source, m.sub_lead_source, o.sub_lead_source) AS sub_lead_source,
        COALESCE(l.publisher, m.publisher, o.publisher) AS publisher,
        COALESCE(l.is_brand, m.is_brand, o.is_brand) AS is_brand,
        COALESCE(l.utm_medium, m.utm_medium, o.utm_medium) AS utm_medium,
        COALESCE(l.utm_source, m.utm_source, o.utm_source) AS utm_source,
        COALESCE(l.solution, m.solution, o.solution) AS solution,
        COALESCE(l.acquisition_program, m.acquisition_program, o.acquisition_program) AS acquisition_program,
        COALESCE(l.keyword, m.keyword, o.keyword) AS keyword,
        COALESCE(l.utm_campaign, m.utm_campaign, o.utm_campaign) AS utm_campaign,
        COALESCE(l.product_interest, m.product_interest, o.product_interest) AS product_interest,
        COALESCE(l.product_services, m.product_services, o.product_services) AS product_services,
        COUNT(DISTINCT l.lead_id) AS leads,
        COUNT(DISTINCT m.lead_id) AS mqls,
        COUNT(DISTINCT CASE WHEN o.type = 'New Business' AND o.opportunity_account_order = 1 THEN o.opportunity_id END) AS sals,
        COUNT(DISTINCT CASE WHEN o.sql_date IS NOT NULL AND o.type = 'New Business' AND o.opportunity_account_order = 1 THEN o.opportunity_id END) AS sqls,
        COUNT(DISTINCT CASE WHEN o.opportunity_status = 'Closed Won' AND o.type = 'New Business' THEN o.opportunity_id END) AS closed_wons,
        SUM(CASE WHEN o.opportunity_status = 'Closed Won' THEN o.amount ELSE 0 END) AS closed_won_mrr,
        COUNT(DISTINCT CASE WHEN o.type = 'New Business' THEN o.opportunity_id END) AS paygo_sals,
        SUM(CASE WHEN subscription_type = 'Subscriber' THEN amount ELSE 0 END) AS subscribers_mrr
    FROM 
        {{ source('dbt_everpro', 'roofsnap_sfdc_360_leads') }} l
    FULL JOIN {{ source('dbt_everpro', 'roofsnap_sfdc_360_mqls') }} m ON l.lead_date = m.mql_date
    FULL JOIN {{ source('dbt_everpro', 'roofsnap_sfdc_360_opportunities') }} o ON l.lead_date = o.sal_date
                            AND o.type = 'New Business'
                            AND o.opportunity_account_order = 1
    FULL JOIN {{ source('dbt_everpro', 'roofsnap_sfdc_360_accounts') }} a ON l.lead_date = a.account_created_date
    GROUP BY reporting_date, lead_source, sub_lead_source, publisher, is_brand, utm_medium, utm_source, solution, acquisition_program, keyword, utm_campaign, product_interest, product_services
)

SELECT 
    reporting_date,
    lead_source,
    sub_lead_source,
    publisher,
    is_brand,
    utm_medium,
    utm_source,
    solution,
    acquisition_program,
    keyword,
    utm_campaign,
    product_interest,
    product_services,
    SUM(leads) AS leads,
    SUM(mqls) AS mqls,
    SUM(sals) AS sals,
    SUM(sqls) AS sqls,
    SUM(closed_wons) AS closed_wons,
    SUM(closed_won_mrr) AS closed_won_mrr,
    SUM(subscribers_mrr) AS subscribers_mrr,
    SUM(paygo_mrr) AS paygo_mrr
FROM {{ ref('aggregated_data') }} GROUP BY reporting_date, lead_source, sub_lead_source, publisher, is_brand, utm_medium, utm_source, solution, acquisition_program, keyword, utm_campaign, product_interest, product_services