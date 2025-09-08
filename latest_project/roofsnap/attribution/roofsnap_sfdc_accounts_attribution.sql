-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_accounts_attribution

{{ config(materialized='table', file_format='delta', partition_by=["created_date"], liquid_clustering_by=["account_id"]) }}

SELECT DISTINCT
      a.id                                                         AS account_id,
      {{ ec_mkt_sfdc_attribution('o.ec_utm_source_first_c', 'o.ec_referrer_first_c', 'a.account_source', 'a.sub_lead_source_c', 'o.ec_utm_term_first_c', 'o.ec_utm_medium_first_c') }}
FROM ec_dbt_staging.sfdc_roofsnap_account a
LEFT JOIN ec_dbt_staging.sfdc_roofsnap_opportunity o
  ON a.id = o.account_id
OPTIMIZE ec_dbt_staging.sfdc_roofsnap_account
WHERE created_date IS NOT NULL 
ZORDER BY account_id;