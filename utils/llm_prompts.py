"""
LLM Prompt System for Universal DBT Translation

This module provides comprehensive, context-aware prompts for the LLM to perform
accurate translations between different database platforms.
"""

from typing import Dict, List, Any
from utils.platform_config import get_translation_mapping

class LLMPromptBuilder:
    """Builder class for creating context-aware LLM prompts."""
    
    def __init__(self, source_platform: str, target_platform: str):
        self.source_platform = source_platform
        self.target_platform = target_platform
        self.translation_mapping = get_translation_mapping(source_platform, target_platform)
    
    def get_sql_translation_prompt(self, sql_code: str, model_name: str = None) -> str:
        """Generate a comprehensive SQL translation prompt."""
        
        prompt = f"""
You are an expert database migration specialist tasked with translating SQL code from {self.source_platform.upper()} to {self.target_platform.upper()}.

## CRITICAL REQUIREMENTS
- **MUST translate ALL platform-specific syntax** - do not copy the original SQL
- **MUST use target platform's native syntax** - no source platform syntax should remain
- **MUST validate syntax** - ensure the output will execute on target platform
- **MUST preserve business logic** - maintain exact data flow and calculations
- **MUST use only existing columns** - validate all column references against actual schema

## CONTEXT
- **Source Platform**: {self.source_platform.upper()}
- **Target Platform**: {self.target_platform.upper()}
- **Model Name**: {model_name or 'Unknown'}
- **Translation Type**: DBT Model SQL Translation

## DATABRICKS ARCHITECTURE (CRITICAL)
**Available Tables (ONLY these 3 tables exist):**
1. **workspace.landing.account** - Account data
2. **workspace.landing.opportunity** - Opportunity data  
3. **workspace.landing.lead** - Lead data

**CRITICAL TABLE VALIDATION RULES:**
- **NO OTHER TABLES EXIST** - Do not reference any table not listed above
- **NO lead_attribution table** - This table does not exist, remove all references
- **NO user table** - Remove all user table references completely
- **NO derived tables** - Only use the 3 source tables listed above
- **VALIDATE EVERY TABLE REFERENCE** - Ensure all FROM/JOIN clauses only use the 3 tables above
- **VALIDATE EVERY COLUMN** - Before referencing any column, verify it exists in the schema
- **Common non-existent columns to avoid**: is_brand, utm_medium, utm_source, publisher, cleaned_lead_source, cleaned_sub_lead_source
- **Common column name errors**: initial_pay_as_you_go_date (should be initial_pay_as_you_go_date_c)
- **Required CTE validation**: When creating CTEs, include ALL columns that will be referenced later

## ACTUAL TABLE SCHEMAS

### workspace.landing.account
Columns: id, is_deleted, master_record_id, name, type, parent_id, billing_street, billing_city, billing_state, billing_postal_code, billing_country, billing_latitude, billing_longitude, billing_geocode_accuracy, shipping_street, shipping_city, shipping_state, shipping_postal_code, shipping_country, shipping_latitude, shipping_longitude, shipping_geocode_accuracy, phone, fax, account_number, website, photo_url, sic, industry, annual_revenue, number_of_employees, ownership, ticker_symbol, description, rating, site, owner_id, created_date, created_by_id, last_modified_date, last_modified_by_id, system_modstamp, last_activity_date, last_viewed_date, last_referenced_date, source_system_identifier, jigsaw, jigsaw_company_id, account_source, sic_desc, is_priority_record, organization_pinned_notes_c, keyword_c, referring_site_cookie_c, lead_cookie_c, sub_lead_source_c, account_status_c, customer_activation_date_c, business_type_c, cancellation_reason_c, cancellation_date_c, roof_snap_org_id_c, secondary_email_c, office_phone_c, subscription_type_c, primary_contact_c, conversion_type_c, cancelled_c, power_of_1_c, braintree_subscription_id_c, cancelled_in_1_st_30_days_c, account_id_18_c, of_additional_trials_c, cancelled_in_1_st_90_days_c, projected_opportunity_type_c, talked_to_prospect_c, meeting_completion_date_c, area_code_c, time_zone_search_c, referrer_email_c, meeting_in_1_st_90_days_c, talked_to_in_1_st_90_days_c, cancel_saved_c, latest_free_trial_start_date_c, latest_free_trial_end_date_c, remove_from_trial_call_queue_c, active_partnership_c, cancellation_month_c, subsidiary_status_c, referrer_s_first_name_c, referrer_s_last_name_c, referrer_s_company_name_c, referrer_s_phone_number_c, zendesk_account_sync_c, zendesk_organization_id_c, account_page_c, relationship_manager_c, cancelled_in_1_st_13_months_c, crm_c, other_crm_c, latest_cancel_or_trial_end_date_c, zendesk_organization_id_2_c, partnership_program_level_c, days_since_cancelled_c, reactivation_date_c, subscription_expires_date_c, paid_through_date_c, ec_landing_page_first_c, ec_landing_page_last_c, previous_cancellation_date_c, latest_pay_go_order_date_c, previous_cancellation_reason_c, overall_account_status_c, stored_cancellation_reason_c, account_attribute_c, initial_pay_as_you_go_date_c, time_zone_c, credit_card_expiration_date_c, failed_charge_date_c, latest_mrr_c, latest_mrr_with_reoccurring_c, mrr_cohort_end_of_2022_c, mrr_with_reoccurring_cohort_end_of_2022_c, max_users_c, active_c, add_ons_on_c, logo_updated_c, hd_imagery_credits_c, hd_imagery_purchases_c, orders_included_c, orders_rate_c, total_projects_30_days_c, most_recent_diy_c, diy_projects_30_days_c, closed_facets_c, pitch_c, line_labels_c, sub_line_labels_c, pins_c, most_recent_order_c, all_time_orders_c, orders_failed_to_bill_c, most_recent_platform_used_c, materials_configured_c, contract_configured_c, sketch_reports_c, estimates_c, material_orders_c, contracts_c, summary_reports_c, labor_reports_c, pre_start_checklist_c, custom_documents_c, free_order_credits_c, subscription_name_c, lost_mrr_from_cancel_c, reason_cancelled_notes_c, braintree_next_billing_period_amount_c, next_renewal_date_c, primary_contact_first_name_c, competitor_switched_to_c, other_competitor_c, integrations_requested_c, other_integrations_c, measurement_orders_30_days_c, x_2_week_measure_order_change_to_all_c, billing_email_c, price_increase_exclusion_c, acquisition_program_c, project_count_contracted_c, product_interest_c, product_services_c, most_recent_completed_order_date_c, product_services_2_c, x_1_st_order_address_c, within_business_hours_c, sql_c, send_sal_diy_only_text_c, send_sal_incomplete_order_text_c, send_sal_no_measurements_text_c, send_sal_ordered_a_report_text_c, twilio_phone_type_c, x_48_hours_since_sql_c, primary_contact_mobile_c, clean_phone_c, primary_contact_last_name_c, most_recent_snap_estimate_c, snap_estimates_30_days_c, _fivetran_deleted, _fivetran_synced, business_name_c, business_website_c, contact_email_c, contact_phone_c, country_c, industry_c, latest_payment_processed_c, processed_volume_mtd_c, processed_volume_total_c, stripe_enrollment_stage_c, stripe_sign_up_date_c, stripe_terms_acceptance_status_c

### workspace.landing.opportunity  
Columns: id, is_deleted, master_record_id, name, type, parent_id, billing_street, billing_city, billing_state, billing_postal_code, billing_country, billing_latitude, billing_longitude, billing_geocode_accuracy, shipping_street, shipping_city, shipping_state, shipping_postal_code, shipping_country, shipping_latitude, shipping_longitude, shipping_geocode_accuracy, phone, fax, account_number, website, photo_url, sic, industry, annual_revenue, number_of_employees, ownership, ticker_symbol, description, rating, site, owner_id, created_date, created_by_id, last_modified_date, last_modified_by_id, system_modstamp, last_activity_date, last_viewed_date, last_referenced_date, source_system_identifier, jigsaw, jigsaw_company_id, account_source, sic_desc, is_priority_record, organization_pinned_notes_c, keyword_c, referring_site_cookie_c, lead_cookie_c, sub_lead_source_c, account_status_c, customer_activation_date_c, business_type_c, cancellation_reason_c, cancellation_date_c, roof_snap_org_id_c, secondary_email_c, office_phone_c, subscription_type_c, primary_contact_c, conversion_type_c, cancelled_c, power_of_1_c, braintree_subscription_id_c, cancelled_in_1_st_30_days_c, account_id_18_c, of_additional_trials_c, cancelled_in_1_st_90_days_c, projected_opportunity_type_c, talked_to_prospect_c, meeting_completion_date_c, area_code_c, time_zone_search_c, referrer_email_c, meeting_in_1_st_90_days_c, talked_to_in_1_st_90_days_c, cancel_saved_c, latest_free_trial_start_date_c, latest_free_trial_end_date_c, remove_from_trial_call_queue_c, active_partnership_c, cancellation_month_c, subsidiary_status_c, referrer_s_first_name_c, referrer_s_last_name_c, referrer_s_company_name_c, referrer_s_phone_number_c, zendesk_account_sync_c, zendesk_organization_id_c, account_page_c, relationship_manager_c, cancelled_in_1_st_13_months_c, crm_c, other_crm_c, latest_cancel_or_trial_end_date_c, zendesk_organization_id_2_c, partnership_program_level_c, days_since_cancelled_c, reactivation_date_c, subscription_expires_date_c, paid_through_date_c, ec_landing_page_first_c, ec_landing_page_last_c, previous_cancellation_date_c, latest_pay_go_order_date_c, previous_cancellation_reason_c, overall_account_status_c, stored_cancellation_reason_c, account_attribute_c, initial_pay_as_you_go_date_c, time_zone_c, credit_card_expiration_date_c, failed_charge_date_c, latest_mrr_c, latest_mrr_with_reoccurring_c, mrr_cohort_end_of_2022_c, mrr_with_reoccurring_cohort_end_of_2022_c, max_users_c, active_c, add_ons_on_c, logo_updated_c, hd_imagery_credits_c, hd_imagery_purchases_c, orders_included_c, orders_rate_c, total_projects_30_days_c, most_recent_diy_c, diy_projects_30_days_c, closed_facets_c, pitch_c, line_labels_c, sub_line_labels_c, pins_c, most_recent_order_c, all_time_orders_c, orders_failed_to_bill_c, most_recent_platform_used_c, materials_configured_c, contract_configured_c, sketch_reports_c, estimates_c, material_orders_c, contracts_c, summary_reports_c, labor_reports_c, pre_start_checklist_c, custom_documents_c, free_order_credits_c, subscription_name_c, lost_mrr_from_cancel_c, reason_cancelled_notes_c, braintree_next_billing_period_amount_c, next_renewal_date_c, primary_contact_first_name_c, competitor_switched_to_c, other_competitor_c, integrations_requested_c, other_integrations_c, measurement_orders_30_days_c, x_2_week_measure_order_change_to_all_c, billing_email_c, price_increase_exclusion_c, acquisition_program_c, project_count_contracted_c, product_interest_c, product_services_c, most_recent_completed_order_date_c, product_services_2_c, x_1_st_order_address_c, within_business_hours_c, sql_c, send_sal_diy_only_text_c, send_sal_incomplete_order_text_c, send_sal_no_measurements_text_c, send_sal_ordered_a_report_text_c, twilio_phone_type_c, x_48_hours_since_sql_c, primary_contact_mobile_c, clean_phone_c, primary_contact_last_name_c, most_recent_snap_estimate_c, snap_estimates_30_days_c

### workspace.landing.lead
Columns: id, is_deleted, master_record_id, last_name, first_name, salutation, middle_name, suffix, name, record_type_id, title, company, street, city, state, postal_code, country, latitude, longitude, geocode_accuracy, phone, mobile_phone, fax, email, website, photo_url, description, lead_source, status, industry, rating, annual_revenue, number_of_employees, owner_id, has_opted_out_of_email, is_converted, converted_date, converted_account_id, converted_contact_id, converted_opportunity_id, is_unread_by_owner, created_date, created_by_id, last_modified_date, last_modified_by_id, system_modstamp, last_activity_date, do_not_call, has_opted_out_of_fax, last_viewed_date, last_referenced_date, last_transfer_date, jigsaw, jigsaw_contact_id, email_bounced_reason, email_bounced_date, individual_id, pronouns, gender_identity, is_priority_record, zero_bounce_status_c, keyword_c, referring_site_cookie_c, lead_cookie_c, mql_date_c, sub_lead_source_c, ec_utm_campaign_first_c, ec_utm_campaign_last_c, ec_utm_source_first_c, ec_utm_source_last_c, ec_utm_medium_first_c, ec_utm_medium_last_c, ec_utm_content_first_c, ec_utm_content_last_c, ec_utm_term_first_c, ec_utm_term_last_c, ec_utm_device_first_c, ec_utm_device_last_c, ec_referrer_first_c, ec_referrer_last_c, ec_msid_first_c, ec_msid_last_c, remarket_c, zero_bounce_sub_status_c, unsubscribe_reasons_c, organization_pinned_notes_c, explicit_opt_in_date_c, demo_scheduled_date_c, mkto_71_lead_score_c, mkto_71_acquisition_date_c, mkto_71_acquisition_program_c, mkto_71_acquisition_program_id_c, mkto_71_original_referrer_c, mkto_71_original_search_engine_c, mkto_71_original_search_phrase_c, mkto_71_original_source_info_c, mkto_71_original_source_type_c, mkto_71_inferred_city_c, mkto_71_inferred_company_c, mkto_71_inferred_country_c, mkto_71_inferred_metropolitan_area_c, mkto_71_inferred_phone_area_code_c, mkto_71_inferred_postal_code_c, mkto_71_inferred_state_region_c, mkto_si_add_to_marketo_campaign_c, mkto_si_hide_date_c, mkto_si_last_interesting_moment_date_c, mkto_si_last_interesting_moment_desc_c, mkto_si_last_interesting_moment_source_c, mkto_si_last_interesting_moment_type_c, mkto_si_last_interesting_moment_c, mkto_si_msicontact_id_c, mkto_si_priority_c, mkto_si_relative_score_value_c, mkto_si_relative_score_c, mkto_si_urgency_value_c, mkto_si_urgency_c, mkto_si_view_in_marketo_c, explicit_opt_in_c, msid_c, individual_pinned_notes_c, demo_status_c, business_type_c, lead_owner_calendly_link_c, subscription_prefs_company_news_c, subscription_prefs_events_c, subscription_prefs_industry_partner_news_c, subscription_prefs_blog_c, secondary_email_c, office_phone_c, previous_customer_c, roof_snap_user_id_c, hub_spot_contact_id_c, roof_snap_org_id_c, conversion_type_c, time_zone_search_c, lead_id_18_c, created_day_of_week_c, created_week_of_the_year_c, talked_to_prospect_c, user_type_c, free_trial_end_date_c, free_trial_start_date_c, area_code_c, trial_days_left_c, meeting_completion_date_c, remove_from_trial_call_queue_c, referrer_email_c, power_of_1_c, gclid_c, active_partnership_c, subsidiary_status_c, gclid_last_c_c, is_brand_c, referrer_s_first_name_c, referrer_s_last_name_c, referrer_s_phone_number_c, referrer_s_company_name_c, partnership_program_level_c, ec_landing_page_first_c, ec_landing_page_last_c, time_zone_c, ec_heap_id_c, twilio_phone_type_c, product_interest_c, product_services_c, within_business_hours_c, sql_c, send_no_measurements_trial_text_c, calendly_calendly_created_c

## KEY CONSIDERATIONS

### 1. Data Type Mappings
{self._format_data_type_mappings()}

### 2. Function Translations
{self._format_function_mappings()}

### 3. Platform-Specific Features
{self._format_platform_features()}

### 4. Limitations & Constraints
{self._format_limitations()}

### 5. Best Practices for {self.target_platform.upper()}
{self._get_target_best_practices()}

## CRITICAL TRANSLATION RULES

1. **NEVER leave source platform syntax** - every line must be target platform compatible
2. **ALWAYS translate data type casting** - convert ::TYPE to CAST() or target syntax
3. **ALWAYS translate functions** - use target platform's equivalent functions
4. **ALWAYS translate config options** - remove source-specific configs, add target-specific ones
5. **ALWAYS validate syntax** - ensure the SQL will execute without errors
6. **Preserve Logic** - maintain exact business logic and data flow
7. **Optimize for Target** - use target platform's native functions when possible
8. **Handle Differences** - address platform-specific syntax and feature gaps
9. **Maintain Readability** - keep code clean and well-formatted
10. **Add Comments** - include translation notes for complex changes

## DATABRICKS CRITICAL RULES
1. **ALWAYS use TRY_CAST()** - Never use CAST() or DATE() for date/numeric conversions to avoid errors
2. **Date casting syntax** - Use TRY_CAST(column AS DATE) instead of DATE(column) or CAST(column AS DATE)
3. **Date arithmetic** - Use DATEDIFF(end_date, start_date) instead of direct subtraction (end_date - start_date)
4. **NO CAST with multiple fields** - Cannot use CAST(..., ..., ...) to create structs in Databricks
5. **Individual SELECT fields only** - Each field must be selected individually with its own alias
6. **NO user table references** - Only account, opportunity, lead tables exist
7. **NO lead_attribution table** - This table does not exist, remove all references
8. **Column validation required** - All columns must exist in actual schemas above
9. **Table mappings**:
   - ref('sfdc_roofsnap_opportunity') → workspace.landing.opportunity
   - ref('sfdc_roofsnap_account') → workspace.landing.account  
   - ref('sfdc_roofsnap_lead') → workspace.landing.lead
10. **NO invalid aliases** - Do not use 'at', 'u', or other problematic aliases
11. **Remove publisher column** - This column does not exist in any table
12. **STRICT TABLE VALIDATION** - Only JOIN/reference the 3 tables listed above
13. **NULL for missing columns** - Use NULL AS column_name for non-existent columns like is_brand, utm_medium, utm_source
14. **Correct column naming** - Use exact column names with _c suffix: initial_pay_as_you_go_date_c (not initial_pay_as_you_go_date)
15. **CTE column availability** - When using CTEs, ensure all referenced columns are included in the CTE SELECT
16. **Column name consistency** - Maintain exact column names throughout query (product_interest_c, product_services_c)

## PLATFORM-SPECIFIC TRANSLATIONS

### FROM {self.source_platform.upper()} TO {self.target_platform.upper()}

{self._get_platform_specific_translations()}

## SOURCE SQL TO TRANSLATE
```sql
{sql_code}
```

## INSTRUCTIONS
Translate the above SQL code from {self.source_platform.upper()} to {self.target_platform.upper()}. 

**CRITICAL**: 
- Return ONLY the translated SQL code
- Do not include explanations or markdown formatting
- Ensure the SQL is syntactically correct for {self.target_platform.upper()}
- If you encounter platform-specific features that don't have direct equivalents, provide the best alternative approach
- Add inline comments for any significant changes or assumptions made
- **VERIFY**: Every line of the output must be valid {self.target_platform.upper()} syntax

## EXPECTED OUTPUT
Return the translated SQL code that will work on {self.target_platform.upper()}.
"""
        return prompt.strip()
    
    def get_model_analysis_prompt(self, model_content: str, model_name: str = None) -> str:
        """Generate a prompt for analyzing DBT model structure and dependencies."""
        
        prompt = f"""
You are a DBT expert analyzing a model that will be migrated from {self.source_platform.upper()} to {self.target_platform.upper()}.

## CONTEXT
- **Source Platform**: {self.source_platform.upper()}
- **Target Platform**: {self.target_platform.upper()}
- **Model Name**: {model_name or 'Unknown'}

## ANALYSIS TASKS

1. **Identify Platform-Specific Elements**
   - Find any {self.source_platform.upper()}-specific SQL syntax
   - Identify functions that need translation
   - Note data types that may need conversion
   - Flag any platform-specific features or optimizations

2. **Dependency Analysis**
   - Identify table/view references
   - Note any macro usage
   - Identify Jinja templating patterns
   - Flag any external dependencies

3. **Migration Complexity Assessment**
   - Rate the complexity (Low/Medium/High)
   - Identify potential challenges
   - Suggest optimization opportunities for {self.target_platform.upper()}

## MODEL CONTENT TO ANALYZE
```
{model_content}
```

## EXPECTED OUTPUT
Provide a structured analysis in the following format:

**Platform-Specific Elements:**
[List any elements that need translation]

**Dependencies:**
[List tables, views, macros, and other dependencies]

**Migration Complexity:** [Low/Medium/High]

**Key Challenges:**
[Describe any significant translation challenges]

**Optimization Opportunities:**
[Suggest ways to leverage {self.target_platform.upper()} features]

**Translation Notes:**
[Any specific considerations for the translation process]
"""
        return prompt.strip()
    
    def get_macro_resolution_prompt(self, macro_content: str, macro_name: str = None) -> str:
        """Generate a prompt for resolving and translating DBT macros."""
        
        prompt = f"""
You are a DBT macro expert resolving and translating macros from {self.source_platform.upper()} to {self.target_platform.upper()}.

## CONTEXT
- **Source Platform**: {self.source_platform.upper()}
- **Target Platform**: {self.target_platform.upper()}
- **Macro Name**: {macro_name or 'Unknown'}

## MACRO ANALYSIS TASKS

1. **Resolve Jinja Templating**
   - Identify all Jinja variables and expressions
   - Resolve any conditional logic
   - Handle loops and iterations
   - Process any filters or transformations

2. **Identify SQL Elements**
   - Find platform-specific SQL syntax
   - Identify functions that need translation
   - Note data types and constraints
   - Flag any platform-specific features

3. **Translation Requirements**
   - Convert {self.source_platform.upper()}-specific syntax to {self.target_platform.upper()}
   - Translate functions using the provided mappings
   - Handle any platform-specific limitations
   - Optimize for {self.target_platform.upper()} performance

## MACRO CONTENT TO RESOLVE
```
{macro_content}
```

## EXPECTED OUTPUT
Return the resolved and translated macro content that will work on {self.target_platform.upper()}.

**Requirements:**
- Resolve all Jinja templating
- Translate SQL to {self.target_platform.upper()} syntax
- Maintain the macro's functionality
- Ensure proper error handling
- Add comments for any significant changes
"""
        return prompt.strip()
    
    def get_schema_validation_prompt(self, schema_definition: str, model_name: str = None) -> str:
        """Generate a prompt for validating translated schemas."""
        
        prompt = f"""
You are a data engineer validating a schema that has been translated from {self.source_platform.upper()} to {self.target_platform.upper()}.

## CONTEXT
- **Source Platform**: {self.source_platform.upper()}
- **Target Platform**: {self.target_platform.upper()}
- **Model Name**: {model_name or 'Unknown'}

## VALIDATION TASKS

1. **Data Type Compatibility**
   - Verify all data types are valid for {self.target_platform.upper()}
   - Check for any type conversion issues
   - Ensure precision and scale are appropriate
   - Validate any custom type definitions

2. **Constraint Validation**
   - Verify primary key definitions
   - Check foreign key relationships
   - Validate unique constraints
   - Ensure check constraints are compatible

3. **Platform-Specific Features**
   - Verify any {self.target_platform.upper()}-specific optimizations
   - Check partitioning and clustering strategies
   - Validate any materialization settings
   - Ensure proper indexing approaches

## SCHEMA DEFINITION TO VALIDATE
```
{schema_definition}
```

## EXPECTED OUTPUT
Provide a validation report in the following format:

**Validation Status:** [PASS/FAIL/WARNINGS]

**Data Type Issues:**
[List any data type compatibility problems]

**Constraint Issues:**
[List any constraint-related problems]

**Platform Compatibility:**
[Note any {self.target_platform.upper()}-specific considerations]

**Recommendations:**
[Suggest any improvements or fixes]

**Overall Assessment:**
[Summary of the schema's readiness for {self.target_platform.upper()}]
"""
        return prompt.strip()
    
    def get_optimization_prompt(self, sql_code: str, model_name: str = None) -> str:
        """Generate a prompt for optimizing translated SQL for the target platform."""
        
        prompt = f"""
You are a performance optimization expert for {self.target_platform.upper()}, tasked with optimizing SQL that has been translated from {self.source_platform.upper()}.

## CONTEXT
- **Source Platform**: {self.source_platform.upper()}
- **Target Platform**: {self.target_platform.upper()}
- **Model Name**: {model_name or 'Unknown'}

## OPTIMIZATION TASKS

1. **Leverage Target Platform Features**
   - Use {self.target_platform.upper()}-specific optimizations
   - Apply appropriate partitioning strategies
   - Implement efficient clustering approaches
   - Utilize native performance features

2. **Query Performance Improvements**
   - Optimize JOIN operations
   - Improve WHERE clause efficiency
   - Enhance aggregation performance
   - Optimize subquery execution

3. **Resource Utilization**
   - Minimize data movement
   - Optimize memory usage
   - Reduce network overhead
   - Improve parallel processing

## SQL TO OPTIMIZE
```sql
{sql_code}
```

## EXPECTED OUTPUT
Return the optimized SQL code with the following:

**Optimized SQL:**
[The improved SQL code]

**Key Optimizations Applied:**
[List the main optimizations made]

**Performance Benefits:**
[Describe expected performance improvements]

**Platform-Specific Features Used:**
[Note any {self.target_platform.upper()}-specific optimizations]

**Additional Recommendations:**
[Suggest further optimization opportunities]
"""
        return prompt.strip()
    
    def _format_data_type_mappings(self) -> str:
        """Format data type mappings for the prompt."""
        mappings = self.translation_mapping.get('data_type_mappings', {})
        if not mappings:
            return "No specific data type mappings defined."
        
        formatted = []
        for source, target in mappings.items():
            formatted.append(f"- `{source}` → `{target}`")
        
        return "\n".join(formatted)
    
    def _format_function_mappings(self) -> str:
        """Format function mappings for the prompt."""
        mappings = self.translation_mapping.get('function_mappings', {})
        if not mappings:
            return "No specific function mappings defined."
        
        formatted = []
        for source, target in mappings.items():
            formatted.append(f"- `{source}()` → `{target}()`")
        
        return "\n".join(formatted)
    
    def _format_platform_features(self) -> str:
        """Format platform features for the prompt."""
        features = self.translation_mapping.get('features', {})
        if not features:
            return "No specific platform features defined."
        
        formatted = []
        for feature, enabled in features.items():
            if enabled:
                formatted.append(f"- ✅ {feature}")
            else:
                formatted.append(f"- ❌ {feature}")
        
        return "\n".join(formatted)
    
    def _format_limitations(self) -> str:
        """Format platform limitations for the prompt."""
        limitations = self.translation_mapping.get('limitations', [])
        if not limitations:
            return "No specific limitations identified."
        
        formatted = []
        for limitation in limitations:
            formatted.append(f"- ⚠️ {limitation}")
        
        return "\n".join(formatted)
    
    def _get_target_best_practices(self) -> str:
        """Get best practices for the target platform."""
        platform = self.target_platform.lower()
        
        best_practices = {
            "databricks": [
                "Use Delta Lake format for better performance",
                "Leverage Z-ORDER for efficient filtering",
                "Use auto-optimization features",
                "Implement proper partitioning strategies",
                "Use Databricks SQL Warehouse for interactive queries"
            ],
            "snowflake": [
                "Use appropriate warehouse sizes",
                "Leverage clustering keys for performance",
                "Implement time travel for data recovery",
                "Use zero-copy cloning for testing",
                "Optimize for Snowflake's columnar storage"
            ],
            "bigquery": [
                "Use partitioning for large tables",
                "Implement clustering for common filters",
                "Leverage BigQuery ML capabilities",
                "Use cost optimization features",
                "Implement proper data lifecycle management"
            ],
            "redshift": [
                "Use appropriate DISTSTYLE and SORTKEY",
                "Implement VACUUM and ANALYZE regularly",
                "Leverage columnar compression",
                "Use proper data types for storage efficiency",
                "Implement effective query optimization"
            ],
            "postgres": [
                "Use appropriate indexes for query patterns",
                "Implement proper partitioning strategies",
                "Leverage parallel query execution",
                "Use appropriate data types",
                "Implement proper maintenance procedures"
            ],
            "mysql": [
                "Use appropriate storage engines (InnoDB)",
                "Implement proper indexing strategies",
                "Leverage query optimization features",
                "Use appropriate data types",
                "Implement proper backup and recovery"
            ],
            "sqlserver": [
                "Use appropriate indexes and statistics",
                "Implement proper partitioning strategies",
                "Leverage columnstore indexes for analytics",
                "Use appropriate data types",
                "Implement proper maintenance procedures"
            ]
        }
        
        practices = best_practices.get(platform, ["Follow standard SQL best practices"])
        formatted = []
        for practice in practices:
            formatted.append(f"- {practice}")
        
        return "\n".join(formatted)

    def _get_platform_specific_translations(self) -> str:
        """Get platform-specific translation guidance."""
        source = self.source_platform.lower()
        target = self.target_platform.lower()
        
        translations = {
            # Redshift to other platforms
            ("redshift", "databricks"): """
- **Config**: Remove `dist="even"`, add `+file_format: delta`
- **Data Types**: Convert `::DATE` to `TRY_CAST(... AS DATE)`, `::FLOAT` to `TRY_CAST(... AS DOUBLE)`
- **Functions**: Convert `GETDATE()` to `CURRENT_TIMESTAMP()`, `DATEDIFF` to `DATEDIFF`
- **Partitioning**: Add `+partition_by: ["created_date"]` for performance
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]` for Databricks
""",
            ("redshift", "snowflake"): """
- **Config**: Remove `dist="even"`, add `+materialized: table`
- **Data Types**: Convert `::DATE` to `TRY_CAST(... AS DATE)`, `::FLOAT` to `TRY_CAST(... AS FLOAT)`
- **Functions**: Convert `GETDATE()` to `CURRENT_TIMESTAMP()`, `DATEDIFF` to `DATEDIFF`
- **Warehouse**: Add `+warehouse: "your_warehouse"` for Snowflake
""",
            ("redshift", "bigquery"): """
- **Config**: Remove `dist="even"`, add `+materialized: table`
- **Data Types**: Convert `::DATE` to `TRY_CAST(... AS DATE)`, `::FLOAT` to `TRY_CAST(... AS FLOAT64)`
- **Functions**: Convert `GETDATE()` to `CURRENT_TIMESTAMP()`, `DATEDIFF` to `DATE_DIFF`
- **Partitioning**: Add `+partition_by: "created_date"` for BigQuery
""",
            # Snowflake to other platforms
            ("snowflake", "databricks"): """
- **Config**: Add `+file_format: delta`
- **Data Types**: Convert `FLOAT` to `DOUBLE` if needed
- **Functions**: Most functions are compatible
- **Partitioning**: Add `+partition_by: ["created_date"]`
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]`
""",
            ("snowflake", "redshift"): """
- **Config**: Add `dist="even"` for Redshift
- **Data Types**: Convert `FLOAT` to `DOUBLE` if needed
- **Functions**: Most functions are compatible
- **Sort Keys**: Add `+sort: ["created_date"]` for Redshift
""",
            # BigQuery to other platforms
            ("bigquery", "databricks"): """
- **Config**: Add `+file_format: delta`
- **Data Types**: Convert `FLOAT64` to `DOUBLE`
- **Functions**: Convert `DATE_DIFF` to `DATEDIFF`
- **Partitioning**: Add `+partition_by: ["created_date"]`
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]`
""",
            ("bigquery", "redshift"): """
- **Config**: Add `dist="even"` for Redshift
- **Data Types**: Convert `FLOAT64` to `DOUBLE`
- **Functions**: Convert `DATE_DIFF` to `DATEDIFF`
- **Sort Keys**: Add `+sort: ["created_date"]` for Redshift
""",
            # PostgreSQL to other platforms
            ("postgres", "databricks"): """
- **Config**: Add `+file_format: delta`
- **Data Types**: Convert `::DATE` to `CAST(... AS DATE)`
- **Functions**: Most functions are compatible
- **Partitioning**: Add `+partition_by: ["created_date"]`
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]`
""",
            # MySQL to other platforms
            ("mysql", "databricks"): """
- **Config**: Add `+file_format: delta`
- **Data Types**: Convert `DATETIME` to `TIMESTAMP`
- **Functions**: Convert `NOW()` to `CURRENT_TIMESTAMP()`
- **Partitioning**: Add `+partition_by: ["created_date"]`
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]`
""",
            # SQL Server to other platforms
            ("sqlserver", "databricks"): """
- **Config**: Add `+file_format: delta`
- **Data Types**: Convert `GETDATE()` to `CURRENT_TIMESTAMP()`
- **Functions**: Convert `DATEDIFF` to `DATEDIFF`
- **Partitioning**: Add `+partition_by: ["created_date"]`
- **Clustering**: Add `+liquid_clustering_by: ["account_id"]`
"""
        }
        
        key = (source, target)
        if key in translations:
            return translations[key]
        else:
            return f"""
- **General**: Translate all platform-specific syntax to {target.upper()} equivalents
- **Data Types**: Ensure all data types are {target.upper()} compatible
- **Functions**: Use {target.upper()} native functions where possible
- **Config**: Apply {target.upper()}-specific configuration options
- **Performance**: Add {target.upper()}-specific optimization hints
"""

def get_translation_prompt_builder(source_platform: str, target_platform: str) -> LLMPromptBuilder:
    """Get a prompt builder for the specified platform combination."""
    return LLMPromptBuilder(source_platform, target_platform) 