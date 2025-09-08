import os
import tempfile
import shutil
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
from queue import Queue

from agents.orchestrator import OrchestratorAgent
from agents.code_crawler import CodeCrawlerAgent
from agents.artifact_parser import ArtifactParserAgent
from agents.sql_analyzer import SQLAnalyzerAgent
from agents.macro_resolver import MacroResolverAgent
from agents.dialect_translator import DialectTranslatorAgent
from agents.sql_linter import SQLLinterAgent
from agents.model_optimizer import ModelOptimizerAgent
from agents.model_generator import ModelGeneratorAgent
from agents.schema_validator import SchemaValidatorAgent
from agents.lineage_visualizer import LineageVisualizerAgent
from agents.table_lineage_agent import TableLineageAgent
from agents.translation_tracker import TranslationTrackerAgent
from models.state import WorkflowState
from utils.pdf_ingest import extract_pdf_text
from databricks_notebook_executor import DatabricksNotebookExecutor

# Load environment variables
load_dotenv()

# Azure OpenAI configuration
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_DEPLOYMENT_NAME = os.getenv("AZURE_DEPLOYMENT_NAME")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION")

def create_workflow():
    """Create the orchestrated workflow for DBT project translation."""
    print("🏗️ Creating orchestrated workflow...")
    
    # Initialize the Azure OpenAI LLM
    llm = AzureChatOpenAI(
        api_key=AZURE_OPENAI_API_KEY,
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        azure_deployment=AZURE_DEPLOYMENT_NAME,
        api_version=AZURE_OPENAI_API_VERSION
    )
    
    # Create the orchestrator agent
    orchestrator = OrchestratorAgent(llm=llm)
    
    # Initialize all agent instances
    code_crawler = CodeCrawlerAgent()
    artifact_parser = ArtifactParserAgent()
    sql_analyzer = SQLAnalyzerAgent(llm=llm)
    macro_resolver = MacroResolverAgent(llm=llm)
    dialect_translator = DialectTranslatorAgent(llm=llm)
    sql_linter = SQLLinterAgent(llm=llm)
    model_optimizer = ModelOptimizerAgent(llm=llm)
    model_generator = ModelGeneratorAgent(llm=llm)
    schema_validator = SchemaValidatorAgent(llm=llm)
    lineage_visualizer = LineageVisualizerAgent(llm=llm)
    table_lineage_agent = TableLineageAgent(llm=llm)
    translation_tracker = TranslationTrackerAgent(llm=llm)
    
    # Register all agents with the orchestrator
    print("📝 Registering agents with orchestrator...")
    
    orchestrator.register_agent("code_crawler", code_crawler, [
        "repository_cloning", "project_structure_analysis", "file_discovery"
    ])
    
    orchestrator.register_agent("artifact_parser", artifact_parser, [
        "dbt_artifact_parsing", "dependency_mapping", "manifest_analysis"
    ])
    
    orchestrator.register_agent("sql_analyzer", sql_analyzer, [
        "sql_parsing", "business_logic_analysis", "structure_extraction"
    ])
    
    orchestrator.register_agent("macro_resolver", macro_resolver, [
        "jinja_templating", "macro_resolution", "variable_substitution"
    ])
    
    orchestrator.register_agent("dialect_translator", dialect_translator, [
        "sql_translation", "platform_conversion", "syntax_adaptation"
    ])
    
    orchestrator.register_agent("sql_linter", sql_linter, [
        "sql_validation", "syntax_checking", "best_practice_enforcement"
    ])
    
    orchestrator.register_agent("model_optimizer", model_optimizer, [
        "performance_optimization", "platform_specific_tuning", "query_enhancement"
    ])
    
    orchestrator.register_agent("model_generator", model_generator, [
        "project_assembly", "file_generation", "structure_creation"
    ])
    
    orchestrator.register_agent("schema_validator", schema_validator, [
        "schema_validation", "constraint_checking", "compatibility_verification"
    ])
    
    orchestrator.register_agent("lineage_visualizer", lineage_visualizer, [
        "lineage_mapping", "dependency_visualization", "graph_generation"
    ])
    
    orchestrator.register_agent("table_lineage_agent", table_lineage_agent, [
        "table_lineage_analysis", "source_table_detection", "dependency_mapping"
    ])
    
    orchestrator.register_agent("translation_tracker", translation_tracker, [
        "translation_tracking", "sql_comparison", "documentation_generation"
    ])
    
    print("✅ All agents registered successfully")
    return orchestrator

