import os
import re
from typing import Dict, List, Any
# from langgraph.graph import Node

class MacroResolverAgent:
    """Agent responsible for resolving Jinja templating in SQL code."""
    
    def __init__(self, llm=None):
        """Initialize the Macro Resolver Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the macro resolver agent logic."""
        model = state.current_model
        print(f"Macro Resolver processing model: {model['name']}")
        
        # Get the raw SQL with Jinja templating
        raw_sql = model["raw_sql"]
        
        # Resolve Jinja templating
        resolved_sql = self._resolve_jinja(raw_sql, state)
        
        # Update the current model with resolved SQL
        state.current_model["resolved_sql"] = resolved_sql
        
        print(f"Macro Resolver completed for model: {model['name']}")
        return state
    
    def _resolve_jinja(self, sql: str, state) -> str:
        """Resolve Jinja templating in SQL code."""
        # This is a simplified implementation
        # A more robust implementation would use a proper Jinja parser
        
        # Resolve ref() calls
        sql = self._resolve_refs(sql, state)
        
        # Resolve source() calls
        sql = self._resolve_sources(sql, state)
        
        # Resolve macros
        sql = self._resolve_macros(sql, state)
        
        return sql
    
    def _resolve_refs(self, sql: str, state) -> str:
        """Resolve ref() calls in SQL code."""
        # Pattern to match ref() calls
        ref_pattern = r"\{\{\s*ref\(['\"]([^'\"]+)['\"]\)\s*\}\}"
        
        # Find all ref() calls
        ref_matches = re.findall(ref_pattern, sql)
        
        # Replace each ref() call with a fully-qualified table name
        for ref_model in ref_matches:
            # For Databricks, use workspace.schema.table format
            if getattr(state, 'target_platform', '').lower() == 'databricks':
                # Map model names to appropriate schema based on model type
                if 'sfdc' in ref_model.lower():
                    replacement = f"workspace.default.{ref_model}"
                elif 'aggregate' in ref_model.lower():
                    replacement = f"workspace.default.{ref_model}"
                else:
                    replacement = f"workspace.default.{ref_model}"
            else:
                # Fallback for other platforms
                replacement = f"ec_dw.{ref_model}"
            
            # Replace the ref() call (fixed character class closure)
            sql = re.sub(
                r"\{\{\s*ref\(['\"]" + ref_model + r"['\"]\)\s*\}\}", 
                replacement, 
                sql
            )
        
        return sql
    
    def _resolve_sources(self, sql: str, state) -> str:
        """Resolve source() calls in SQL code."""
        # Pattern to match source() calls
        source_pattern = r"\{\{\s*source\(['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]\)\s*\}\}"
        
        # Find all source() calls
        source_matches = re.findall(source_pattern, sql)
        
        # Replace each source() call with a fully-qualified table name
        for source_match in source_matches:
            source_name, table_name = source_match
            
            # For Databricks, use workspace.schema.table format
            if getattr(state, 'target_platform', '').lower() == 'databricks':
                # Map source schemas to Databricks workspace schemas
                if source_name.lower() in ['sfdc', 'salesforce']:
                    replacement = f"workspace.landing.{table_name}"
                elif source_name.lower() in ['staging', 'stg']:
                    replacement = f"workspace.staging.{table_name}"
                else:
                    replacement = f"workspace.{source_name}.{table_name}"
            else:
                # Fallback for other platforms
                replacement = f"{source_name}.{table_name}"
            
            # Replace the source() call (fixed character class closure)
            sql = re.sub(
                r"\{\{\s*source\(['\"]" + source_name + r"['\"]\s*,\s*['\"]" + table_name + r"['\"]\)\s*\}\}", 
                replacement, 
                sql
            )
        
        return sql
    
    def _resolve_macros(self, sql: str, state) -> str:
        """Resolve macro calls in SQL code."""
        # This is a very simplified implementation
        # A real implementation would need to parse and execute Jinja macros
        
        # For now, we'll just handle a few common macros as examples
        
        # Replace current_timestamp() macro
        sql = re.sub(
            r"\{\{\s*current_timestamp\(\)\s*\}\}", 
            "GETDATE()", 
            sql
        )
        
        # Replace dateadd macro
        dateadd_pattern = r"\{\{\s*dateadd\(['\"]([^'\"]+)['\"]\s*,\s*([^,]+)\s*,\s*([^\)]+)\)\s*\}\}"
        dateadd_matches = re.findall(dateadd_pattern, sql)
        
        for dateadd_match in dateadd_matches:
            datepart, number, date = dateadd_match
            replacement = f"DATEADD({datepart}, {number}, {date})"
            
            # Replace the dateadd() call (fixed character class closure)
            sql = re.sub(
                r"\{\{\s*dateadd\(['\"]" + datepart + r"['\"]\s*,\s*" + number + r"\s*,\s*" + date + r"\)\s*\}\}", 
                replacement, 
                sql
            )
        
        # Handle other macros as needed...
        
        return sql
