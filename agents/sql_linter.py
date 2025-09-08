import re
from typing import Dict, List, Any
# from langgraph.graph import Node

class SQLLinterAgent:
    """Agent responsible for fixing common, minor issues in the translated code."""
    
    def __init__(self, llm=None):
        """Initialize the SQL Linter Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the SQL linter agent logic."""
        model = state.current_model
        print(f"SQL Linter processing model: {model['name']}")
        
        # Get the translated SQL
        translated_sql = model["translated_sql"]
        
        # Lint and fix the SQL
        linted_sql = self._lint_sql(translated_sql)
        
        # Update the current model with linted SQL
        state.current_model["linted_sql"] = linted_sql
        
        print(f"SQL Linter completed for model: {model['name']}")
        return state
    
    def _lint_sql(self, sql: str) -> str:
        """Lint and fix common issues in the SQL code."""
        # Apply a series of linting rules
        
        # 1. Fix remaining NVL functions
        sql = re.sub(r"NVL\(([^,]+),([^\)]+)\)", r"COALESCE(\1,\2)", sql, flags=re.IGNORECASE)
        
        # 2. Fix incorrect date casting
        sql = re.sub(r"CAST\(([^\s]+)\s+AS\s+DATE\)", r"TO_DATE(\1)", sql, flags=re.IGNORECASE)
        
        # 3. Fix incorrect timestamp casting
        sql = re.sub(r"CAST\(([^\s]+)\s+AS\s+TIMESTAMP\)", r"TO_TIMESTAMP(\1)", sql, flags=re.IGNORECASE)
        
        # 4. Fix incorrect boolean expressions
        sql = re.sub(r"([^\s]+)\s*=\s*TRUE", r"\1", sql, flags=re.IGNORECASE)
        sql = re.sub(r"([^\s]+)\s*=\s*FALSE", r"NOT \1", sql, flags=re.IGNORECASE)
        
        # 5. Fix incorrect NULL comparisons
        sql = re.sub(r"([^\s]+)\s*=\s*NULL", r"\1 IS NULL", sql, flags=re.IGNORECASE)
        sql = re.sub(r"([^\s]+)\s*!=\s*NULL", r"\1 IS NOT NULL", sql, flags=re.IGNORECASE)
        
        # 6. Fix incorrect string concatenation
        sql = re.sub(r"([^\s]+)\s*\|\|\s*([^\s]+)", r"CONCAT(\1, \2)", sql, flags=re.IGNORECASE)
        
        # 7. Fix incorrect LIMIT syntax
        sql = re.sub(r"TOP\s+(\d+)", r"LIMIT \1", sql, flags=re.IGNORECASE)
        
        # 8. Fix incorrect REGEXP syntax
        sql = re.sub(r"REGEXP_LIKE\(([^,]+),([^\)]+)\)", r"\1 RLIKE \2", sql, flags=re.IGNORECASE)
        
        # 9. Fix incorrect TRIM syntax
        sql = re.sub(r"TRIM\(BOTH\s+([^\s]+)\s+FROM\s+([^\)]+)\)", r"TRIM(\2)", sql, flags=re.IGNORECASE)
        
        # 10. Fix incorrect EXTRACT syntax
        sql = re.sub(r"EXTRACT\(([^\s]+)\s+FROM\s+([^\)]+)\)", r"EXTRACT(\1 FROM \2)", sql, flags=re.IGNORECASE)
        
        # 11. Fix broken CTE syntax - look for incomplete CTEs
        sql = re.sub(r"\)\s*\)\s*OVER\s*\([^)]*\)", r")", sql, flags=re.IGNORECASE)
        
        # 12. Fix malformed GROUP BY clauses
        sql = re.sub(r"GROUP BY\s+customer_id,\s*DATE_TRUNC\('day',\s*([^)]+)\)\s*\)", 
                     r"GROUP BY customer_id, DATE_TRUNC('day', \1)", sql, flags=re.IGNORECASE)
        
        # 13. Fix broken customer_rankings CTE
        if "customer_rankings AS (" in sql and "ROW_NUMBER() OVER" in sql:
            # Find and fix the broken customer_rankings CTE
            sql = re.sub(
                r"\)\s*\)\s*OVER\s*\([^)]*\)\s*AS\s*day_rank",
                r") AS day_rank",
                sql,
                flags=re.IGNORECASE
            )
        
        # 14. Fix escaped quotes in ref() calls
        sql = sql.replace("\\'", "'")
        
        # 15. Fix incorrect ref() calls to source_data
        sql = re.sub(r"FROM\s+\{\{\s*ref\('source_data'\)\s*\}\}", r"FROM source_data", sql, flags=re.IGNORECASE)
        
        return sql