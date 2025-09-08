-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_360_partner_leads

{{ 
    config(
        materialized='table', 
        file_format='delta', 
        partition_by=["created_date"], 
        liquid_clustering_by=["account_id"]
    ),
    file_format='delta' 
}}

WITH partner_array AS (
    SELECT 
        id AS lead_id,
        CASE 
            WHEN TRIM(LOWER(lead_source)) LIKE '%partner%' 
                OR TRIM(LOWER(lead_source)) LIKE '%trade%' 
                OR TRIM(LOWER(lead_source)) LIKE '%event%' 
            THEN SPLIT(SCOALESCE(sub_lead_source_c, 'Unattributed') || ';' || COALESCE(active_partnership_c, 'null'), ';') 
            ELSE SPLIT(active_partnership_c, ';') 
        END AS partner_array
    FROM ec_dbt_staging.sfdc_roofsnap_lead
),

lead_partners AS (
    SELECT
        lead_id,
        TRIM(TRIM('"' FROM partner_affiliation)) AS partner,
        COUNT(partner_affiliation) OVER(PARTITION BY lead_id) AS total_lead_id_rows
    FROM {{ ref('partner_array') }} p
    LATERAL VIEW explode(p.partner_array) AS partner_affiliation
    WHERE TRIM(TRIM('"' FROM partner_affiliation)) IS NOT NULL  -- Directly filter out NULL
),

clean_partners AS (
    SELECT DISTINCT
        lead_id,
        {{ ec_mkt_clean_partner('partner') }} AS partner,
        COUNT(partner) OVER(PARTITION BY lead_id) AS total_lead_id_rows
    FROM {{ ref('lead_partners') }} )

SELECT DISTINCT
    l.*,
    COUNT(p.partner) OVER(PARTITION BY l.lead_id) AS total_affiliated_partners,
    COALESCE(1.0 / NULLIF(COUNT(l.lead_id) OVER(PARTITION BY l.lead_id), 0), 1) AS distributed_count,
    CASE
        WHEN COALESCE(p.partner, 'None') = 'None' THEN 0
        ELSE 1                                                              
    END AS affiliated_count,
    CASE
        WHEN p.partner = COALESCE({{ ec_mkt_clean_partner('l.sub_lead_source') }}, 'Unattributed') THEN 'Direct Partner'
        ELSE 'Affiliated Partner'
    END AS partner_type,
    p.partner
FROM {{ ref('roofsnap_sfdc_360_leads') }} l
LEFT JOIN {{ ref('clean_partners') }} p
    ON l.lead_id = p.lead_id