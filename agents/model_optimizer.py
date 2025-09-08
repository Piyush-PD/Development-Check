import os
import re
from typing import Dict, List, Any, Optional
from utils.llm_prompts import get_translation_prompt_builder

class ModelOptimizerAgent:
    """Agent responsible for optimizing translated models for the target platform performance."""
    
    def __init__(self, llm=None):
        """Initialize the Model Optimizer Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the model optimizer agent logic."""
        
        # Check if this is a single model optimization or full dependency optimization
        if hasattr(state, 'current_model') and state.current_model:
            # Single model optimization
            return self._optimize_single_model(state)
        else:
            # Full dependency optimization across all models
            return self._optimize_dependencies(state)
    
    def _optimize_single_model(self, state):
        """Optimize a single model."""
        model = state.current_model
        print(f"Model Optimizer processing model: {model['name']}")
        
        # Get the translated SQL
        translated_sql = model.get("translated_sql")
        if not translated_sql:
            print(f"Warning: No translated SQL found for model {model['name']}")
            return state
        
        # Optimize the SQL for the target platform
        optimized_sql = self._optimize_sql(
            translated_sql, 
            model['name'], 
            state.target_platform,
            state.source_platform
        )
        
        # Update the current model with optimized SQL
        state.current_model["optimized_sql"] = optimized_sql
        
        print(f"Model Optimizer completed for model: {model['name']}")
        return state
    
    def _optimize_dependencies(self, state):
        """Perform dependency optimization across all models."""
        print("🔍 Starting dependency optimization analysis...")
        
        processed_models = getattr(state, 'processed_models', {})
        if not processed_models:
            print("⚠️ No processed models found for dependency optimization")
            return state
        
        # Build dependency graph
        dependency_graph = self._build_dependency_graph(processed_models)
        
        # Identify unused models
        unused_models = self._identify_unused_models(dependency_graph, processed_models)
        
        # Remove unused models
        if unused_models:
            print(f"🗑️ Found {len(unused_models)} unused models to eliminate:")
            for model_name in unused_models:
                print(f"   - {model_name}")
                if model_name in processed_models:
                    del processed_models[model_name]
        else:
            print("✅ No unused models found - all models are necessary")
        
        # Optimize remaining models
        for model_name, model_data in processed_models.items():
            if "translated_sql" in model_data:
                optimized_sql = self._optimize_sql(
                    model_data["translated_sql"],
                    model_name,
                    state.target_platform,
                    state.source_platform
                )
                model_data["optimized_sql"] = optimized_sql
        
        print(f"✅ Dependency optimization completed. {len(processed_models)} models remaining.")
        return state
    
    def _optimize_sql(self, sql: str, model_name: str, target_platform: str, source_platform: str) -> str:
        """Optimize SQL for the target platform using LLM and rule-based approaches."""
        
        # If we have an LLM, use it for intelligent optimization
        if self.llm:
            return self._optimize_with_llm(sql, model_name, target_platform, source_platform)
        else:
            # Fallback to rule-based optimization
            return self._optimize_with_rules(sql, target_platform)
    
    def _optimize_with_llm(self, sql: str, model_name: str, target_platform: str, source_platform: str) -> str:
        """Use LLM for intelligent SQL optimization."""
        try:
            # Get the prompt builder for this platform combination
            prompt_builder = get_translation_prompt_builder(source_platform, target_platform)
            
            # Generate the optimization prompt
            prompt = prompt_builder.get_optimization_prompt(sql, model_name)
            
            # Use the LLM to optimize
            response = self.llm.invoke(prompt)
            optimized_sql = response.content.strip()
            
            # Clean up the response (remove markdown if present)
            if optimized_sql.startswith('```sql'):
                optimized_sql = optimized_sql[7:]
            if optimized_sql.endswith('```'):
                optimized_sql = optimized_sql[:-3]
            
            optimized_sql = optimized_sql.strip()
            
            print(f"🧠 LLM optimization completed for {model_name}")
            return optimized_sql
            
        except Exception as e:
            print(f"LLM optimization failed, falling back to rule-based: {e}")
            return self._optimize_with_rules(sql, target_platform)
    
    def _optimize_with_rules(self, sql: str, target_platform: str) -> str:
        """Use rule-based optimization as fallback."""
        print(f"Using rule-based optimization for {target_platform}")
        
        optimized_sql = sql
        
        # Apply platform-specific optimizations
        if target_platform.lower() == "databricks":
            optimized_sql = self._optimize_for_databricks(optimized_sql)
        elif target_platform.lower() == "snowflake":
            optimized_sql = self._optimize_for_snowflake(optimized_sql)
        elif target_platform.lower() == "bigquery":
            optimized_sql = self._optimize_for_bigquery(optimized_sql)
        elif target_platform.lower() == "redshift":
            optimized_sql = self._optimize_for_redshift(optimized_sql)
        
        # Apply general optimizations
        optimized_sql = self._apply_general_optimizations(optimized_sql)
        
        return optimized_sql
    
    def _optimize_for_databricks(self, sql: str) -> str:
        """Apply Databricks-specific optimizations."""
        optimized_sql = sql
        
        # Add Delta Lake optimizations
        if "CREATE TABLE" in sql.upper() or "CREATE OR REPLACE TABLE" in sql.upper():
            # Add Delta format specification
            if "USING DELTA" not in sql.upper():
                optimized_sql = sql.replace(
                    "CREATE TABLE", "CREATE TABLE USING DELTA"
                ).replace(
                    "CREATE OR REPLACE TABLE", "CREATE OR REPLACE TABLE USING DELTA"
                )
        
        # Add Z-ORDER optimization for common filter columns
        if "CREATE TABLE" in optimized_sql.upper() and "USING DELTA" in optimized_sql.upper():
            # Look for common filter columns like date, id, etc.
            filter_columns = self._identify_filter_columns(optimized_sql)
            if filter_columns:
                z_order_clause = f"\nUSING DELTA\nOPTIMIZE ZORDER BY ({', '.join(filter_columns)})"
                optimized_sql = optimized_sql.replace("USING DELTA", z_order_clause)
        
        # Add partitioning for date-based tables
        if self._has_date_column(optimized_sql):
            partition_clause = "\nPARTITIONED BY (date_column)"
            if "PARTITIONED BY" not in optimized_sql.upper():
                # Find the end of CREATE TABLE statement
                create_end = optimized_sql.find(";")
                if create_end != -1:
                    optimized_sql = optimized_sql[:create_end] + partition_clause + optimized_sql[create_end:]
        
        return optimized_sql
    
    def _optimize_for_snowflake(self, sql: str) -> str:
        """Apply Snowflake-specific optimizations."""
        optimized_sql = sql
        
        # Add clustering keys for common filter columns
        if "CREATE TABLE" in sql.upper():
            filter_columns = self._identify_filter_columns(optimized_sql)
            if filter_columns:
                cluster_clause = f"\nCLUSTER BY ({', '.join(filter_columns[:3])})"  # Limit to 3 columns
                if "CLUSTER BY" not in optimized_sql.upper():
                    # Find the end of CREATE TABLE statement
                    create_end = optimized_sql.find(";")
                    if create_end != -1:
                        optimized_sql = optimized_sql[:create_end] + cluster_clause + optimized_sql[create_end:]
        
        # Add data retention settings
        if "CREATE TABLE" in optimized_sql.upper():
            retention_clause = "\nDATA_RETENTION_TIME_IN_DAYS = 90"
            if "DATA_RETENTION_TIME_IN_DAYS" not in optimized_sql.upper():
                create_end = optimized_sql.find(";")
                if create_end != -1:
                    optimized_sql = optimized_sql[:create_end] + retention_clause + optimized_sql[create_end:]
        
        return optimized_sql
    
    def _optimize_for_bigquery(self, sql: str) -> str:
        """Apply BigQuery-specific optimizations."""
        optimized_sql = sql
        
        # Add partitioning for date-based tables
        if self._has_date_column(optimized_sql):
            partition_clause = "\nPARTITION BY DATE(date_column)"
            if "PARTITION BY" not in optimized_sql.upper():
                create_end = optimized_sql.find(";")
                if create_end != -1:
                    optimized_sql = optimized_sql[:create_end] + partition_clause + optimized_sql[create_end:]
        
        # Add clustering for common filter columns
        if "CREATE TABLE" in sql.upper():
            filter_columns = self._identify_filter_columns(optimized_sql)
            if filter_columns:
                cluster_clause = f"\nCLUSTER BY {', '.join(filter_columns[:4])}"  # Limit to 4 columns
                if "CLUSTER BY" not in optimized_sql.upper():
                    create_end = optimized_sql.find(";")
                    if create_end != -1:
                        optimized_sql = optimized_sql[:create_end] + cluster_clause + optimized_sql[create_end:]
        
        return optimized_sql
    
    def _optimize_for_redshift(self, sql: str) -> str:
        """Apply Redshift-specific optimizations."""
        optimized_sql = sql
        
        # Add DISTKEY for common join columns
        if "CREATE TABLE" in sql.upper():
            join_columns = self._identify_join_columns(optimized_sql)
            if join_columns:
                distkey_clause = f"\nDISTKEY({join_columns[0]})"
                if "DISTKEY" not in optimized_sql.upper():
                    create_end = optimized_sql.find(";")
                    if create_end != -1:
                        optimized_sql = optimized_sql[:create_end] + distkey_clause + optimized_sql[create_end:]
        
        # Add SORTKEY for common filter columns
        if "CREATE TABLE" in sql.upper():
            filter_columns = self._identify_filter_columns(optimized_sql)
            if filter_columns:
                sortkey_clause = f"\nSORTKEY({', '.join(filter_columns[:2])})"  # Limit to 2 columns
                if "SORTKEY" not in optimized_sql.upper():
                    create_end = optimized_sql.find(";")
                    if create_end != -1:
                        optimized_sql = optimized_sql[:create_end] + sortkey_clause + optimized_sql[create_end:]
        
        return optimized_sql
    
    def _apply_general_optimizations(self, sql: str) -> str:
        """Apply general SQL optimizations."""
        optimized_sql = sql
        
        # Optimize JOIN order (simple heuristic)
        optimized_sql = self._optimize_join_order(optimized_sql)
        
        # Add hints for better performance
        optimized_sql = self._add_performance_hints(optimized_sql)
        
        # Optimize WHERE clause order
        optimized_sql = self._optimize_where_clause(optimized_sql)
        
        return optimized_sql
    
    def _identify_filter_columns(self, sql: str) -> List[str]:
        """Identify columns commonly used in WHERE clauses for optimization."""
        filter_columns = []
        
        # Common filter column patterns
        common_filters = [
            "date", "created_date", "updated_date", "timestamp",
            "id", "user_id", "customer_id", "order_id",
            "status", "type", "category", "region"
        ]
        
        # Look for these columns in the SQL
        for column in common_filters:
            if column in sql.lower():
                filter_columns.append(column)
        
        return filter_columns[:5]  # Limit to 5 columns
    
    def _identify_join_columns(self, sql: str) -> List[str]:
        """Identify columns commonly used in JOINs for optimization."""
        join_columns = []
        
        # Common join column patterns
        common_joins = [
            "id", "user_id", "customer_id", "order_id",
            "product_id", "category_id", "region_id"
        ]
        
        # Look for these columns in the SQL
        for column in common_joins:
            if column in sql.lower():
                join_columns.append(column)
        
        return join_columns[:3]  # Limit to 3 columns
    
    def _has_date_column(self, sql: str) -> bool:
        """Check if the SQL has date-related columns."""
        date_patterns = [
            "date", "created_date", "updated_date", "timestamp",
            "created_at", "updated_at", "created_time", "updated_time"
        ]
        
        return any(pattern in sql.lower() for pattern in date_patterns)
    
    def _optimize_join_order(self, sql: str) -> str:
        """Optimize JOIN order for better performance."""
        # This is a simplified optimization
        # In practice, you'd want more sophisticated analysis
        
        # Look for multiple JOINs and suggest ordering
        if sql.lower().count("join") > 2:
            # Add comment suggesting JOIN optimization
            comment = "\n-- Consider ordering JOINs from smallest to largest table for better performance"
            if comment not in sql:
                sql = sql.replace(";", comment + ";")
        
        return sql
    
    def _add_performance_hints(self, sql: str) -> str:
        """Add performance hints to the SQL."""
        hints = []
        
        # Add hints based on SQL structure
        if "GROUP BY" in sql.upper():
            hints.append("-- Consider adding indexes on GROUP BY columns")
        
        if "ORDER BY" in sql.upper():
            hints.append("-- Consider adding indexes on ORDER BY columns")
        
        if "WHERE" in sql.upper() and sql.lower().count("where") > 1:
            hints.append("-- Consider combining multiple WHERE clauses for better performance")
        
        # Add hints to the SQL
        if hints:
            hints_text = "\n".join(hints)
            if hints_text not in sql:
                sql = sql.replace(";", "\n" + hints_text + "\n;")
        
        return sql
    
    def _optimize_where_clause(self, sql: str) -> str:
        """Optimize WHERE clause order for better performance."""
        # This is a simplified optimization
        # In practice, you'd want more sophisticated analysis
        
        # Look for multiple conditions in WHERE clause
        if "WHERE" in sql.upper() and "AND" in sql.upper():
            comment = "\n-- Consider ordering WHERE conditions from most selective to least selective"
            if comment not in sql:
                sql = sql.replace(";", comment + ";")
        
        return sql
    
    def _extract_optimization_metadata(self, sql: str, target_platform: str) -> Dict[str, Any]:
        """Extract metadata about optimizations applied."""
        metadata = {
            "platform": target_platform,
            "optimizations_applied": [],
            "performance_improvements": [],
            "recommendations": []
        }
        
        # Analyze what optimizations were applied
        if "USING DELTA" in sql.upper():
            metadata["optimizations_applied"].append("Delta Lake format")
            metadata["performance_improvements"].append("Better compression and ACID compliance")
        
        if "ZORDER BY" in sql.upper():
            metadata["optimizations_applied"].append("Z-ORDER optimization")
            metadata["performance_improvements"].append("Faster filtering on common columns")
        
        if "PARTITIONED BY" in sql.upper():
            metadata["optimizations_applied"].append("Table partitioning")
            metadata["performance_improvements"].append("Faster queries on date ranges")
        
        if "CLUSTER BY" in sql.upper():
            metadata["optimizations_applied"].append("Clustering")
            metadata["performance_improvements"].append("Better data locality for common queries")
        
        if "DISTKEY" in sql.upper():
            metadata["optimizations_applied"].append("Distribution key")
            metadata["performance_improvements"].append("Better data distribution across nodes")
        
        if "SORTKEY" in sql.upper():
            metadata["optimizations_applied"].append("Sort key")
            metadata["performance_improvements"].append("Faster range queries and sorting")
        
        # Add general recommendations
        if "CREATE TABLE" in sql.upper():
            metadata["recommendations"].append("Consider adding appropriate indexes")
            metadata["recommendations"].append("Monitor query performance and adjust optimizations")
        
        return metadata
    
    def _build_dependency_graph(self, processed_models: Dict[str, Any]) -> Dict[str, List[str]]:
        """Build a dependency graph showing which models depend on which other models."""
        dependency_graph = {}
        
        for model_name, model_data in processed_models.items():
            dependencies = []
            
            # Get the SQL content to analyze
            sql_content = model_data.get('translated_sql', model_data.get('resolved_sql', ''))
            
            # Look for references to other models in the SQL
            for other_model_name in processed_models.keys():
                if other_model_name != model_name:
                    # Check if this model references the other model
                    if self._references_model(sql_content, other_model_name):
                        dependencies.append(other_model_name)
            
            dependency_graph[model_name] = dependencies
        
        print(f"📊 Built dependency graph:")
        for model, deps in dependency_graph.items():
            if deps:
                print(f"   {model} depends on: {', '.join(deps)}")
            else:
                print(f"   {model} has no dependencies")
        
        return dependency_graph
    
    def _references_model(self, sql_content: str, model_name: str) -> bool:
        """Check if SQL content references a specific model."""
        if not sql_content:
            return False
        
        sql_lower = sql_content.lower()
        model_lower = model_name.lower()
        
        # Look for various ways the model might be referenced with word boundaries
        import re
        
        reference_patterns = [
            rf"\bfrom\s+{re.escape(model_lower)}\b",
            rf"\bjoin\s+{re.escape(model_lower)}\b",
            rf"ref\s*\(\s*['\"]?{re.escape(model_name)}['\"]?\s*\)",
            rf"workspace\.default\.{re.escape(model_lower)}\b",
            rf"workspace\.landing\.{re.escape(model_lower)}\b"
        ]
        
        return any(re.search(pattern, sql_lower) for pattern in reference_patterns)
    
    def _identify_unused_models(self, dependency_graph: Dict[str, List[str]], processed_models: Dict[str, Any]) -> List[str]:
        """Identify models that are not used by any other model and are not final outputs."""
        
        # Find all models that are referenced by other models (table-level dependencies)
        referenced_models = set()
        for model_name, dependencies in dependency_graph.items():
            referenced_models.update(dependencies)
        
        # Also check for column-level dependencies (models that provide columns to other models)
        column_referenced_models = self._find_column_dependencies(processed_models)
        referenced_models.update(column_referenced_models)
        
        # Find models that are never referenced (potential unused models)
        unreferenced_models = []
        for model_name in processed_models.keys():
            if model_name not in referenced_models:
                unreferenced_models.append(model_name)
        
        # Filter out models that might be final outputs or attribution models
        # (models with names suggesting they are final outputs or provide attribution data)
        final_output_patterns = [
            'final', 'output', 'result', 'mart', 'dim_', 'fact_', 
            'aggregate', 'summary', 'report', '360', 'dashboard'
        ]
        
        # Attribution models are often needed for column-level data enrichment
        attribution_patterns = [
            'attribution', 'attr', 'clean', 'enriched', 'enhanced', 'processed'
        ]
        
        unused_models = []
        for model_name in unreferenced_models:
            model_lower = model_name.lower()
            
            # Check if this looks like a final output model
            is_final_output = any(pattern in model_lower for pattern in final_output_patterns)
            
            # Check if this looks like an attribution/enrichment model
            is_attribution_model = any(pattern in model_lower for pattern in attribution_patterns)
            
            if not is_final_output and not is_attribution_model:
                # This model is not referenced and doesn't look like a final output or attribution model
                unused_models.append(model_name)
            else:
                if is_final_output:
                    print(f"📌 Keeping {model_name} as it appears to be a final output model")
                if is_attribution_model:
                    print(f"📌 Keeping {model_name} as it appears to be an attribution/enrichment model")
        
        return unused_models
    
    def _find_column_dependencies(self, processed_models: Dict[str, Any]) -> set:
        """Find models that provide columns used by other models (column-level dependencies)."""
        column_referenced_models = set()
        
        # Look for column references that might come from other models
        for model_name, model_data in processed_models.items():
            sql = model_data.get('translated_sql', model_data.get('resolved_sql', ''))
            if not sql:
                continue
                
            sql_lower = sql.lower()
            
            # Check for common column patterns that suggest attribution/enrichment model usage
            attribution_column_patterns = [
                'cleaned_lead_source', 'cleaned_sub_lead_source', 'publisher', 'is_brand',
                'utm_medium', 'utm_source', 'lead_source', 'sub_lead_source'
            ]
            
            for pattern in attribution_column_patterns:
                if pattern in sql_lower:
                    # Find potential source models for these columns
                    for other_model_name in processed_models.keys():
                        if other_model_name != model_name:
                            other_model_lower = other_model_name.lower()
                            # If the column pattern suggests it comes from an attribution model
                            if ('attribution' in other_model_lower or 'clean' in other_model_lower):
                                column_referenced_models.add(other_model_name)
                                print(f"🔗 Found column dependency: {model_name} uses columns from {other_model_name}")
        
        return column_referenced_models
    
    def _optimize_model_dependencies(self, processed_models: Dict[str, Any]) -> Dict[str, Any]:
        """Optimize the dependency chain by eliminating unnecessary intermediate steps."""
        
        # Build dependency graph
        dependency_graph = self._build_dependency_graph(processed_models)
        
        # Find models that can be inlined (simple pass-through models)
        inlinable_models = self._find_inlinable_models(processed_models, dependency_graph)
        
        # Perform inlining optimization
        if inlinable_models:
            print(f"🔄 Found {len(inlinable_models)} models that can be inlined:")
            for model_name in inlinable_models:
                print(f"   - {model_name}")
                self._inline_model(model_name, processed_models, dependency_graph)
        
        return processed_models
    
    def _find_inlinable_models(self, processed_models: Dict[str, Any], dependency_graph: Dict[str, List[str]]) -> List[str]:
        """Find models that are simple pass-throughs and can be inlined."""
        inlinable = []
        
        for model_name, model_data in processed_models.items():
            sql_content = model_data.get('translated_sql', '')
            
            # Check if this is a simple SELECT * or SELECT with minimal transformation
            if self._is_simple_passthrough(sql_content):
                # Check if only one model depends on this one
                dependent_count = sum(1 for deps in dependency_graph.values() if model_name in deps)
                
                # Also check that this model is not a source table (has dependencies)
                has_dependencies = len(dependency_graph.get(model_name, [])) > 0
                
                if dependent_count == 1 and has_dependencies:
                    inlinable.append(model_name)
        
        return inlinable
    
    def _is_simple_passthrough(self, sql_content: str) -> bool:
        """Check if SQL is a simple pass-through that can be inlined."""
        if not sql_content:
            return False
        
        sql_lower = sql_content.lower().strip()
        
        # Remove comments and extra whitespace
        sql_clean = ' '.join(sql_lower.split())
        
        # Must be simple SELECT * with minimal complexity
        is_select_star = sql_clean.startswith('select *')
        has_single_from = sql_clean.count('from') == 1
        has_no_joins = 'join' not in sql_clean
        has_no_where = 'where' not in sql_clean
        has_no_group_by = 'group by' not in sql_clean
        has_no_order_by = 'order by' not in sql_clean
        has_no_having = 'having' not in sql_clean
        
        # Only consider it a passthrough if it's truly simple
        return (is_select_star and has_single_from and has_no_joins and 
                has_no_where and has_no_group_by and has_no_order_by and has_no_having)
    
    def _inline_model(self, model_name: str, processed_models: Dict[str, Any], dependency_graph: Dict[str, List[str]]):
        """Inline a model by replacing references to it with its actual SQL."""
        
        model_to_inline = processed_models[model_name]
        inline_sql = model_to_inline.get('translated_sql', '')
        
        # Find models that depend on this one
        for dependent_model_name, dependencies in dependency_graph.items():
            if model_name in dependencies:
                dependent_model = processed_models[dependent_model_name]
                dependent_sql = dependent_model.get('translated_sql', '')
                
                # Replace references to the inlined model with its SQL
                updated_sql = self._replace_model_reference(dependent_sql, model_name, inline_sql)
                dependent_model['translated_sql'] = updated_sql
                
                print(f"   ✅ Inlined {model_name} into {dependent_model_name}")
        
        # Remove the inlined model
        del processed_models[model_name]
    
    def _replace_model_reference(self, sql: str, model_name: str, replacement_sql: str) -> str:
        """Replace references to a model with its actual SQL."""
        
        # This is a simplified replacement - in practice you'd want more sophisticated parsing
        model_lower = model_name.lower()
        
        # Replace common reference patterns
        replacements = [
            (f"FROM {model_name}", f"FROM ({replacement_sql})"),
            (f"from {model_lower}", f"from ({replacement_sql})"),
            (f"JOIN {model_name}", f"JOIN ({replacement_sql})"),
            (f"join {model_lower}", f"join ({replacement_sql})")
        ]
        
        updated_sql = sql
        for old_pattern, new_pattern in replacements:
            updated_sql = updated_sql.replace(old_pattern, new_pattern)
        
        return updated_sql