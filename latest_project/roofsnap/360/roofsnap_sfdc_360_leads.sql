-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_360_leads

{{ config(materialized='table', 
            +file_format: delta, 
            +partition_by: ["created_date"], 
            +liquid_clustering_by: ["account_id"]) }}

SELECT
    CAST(created_date AS DATE) AS lead_date,
    CAST(mql_date_c AS DATE) AS mql_date,
    converted_date,
    id AS lead_id,
    converted_opportunity_id AS converted_opportunity_id,
    owner_id AS owner_id,
    Name AS user_name,
    email AS user_email,
    is_deleted AS is_deleted,
    is_converted AS is_converted,
    status AS lead_status,
    a.cleaned_lead_source AS lead_source,
    a.cleaned_sub_lead_source AS sub_lead_source,
    a.publisher,
    a.is_brand,
    a.utm_medium,
    a.utm_source,
    'RoofSnap' AS solution,
    ec_utm_campaign_first_c AS utm_campaign,
    ec_utm_term_first_c AS keyword,
    
    CASE 
        WHEN converted_opportunity_id IS NULL 
            THEN 1
        ELSE ROW_NUMBER() OVER(PARTITION BY converted_opportunity_id ORDER BY created_date ASC)    
    END AS order_lead_created_per_opportunity,

    CASE 
        WHEN LOWER(mkto_71_acquisition_program_c) LIKE '%gutter%' THEN 'Gutter'
        WHEN LOWER(mkto_71_acquisition_program_c) LIKE '%metal%' THEN 'Metal'
        WHEN LOWER(mkto_71_acquisition_program_c) LIKE '%standard%' THEN 'Standard'
        ELSE mkto_71_acquisition_program_c 
    END AS acquisition_program,

    CASE 
        WHEN LOWER(COALESCE(product_interest_c, mkto_71_acquisition_program_c)) LIKE '%gutter%' THEN 'Gutter'
        WHEN LOWER(COALESCE(product_interest_c, mkto_71_acquisition_program_c)) LIKE '%metal%' THEN 'Metal'
        WHEN LOWER(COALESCE(product_interest_c, mkto_71_acquisition_program_c)) LIKE '%standard%' THEN 'Standard'
        ELSE mkto_71_acquisition_program_c 
    END AS product_interest,

    product_services_c AS product_services

FROM ec_dbt_staging.sfdc_roofsnap_lead l
LEFT JOIN {{ ref('roofsnap_sfdc_leads_attribution') }} a
    ON l.id = a.lead_id 
WHERE is_deleted = FALSE