import os
import time
import sqlparse
from typing import Dict, List, Any, Optional
from utils.llm_prompts import get_translation_prompt_builder

class SQLAnalyzerAgent:
    """Agent responsible for understanding the business logic within each model's raw SQL code."""
    
    def __init__(self, llm=None):
        """Initialize the SQL Analyzer Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the SQL analyzer agent logic."""
        print(f"DEBUG: SQL Analyzer starting. models_processed={state.models_processed}")
        try:
            qsize = state.models_queue.qsize()
        except Exception:
            qsize = 0
        print(f"DEBUG: models_queue size: {qsize}")
        print(f"DEBUG: project_structure models count: {len(state.project_structure.get('models', []))}")
        
        # Determine which model to process: prefer orchestrator-provided current_model
        model = getattr(state, 'current_model', None)
        if not model:
            # Fallback to queue if available
            if hasattr(state, 'models_queue') and not state.models_queue.empty():
                model = state.models_queue.get()
                state.current_model = model
            else:
                print("No more models to process. SQL Analyzer completed.")
                return state
        
        print(f"SQL Analyzer processing model: {model['name']}")
        print(f"DEBUG: Before incrementing - models_processed={state.models_processed}")
        try:
            print(f"DEBUG: Models remaining in queue: {state.models_queue.qsize()}")
        except Exception:
            pass
        
        # Read the SQL file
        with open(model["full_path"], 'r') as f:
            sql_content = f.read()
        
        # Parse the SQL to understand its structure
        parsed_sql = self._parse_sql(sql_content)
        
        # If we have an LLM, perform intelligent analysis
        if self.llm:
            enhanced_analysis = self._enhance_analysis_with_llm(sql_content, model['name'], state)
            parsed_sql.update(enhanced_analysis)
        
        # Update the current model with parsed SQL information
        state.current_model["raw_sql"] = sql_content
        state.current_model["parsed_sql"] = parsed_sql
        
        # Add the processed model to the processed_models dictionary
        state.processed_models[model['name']] = state.current_model
        
        # Increment the models processed counter
        state.models_processed += 1
        print(f"DEBUG: After incrementing - models_processed={state.models_processed}")
        print(f"DEBUG: Models remaining in queue: {state.models_queue.qsize()}")
        
        print(f"SQL Analyzer completed for model: {model['name']}")
        return state
    
    def _enhance_analysis_with_llm(self, sql_content: str, model_name: str, state) -> Dict[str, Any]:
        """Use LLM to enhance SQL analysis with business logic insights."""
        try:
            # Get the prompt builder for this platform combination
            prompt_builder = get_translation_prompt_builder(
                state.source_platform, 
                state.target_platform
            )
            
            # Generate the model analysis prompt
            prompt = prompt_builder.get_model_analysis_prompt(sql_content, model_name)

            # Prepend external DBT context if available (clipped to keep prompt size manageable)
            ctx_included = False
            ctx_len = 0
            if getattr(state, 'external_context', None):
                ctx = state.external_context[:4000]
                ctx_len = len(ctx)
                ctx_included = True
                prompt = (
                    f"Additional DBT Context (from PDF):\n\n{ctx}\n\n---\n\n" + prompt
                )
            print(f"🧩 SQLAnalyzer LLM context included={ctx_included} size={ctx_len} model={model_name}")
            
            # Use the LLM to analyze
            t0 = time.time()
            response = self.llm.invoke(prompt)
            dt = time.time() - t0
            print(f"⏱️ SQLAnalyzer LLM call duration {dt:.2f}s for model={model_name}")
            analysis_text = response.content.strip()
            
            # Parse the structured analysis response
            enhanced_analysis = self._parse_llm_analysis(analysis_text)
            
            print(f"🧠 LLM analysis completed for {model_name}")
            return enhanced_analysis
            
        except Exception as e:
            print(f"LLM analysis failed, using basic parsing: {e}")
            return {}
    
    def _parse_llm_analysis(self, analysis_text: str) -> Dict[str, Any]:
        """Parse the LLM analysis response into structured data."""
        analysis = {}
        
        # Extract key sections from the analysis
        sections = analysis_text.split('\n\n')
        
        for section in sections:
            if 'Platform-Specific Elements:' in section:
                elements = []
                for line in section.split('\n'):
                    if line.strip().startswith('-') or line.strip().startswith('*'):
                        elements.append(line.strip()[1:].strip())
                analysis['platform_specific_elements'] = elements
            
            elif 'Dependencies:' in section:
                deps = []
                for line in section.split('\n'):
                    if line.strip().startswith('-') or line.strip().startswith('*'):
                        deps.append(line.strip()[1:].strip())
                analysis['dependencies'] = deps
            
            elif 'Migration Complexity:' in section:
                for line in section.split('\n'):
                    if 'Low' in line or 'Medium' in line or 'High' in line:
                        if 'Low' in line:
                            analysis['migration_complexity'] = 'Low'
                        elif 'Medium' in line:
                            analysis['migration_complexity'] = 'Medium'
                        elif 'High' in line:
                            analysis['migration_complexity'] = 'High'
                        break
            
            elif 'Key Challenges:' in section:
                challenges = []
                for line in section.split('\n'):
                    if line.strip().startswith('-') or line.strip().startswith('*'):
                        challenges.append(line.strip()[1:].strip())
                analysis['key_challenges'] = challenges
            
            elif 'Optimization Opportunities:' in section:
                opportunities = []
                for line in section.split('\n'):
                    if line.strip().startswith('-') or line.strip().startswith('*'):
                        opportunities.append(line.strip()[1:].strip())
                analysis['optimization_opportunities'] = opportunities
        
        return analysis
    
    def _parse_sql(self, sql_content: str) -> Dict[str, Any]:
        """Parse SQL content to extract its structure and components."""
        parsed = sqlparse.parse(sql_content)
        
        if not parsed:
            return {"error": "Failed to parse SQL"}
        
        # Extract basic information
        parsed_info = {
            "statements": [],
            "ctes": [],
            "tables": [],
            "columns": [],
            "joins": [],
            "where_clauses": [],
            "group_by": [],
            "order_by": [],
            "limit": None,
            "has_jinja": "{{" in sql_content or "{%" in sql_content,
        }
        
        # Process each statement
        for statement in parsed:
            stmt_info = self._analyze_statement(statement)
            parsed_info["statements"].append(stmt_info)
            
            # Collect CTEs
            if "ctes" in stmt_info:
                parsed_info["ctes"].extend(stmt_info["ctes"])
            
            # Collect tables
            if "tables" in stmt_info:
                parsed_info["tables"].extend(stmt_info["tables"])
            
            # Collect joins
            if "joins" in stmt_info:
                parsed_info["joins"].extend(stmt_info["joins"])
            
            # Collect where clauses
            if "where_clause" in stmt_info and stmt_info["where_clause"]:
                parsed_info["where_clauses"].append(stmt_info["where_clause"])
            
            # Collect group by
            if "group_by" in stmt_info and stmt_info["group_by"]:
                parsed_info["group_by"].extend(stmt_info["group_by"])
            
            # Collect order by
            if "order_by" in stmt_info and stmt_info["order_by"]:
                parsed_info["order_by"].extend(stmt_info["order_by"])
        
        return parsed_info
    
    def _analyze_statement(self, statement) -> Dict[str, Any]:
        """Analyze a single SQL statement."""
        stmt_info = {
            "type": statement.get_type(),
            "ctes": [],
            "tables": [],
            "joins": [],
            "where_clause": None,
            "group_by": [],
            "order_by": [],
            "limit": None
        }
        
        # Extract CTEs
        if statement.get_type() == 'SELECT':
            for token in statement.tokens:
                if token.is_keyword and token.value.upper() == 'WITH':
                    # Find CTE definitions
                    cte_section = self._find_cte_section(statement)
                    if cte_section:
                        stmt_info["ctes"] = cte_section
        
        # Extract tables from FROM clause
        from_clause = self._find_from_clause(statement)
        if from_clause:
            stmt_info["tables"] = self._extract_tables(from_clause)
        
        # Extract JOINs
        join_clauses = self._find_join_clauses(statement)
        if join_clauses:
            stmt_info["joins"] = join_clauses
        
        # Extract WHERE clause
        where_clause = self._find_where_clause(statement)
        if where_clause:
            stmt_info["where_clause"] = str(where_clause)
        
        # Extract GROUP BY
        group_by = self._find_group_by(statement)
        if group_by:
            stmt_info["group_by"] = group_by
        
        # Extract ORDER BY
        order_by = self._find_order_by(statement)
        if order_by:
            stmt_info["order_by"] = order_by
        
        # Extract LIMIT
        limit = self._find_limit(statement)
        if limit:
            stmt_info["limit"] = limit
        
        return stmt_info
    
    def _find_cte_section(self, statement):
        """Find and extract CTE definitions."""
        ctes = []
        in_cte = False
        
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'WITH':
                in_cte = True
                continue
            
            if in_cte and token.is_keyword and token.value.upper() in ['SELECT', 'INSERT', 'UPDATE', 'DELETE']:
                break
            
            if in_cte and hasattr(token, 'tokens'):
                # This might be a CTE definition
                cte_name = self._extract_cte_name(token)
                if cte_name:
                    ctes.append(cte_name)
        
        return ctes
    
    def _extract_cte_name(self, token):
        """Extract CTE name from token."""
        if hasattr(token, 'tokens'):
            for subtoken in token.tokens:
                if subtoken.is_name:
                    return subtoken.value
        return None
    
    def _find_from_clause(self, statement):
        """Find the FROM clause in a statement."""
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'FROM':
                # Return the next token which should be the table reference
                idx = statement.tokens.index(token)
                if idx + 1 < len(statement.tokens):
                    return statement.tokens[idx + 1]
        return None
    
    def _extract_tables(self, from_token):
        """Extract table names from FROM clause."""
        tables = []
        
        if hasattr(from_token, 'tokens'):
            for token in from_token.tokens:
                if token.is_name:
                    tables.append(token.value)
                elif token.is_keyword and token.value.upper() in ['JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER']:
                    # This is a JOIN, skip for now
                    continue
        
        return tables
    
    def _find_join_clauses(self, statement):
        """Find JOIN clauses in a statement."""
        joins = []
        
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() in ['JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER']:
                # This is a JOIN clause
                join_info = self._extract_join_info(token)
                if join_info:
                    joins.append(join_info)
        
        return joins
    
    def _extract_join_info(self, join_token):
        """Extract information from a JOIN clause."""
        # This is a simplified extraction
        return {"type": "JOIN", "details": str(join_token)}
    
    def _find_where_clause(self, statement):
        """Find the WHERE clause in a statement."""
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'WHERE':
                # Return the next token which should be the condition
                idx = statement.tokens.index(token)
                if idx + 1 < len(statement.tokens):
                    return statement.tokens[idx + 1]
        return None
    
    def _find_group_by(self, statement):
        """Find GROUP BY clause in a statement."""
        group_by = []
        
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'GROUP':
                # Look for BY keyword
                idx = statement.tokens.index(token)
                if idx + 1 < len(statement.tokens) and statement.tokens[idx + 1].value.upper() == 'BY':
                    # Extract the columns
                    if idx + 2 < len(statement.tokens):
                        columns_token = statement.tokens[idx + 2]
                        if hasattr(columns_token, 'tokens'):
                            for col_token in columns_token.tokens:
                                if col_token.is_name:
                                    group_by.append(col_token.value)
        
        return group_by
    
    def _find_order_by(self, statement):
        """Find ORDER BY clause in a statement."""
        order_by = []
        
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'ORDER':
                # Look for BY keyword
                idx = statement.tokens.index(token)
                if idx + 1 < len(statement.tokens) and statement.tokens[idx + 1].value.upper() == 'BY':
                    # Extract the columns
                    if idx + 2 < len(statement.tokens):
                        columns_token = statement.tokens[idx + 2]
                        if hasattr(columns_token, 'tokens'):
                            for col_token in columns_token.tokens:
                                if col_token.is_name:
                                    order_by.append(col_token.value)
        
        return order_by
    
    def _find_limit(self, statement):
        """Find LIMIT clause in a statement."""
        for token in statement.tokens:
            if token.is_keyword and token.value.upper() == 'LIMIT':
                # Return the next token which should be the limit value
                idx = statement.tokens.index(token)
                if idx + 1 < len(statement.tokens):
                    return statement.tokens[idx + 1].value
        return None