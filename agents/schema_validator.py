import os
import subprocess
import json
from typing import Dict, List, Any
# from langgraph.graph import Node

class SchemaValidatorAgent:
    """Agent responsible for validating the schema of translated models."""
    
    def __init__(self, llm=None):
        """Initialize the Schema Validator Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the schema validator agent logic."""
        print("Starting Schema Validator")
        
        # Path to the translated project - use output_dir directly as it's already absolute
        translated_project_path = state.output_dir
        if not translated_project_path:
            raise ValueError("No output directory found in state")
        
        # Validate the schemas of translated models
        validation_results = self._validate_schemas(translated_project_path, state)
        
        # Update state with validation results
        state.validation_results = validation_results
        
        print("Schema Validator completed")
        return state
    
    def _validate_schemas(self, project_path: str, state) -> Dict[str, Any]:
        """Validate the schemas of translated models against the original schemas."""
        validation_results = {
            "models": {},
            "overall_status": "success",
            "issues_count": 0
        }
        
        try:
            # Compile the translated project to infer schemas
            # This would typically run 'dbt compile' but we'll simulate it here
            print(f"Compiling translated project at: {project_path}")
            
            # In a real implementation, you would run dbt compile and parse the results
            # subprocess.run(["dbt", "compile", "--project-dir", project_path], check=True)
            
            # For each processed model, compare schemas
            for model_name, model in state.processed_models.items():
                # In a real implementation, you would extract the compiled schema from the manifest
                # and compare it with the original schema from the catalog
                
                # Simulate schema validation
                model_validation = self._validate_model_schema(model, state.artifacts)
                validation_results["models"][model_name] = model_validation
                
                # Update overall status and issues count
                if model_validation["status"] != "success":
                    validation_results["overall_status"] = "issues_found"
                    validation_results["issues_count"] += len(model_validation["issues"])
        
        except Exception as e:
            validation_results["overall_status"] = "error"
            validation_results["error"] = str(e)
        
        return validation_results
    
    def _validate_model_schema(self, model: Dict[str, Any], artifacts: Dict[str, Any]) -> Dict[str, Any]:
        """Validate the schema of a single model against its original schema."""
        # In a real implementation, this would compare column names, types, and order
        # between the original and translated models
        
        # Simulate validation results
        validation = {
            "status": "success",
            "issues": []
        }
        
        # If catalog is available, use it for validation
        if "catalog" in artifacts:
            # Find the model in the catalog
            model_name = model["name"]
            catalog = artifacts["catalog"]
            
            # This is a simplified approach - in a real implementation,
            # you would extract the model's columns from the catalog and compare
            # them with the inferred columns from the compiled model
            
            # Simulate finding issues (in a real implementation, this would be actual comparison)
            # For demonstration, we'll assume no issues
            pass
        
        return validation