def run_workflow(workflow, git_repo_url, branch_name, git_username=None, git_token=None, output_dir=None, source_platform="redshift", target_platform="databricks", translation_config=None, target_folder=None):
    """Run the orchestrated workflow with the given inputs."""
    print(f"🚀 Starting orchestrated workflow execution...")
    print(f"📊 Source Platform: {source_platform}")
    print(f"🎯 Target Platform: {target_platform}")
    
    # Create temporary directory for this workflow
    if output_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="dbt_translation_")
        output_dir = temp_dir
        print(f"📁 Created temporary directory: {output_dir}")
    else:
        temp_dir = None
        if not os.path.isabs(output_dir):
            output_dir = os.path.abspath(output_dir)
        print(f"📁 Using specified directory: {output_dir}")
    
    # Show target folder if specified
    if target_folder:
        print(f"🎯 Target Folder: {target_folder}")
    else:
        print("🌐 Translating entire repository")
    
    # Initialize the state
    initial_state = WorkflowState(
        git_repo_url=git_repo_url,
        branch_name=branch_name,
        git_username=git_username,
        git_token=git_token,
        output_dir=output_dir,
        target_folder=target_folder,
        source_platform=source_platform,
        target_platform=target_platform,
        translation_config=translation_config or {},
        models_queue=Queue(),
        processed_models={},
        current_model=None,
        project_structure={},
        artifacts={},
        validation_results={},
        temp_dir=temp_dir,
    )

    # Attempt to ingest external DBT context from local PDF if available
    try:
        pdf_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "771846648-dbt-Notes.pdf"))
        if os.path.exists(pdf_path):
            ctx = extract_pdf_text(pdf_path, max_chars=15000)
            if ctx:
                initial_state.external_context = ctx
                print(f"📚 Loaded external DBT context from PDF ({len(ctx)} chars)")
        else:
            # Also try one level up (project root)
            project_root_pdf = os.path.abspath(os.path.join(os.path.dirname(__file__), "./771846648-dbt-Notes.pdf"))
            if os.path.exists(project_root_pdf):
                ctx = extract_pdf_text(project_root_pdf, max_chars=15000)
                if ctx:
                    initial_state.external_context = ctx
                    print(f"📚 Loaded external DBT context from PDF ({len(ctx)} chars)")
    except Exception as _e:
        # Non-fatal if PDF extraction fails
        print("ℹ️ Skipping PDF context ingestion: ", str(_e))
    
    try:
        # Execute the workflow using the orchestrator
        print("🎭 Executing workflow with orchestrator...")
        final_report = workflow.execute_workflow(initial_state)
        
        # Extract final state information
        final_state = initial_state  # The orchestrator updates the state through agents
        
        print("📋 Workflow Execution Report:")
        print(f"   Total Tasks: {final_report['workflow_summary']['total_tasks']}")
        print(f"   Completed: {final_report['workflow_summary']['completed_tasks']}")
        print(f"   Failed: {final_report['workflow_summary']['failed_tasks']}")
        print(f"   Success Rate: {final_report['workflow_summary']['success_rate']:.1f}%")
        print(f"   Total Duration: {final_report['timing']['total_duration']:.2f} seconds")
        
        # Auto-execute Databricks notebook creation if target is Databricks
        databricks_result = None
        if target_platform.lower() == "databricks" and final_state.output_dir:
            print("\n🚀 Auto-creating Databricks notebook...")
            databricks_result = _auto_create_databricks_notebook(final_state.output_dir, final_report)
        
        # Return comprehensive results
        result = {
            "output_dir": final_state.output_dir,
            "processed_models": list(final_state.processed_models.keys()) if final_state.processed_models else [],
            "validation_results": final_state.validation_results if final_state.validation_results else {},
            "lineage_graph": getattr(final_state, 'lineage_graph_path', None),
            "models_count": len(final_state.processed_models) if final_state.processed_models else 0,
            "project_structure": final_state.project_structure if hasattr(final_state, 'project_structure') else {},
            "workflow_report": final_report,
            "source_platform": source_platform,
            "target_platform": target_platform,
            "translation_config": translation_config or {}
        }
        
        # Add Databricks notebook info if created
        if databricks_result:
            result["databricks_notebook"] = databricks_result
            # Store notebook tracking info in state
            if databricks_result.get("status") == "success":
                initial_state.databricks_notebook_path = databricks_result.get("notebook_path")
                initial_state.databricks_job_id = databricks_result.get("job_id")
                initial_state.databricks_run_id = databricks_result.get("run_id")
        
        # Store temp directory in result for cleanup tracking
        result["temp_dir"] = temp_dir
        result["is_temporary"] = temp_dir is not None
            
        return result
        
    except Exception as e:
        print(f"❌ Error in workflow execution: {str(e)}")
        import traceback
        print(f"📚 Traceback: {traceback.format_exc()}")
        
        # Return error information
        return {
            "error": str(e),
            "output_dir": output_dir,
            "source_platform": source_platform,
            "target_platform": target_platform,
            "processed_models": [],
            "validation_results": {},
            "lineage_graph": None,
            "models_count": 0,
            "project_structure": {},
            "workflow_report": {
                "workflow_summary": {
                    "total_tasks": 0,
                    "completed_tasks": 0,
                    "failed_tasks": 1,
                    "success_rate": 0.0
                },
                "error": str(e)
            }
        }


