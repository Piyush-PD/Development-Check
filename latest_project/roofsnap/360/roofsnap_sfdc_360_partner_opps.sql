-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_360_partner_opps

{{ config(materialized='table', file_format: 'delta', partition_by: ['created_date'], liquid_clustering_by: ['account_id']) }}

WITH partner_array AS (
    SELECT 
        so.opportunity_id AS opportunity_id,
        CASE
            WHEN TRIM(LOWER(so.lead_source)) RLIKE 'partner|trade|.*event'
            THEN SPLIT(SPLIT(CONCAT_WS(';', COALESCE(so.sub_lead_source, 'Unattributed'), COALESCE(a.active_partnership_c, 'null'), COALESCE(so.active_partnership_c, 'null')), ';', 1), ';', 2)
            ELSE SPLIT(SPLIT(CONCAT_WS(';', COALESCE(a.active_partnership_c, 'null'), COALESCE(so.active_partnership_c, 'null')), ';', 1), ';', 2)
        END AS partner_array
    FROM {{ ref('roofsnap_sfdc_360_opportunities') }} so
    LEFT JOIN ec_dbt_staging.sfdc_roofsnap_account a
    ON so.account_id = a.id 
),

-- Use ARRAY_AGG for partner affiliations to reduce data movement
opp_partners AS (
    SELECT 
        opportunity_id,
        TRIM(TRIM(BOTH '"' FROM partner_affiliation)) AS partner,
        COALESCE(COUNT(partner_affiliation) OVER(PARTITION BY opportunity_id), 1) AS total_account_id_rows
    FROM {{ ref('partner_array') }} p
    LATERAL VIEW explode(p.partner_array) AS partner_affiliation
    WHERE COALESCE(TRIM(TRIM(BOTH '"' FROM partner_affiliation)), 'null') <> 'null' 
),

clean_partners AS (
    SELECT DISTINCT
        opportunity_id,
        {{ ec_mkt_clean_partner('partner') }} AS partner,
        COALESCE(COUNT(partner) OVER(PARTITION BY opportunity_id), 1) AS total_opp_id_rows
    FROM {{ ref('opp_partners') }} )                    

SELECT DISTINCT
    o.*,
    COUNT(partner) OVER(PARTITION BY o.opportunity_id) AS total_affiliated_partners,
    COALESCE(1.0 / NULLIF(COUNT(o.opportunity_id) OVER(PARTITION BY o.opportunity_id), 0), 1) AS distributed_count,
    CASE
        WHEN COALESCE(partner, 'None') = 'None' THEN 0
        ELSE 1
    END AS affiliated_count,
    CASE
        WHEN COALESCE(partner, 'None') = 'None' THEN 0
        ELSE o.amount
    END AS affiliated_amount,
    COALESCE(1.0 / NULLIF(SUM(o.amount) OVER(PARTITION BY o.opportunity_id), 0), 1) AS distributed_amount,
    CASE
        WHEN partner = COALESCE({{ ec_mkt_clean_partner('o.sub_lead_source') }}, 'Unattributed') 
            THEN 'Direct Partner'
        WHEN LOWER(o.lead_source) RLIKE 'partner|trade|event' 
            THEN 'Direct Partner'            
        ELSE 'Affiliated Partner'
    END AS partner_type,
    partner
FROM {{ ref('roofsnap_sfdc_360_opportunities') }} o
LEFT JOIN {{ ref('clean_partners') }} p ON o.opportunity_id = p.opportunity_id