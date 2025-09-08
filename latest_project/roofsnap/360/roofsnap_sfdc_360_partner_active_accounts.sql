-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_360_partner_active_accounts

{{ config(materialized='table', +file_format: delta, +partition_by: ["created_date"], +liquid_clustering_by: ["account_id"]) }}

/* Optimize by filtering and transforming partner array inline, reducing CTEs */

SELECT
    a.id AS account_id,
    a.name AS account_name,
    a.billing_state,
    CAST(a.created_date AS DATE) AS account_date,
    CAST(a.last_modified_date AS DATE) AS last_modified_date,
    CAST(a.last_activity_date AS DATE) AS last_activity_date,
    a.type AS account_type,
    'RoofSnap' AS solution,
    o.lead_source AS lead_source,
    COALESCE(o.sub_lead_source, a.sub_lead_source_c, 'Unattributed') AS sub_lead_source,
    COALESCE(p.total_affiliated_partners, 0) AS total_affiliated_partners,
    CASE
        WHEN COALESCE(p.partner, 'None') = 'None' THEN 0
        ELSE 1                                                              
    END AS affiliated_count,
    CASE
        WHEN p.partner = COALESCE(o.sub_lead_source, a.sub_lead_source_c, 'Unattributed') THEN 'Direct Partner'
        ELSE 'Affiliated Partner'
    END AS partner_type,
    COALESCE(p.partner, 'None') AS partner
FROM 
    ec_dbt_staging.sfdc_roofsnap_account a
LEFT JOIN 
    {{ ref('roofsnap_sfdc_360_opportunities') }} o ON o.account_id = a.id
LEFT JOIN (
    SELECT DISTINCT
        p.account_id,
        TRIM('"' FROM partner_affiliation) AS partner,
        COUNT(TRIM('"' FROM partner_affiliation) AS total_affiliated_partners,
        1 AS total_opportunity_id_rows  -- use static value as we calculate it in earlier step
    FROM (
        SELECT 
            a.id AS account_id,
            CASE 
                WHEN TRIM(LOWER(so.lead_source)) LIKE '%partner%' OR 
                        TRIM(LOWER(so.lead_source)) LIKE '%trade%' OR 
                        TRIM(LOWER(so.lead_source)) LIKE '%event%' 
                THEN SPLIT(COALESCE(so.sub_lead_source_c, a.sub_lead_source_c, 'Unattributed') || ';' || 
                           COALESCE(so.active_partnership_c, 'null') || ';' || 
                           COALESCE(a.active_partnership_c, 'null'), ';', 1) 
                ELSE SPLIT(so.active_partnership_c || ';' || COALESCE(a.active_partnership_c, 'null'), ';', 1) 
            END AS partner_array
        FROM 
            ec_dbt_staging.sfdc_roofsnap_account a
        LEFT JOIN 
            ec_dbt_staging.sfdc_roofsnap_opportunity so ON so.account_id = a.id
    ) p
    LATERAL VIEW explode(p.partner_array) AS partner_affiliation
    WHERE COALESCE(TRIM('"' FROM partner_affiliation), 'null') <> 'null'
) p ON a.id = p.account_id
WHERE 
    1=1
    AND NOT a.is_deleted
    AND a.overall_account_status_c LIKE '%Subscription%'