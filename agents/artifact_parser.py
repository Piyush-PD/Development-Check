import os
import json
from typing import Dict, List, Any
# from langgraph.graph import Node

class ArtifactParserAgent:
    """Agent responsible for parsing pre-compiled DBT artifacts for dependency mapping."""
    
    def run(self, state):
        """Execute the artifact parser agent logic."""
        print("Starting Artifact Parser")
        print(f"DEBUG: project_root: {state.project_root}")
        print(f"DEBUG: project_structure keys: {list(state.project_structure.keys())}")
        print(f"DEBUG: models count: {len(state.project_structure.get('models', []))}")
        
        # Look for manifest.json and catalog.json in the project
        manifest_path = self._find_artifact(state.project_root, "manifest.json")
        catalog_path = self._find_artifact(state.project_root, "catalog.json")
        
        artifacts = {}
        dependency_map = {}
        
        # Parse manifest.json if found
        if manifest_path:
            print(f"Found manifest.json at: {manifest_path}")
            with open(manifest_path, 'r') as f:
                manifest = json.load(f)
                artifacts["manifest"] = manifest
                
                # Extract dependency information
                dependency_map = self._extract_dependencies(manifest)
        else:
            print("No manifest.json found. Will need to infer dependencies from SQL code.")
        
        # Parse catalog.json if found
        if catalog_path:
            print(f"Found catalog.json at: {catalog_path}")
            with open(catalog_path, 'r') as f:
                catalog = json.load(f)
                artifacts["catalog"] = catalog
        else:
            print("No catalog.json found. Schema validation may be limited.")
        
        # Update state with artifacts and dependency information
        state.artifacts = artifacts
        state.dependency_map = dependency_map
        
        # Create a processing queue based on dependencies
        models = state.project_structure.get("models", [])
        print(f"DEBUG: Creating queue for {len(models)} models")
        
        if models:
            models_queue = self._create_processing_queue(models, dependency_map)
            print(f"DEBUG: Created queue with {len(models_queue)} models")
            
            # Add models to the queue
            for model in models_queue:
                state.models_queue.put(model)
                print(f"DEBUG: Added model to queue: {model['name']}")
            
            # Initialize the models_processed counter for the processing loop
            state.models_processed = 0
        else:
            print("DEBUG: No models found in project_structure")
        
        print(f"Artifact Parser completed. Added {state.models_queue.qsize()} models to queue")
        return state
    
    def _find_artifact(self, project_root: str, filename: str) -> str:
        """Find a DBT artifact file in the project directory."""
        # Common locations for DBT artifacts
        common_paths = [
            os.path.join(project_root, "target", filename),
            os.path.join(project_root, "dbt_packages", "target", filename),
            os.path.join(project_root, ".dbt", "target", filename)
        ]
        
        # Check common paths first
        for path in common_paths:
            if os.path.exists(path):
                return path
        
        # If not found in common paths, search the entire project
        for root, dirs, files in os.walk(project_root):
            if filename in files:
                return os.path.join(root, filename)
        
        return None
    
    def _extract_dependencies(self, manifest: Dict[str, Any]) -> Dict[str, List[str]]:
        """Extract model dependencies from the manifest."""
        dependency_map = {}
        
        # Process nodes in the manifest
        if "nodes" in manifest:
            for node_id, node in manifest["nodes"].items():
                # Only process model nodes
                if node.get("resource_type") == "model":
                    model_name = node.get("name")
                    dependencies = []
                    
                    # Extract refs
                    if "depends_on" in node and "nodes" in node["depends_on"]:
                        dependencies.extend(node["depends_on"]["nodes"])
                    
                    dependency_map[model_name] = dependencies
        
        return dependency_map
    
    def _create_processing_queue(self, models: List[Dict[str, Any]], dependency_map: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """Create a processing queue for models based on dependencies."""
        # Create a map of model names to model info
        model_map = {model["name"]: model for model in models}
        
        # Create a set of processed models
        processed = set()
        
        # Create the processing queue
        queue = []
        
        # Helper function to add a model and its dependencies to the queue
        def add_to_queue(model_name):
            # Skip if already processed
            if model_name in processed:
                return
            
            # Process dependencies first
            if model_name in dependency_map:
                for dep_id in dependency_map[model_name]:
                    # Extract model name from node ID
                    dep_parts = dep_id.split('.')
                    if len(dep_parts) >= 3:
                        dep_name = dep_parts[2]
                        add_to_queue(dep_name)
            
            # Add model to queue if it exists in the project
            if model_name in model_map:
                queue.append(model_map[model_name])
                processed.add(model_name)
        
        # Process all models
        for model in models:
            add_to_queue(model["name"])
        
        return queue