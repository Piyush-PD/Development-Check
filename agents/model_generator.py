import os
import shutil
import re
from typing import Dict, List, Any
# from langgraph.graph import Node

class ModelGeneratorAgent:
    """Agent responsible for assembling the final, translated files and project structure."""
    
    def __init__(self, llm=None):
        """Initialize the Model Generator Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the model generator agent logic."""
        print("Starting Model Generator")
        
        # Create output directory if it doesn't exist
        # Use the absolute output_dir from state directly
        output_dir = state.output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            print(f"DEBUG: Created output directory: {output_dir}")
        
        # Copy project structure (excluding models that will be replaced)
        self._copy_project_structure(state.project_root, output_dir, state.processed_models, state)
        
        # Generate translated model files
        self._generate_model_files(output_dir, state.processed_models, state.project_root)
        
        # Generate or update schema.yml files
        self._generate_schema_files(output_dir, state.processed_models, state.project_structure, state.project_root)
        
        # Update dbt_project.yml for Databricks
        self._update_dbt_project_yml(output_dir, state.project_root)
        
        # Create Databricks profiles.yml template
        self._create_databricks_profiles(output_dir)
        
        # Create Databricks setup README
        self._create_databricks_readme(output_dir)
        
        # Clean up Redshift-specific macros and files
        self._cleanup_redshift_files(output_dir)
        
        print(f"Model Generator completed. Output directory: {output_dir}")
        return state
    
    def _copy_project_structure(self, source_dir: str, target_dir: str, processed_models: Dict[str, Any], state):
        """Copy the project structure, excluding models that will be replaced."""
        # Get the list of model paths to exclude
        exclude_paths = [model["full_path"] for model in processed_models.values()]
        
        # Check if target_folder is specified in the state
        target_folder = getattr(state, 'target_folder', None)
        
        # Walk through the source directory and copy files
        for root, dirs, files in os.walk(source_dir):
            # Skip the target directory if it's inside the source directory
            if os.path.abspath(target_dir) in os.path.abspath(root):
                continue
                
            # Skip .git directory
            if ".git" in root.split(os.sep):
                continue
            
            # If target_folder is specified, only copy files within that folder
            if target_folder:
                rel_path = os.path.relpath(root, source_dir)
                if not rel_path.startswith(target_folder) and rel_path != ".":
                    continue
                
            # Create corresponding directory in target
            rel_path = os.path.relpath(root, source_dir)
            target_path = os.path.join(target_dir, rel_path)
            if rel_path != "." and not os.path.exists(target_path):
                os.makedirs(target_path)
            
            # Copy files that are not in the exclude list
            for file in files:
                source_file = os.path.join(root, file)
                if source_file not in exclude_paths:
                    target_file = os.path.join(target_path, file)
                    shutil.copy2(source_file, target_file)
    
    def _generate_model_files(self, output_dir: str, processed_models: Dict[str, Any], project_root: str):
        """Generate translated model files in the output directory."""
        for model_name, model in processed_models.items():
            # Get the relative path of the model
            rel_path = os.path.relpath(model["full_path"], project_root)
            
            # Create the target directory if it doesn't exist
            target_dir = os.path.join(output_dir, os.path.dirname(rel_path))
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)
            
            # Write the optimized SQL to the target file
            target_file = os.path.join(output_dir, rel_path)
            with open(target_file, 'w', encoding='utf-8') as f:
                # Add minimal header comment
                f.write("-- Translated from Redshift to Databricks SQL\n")
                f.write("-- Original model: {}\n\n".format(model_name))
                
                # Write the clean SQL content (documentation already removed)
                sql_content = self._get_databricks_sql_content(model)
                f.write(sql_content)
    
    def _get_databricks_sql_content(self, model: Dict[str, Any]) -> str:
        """Get the SQL content with Databricks-specific configurations."""
        # Get the best available SQL version
        sql_content = None
        if "optimized_sql" in model and model["optimized_sql"]:
            sql_content = model["optimized_sql"]
        elif "linted_sql" in model and model["linted_sql"]:
            sql_content = model["linted_sql"]
        elif "translated_sql" in model and model["translated_sql"]:
            sql_content = model["translated_sql"]
        elif "resolved_sql" in model and model["resolved_sql"]:
            sql_content = model["resolved_sql"]
        elif "raw_sql" in model and model["raw_sql"]:
            sql_content = model["raw_sql"]
        else:
            return "-- No translated SQL available\n-- Original SQL:\n" + model.get("raw_sql", "-- No SQL content")
        
        # Clean the SQL content to remove any documentation or explanatory text
        sql_content = self._clean_sql_content(sql_content)
        
        # Apply Databricks-specific transformations
        sql_content = self._apply_databricks_transformations(sql_content, model)
        
        # Final cleanup - remove any remaining broken syntax
        sql_content = self._cleanup_broken_syntax(sql_content)
        
        return sql_content
    
    def _apply_databricks_transformations(self, sql_content: str, model: Dict[str, Any]) -> str:
        """Apply Databricks-specific transformations to remove DBT templating."""
        import re
        
        # 1. Remove DBT config blocks entirely
        sql_content = re.sub(r'\{\{\s*config\([^}]*\)\s*\}\}', '', sql_content, flags=re.IGNORECASE | re.DOTALL)
        
        # 2. Replace ref() calls with direct table references
        def replace_ref(match):
            table_name = match.group(1)
            # Only 3 tables exist: opportunity, account, lead in workspace.landing
            # Remove ALL other table references since they don't exist
            if 'user' in table_name.lower():
                return ""  # Remove user table references
            elif any(source in table_name.lower() for source in ['opportunity', 'account', 'lead']):
                # Map to source table names in landing
                if 'sfdc_roofsnap_opportunity' in table_name.lower():
                    return "workspace.landing.opportunity"
                elif 'sfdc_roofsnap_account' in table_name.lower():
                    return "workspace.landing.account"
                elif 'sfdc_roofsnap_lead' in table_name.lower():
                    return "workspace.landing.lead"
                else:
                    return ""  # Remove any other table references
            else:
                # Remove all other derived/transformed table references since they don't exist
                return ""
        
        # First pass: replace ref() calls
        sql_content = re.sub(r'\{\{\s*ref\([\'"]([^\'"]+)[\'"]\)\s*\}\}', replace_ref, sql_content)
        
        # Second pass: remove any JOIN lines that now have empty table references
        sql_content = re.sub(r'LEFT JOIN\s+\s+[a-z]+\s+ON[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'JOIN\s+\s+[a-z]+\s+ON[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        
        # 3. Replace source() calls with direct table references
        def replace_source(match):
            source_name = match.group(1)
            table_name = match.group(2)
            # All source tables go to workspace.landing based on user's architecture
            # Only opportunity, account, and lead exist in landing
            if table_name.lower() in ['opportunity', 'account', 'lead']:
                return f"workspace.landing.{table_name}"
            else:
                # For other sources, assume they're in landing but keep original name
                return f"workspace.landing.{table_name}"
        
        sql_content = re.sub(r'\{\{\s*source\([\'"]([^\'"]+)[\'"]\s*,\s*[\'"]([^\'"]+)[\'"]\)\s*\}\}', replace_source, sql_content)
        
        # 4. Convert ::type casting to CAST() or try_cast()
        sql_content = re.sub(r'(\w+\.?\w*)::(\w+)', r'CAST(\1 AS \2)', sql_content)
        sql_content = re.sub(r'([\'"][^\'"]*[\'"])\s*::\s*(\w+)', r'CAST(\1 AS \2)', sql_content)
        
        # 5. Add try_cast for potentially problematic conversions
        sql_content = re.sub(r'CAST\(([^)]+\.sql_date_c) AS DATE\)', r'try_cast(\1 AS DATE)', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'CAST\(([^)]+\.amount) AS DOUBLE\)', r'try_cast(\1 AS DOUBLE)', sql_content, flags=re.IGNORECASE)
        
        # 6. Convert data types for Databricks compatibility
        sql_content = re.sub(r'CAST\(([^)]+) AS FLOAT\)', r'CAST(\1 AS DOUBLE)', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'CAST\(([^)]+) AS VARCHAR\)', r'CAST(\1 AS STRING)', sql_content, flags=re.IGNORECASE)
        
        # 7. Remove any remaining Redshift-specific syntax
        sql_content = re.sub(r'dist\s*=\s*[\'"][^\'"]*[\'"]', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'sortkey\s*=\s*[\'"][^\'"]*[\'"]', '', sql_content, flags=re.IGNORECASE)
        
        # 8. Handle hardcoded schema references that might exist
        # Replace ec_dbt_staging.table_name with workspace.landing.table_name for source tables
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_opportunity', 'workspace.landing.opportunity', sql_content)
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_account', 'workspace.landing.account', sql_content)
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_lead', 'workspace.landing.lead', sql_content)
        
        # Remove any non-existent table references entirely
        # Remove entire JOIN clauses that reference tables that don't exist
        sql_content = re.sub(r'LEFT JOIN\s+[^\s]+\.sfdc_roofsnap_user[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'LEFT JOIN\s+ec_dbt_staging\.sfdc_roofsnap_user[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'LEFT JOIN\s+workspace\.default\.sfdc_roofsnap_user[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'LEFT JOIN\s+workspace\.default\.[^\s]+\s+[a-z]+\s+ON[^\n]*\n', '', sql_content, flags=re.IGNORECASE)
        
        # Remove user-related columns from SELECT statements
        sql_content = re.sub(r',\s*u\.name\s+AS\s+opportunity_owner[^\n]*\n', '\n', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'u\.name\s+AS\s+opportunity_owner[^\n]*,', '', sql_content, flags=re.IGNORECASE)
        
        # Remove any columns from non-existent tables (like a.cleaned_lead_source)
        sql_content = re.sub(r',\s*a\.[^\s,]+[^\n]*\n', '\n', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'a\.[^\s,]+[^\n]*,', '', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'\n\s*a\.[^\s,]+[^\n]*\n', '\n', sql_content, flags=re.IGNORECASE)
        
        # Fix missing commas in SELECT statements - add comma after columns that don't have one
        sql_content = re.sub(r'(\w+)\s*\n\s*(\w+\.)', r'\1,\n    \2', sql_content)
        
        # Clean up any orphaned lines without commas in SELECT statements
        lines = sql_content.split('\n')
        in_select = False
        fixed_lines = []
        
        for i, line in enumerate(lines):
            stripped = line.strip()
            
            if stripped.upper().startswith('SELECT'):
                in_select = True
                fixed_lines.append(line)
            elif stripped.upper().startswith('FROM'):
                in_select = False
                fixed_lines.append(line)
            elif in_select and stripped and not stripped.startswith('--'):
                # If we're in SELECT and this line doesn't end with comma, add one
                # unless it's the last column before FROM
                next_non_empty = None
                for j in range(i + 1, len(lines)):
                    if lines[j].strip():
                        next_non_empty = lines[j].strip().upper()
                        break
                
                if (next_non_empty and not next_non_empty.startswith('FROM') and 
                    not stripped.endswith(',') and not stripped.endswith('(')):
                    fixed_lines.append(line + ',')
                else:
                    fixed_lines.append(line)
            else:
                fixed_lines.append(line)
        
        sql_content = '\n'.join(fixed_lines)
        
        # Handle any remaining ec_dbt_staging references for other tables
        sql_content = re.sub(r'ec_dbt_staging\.([a-zA-Z_][a-zA-Z0-9_]*)', r'workspace.default.\1', sql_content)
        
        # Fix any duplicate workspace.workspace issues
        sql_content = re.sub(r'workspace\.workspace\.', 'workspace.', sql_content)
        
        # 9. Fix column name mappings for actual Databricks schema
        # Account table column mappings
        sql_content = re.sub(r'ac\.initial_pay_as_you_go_date', 'ac.initial_pay_as_you_go_date_c', sql_content)
        sql_content = re.sub(r'ac\.mrr', 'ac.latest_mrr_c', sql_content)
        
        # Remove columns that don't exist in any of the 3 tables
        # These columns are referenced in the SQL but don't exist in the actual schema
        columns_to_remove = [
            'ac.initial_pay_as_you_go_date,',
            'ac.mrr,',
            'o.ec_utm_campaign_first_c,',
            'o.ec_utm_term_first_c,',
            'o.campaign_id,',
            'o.sub_loss_reason_c,',
            'o.active_partnership_c,',
            'o.acquisition_program_c,',
            'o.product_interest_c,',
            'o.product_services_c,'
        ]
        
        for col in columns_to_remove:
            # Remove the column if it doesn't exist in the actual schema
            if 'initial_pay_as_you_go_date,' in col:
                sql_content = sql_content.replace(col, 'ac.initial_pay_as_you_go_date_c,')
            elif 'mrr,' in col:
                sql_content = sql_content.replace(col, 'ac.latest_mrr_c,')
            elif any(missing in col for missing in ['ec_utm_campaign_first_c', 'ec_utm_term_first_c', 'campaign_id', 'sub_loss_reason_c']):
                # These columns exist in opportunity table, keep them
                continue
            else:
                # Remove columns that don't exist
                sql_content = sql_content.replace(col, '')
        
        # 10. Fix comprehensive syntax issues
        # Remove comma after SELECT keyword
        sql_content = re.sub(r'SELECT\s*,', 'SELECT', sql_content, flags=re.IGNORECASE)
        
        # Remove commas after CASE keywords
        sql_content = re.sub(r'CASE\s*,', 'CASE', sql_content, flags=re.IGNORECASE)
        
        # Remove commas before ELSE in CASE statements
        sql_content = re.sub(r',\s*ELSE\s+', '\n        ELSE ', sql_content, flags=re.IGNORECASE)
        
        # Remove trailing commas in WHEN/THEN clauses
        sql_content = re.sub(r'THEN\s+([^,\n]+),\s*\n', r'THEN \1\n', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'ELSE\s+([^,\n]+),\s*\n', r'ELSE \1\n', sql_content, flags=re.IGNORECASE)
        
        # Fix incomplete ELSE clauses (ELSE followed by END or just whitespace)
        sql_content = re.sub(r'ELSE\s*\n\s*END', 'ELSE NULL\n    END', sql_content, flags=re.IGNORECASE)
        sql_content = re.sub(r'ELSE\s+END', 'ELSE NULL\n    END', sql_content, flags=re.IGNORECASE)
        # Handle ELSE followed by comma and newline then END
        sql_content = re.sub(r'ELSE\s*,\s*\n\s*END', 'ELSE NULL\n    END', sql_content, flags=re.IGNORECASE)
        # Handle ELSE with just whitespace before END
        sql_content = re.sub(r'ELSE\s+,\s*\n\s*END', 'ELSE NULL\n    END', sql_content, flags=re.IGNORECASE)
        
        # Fix DATE_DIFF to DATEDIFF for Databricks
        sql_content = re.sub(r'DATE_DIFF\s*\(', 'DATEDIFF(', sql_content, flags=re.IGNORECASE)
        
        # Add missing JOIN clause if ac. columns are referenced but no JOIN exists
        if 'ac.' in sql_content and 'LEFT JOIN workspace.landing.account ac' not in sql_content:
            # Find the FROM clause and add the JOIN after it
            from_pattern = r'(FROM\s+workspace\.landing\.opportunity\s+o)'
            join_clause = r'\1\nLEFT JOIN workspace.landing.account ac ON o.account_id = ac.id'
            sql_content = re.sub(from_pattern, join_clause, sql_content, flags=re.IGNORECASE)
        
        # Fix missing commas after CASE statements followed by column references
        sql_content = re.sub(r'(END\s+AS\s+\w+)\s*\n\s*([a-zA-Z_][a-zA-Z0-9_.]*\s+AS)', r'\1,\n    \2', sql_content, flags=re.IGNORECASE)
        
        # Fix date arithmetic - replace subtraction with DATEDIFF
        sql_content = re.sub(r'\(CAST\([^)]+\s+AS\s+DATE\)\s*-\s*CAST\([^)]+\s+AS\s+DATE\)\)', 
                           lambda m: m.group(0).replace('CAST(o.close_date AS DATE) - CAST(o.created_date AS DATE)', 
                                                       'DATEDIFF(CAST(o.close_date AS DATE), CAST(o.created_date AS DATE))'), 
                           sql_content, flags=re.IGNORECASE)
        
        # 11. Final syntax validation with LLM if available
        try:
            sql_content = self._llm_syntax_validation(sql_content)
        except Exception as e:
            print(f"⚠️ LLM syntax validation failed: {e}")
        
        # 12. Clean up any extra newlines left behind
        sql_content = re.sub(r'\n\s*\n\s*\n', '\n\n', sql_content)
        sql_content = sql_content.strip()
        
        return sql_content
    
    def _llm_syntax_validation(self, sql_content: str) -> str:
        """Use LLM to validate and fix SQL syntax issues."""
        if not self.llm:
            return sql_content
            
        prompt = f"""
        You are a SQL syntax validator. Fix any syntax errors in the following Databricks SQL query.
        Common issues to fix:
        1. Missing commas between columns in SELECT statements
        2. Incomplete CASE statements
        3. Incorrect date arithmetic syntax
        4. Missing JOIN clauses when table aliases are referenced
        
        Return ONLY the corrected SQL without any explanations or markdown formatting.
        
        SQL to fix:
        {sql_content}
        """
        
        try:
            response = self.llm.invoke(prompt)
            fixed_sql = response.content.strip()
            
            # Clean up any markdown formatting
            if fixed_sql.startswith('```sql'):
                fixed_sql = fixed_sql[7:]
            if fixed_sql.endswith('```'):
                fixed_sql = fixed_sql[:-3]
                
            return fixed_sql.strip()
        except Exception as e:
            print(f"⚠️ LLM syntax validation error: {e}")
            return sql_content
    
    def _clean_sql_content(self, sql_content: str) -> str:
        """Clean SQL content to remove documentation and keep only the SQL query."""
        if not sql_content:
            return sql_content
        
        lines = sql_content.split('\n')
        cleaned_lines = []
        in_sql_block = False
        sql_started = False
        
        for line in lines:
            line_stripped = line.strip()
            
            # Skip lines that are clearly documentation
            if any(doc_marker in line.lower() for doc_marker in [
                'certainly!', 'below is the', 'key optimizations applied:', 
                'performance benefits:', 'platform-specific features used:', 
                'additional recommendations:', '---', '**optimized sql:**',
                '**key optimizations applied:**', '**performance benefits:**',
                '**platform-specific features used:**', '**additional recommendations:**',
                'by implementing these', 'we can achieve', 'substantial performance improvements'
            ]):
                continue
            
            # Skip empty lines at the beginning
            if not sql_started and line_stripped == '':
                continue
            
            # Skip numbered list items (documentation)
            if line_stripped.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
                continue
            
            # Skip bullet points (documentation)
            if line_stripped.startswith('- **') or line_stripped.startswith('- '):
                continue
            
            # Look for the start of actual SQL (usually starts with {{ config or WITH or SELECT)
            if not sql_started and (
                line_stripped.startswith('{{') or 
                line_stripped.startswith('WITH') or 
                line_stripped.startswith('SELECT') or
                line_stripped.startswith('/*') or
                line_stripped.startswith('--') or
                line_stripped.startswith('```sql')
            ):
                sql_started = True
            
            # If we're in a SQL block, keep the line
            if sql_started:
                # Remove markdown code block markers
                if line_stripped == '```sql' or line_stripped == '```':
                    continue
                # Stop if we hit another documentation section
                if line_stripped.startswith('---') and len(cleaned_lines) > 0:
                    break
                cleaned_lines.append(line)
        
        # Join the cleaned lines and remove any trailing empty lines
        cleaned_sql = '\n'.join(cleaned_lines).rstrip()
        
        # Additional cleanup: remove any remaining documentation patterns
        import re
        
        # Remove any remaining numbered lists
        cleaned_sql = re.sub(r'^\d+\.\s*\*\*[^*]+\*\*:.*$', '', cleaned_sql, flags=re.MULTILINE)
        
        # Remove any remaining bullet points
        cleaned_sql = re.sub(r'^\s*-\s*\*\*[^*]+\*\*:.*$', '', cleaned_sql, flags=re.MULTILINE)
        
        # Remove any remaining documentation text
        cleaned_sql = re.sub(r'^\s*[A-Z][^:]*:.*$', '', cleaned_sql, flags=re.MULTILINE)
        
        # Clean up multiple empty lines
        cleaned_sql = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned_sql)
        
        return cleaned_sql.strip()
    
    def _cleanup_broken_syntax(self, sql_content: str) -> str:
        """Clean up any remaining broken SQL syntax."""
        # Fix broken CTE syntax
        sql_content = re.sub(r"\)\s*\)\s*OVER\s*\([^)]*\)", r")", sql_content)
        
        # Fix malformed GROUP BY clauses
        sql_content = re.sub(
            r"GROUP BY\s+customer_id,\s*DATE_TRUNC\('day',\s*([^)]+)\)\s*\)", 
            r"GROUP BY customer_id, DATE_TRUNC('day', \1)", 
            sql_content
        )
        
        # Fix broken customer_rankings CTE
        if "customer_rankings AS (" in sql_content and "ROW_NUMBER() OVER" in sql_content:
            # Find and fix the broken customer_rankings CTE
            sql_content = re.sub(
                r"\)\s*\)\s*OVER\s*\([^)]*\)\s*AS\s*day_rank",
                r") AS day_rank",
                sql_content
            )
        
        # Fix missing COUNT(*) in daily_metrics CTE
        if "daily_metrics AS (" in sql_content and "DATE_TRUNC('day', order_DATE) AS metric_DATE)" in sql_content:
            sql_content = re.sub(
                r"DATE_TRUNC\('day', order_DATE\) AS metric_DATE\) AS order_count",
                r"DATE_TRUNC('day', order_DATE) AS metric_DATE,\n    COUNT(*) AS order_count",
                sql_content
            )
        
        # Fix escaped quotes
        sql_content = sql_content.replace("\\'", "'")
        
        # Fix incorrect ref() calls to source_data
        sql_content = re.sub(
            r"FROM\s+\{\{\s*ref\('source_data'\)\s*\}\}", 
            r"FROM source_data", 
            sql_content
        )
        
        return sql_content
    
    def _fix_redshift_configs(self, sql_content: str, model: Dict[str, Any]) -> str:
        """Fix Redshift-specific configurations for Databricks."""
        # Remove distkey and sortkey (Redshift-specific) - more comprehensive patterns
        sql_content = sql_content.replace("distkey='customer_id'", "")
        sql_content = sql_content.replace("distkey='order_id'", "")
        sql_content = sql_content.replace("sortkey='registration_date'", "")
        sql_content = sql_content.replace("sortkey='order_date'", "")
        sql_content = sql_content.replace("sortkey='metric_date'", "")
        sql_content = sql_content.replace("sortkey='registration_DATE'", "")
        sql_content = sql_content.replace("sortkey='order_DATE'", "")
        sql_content = sql_content.replace("sortkey='metric_DATE'", "")
        
        # Also remove any remaining sortkey lines with different quotes or spacing
        import re
        sql_content = re.sub(r"sortkey\s*=\s*['\"][^'\"]*['\"]", "", sql_content)
        sql_content = re.sub(r"distkey\s*=\s*['\"][^'\"]*['\"]", "", sql_content)
        
        # Clean up any empty config blocks and add Databricks-specific configurations
        # Use a more robust approach to find and replace config blocks
        if "materialized='view'" in sql_content:
            # Find the config block and add file_format
            sql_content = re.sub(
                r"(config\(\s*\n\s*materialized='view'[^)]*\))",
                r"\1,\n    file_format='delta'",
                sql_content
            )
        elif "materialized='table'" in sql_content:
            # Find the config block and add file_format
            sql_content = re.sub(
                r"(config\(\s*\n\s*materialized='table'[^)]*\))",
                r"\1,\n    file_format='delta'",
                sql_content
            )
        elif "materialized='incremental'" in sql_content:
            # Find the config block and add file_format
            sql_content = re.sub(
                r"(config\(\s*\n\s*materialized='incremental'[^)]*\))",
                r"\1,\n    file_format='delta'",
                sql_content
            )
        
        # Add liquid_clustering_by for large tables (replacement for distkey/sortkey)
        if model.get("is_incremental", False) or "materialized='table'" in sql_content:
            if "customer_id" in sql_content:
                # Add liquid_clustering_by for customer-related tables
                sql_content = sql_content.replace(
                    "file_format='delta'",
                    "file_format='delta',\n    liquid_clustering_by=['customer_id']"
                )
        
        # Clean up any empty lines in config blocks
        sql_content = sql_content.replace(",\n    ,", ",")
        sql_content = sql_content.replace(",\n  )", "\n  )")
        
        # Also handle hardcoded schema references that might exist
        # Replace ec_dbt_staging.table_name with workspace.landing.table_name for source tables
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_opportunity', 'workspace.landing.opportunity', sql_content)
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_account', 'workspace.landing.account', sql_content)
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_user', 'workspace.landing.user', sql_content)
        sql_content = re.sub(r'ec_dbt_staging\.sfdc_roofsnap_lead', 'workspace.landing.lead', sql_content)
        
        # Handle any remaining ec_dbt_staging references
        sql_content = re.sub(r'ec_dbt_staging\.([a-zA-Z_][a-zA-Z0-9_]*)', r'workspace.landing.\1', sql_content)
        
        # Remove any remaining empty config parameters
        sql_content = re.sub(r",\s*\n\s*\)", "\n  )", sql_content)
        sql_content = re.sub(r"\(\s*\n\s*\)", "()", sql_content)
        
        # Clean up any empty lines in config blocks
        sql_content = re.sub(r",\s*\n\s*\n\s*,", ",\n    ", sql_content)
        sql_content = re.sub(r",\s*\n\s*\n\s*\)", "\n  )", sql_content)
        
        # Fix any remaining formatting issues
        sql_content = re.sub(r"\(\s*\n\s*\n\s*", "(\n    ", sql_content)
        sql_content = re.sub(r"\s*\n\s*\n\s*\)", "\n  )", sql_content)
        
        # Remove any remaining empty config parameters
        sql_content = re.sub(r",\s*\n\s*\)", "\n  )", sql_content)
        sql_content = re.sub(r"\(\s*\n\s*\)", "()", sql_content)
        
        return sql_content
    
    def _fix_sql_functions(self, sql_content: str) -> str:
        """Fix SQL function syntax for Databricks."""
        # Fix GETDATE() -> current_timestamp()
        sql_content = sql_content.replace("GETDATE()", "current_timestamp()")
        
        # Fix DATE_TRUNC to use proper Databricks syntax
        # Databricks uses DATE_TRUNCATE(unit, timestamp, [week_start]) or DATE_TRUNC(unit, timestamp)
        # For day-level truncation, we'll use DATE_TRUNC which is simpler
        sql_content = re.sub(
            r"DATE_TRUNC\s*\(\s*'day'\s*,\s*([^,]+)\s*,\s*[^)]+\)",
            r"DATE_TRUNC('day', \1)",
            sql_content
        )
        
        # Fix DATEDIFF argument order for Databricks
        # Databricks: DATEDIFF(end_date, start_date) - no unit parameter needed
        # Pattern to match DATEDIFF('day', start_date, end_date) and convert to DATEDIFF(end_date, start_date)
        sql_content = re.sub(
            r"DATEDIFF\s*\(\s*'day'\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\)",
            lambda m: f"DATEDIFF({m.group(2).strip()}, {m.group(1).strip()})",
            sql_content
        )
        
        # Fix any remaining malformed DATEDIFF calls with incorrect parentheses
        # Look for patterns like DATEDIFF(MAX(order_DATE), MIN(order_DATE)) and ensure proper syntax
        sql_content = re.sub(
            r"DATEDIFF\s*\(\s*([^,]+)\s*,\s*([^)]+)\s*\)",
            lambda m: f"DATEDIFF({m.group(1).strip()}, {m.group(2).strip()})",
            sql_content
        )
        
        # Fix any remaining malformed DATEDIFF calls with incorrect parentheses
        # Look for patterns like DATEDIFF(MAX(order_DATE, MIN(order_DATE))) and fix them
        sql_content = re.sub(
            r"DATEDIFF\s*\(\s*MAX\s*\(\s*([^)]+)\s*,\s*MIN\s*\(\s*([^)]+)\s*\)\s*\)\s*\)",
            r"DATEDIFF(MAX(\1), MIN(\2))",
            sql_content
        )
        
        # Remove the manual MERGE wrapper from daily_customer_metrics if present
        if "MERGE INTO daily_customer_metrics AS target" in sql_content:
            # Extract the SELECT statement from inside the MERGE
            start_marker = "USING (\n"
            end_marker = "\n) AS source"
            
            start_idx = sql_content.find(start_marker)
            end_idx = sql_content.find(end_marker)
            
            if start_idx != -1 and end_idx != -1:
                # Extract the SELECT statement
                select_start = start_idx + len(start_marker)
                select_content = sql_content[select_start:end_idx]
                
                # Remove the MERGE wrapper and keep only the SELECT
                sql_content = select_content
        
        return sql_content
    
    def _generate_schema_files(self, output_dir: str, processed_models: Dict[str, Any], project_structure: Dict[str, Any], project_root: str):
        """Generate or update schema.yml files with model descriptions, columns, and tests."""
        # Group models by directory
        models_by_dir = {}
        for model_name, model in processed_models.items():
            rel_path = os.path.relpath(model["full_path"], project_root)
            dir_path = os.path.dirname(rel_path)
            
            if dir_path not in models_by_dir:
                models_by_dir[dir_path] = []
            
            models_by_dir[dir_path].append(model)
        
        # Process each directory
        for dir_path, models in models_by_dir.items():
            # Create schema.yml content
            schema_content = "version: 2\n\nmodels:\n"
            
            # Add each model to the schema
            for model in models:
                schema_content += "  - name: {}\n".format(model["name"])
                schema_content += "    description: \"Translated from Redshift to Databricks SQL\"\n"
                
                # Add columns if available
                if "columns" in model:
                    schema_content += "    columns:\n"
                    for column in model["columns"]:
                        schema_content += "      - name: {}\n".format(column["name"])
                        if "description" in column:
                            schema_content += "        description: \"{}\"\n".format(column["description"])
                        if "tests" in column:
                            schema_content += "        tests:\n"
                            for test in column["tests"]:
                                schema_content += "          - {}\n".format(test)
            
            # Write the schema file
            schema_file = os.path.join(output_dir, dir_path, "schema.yml")
            with open(schema_file, 'w', encoding='utf-8') as f:
                f.write(schema_content)
    
    def _update_dbt_project_yml(self, output_dir: str, project_root: str):
        """Update dbt_project.yml to be Databricks-specific."""
        source_dbt_project = os.path.join(project_root, "dbt_project.yml")
        target_dbt_project = os.path.join(output_dir, "dbt_project.yml")
        
        if os.path.exists(source_dbt_project):
            with open(source_dbt_project, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Update project name and description
            content = content.replace("sample-redshift-dbt", "sample-databricks-dbt")
            content = content.replace("sample_redshift_project", "sample_databricks_project")
            
            # Remove Redshift-specific variables and configurations
            content = re.sub(r'redshift_schema\s*:\s*["\'][^"\']*["\']', '', content)
            content = re.sub(r'redshift_database\s*:\s*["\'][^"\']*["\']', '', content)
            content = re.sub(r'redshift_warehouse\s*:\s*["\'][^"\']*["\']', '', content)
            
            # Add Databricks-specific configurations
            if "models:" in content:
                # Add Databricks-specific model configurations
                databricks_config = """
  # Databricks-specific configurations
  +materialized: table
  +file_format: delta
  +partition_by: []
  +liquid_clustering_by: []
  
  # Model-specific overrides
  staging:
    +materialized: view
    +file_format: delta
  
  marts:
    +materialized: table
    +file_format: delta
    +liquid_clustering_by: ["customer_id"]
  
  core:
    +materialized: incremental
    +file_format: delta
    +liquid_clustering_by: ["customer_id"]
"""
                content = content.replace("models:", "models:" + databricks_config)
            
            # Add Databricks-specific variables
            if "vars:" in content:
                # Add Databricks-specific variables
                databricks_vars = """
  # Databricks-specific variables
  databricks_warehouse: "your_warehouse_name"
  databricks_catalog: "your_catalog_name"
  databricks_schema: "your_schema_name"
"""
                content = content.replace("vars:", "vars:" + databricks_vars)
            else:
                # Add vars section if it doesn't exist
                content += """

vars:
  # Databricks-specific variables
  databricks_warehouse: "your_warehouse_name"
  databricks_catalog: "your_catalog_name"
  databricks_schema: "your_schema_name"
"""
            
            # Add Databricks-specific profiles configuration
            if "profile:" in content:
                content = content.replace("profile: sample_redshift_project", "profile: sample_databricks_project")
            
            # Write the updated dbt_project.yml
            with open(target_dbt_project, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"Updated dbt_project.yml for Databricks: {target_dbt_project}")
        else:
            # Create a new Databricks-specific dbt_project.yml
            databricks_project_content = """name: 'sample-databricks-dbt'
version: '1.0.0'
config-version: 2

profile: 'sample_databricks_project'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

clean-targets:
  - "target"
  - "dbt_packages"

models:
  sample_databricks_project:
    # Databricks-specific configurations
    +materialized: table
    +file_format: delta
    +partition_by: []
    +liquid_clustering_by: []
    
    # Model-specific overrides
    staging:
      +materialized: view
      +file_format: delta
    
    marts:
      +materialized: table
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]
    
    core:
      +materialized: incremental
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]

vars:
  # Databricks-specific variables
  databricks_warehouse: "your_warehouse_name"
  databricks_catalog: "your_catalog_name"
  databricks_schema: "your_schema_name"

seeds:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]

snapshots:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]
"""
            
            with open(target_dbt_project, 'w', encoding='utf-8') as f:
                f.write(databricks_project_content)
            
            print(f"Created new Databricks-specific dbt_project.yml: {target_dbt_project}")

    def _create_databricks_profiles(self, output_dir: str):
        """Create a Databricks profiles.yml template file."""
        profiles_content = """[profiles]

[profiles.sample_databricks_project]
target: sample_databricks_project

[profiles.sample_databricks_project.connections]
databricks_warehouse: "your_warehouse_name"
databricks_catalog: "your_catalog_name"
databricks_schema: "your_schema_name"
"""
        profiles_file = os.path.join(output_dir, "profiles.yml")
        with open(profiles_file, 'w', encoding='utf-8') as f:
            f.write(profiles_content)
        print(f"Created Databricks profiles.yml template: {profiles_file}")

    def _create_databricks_readme(self, output_dir: str):
        """Create a comprehensive README file with Databricks setup instructions."""
        readme_content = """# Databricks Setup Instructions

This README provides step-by-step instructions for setting up and running the Databricks project.

## Prerequisites

- Databricks Workspace
- Databricks CLI
- dbt CLI
- Python environment (for running dbt models)

## Project Structure

```
<project_root>/
├── dbt_project.yml
├── profiles.yml
├── models/
│   ├── schema.yml
│   └── <model_name>/
│       └── optimized_sql.sql
├── analyses/
├── tests/
├── seeds/
├── macros/
└── snapshots/
```

## dbt_project.yml

The `dbt_project.yml` file contains Databricks-specific configurations and model overrides.

```yaml
name: 'sample-databricks-dbt'
version: '1.0.0'
config-version: 2

profile: 'sample_databricks_project'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

clean-targets:
  - "target"
  - "dbt_packages"

models:
  sample_databricks_project:
    # Databricks-specific configurations
    +materialized: table
    +file_format: delta
    +partition_by: []
    +liquid_clustering_by: []
    
    # Model-specific overrides
    staging:
      +materialized: view
      +file_format: delta
    
    marts:
      +materialized: table
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]
    
    core:
      +materialized: incremental
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]

vars:
  # Databricks-specific variables
  databricks_warehouse: "your_warehouse_name"
  databricks_catalog: "your_catalog_name"
  databricks_schema: "your_schema_name"

seeds:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]

snapshots:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]
```

## profiles.yml

The `profiles.yml` file contains connection details for Databricks.

```yaml
[profiles]

[profiles.sample_databricks_project]
target: sample_databricks_project

[profiles.sample_databricks_project.connections]
databricks_warehouse: "your_warehouse_name"
databricks_catalog: "your_catalog_name"
databricks_schema: "your_schema_name"
```

## Running dbt Models

1. **Activate your Python environment** (if using one):
   ```bash
   source venv/bin/activate # On Unix/macOS
   source venv/Scripts/activate # On Windows
   ```

2. **Install dbt packages** (if not already installed):
   ```bash
   dbt deps
   ```

3. **Run dbt models** (from the project root):
   ```bash
   dbt run
   ```

4. **Run dbt tests** (from the project root):
   ```bash
   dbt test
   ```

## Troubleshooting

- If you encounter "No profiles found" or "Profile not found" errors, ensure `profiles.yml` is in the correct location and contains the correct profile name.
- Check your Databricks CLI configuration:
  ```bash
  databricks configure --token
  ```
- If you get "databricks_warehouse not found" errors, verify the `databricks_warehouse` variable in `dbt_project.yml` and `profiles.yml`.

## Next Steps

- Explore the generated models in the `models/` directory.
- Run `dbt docs generate` to generate documentation.
- Run `dbt test` to execute tests.
- Modify `dbt_project.yml` and `profiles.yml` to suit your Databricks environment.
"""
        readme_file = os.path.join(output_dir, "README.md")
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(readme_content)
        print(f"Created Databricks setup README: {readme_file}")

    def _fix_schema_references(self, sql_content: str) -> str:
        """Fix hardcoded schema references to use proper dbt ref() function."""
        import re
        
        # Replace hardcoded schema references like ec_dw.stg_customers with {{ ref('stg_customers') }}
        # Look for patterns like schema_name.table_name
        sql_content = re.sub(
            r'ec_dw\.([a-zA-Z_][a-zA-Z0-9_]*)',
            r'{{ ref(\'\1\') }}',
            sql_content
        )
        
        # Also handle other common schema patterns
        sql_content = re.sub(
            r'raw_data\.([a-zA-Z_][a-zA-Z0-9_]*)',
            r'{{ source(\'raw_data\', \'\1\') }}',
            sql_content
        )
        
        # Fix any remaining hardcoded references that might have different schemas
        # Look for patterns like database.schema.table or schema.table
        sql_content = re.sub(
            r'([a-zA-Z_][a-zA-Z0-9_]*)\.[a-zA-Z_][a-zA-Z0-9_]*\.([a-zA-Z_][a-zA-Z0-9_]*)',
            r'{{ ref(\'\2\') }}',
            sql_content
        )
        
        # Fix any remaining hardcoded table references that don't use ref()
        # Look for FROM table_name patterns that should be FROM {{ ref('table_name') }}
        sql_content = re.sub(
            r'FROM\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+(?!{{)',
            r'FROM {{ ref(\'\1\') }} ',
            sql_content
        )
        
        # Fix JOIN patterns
        sql_content = re.sub(
            r'JOIN\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+(?!{{)',
            r'JOIN {{ ref(\'\1\') }} ',
            sql_content
        )
        
        return sql_content
    
    def _cleanup_redshift_files(self, output_dir: str):
        """Clean up Redshift-specific files and macros that are no longer needed."""
        # Remove Redshift-specific macro files
        redshift_macros = [
            "macros/redshift_utils.sql",
            "macros/redshift_functions.sql",
            "macros/redshift_helpers.sql"
        ]
        
        for macro_path in redshift_macros:
            full_path = os.path.join(output_dir, macro_path)
            if os.path.exists(full_path):
                try:
                    os.remove(full_path)
                    print(f"Removed Redshift macro: {macro_path}")
                except Exception as e:
                    print(f"Warning: Could not remove {macro_path}: {e}")
        
        # Remove any other Redshift-specific files
        redshift_patterns = [
            "*redshift*",
            "*aws*",
            "*s3*"
        ]
        
        for pattern in redshift_patterns:
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    if pattern.lower() in file.lower() and "redshift" in file.lower():
                        try:
                            file_path = os.path.join(root, file)
                            os.remove(file_path)
                            print(f"Removed Redshift file: {file}")
                        except Exception as e:
                            print(f"Warning: Could not remove {file}: {e}")
        
        print("Redshift-specific files cleanup completed")