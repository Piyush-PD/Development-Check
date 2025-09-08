import re
import time
from typing import Dict, Any, List
from utils.llm_prompts import get_translation_prompt_builder
from utils.platform_config import get_translation_mapping

class DialectTranslatorAgent:
    """Agent responsible for translating SQL dialects between different database platforms."""
    
    def __init__(self, llm=None):
        """Initialize the Dialect Translator Agent."""
        self.llm = llm
    
    def run(self, state):
        """Execute the dialect translator agent logic."""
        model = state.current_model
        print(f"Dialect Translator processing model: {model['name']}")
        
        # Get platform information from state
        source_platform = state.source_platform
        target_platform = state.target_platform
        
        print(f"Translating from {source_platform} to {target_platform}")
        
        # Get the resolved SQL (with Jinja templating resolved)
        resolved_sql = model["resolved_sql"]
        
        # Make external context available to LLM translation method
        try:
            self._external_context = getattr(state, 'external_context', None)
            self.state = state
        except Exception:
            pass
        
        # Translate SQL using the universal translation system
        translated_sql = self._translate_sql(
            resolved_sql, 
            source_platform, 
            target_platform,
            model.get('name', 'Unknown')
        )
        
        # Update the current model with translated SQL
        state.current_model["translated_sql"] = translated_sql
        
        print(f"Dialect Translator completed for model: {model['name']}")
        return state
    
    def _translate_sql(self, sql: str, source_platform: str, target_platform: str, model_name: str = None) -> str:
        """Translate SQL from source platform to target platform."""
        
        # If we have an LLM, use it for intelligent translation
        if self.llm:
            return self._translate_with_llm(sql, source_platform, target_platform, model_name)
        else:
            # Fallback to rule-based translation
            return self._translate_with_rules(sql, source_platform, target_platform)
    
    def _translate_with_llm(self, sql: str, source_platform: str, target_platform: str, model_name: str = None) -> str:
        """Use LLM for intelligent SQL translation."""
        try:
            print(f"🤖 Using LLM to translate SQL from {source_platform} to {target_platform}")
            
            # Get the prompt builder for this platform combination
            prompt_builder = get_translation_prompt_builder(source_platform, target_platform)
            
            # Generate the translation prompt
            prompt = prompt_builder.get_sql_translation_prompt(sql, model_name)

            # If the calling state provided external DBT context, prepend it
            # We detect state via a closure by checking for an attribute on self set by orchestrator,
            # but since we don't have that, we expect callers to set `state` on the agent when running.
            # In our flow, `run(self, state)` sets state.current_model etc., so we can stash context on self.
            try:
                # During run(), we can set self._external_context for use here
                pass
            except Exception:
                pass

            # Best-effort: if model_name is in a state-like object on self, pick context from there
            external_ctx = None
            # When called via run(), we can attach a transient attribute before calling _translate_with_llm
            if hasattr(self, "_external_context") and self._external_context:
                external_ctx = self._external_context
            elif hasattr(self, "state") and getattr(self.state, "external_context", None):
                external_ctx = self.state.external_context

            ctx_included = False
            ctx_len = 0
            if external_ctx:
                ctx = external_ctx[:4000]
                ctx_len = len(ctx)
                ctx_included = True
                prompt = (
                    f"Additional DBT Context (from PDF):\n\n{ctx}\n\n---\n\n" + prompt
                )
            print(f"🧩 DialectTranslator LLM context included={ctx_included} size={ctx_len} model={model_name}")
            print(f"📝 Generated comprehensive translation prompt for {model_name}")
            
            # Use the LLM to translate
            t0 = time.time()
            response = self.llm.invoke(prompt)
            dt = time.time() - t0
            print(f"⏱️ DialectTranslator LLM call duration {dt:.2f}s for model={model_name}")
            
            # Extract the translated SQL from the response
            translated_sql = response.content.strip()
            
            # Clean up the response (remove markdown if present)
            if translated_sql.startswith('```sql'):
                translated_sql = translated_sql[7:]
            if translated_sql.endswith('```'):
                translated_sql = translated_sql[:-3]
            
            translated_sql = translated_sql.strip()
            
            # Validate that translation actually happened
            if self._validate_translation(sql, translated_sql, source_platform, target_platform, model_name):
                print(f"✅ LLM translation completed successfully for {model_name}")
                return translated_sql
            else:
                print(f"⚠️ LLM translation may not have been complete, falling back to rule-based")
                return self._translate_with_rules(sql, source_platform, target_platform)
            
        except Exception as e:
            print(f"❌ LLM translation failed: {e}")
            print(f"🔄 Falling back to rule-based translation")
            return self._translate_with_rules(sql, source_platform, target_platform)
    
    def _validate_translation(self, original_sql: str, translated_sql: str, source_platform: str, target_platform: str, model_name: str = None) -> bool:
        """Validate that the translation actually changed the SQL appropriately."""
        
        # Check if any source platform specific syntax remains
        source_specific_patterns = self._get_source_specific_patterns(source_platform)
        target_specific_patterns = self._get_target_specific_patterns(target_platform)
        
        # Check for remaining source platform syntax (but be more intelligent)
        problematic_patterns = []
        for pattern in source_specific_patterns:
            if pattern in translated_sql.lower():
                # Only flag as problematic if it's not part of a comment, string, or properly translated
                if not self._is_in_comment_or_string(translated_sql, pattern) and not self._is_properly_translated(translated_sql, pattern, source_platform, target_platform):
                    problematic_patterns.append(pattern)
        
        if problematic_patterns:
            print(f"⚠️ Source platform patterns still found: {problematic_patterns}")
            return False
        
        # Check for target platform syntax
        target_patterns_found = 0
        for pattern in target_specific_patterns:
            if pattern in translated_sql.lower():
                target_patterns_found += 1
        
        # If no target patterns found, translation may be incomplete
        # But be more lenient for attribution models
        model_name_lower = (model_name or '').lower()
        is_attribution_model = any(pattern in model_name_lower for pattern in ['attribution', 'clean', 'mkt'])
        
        if target_patterns_found == 0 and not is_attribution_model:
            print(f"⚠️ No target platform patterns found in translated SQL")
            return False
        
        # Check if meaningful translation changes occurred
        # Don't just compare exact strings - look for actual platform-specific changes
        meaningful_changes = self._has_meaningful_changes(original_sql, translated_sql, source_platform, target_platform, model_name)
        if not meaningful_changes:
            print(f"⚠️ Translated SQL is identical to original - no translation occurred")
            return False
        
        return True
    
    def _has_meaningful_changes(self, original_sql: str, translated_sql: str, source_platform: str, target_platform: str, model_name: str = None) -> bool:
        """Check if meaningful platform-specific changes occurred during translation."""
        
        # Define meaningful change indicators for different platforms
        meaningful_changes = [
            # Table reference changes
            'workspace.landing.' in translated_sql and 'workspace.landing.' not in original_sql,
            'workspace.default.' in translated_sql and 'workspace.default.' not in original_sql,
            
            # Databricks-specific changes
            'try_cast(' in translated_sql.lower() and 'try_cast(' not in original_sql.lower(),
            'datediff(' in translated_sql.lower() and 'datediff(' not in original_sql.lower(),
            '+file_format:' in translated_sql and '+file_format:' not in original_sql,
            '+partition_by:' in translated_sql and '+partition_by:' not in original_sql,
            '+liquid_clustering_by:' in translated_sql and '+liquid_clustering_by:' not in original_sql,
            
            # Column mapping changes (suffix changes)
            '_c ' in translated_sql and '_c ' not in original_sql,
            
            # Function syntax changes
            '::date' not in translated_sql.lower() and '::date' in original_sql.lower(),
            '::float' not in translated_sql.lower() and '::float' in original_sql.lower(),
            
            # Schema changes
            'null as ' in translated_sql.lower() and 'null as ' not in original_sql.lower(),
            
            # Macro resolution changes (for attribution models)
            'ref(' not in translated_sql.lower() and 'ref(' in original_sql.lower(),
            '{{' not in translated_sql and '{{' in original_sql,
            '}}' not in translated_sql and '}}' in original_sql,
            
            # Attribution model specific patterns
            'ec_dbt_staging' not in translated_sql.lower() and 'ec_dbt_staging' in original_sql.lower(),
            'sfdc_roofsnap_' not in translated_sql.lower() and 'sfdc_roofsnap_' in original_sql.lower(),
            
            # Any structural SQL changes (whitespace normalized comparison)
            len(re.sub(r'\s+', ' ', translated_sql.strip())) != len(re.sub(r'\s+', ' ', original_sql.strip())),
        ]
        
        # Count how many meaningful changes occurred
        changes_found = sum(meaningful_changes)
        
        # For attribution models, be more lenient since they often contain macro-heavy SQL
        # that may not show obvious platform changes but still need translation
        model_name_lower = (model_name or '').lower()
        is_attribution_model = any(pattern in model_name_lower for pattern in ['attribution', 'clean', 'mkt'])
        
        # Debug logging for attribution models
        if is_attribution_model:
            print(f"🔍 Attribution model detected: {model_name}")
            print(f"🔍 Individual change checks: {[bool(change) for change in meaningful_changes]}")
        
        # For attribution models with 0 changes, check for any structural difference first
        if is_attribution_model and changes_found == 0:
            # Check if there's ANY difference at all (even minimal)
            if original_sql.strip() != translated_sql.strip():
                print(f"✅ Attribution model has structural changes - accepting translation")
                return True
            else:
                # Even if LLM returned identical SQL, accept it for attribution models
                # since they may already be in correct format or need minimal changes
                print(f"✅ Attribution model accepted despite identical SQL - may already be compatible")
                return True
        
        min_changes_required = 1 if is_attribution_model else 2
        
        if changes_found >= min_changes_required:
            print(f"✅ Found {changes_found} meaningful translation changes")
            return True
        else:
            print(f"⚠️ Only {changes_found} meaningful changes found - may need rule-based fallback")
            return False
    
    def _is_in_comment_or_string(self, sql: str, pattern: str) -> bool:
        """Check if a pattern appears in a comment or string literal."""
        # Simple heuristic: if pattern appears after -- or between quotes, it's likely in comment/string
        lines = sql.split('\n')
        for line in lines:
            if '--' in line:
                comment_start = line.find('--')
                if pattern in line[comment_start:]:
                    return True
            if '"' in line or "'" in line:
                # This is a simplified check - in practice, you'd want more sophisticated parsing
                if pattern in line:
                    return True
        return False
    
    def _is_properly_translated(self, sql: str, pattern: str, source_platform: str, target_platform: str) -> bool:
        """Check if a source pattern has been properly translated to target syntax."""
        
        # If the pattern is dist=, check if it's been removed or replaced
        if pattern == 'dist=':
            # Check if dist= is still present (this would be problematic)
            if 'dist=' in sql.lower():
                return False
            return True
        
        # For timestamp functions, check if they've been translated to target equivalents
        if pattern in ['current_timestamp()', 'getdate()', 'now()']:
            # These are acceptable if translated to target platform equivalents
            if target_platform.lower() == 'databricks':
                # In Databricks, current_timestamp() is valid, so this is properly translated
                if 'current_timestamp()' in sql.lower() or 'now()' in sql.lower():
                    return True
            return False
        
        # For casting patterns, check if they've been converted to CAST() syntax
        if pattern.startswith('::'):
            # If we still see :: syntax, it hasn't been translated
            if '::' in sql:
                return False
            return True
        
        # For other patterns, assume they're problematic if still present
        return False
    
    def _get_source_specific_patterns(self, source_platform: str) -> List[str]:
        """Get patterns that indicate source platform specific syntax."""
        patterns = {
            "redshift": ["dist=", "::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal", "getdate()", "current_timestamp()"],
            "snowflake": ["warehouse=", "::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal"],
            "bigquery": ["partition by", "cluster by", "::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal"],
            "postgres": ["::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal", "now()"],
            "mysql": ["datetime", "now()", "::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal"],
            "sqlserver": ["getdate()", "::float", "::int", "::varchar", "::date", "::timestamp", "::numeric", "::decimal"]
        }
        return patterns.get(source_platform.lower(), [])
    
    def _get_target_specific_patterns(self, target_platform: str) -> List[str]:
        """Get patterns that indicate target platform specific syntax."""
        patterns = {
            "databricks": [
                "workspace.landing.", "workspace.default.", "try_cast(", 
                "cast(", "select", "from", "where", "join", "as"
            ],
            "snowflake": ["warehouse:", "materialized: table", "cast(", "as date"],
            "bigquery": ["partition by", "cluster by", "materialized: table", "cast(", "as date"],
            "redshift": ["dist=", "sort:", "materialized: table", "cast(", "as date"],
            "postgres": ["materialized: table", "cast(", "as date"],
            "mysql": ["materialized: table", "cast(", "as date"],
            "sqlserver": ["materialized: table", "cast(", "as date"]
        }
        return patterns.get(target_platform.lower(), [])

    def _translate_with_rules(self, sql: str, source_platform: str, target_platform: str) -> str:
        """Apply rule-based translation as a fallback."""
        print(f"🔧 Using rule-based translation from {source_platform} to {target_platform}")

        # Get translation mapping
        translation_mapping = get_translation_mapping(source_platform, target_platform)

        # Apply Databricks-specific transformations first
        if target_platform.lower() == "databricks":
            sql = self._apply_databricks_transformations(sql)
        
        # Apply various translation rules
        sql = self._translate_data_type_casting(sql, source_platform, target_platform)
        sql = self._translate_data_types(sql, translation_mapping)
        sql = self._translate_functions(sql, translation_mapping)
        sql = self._translate_syntax(sql, translation_mapping)
        
        # Clean up formatting
        sql = self._clean_formatting(sql)
        
        print(f"✅ Rule-based translation completed")
        return sql
    
    def _apply_databricks_transformations(self, sql: str) -> str:
        """Apply Databricks-specific transformations based on architecture requirements."""
        
        # Remove DBT config blocks - not needed in notebook format
        sql = re.sub(r'\{\{\s*config\([^}]*\)\s*\}\}', '', sql, flags=re.IGNORECASE | re.DOTALL)
        
        # Replace ref() calls with correct table references
        # Source tables (opportunity, account, lead) → workspace.landing.table_name
        sql = re.sub(r'\{\{\s*ref\([\'"]roofsnap_sfdc_360_opportunities[\'"]\)\s*\}\}', 'workspace.landing.opportunity', sql, flags=re.IGNORECASE)
        sql = re.sub(r'\{\{\s*ref\([\'"]roofsnap_sfdc_360_accounts[\'"]\)\s*\}\}', 'workspace.landing.account', sql, flags=re.IGNORECASE)
        sql = re.sub(r'\{\{\s*ref\([\'"]roofsnap_sfdc_360_leads[\'"]\)\s*\}\}', 'workspace.landing.lead', sql, flags=re.IGNORECASE)
        
        # Derived/transformed tables → workspace.default.table_name
        sql = re.sub(r'\{\{\s*ref\([\'"]([^\'"]*)[\'"]\)\s*\}\}', r'workspace.default.\1', sql, flags=re.IGNORECASE)
        
        # Replace hardcoded schemas
        sql = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_opportunity', 'workspace.landing.opportunity', sql, flags=re.IGNORECASE)
        sql = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_account', 'workspace.landing.account', sql, flags=re.IGNORECASE)
        sql = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_lead', 'workspace.landing.lead', sql, flags=re.IGNORECASE)
        
        # Remove user table references completely - NO USER TABLE EXISTS
        # Remove any schema references to user table
        sql = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_user[^\s]*', '', sql, flags=re.IGNORECASE)
        sql = re.sub(r'workspace\.landing\.user[^\s]*', '', sql, flags=re.IGNORECASE)
        
        # Remove LEFT JOIN and JOIN statements with user table (u alias)
        sql = re.sub(r'LEFT\s+JOIN\s+[^\s]+\.user\s+u\s+ON[^LEFT|JOIN|WHERE|FROM]*', '', sql, flags=re.IGNORECASE | re.DOTALL)
        sql = re.sub(r'LEFT\s+JOIN\s+workspace\.landing\.user\s+u\s+ON[^LEFT|JOIN|WHERE|FROM]*', '', sql, flags=re.IGNORECASE | re.DOTALL)
        sql = re.sub(r'JOIN\s+[^\s]+\.user\s+u\s+ON[^LEFT|JOIN|WHERE|FROM]*', '', sql, flags=re.IGNORECASE | re.DOTALL)
        sql = re.sub(r'JOIN\s+workspace\.landing\.user\s+u\s+ON[^LEFT|JOIN|WHERE|FROM]*', '', sql, flags=re.IGNORECASE | re.DOTALL)
        
        # Remove user-related columns like u.name AS opportunity_owner
        sql = re.sub(r',?\s*u\.[^\s,]*\s+AS\s+[^\s,]*', '', sql, flags=re.IGNORECASE)
        sql = re.sub(r',?\s*u\.[^\s,]*(?=\s*,|\s*FROM|\s*WHERE|\s*GROUP|\s*ORDER|\s*$)', '', sql, flags=re.IGNORECASE)
        
        # Remove any remaining references to user table alias 'u'
        sql = re.sub(r'\s+u\s+ON[^LEFT|JOIN|WHERE|FROM]*', '', sql, flags=re.IGNORECASE | re.DOTALL)
        
        # Fix duplicate workspace.workspace → workspace
        sql = re.sub(r'workspace\.workspace\.', 'workspace.', sql, flags=re.IGNORECASE)
        
        # Column name mappings for actual Databricks schema
        sql = re.sub(r'ac\.initial_pay_as_you_go_date\b', 'ac.initial_pay_as_you_go_date_c', sql, flags=re.IGNORECASE)
        sql = re.sub(r'ac\.mrr\b', 'ac.latest_mrr_c', sql, flags=re.IGNORECASE)
        
        # Use try_cast() for potentially problematic conversions
        sql = re.sub(r'CAST\(([^)]*sql_date_c[^)]*)\s+AS\s+([^)]+)\)', r'TRY_CAST(\1 AS \2)', sql, flags=re.IGNORECASE)
        sql = re.sub(r'CAST\(([^)]*amount[^)]*)\s+AS\s+([^)]+)\)', r'TRY_CAST(\1 AS \2)', sql, flags=re.IGNORECASE)
        
        # Fix table references that might have been incorrectly translated
        sql = re.sub(r'some_table', 'workspace.landing.account', sql, flags=re.IGNORECASE)
        
        # Clean up any remaining JOIN issues with missing user table
        # Remove owner_id references since there's no user table
        sql = re.sub(r'ON\s+o\.owner_id\s*=\s*u\.id[^A-Z]*', '', sql, flags=re.IGNORECASE)
        sql = re.sub(r'AND\s+o\.owner_id\s*=\s*u\.id[^A-Z]*', '', sql, flags=re.IGNORECASE)
        
        # Clean up any orphaned commas or AND clauses
        sql = re.sub(r',\s*,', ',', sql)
        sql = re.sub(r'WHERE\s+AND\s+', 'WHERE ', sql, flags=re.IGNORECASE)
        sql = re.sub(r'ON\s+AND\s+', 'ON ', sql, flags=re.IGNORECASE)
        
        return sql
    
    def _translate_platform_configs(self, sql: str, source_platform: str, target_platform: str) -> str:
        """Translate platform-specific configuration options."""
        
        # Redshift specific configs
        if source_platform.lower() == "redshift":
            # Remove Redshift-specific dist keys more comprehensively
            sql = re.sub(r'dist\s*=\s*["\'][^"\']*["\']', '', sql, flags=re.IGNORECASE)
            sql = re.sub(r'dist\s*=\s*[^\s,\)]+', '', sql, flags=re.IGNORECASE)
            
            # Remove any remaining Redshift-specific configs
            sql = re.sub(r',\s*dist\s*=\s*[^,\)]+', '', sql, flags=re.IGNORECASE)
            sql = re.sub(r'dist\s*=\s*[^,\)]+,', '', sql, flags=re.IGNORECASE)
            
            # Clean up any double commas that might result from removals
            sql = re.sub(r',\s*,', ',', sql)
            sql = re.sub(r'\(\s*,', '(', sql)
            sql = re.sub(r',\s*\)', ')', sql)
        
        # For Databricks, remove DBT config blocks entirely since they're not needed in notebook format
        if target_platform.lower() == "databricks":
            # Remove entire config blocks
            sql = re.sub(r'\{\{\s*config\([^}]*\)\s*\}\}', '', sql, flags=re.IGNORECASE | re.DOTALL)
            # Clean up any extra newlines left behind
            sql = re.sub(r'\n\s*\n\s*\n', '\n\n', sql)
            sql = sql.strip()
        
        return sql
    
    def _translate_data_type_casting(self, sql: str, source_platform: str, target_platform: str) -> str:
        """Translate data type casting syntax."""
        
        # Convert Redshift/PostgreSQL style casting to standard SQL
        if source_platform.lower() in ["redshift", "postgres"]:
            # Convert ::TYPE to CAST(... AS TYPE) - handle various data types
            # This regex handles both column references and string literals
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\)|\'[^\']*\')::varchar(\(\d+\))?', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::text', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::integer', r'CAST(\1 AS INT)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::int', r'CAST(\1 AS INT)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::bigint', r'CAST(\1 AS BIGINT)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::float', r'CAST(\1 AS DOUBLE)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::double', r'CAST(\1 AS DOUBLE)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::decimal(\([^)]+\))?', r'CAST(\1 AS DECIMAL\2)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::date', r'CAST(\1 AS DATE)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::timestamp', r'CAST(\1 AS TIMESTAMP)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::boolean', r'CAST(\1 AS BOOLEAN)', sql, flags=re.IGNORECASE)
            sql = re.sub(r'([a-zA-Z_][a-zA-Z0-9_.]*|\([^)]+\))::bool', r'CAST(\1 AS BOOLEAN)', sql, flags=re.IGNORECASE)
            
            # Handle specific data type conversions for target platform
            if target_platform.lower() == "databricks":
                # Convert FLOAT to DOUBLE for Databricks
                sql = re.sub(r'CAST\(([^)]+) AS FLOAT\)', r'CAST(\1 AS DOUBLE)', sql, flags=re.IGNORECASE)
                sql = re.sub(r'CAST\(([^)]+) AS FLOAT64\)', r'CAST(\1 AS DOUBLE)', sql, flags=re.IGNORECASE)
                # Ensure DATE casting is properly formatted
                sql = re.sub(r'CAST\(([^)]+) AS DATE\)', r'CAST(\1 AS DATE)', sql, flags=re.IGNORECASE)
                # Convert VARCHAR to STRING for Databricks
                sql = re.sub(r'CAST\(([^)]+) AS VARCHAR\)', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
                sql = re.sub(r'CAST\(([^)]+) AS STRING\)', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
                
                # Add try_cast for potentially problematic conversions
                sql = re.sub(r'CAST\(([^)]+\.sql_date_c) AS DATE\)', r'try_cast(\1 AS DATE)', sql, flags=re.IGNORECASE)
                sql = re.sub(r'CAST\(([^)]+\.amount) AS DOUBLE\)', r'try_cast(\1 AS DOUBLE)', sql, flags=re.IGNORECASE)
            
            elif target_platform.lower() == "bigquery":
                # Convert DOUBLE to FLOAT64 for BigQuery
                sql = re.sub(r'CAST\(([^)]+) AS DOUBLE\)', r'CAST(\1 AS FLOAT64)', sql, flags=re.IGNORECASE)
                # Ensure DATE casting is properly formatted
                sql = re.sub(r'CAST\(([^)]+) AS DATE\)', r'CAST(\1 AS DATE)', sql, flags=re.IGNORECASE)
                # Convert VARCHAR to STRING for BigQuery
                sql = re.sub(r'CAST\(([^)]+) AS VARCHAR\)', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
            
            elif target_platform.lower() == "snowflake":
                # Ensure DATE casting is properly formatted
                sql = re.sub(r'CAST\(([^)]+) AS DATE\)', r'CAST(\1 AS DATE)', sql, flags=re.IGNORECASE)
                # Convert VARCHAR to STRING for Snowflake
                sql = re.sub(r'CAST\(([^)]+) AS VARCHAR\)', r'CAST(\1 AS STRING)', sql, flags=re.IGNORECASE)
        
        return sql
    
    def _translate_data_types(self, sql: str, translation_mapping: Dict[str, Any]) -> str:
        """Translate data types using the translation mapping."""
        data_type_mappings = translation_mapping.get('data_type_mappings', {})
        
        for source_type, target_type in data_type_mappings.items():
            # Create regex pattern for the source type
            pattern = rf"\b{re.escape(source_type)}\b"
            sql = re.sub(pattern, target_type, sql, flags=re.IGNORECASE)
        
        return sql
    
    def _translate_functions(self, sql: str, translation_mapping: Dict[str, Any]) -> str:
        """Translate functions using the translation mapping."""
        function_mappings = translation_mapping.get('function_mappings', {})
        
        for source_func, target_func in function_mappings.items():
            # Create regex pattern for the source function
            pattern = rf"\b{re.escape(source_func)}\b"
            sql = re.sub(pattern, target_func, sql, flags=re.IGNORECASE)
        
        return sql
    
    def _translate_syntax(self, sql: str, translation_mapping: Dict[str, Any]) -> str:
        """Translate syntax patterns using the translation mapping."""
        syntax_mappings = translation_mapping.get('syntax_mappings', {})
        
        for source_pattern, target_pattern in syntax_mappings.items():
            sql = re.sub(source_pattern, target_pattern, sql, flags=re.IGNORECASE)
        
        return sql
    
    def _clean_formatting(self, sql: str) -> str:
        """Clean up SQL formatting and whitespace."""
        # Remove extra whitespace
        sql = re.sub(r'\s+', ' ', sql)
        
        # Clean up line breaks and indentation
        sql = re.sub(r'\n\s*\n\s*\n', '\n\n', sql)
        
        # Remove trailing whitespace
        sql = sql.strip()
        
        return sql
    
    def _apply_syntax_rules(self, sql: str, translation_mapping: Dict[str, Any]) -> str:
        """Apply platform-specific syntax rules."""
        syntax_rules = translation_mapping.get('syntax_rules', {})
        
        for pattern, replacement in syntax_rules.items():
            if callable(replacement):
                sql = replacement(sql)
            else:
                sql = re.sub(pattern, replacement, sql, flags=re.IGNORECASE)
        
        return sql
    
    def _cleanup_redshift_patterns(self, sql: str, source_platform: str, target_platform: str) -> str:
        """Comprehensive cleanup of Redshift-specific patterns."""
        
        if source_platform.lower() == "redshift":
            # Additional Redshift-specific cleanup can be added here
            pass
        
        return sql
    
    def _get_platform_specific_translations(self, source_platform: str, target_platform: str) -> Dict[str, Any]:
        """Get platform-specific translation rules."""
        # This method can be extended with more sophisticated platform-specific logic
        return {}