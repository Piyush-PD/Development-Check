-- Translated from Redshift to Databricks SQL
-- Original model: roofsnap_aggregate_partner_opps

{{ config(materialized='table', file_format='delta', partition_by=['created_date'], liquid_clustering_by=['account_id']) }}

WITH
     leads AS ( SELECT
                      CAST(lead_date AS DATE) AS reporting_date
                    , lead_source
                    , sub_lead_source
                    , partner
                    , total_affiliated_partners
                    , SUM(distributed_count) AS leads
                    , SUM(affiliated_count) AS total_associated_leads     
               FROM {{ ref('roofsnap_sfdc_360_partner_leads') }}
               WHERE lead_date >= '2020-01-01' 
                   AND COALESCE(lead_status, 'null') <> 'Convert - No Oppty'
               GROUP BY reporting_date, lead_source, sub_lead_source, partner, total_affiliated_partners
            ),

mqls AS ( SELECT
                      CAST(mql_date AS DATE) AS reporting_date
                    , lead_source
                    , sub_lead_source
                    , partner
                    , total_affiliated_partners
                    , SUM(distributed_count) AS mqls
                    , SUM(affiliated_count) AS total_associated_mqls     
               FROM {{ ref('roofsnap_sfdc_360_partner_leads') }}
               WHERE mql_date >= '2020-01-01'
                   AND NOT COALESCE(lead_status, 'null') IN ('Convert - No Oppty', 'Unqualified')
               GROUP BY reporting_date, lead_source, sub_lead_source, partner, total_affiliated_partners
            ),

sals AS ( SELECT
                      CAST(sal_date AS DATE) AS reporting_date
                    , lead_source
                    , sub_lead_source
                    , partner
                    , total_affiliated_partners
                    , SUM(distributed_count) AS sals
                    , SUM(affiliated_count) AS total_associated_sals     
                    , SUM(distributed_amount) AS new_opp_mrr
                    , SUM(amount) AS total_associated_new_opp_mrr
               FROM {{ ref('roofsnap_sfdc_360_partner_opps') }}
               WHERE type = 'New Business'   
                     AND sal_date >= '2020-01-01'
               GROUP BY reporting_date, lead_source, sub_lead_source, partner, total_affiliated_partners
            ),

sqls AS ( SELECT
                      CAST(sql_date AS DATE) AS reporting_date
                    , lead_source
                    , sub_lead_source
                    , partner
                    , total_affiliated_partners
                    , SUM(distributed_count) AS sqls
                    , SUM(affiliated_count) AS total_associated_sqls
               FROM {{ ref('roofsnap_sfdc_360_partner_opps') }}
               WHERE type = 'New Business' 
                     AND sql_date >= '2020-01-01'
               GROUP BY reporting_date, lead_source, sub_lead_source, partner, total_affiliated_partners
            ),

closed_wons AS ( SELECT
                      CAST(close_date AS DATE) AS reporting_date
                    , lead_source
                    , sub_lead_source
                    , partner
                    , total_affiliated_partners
                    , SUM(distributed_count) AS closed_wons
                    , SUM(affiliated_count) AS total_associated_closed_wons
                    , SUM(distributed_amount) AS closed_won_mrr
                    , SUM(amount) AS total_associated_closed_won_mrr
               FROM {{ ref('roofsnap_sfdc_360_partner_opps') }}
               WHERE type = 'New Business' 
                     AND close_date >= '2020-01-01'
                     AND LOWER(opportunity_status) = 'closed won'
               GROUP BY reporting_date, lead_source, sub_lead_source, partner, total_affiliated_partners
            )

SELECT
      leads.reporting_date
    , leads.lead_source
    , leads.sub_lead_source
    , leads.partner
    , leads.total_affiliated_partners
    , 'RoofSnap' AS solution
    , COALESCE(SUM(leads.leads), 0) AS leads
    , COALESCE(SUM(mqls.mqls), 0) AS mqls
    , COALESCE(SUM(sals.sals), 0) AS sals
    , COALESCE(SUM(sqls.sqls), 0) AS sqls
    , COALESCE(SUM(closed_wons.closed_wons), 0) AS closed_wons
    , COALESCE(SUM(sals.new_opp_mrr), 0) AS new_opp_mrr
    , COALESCE(SUM(closed_wons.closed_won_mrr), 0) AS closed_won_mrr
    , COALESCE(SUM(leads.total_associated_leads), 0) AS total_associated_leads
    , COALESCE(SUM(mqls.total_associated_mqls), 0) AS total_associated_mqls
    , COALESCE(SUM(sals.total_associated_sals), 0) AS total_associated_sals
    , COALESCE(SUM(sqls.total_associated_sqls), 0) AS total_associated_sqls
    , COALESCE(SUM(closed_wons.total_associated_closed_wons), 0) AS total_associated_closed_wons
    , COALESCE(SUM(sals.total_associated_new_opp_mrr), 0) AS total_associated_new_opp_mrr
    , COALESCE(SUM(closed_wons.total_associated_closed_won_mrr), 0) AS total_associated_closed_won_mrr
FROM {{ ref('leads') }} FULL OUTER JOIN {{ ref('mqls') }} ON leads.reporting_date = mqls.reporting_date AND 
       leads.lead_source = mqls.lead_source AND 
       leads.sub_lead_source = mqls.sub_lead_source AND 
       leads.partner = mqls.partner AND 
       leads.total_affiliated_partners = mqls.total_affiliated_partners
FULL OUTER JOIN {{ ref('sals') }} ON leads.reporting_date = sals.reporting_date AND 
       leads.lead_source = sals.lead_source AND 
       leads.sub_lead_source = sals.sub_lead_source AND 
       leads.partner = sals.partner AND 
       leads.total_affiliated_partners = sals.total_affiliated_partners
FULL OUTER JOIN {{ ref('sqls') }} ON leads.reporting_date = sqls.reporting_date AND 
       leads.lead_source = sqls.lead_source AND 
       leads.sub_lead_source = sqls.sub_lead_source AND 
       leads.partner = sqls.partner AND 
       leads.total_affiliated_partners = sqls.total_affiliated_partners
FULL OUTER JOIN {{ ref('closed_wons') }} ON leads.reporting_date = closed_wons.reporting_date AND 
       leads.lead_source = closed_wons.lead_source AND 
       leads.sub_lead_source = closed_wons.sub_lead_source AND 
       leads.partner = closed_wons.partner AND 
       leads.total_affiliated_partners = closed_wons.total_affiliated_partners
GROUP BY leads.reporting_date, leads.lead_source, leads.sub_lead_source, leads.partner, leads.total_affiliated_partners