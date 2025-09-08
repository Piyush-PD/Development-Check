-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_sfdc_opps_attribution

{{ config(materialized='table', file_format='delta', partition_by=["created_date"], liquid_clustering_by=["account_id"]) }}

/*

    Collapsed the derived columns into case expressions for better read performance.
*/

SELECT 
      DISTINCT id AS opportunity_id,
      CASE 
          WHEN ec_mkt_sfdc_attribution.source = 'paid search' AND ec_mkt_sfdc_attribution.source_reference = 'google' AND ec_mkt_sfdc_attribution.keyword LIKE '%collaborate%' THEN 'Paid Search - Google - Brand'
          WHEN ec_mkt_sfdc_attribution.source = 'paid search' AND ec_mkt_sfdc_attribution.source_reference = 'google' THEN 'Paid Search - Google - Non-Brand'
          WHEN ec_mkt_sfdc_attribution.source = 'paid search' AND ec_mkt_sfdc_attribution.source_reference = 'bing' AND ec_mkt_sfdc_attribution.keyword LIKE '%collaborate%' THEN 'Paid Search - Bing - Brand'
          WHEN ec_mkt_sfdc_attribution.source = 'paid search' AND ec_mkt_sfdc_attribution.source_reference = 'bing' THEN 'Paid Search - Bing - Non-Brand'
          WHEN ec_mkt_sfdc_attribution.source = 'directory' AND ec_mkt_sfdc_attribution.referrer LIKE '%360%' THEN '360Connect'
          WHEN ec_mkt_sfdc_attribution.source = 'directory' AND ec_mkt_sfdc_attribution.referrer LIKE '%capterra%' THEN 'Capterra'
          WHEN ec_mkt_sfdc_attribution.source = 'directory' AND ec_mkt_sfdc_attribution.referrer LIKE '%Software Advice%' THEN 'Software Advice'
          ELSE ec_mkt_sfdc_attribution.sub_lead_source
      END AS sub_lead_source,
      ec_mkt_sfdc_attribution.campaign_id
FROM ec_dbt_staging.sfdc_roofsnap_opportunity
WHERE ec_mkt_sfdc_attribution.created_date IS NOT NULL  -- Add filters to optimize during scan phase