def _auto_create_databricks_notebook(output_dir: str, workflow_report: Dict) -> Dict[str, any]:
    """
    Automatically create Databricks notebook when translation is complete.
    """
    try:
        # Check if Databricks credentials are available
        workspace_url = os.getenv("DATABRICKS_WORKSPACE_URL", "https://dbc-f72c8379-23b9.cloud.databricks.com")
        access_token = os.getenv("DATABRICKS_TOKEN")
        
        if not access_token:
            print("⚠️ DATABRICKS_TOKEN not found. Skipping automatic notebook creation.")
            return {
                "status": "skipped",
                "reason": "No Databricks credentials found",
                "message": "Set DATABRICKS_TOKEN environment variable to enable auto-creation"
            }
        
        # Generate dynamic notebook name based on timestamp and actual project structure
        import time
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        
        # Extract project name from actual folder structure
        project_name = "project"  # default fallback
        if os.path.exists(output_dir):
            # Look for the main project folder (first subdirectory with SQL files)
            for item in os.listdir(output_dir):
                item_path = os.path.join(output_dir, item)
                if os.path.isdir(item_path):
                    # Check if this directory contains SQL files (directly or in subdirs)
                    has_sql = False
                    for root, dirs, files in os.walk(item_path):
                        if any(f.endswith('.sql') for f in files):
                            has_sql = True
                            break
                    if has_sql:
                        project_name = item
                        break
        
        notebook_name = f"translated_models_{project_name}_{timestamp}"
        
        print(f"📝 Creating notebook: {notebook_name}")
        print(f"🔗 Workspace: {workspace_url}")
        
        # Initialize Databricks executor
        executor = DatabricksNotebookExecutor(workspace_url, access_token)
        
        # Create enhanced notebook with workflow metadata
        result = executor.run_translation_execution_enhanced(
            translated_folder=output_dir,
            notebook_name=notebook_name,
            workflow_metadata=workflow_report
        )
        
        if result.get("status") == "success":
            print(f"✅ Databricks notebook created successfully!")
            print(f"📍 Notebook path: {result.get('notebook_path')}")
            print(f"📊 SQL files included: {result.get('sql_files_count', 0)}")
        else:
            print(f"⚠️ Notebook creation completed with status: {result.get('status')}")
            
        return result
        
    except Exception as e:
        print(f"❌ Error in auto-creating Databricks notebook: {e}")
        return {
            "status": "error",
            "error": str(e),
            "message": "Failed to auto-create Databricks notebook"
        }