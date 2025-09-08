from typing import Dict, List, Optional, Any
from queue import Queue
from pydantic import BaseModel, Field
import tempfile

class WorkflowState(BaseModel):
    """State model for the DBT translation workflow."""
    # Input parameters
    git_repo_url: str
    branch_name: str
    git_username: Optional[str] = None
    git_token: Optional[str] = None
    output_dir: Optional[str] = None  # Will be set to temp directory dynamically
    target_folder: Optional[str] = None  # Specific folder within the repo to translate
    
    # Platform information
    source_platform: str  # Source platform (e.g., "redshift", "snowflake")
    target_platform: str  # Target platform (e.g., "databricks", "bigquery")
    translation_config: Dict[str, Any] = Field(default_factory=dict)  # Platform-specific config
    
    # Workflow state
    models_queue: Queue = Field(default_factory=Queue)
    processed_models: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    current_model: Optional[Dict[str, Any]] = None
    models_processed: int = 0  # Counter to track processed models
    
    # Project information
    project_structure: Dict[str, Any] = Field(default_factory=dict)
    project_root: Optional[str] = None
    translated_project_path: Optional[str] = None
    artifacts: Dict[str, Any] = Field(default_factory=dict)
    dependency_map: Dict[str, Any] = Field(default_factory=dict)
    
    # Temporary directory management
    temp_dir: Optional[str] = None
    
    # Databricks notebook tracking
    databricks_notebook_path: Optional[str] = None
    databricks_job_id: Optional[str] = None
    databricks_run_id: Optional[str] = None
    
    # Validation results
    validation_results: Dict[str, Any] = Field(default_factory=dict)
    
    # Lineage visualization
    lineage_graph_path: Optional[str] = None
    lineage_analysis: Dict[str, Any] = Field(default_factory=dict)

    # External knowledge/context (e.g., PDF-derived dbt notes)
    external_context: Optional[str] = None
    
    class Config:
        arbitrary_types_allowed = True