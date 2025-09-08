-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_leads_attribution

{{ config(materialized='table', file_format='delta', 
           partition_by=["created_date"], 
           liquid_clustering_by=["account_id"], 
           optimize_write=true,
           clone_mode="notime") }}

/* 

    Assign sub lead source based on criteria for better ETL processing.
*/

WITH lead_source AS (
    SELECT 
        id AS lead_id,
        -- Use CASE statement to categorize sub lead source
        CASE 
            WHEN ec_utm_medium_first_c = 'paid search' AND ec_utm_source_first_c = 'google' AND ec_referrer_first_c LIKE '%collaborate%' 
                THEN 'Paid Search - Google - Brand'
            WHEN ec_utm_medium_first_c = 'paid search' AND ec_utm_source_first_c = 'google' 
                THEN 'Paid Search - Google - Non-Brand'
            WHEN ec_utm_medium_first_c = 'paid search' AND ec_utm_source_first_c = 'bing' AND ec_referrer_first_c LIKE '%collaborate%' 
                THEN 'Paid Search - Bing - Brand'
            WHEN ec_utm_medium_first_c = 'paid search' AND ec_utm_source_first_c = 'bing' 
                THEN 'Paid Search - Bing - Non-Brand'
            WHEN ec_utm_medium_first_c = 'directory' AND ec_referrer_first_c LIKE '%360%' 
                THEN '360Connect'
            WHEN ec_utm_medium_first_c = 'directory' AND ec_referrer_first_c LIKE '%capterra%' 
                THEN 'Capterra'
            WHEN ec_utm_medium_first_c = 'directory' 
                THEN 'Software Advice'
            ELSE lead_source 
        END AS sub_lead_source
    FROM ec_dbt_staging.sfdc_roofsnap_lead
)

SELECT DISTINCT 
    lead_id, 
    sub_lead_source 
FROM {{ ref('lead_source') }} WHERE sub_lead_source IS NOT NULL