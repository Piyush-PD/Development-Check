import os
import shutil
import tempfile
import threading
import time
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks
from agents.model_generator import ModelGeneratorAgent
from agents.dialect_translator import DialectTranslatorAgent
from agents.artifact_parser import ArtifactParserAgent
from agents.code_crawler import CodeCrawlerAgent
from agents.lineage_visualizer import LineageVisualizerAgent
from agents.table_lineage_analyzer import TableLineageAnalyzer
from pydantic import BaseModel
from workflow import create_workflow, run_workflow
from api.endpoints import router as api_router
from utils.pdf_ingest import extract_pdf_text

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(title="Universal DBT Project Translator", 
              description="A system to translate DBT projects between any source and target platforms")

# Include API router
app.include_router(api_router, prefix="/api")

# Define request models
class TranslationRequest(BaseModel):
    git_repo_url: str
    branch_name: str = "main"
    git_username: str = None
    git_token: str = None
    output_dir: str = None  # Will be dynamically created as temp directory
    target_folder: str = None  # Specific folder within the repo to translate
    source_platform: str  # e.g., "redshift", "snowflake", "bigquery", "postgres"
    target_platform: str  # e.g., "databricks", "snowflake", "bigquery", "redshift"
    translation_config: dict = {}  # Platform-specific configuration options

class TranslationResponse(BaseModel):
    job_id: str
    status: str
    message: str

def cleanup_old_temp_files():
    """Background task to cleanup old temporary files."""
    while True:
        try:
            current_time = time.time()
            for job_id, job_data in list(jobs.items()):
                # Cleanup temp files older than 1 hour for completed jobs
                if (job_data.get("status") in ["completed", "failed"] and 
                    job_data.get("temp_dir") and 
                    os.path.exists(job_data["temp_dir"])):
                    
                    # Check if temp dir is older than 1 hour
                    temp_dir_age = current_time - os.path.getctime(job_data["temp_dir"])
                    if temp_dir_age > 3600:  # 1 hour
                        try:
                            shutil.rmtree(job_data["temp_dir"], ignore_errors=True)
                            job_data["temp_dir"] = None
                            print(f"🧹 Cleaned up old temp files for job {job_id}")
                        except Exception as e:
                            print(f"⚠️ Error cleaning up temp files for job {job_id}: {e}")
            
            # Sleep for 10 minutes before next cleanup
            time.sleep(600)
        except Exception as e:
            print(f"⚠️ Error in cleanup task: {e}")
            time.sleep(600)

@app.on_event("startup")
async def startup_diagnostics():
    """Log diagnostics to confirm Unstructured and PDF context ingestion are available."""
    print("🔎 Startup diagnostics: checking Unstructured + PDF context...")
    # Check Unstructured availability
    try:
        import unstructured  # noqa: F401
        print("✅ Unstructured installed")
    except Exception as e:
        print(f"⚠️ Unstructured not available: {e}")

    # Check PDF presence and attempt a small extraction
    try:
        project_root = os.path.abspath(os.path.dirname(__file__))
        pdf_path = os.path.join(project_root, "771846648-dbt-Notes.pdf")
        if os.path.exists(pdf_path):
            snippet = extract_pdf_text(pdf_path, max_chars=200)
            if snippet:
                print("📚 PDF found and parsed successfully (showing first 100 chars):")
                print(snippet[:100].replace("\n", " ") + ("..." if len(snippet) > 100 else ""))
            else:
                print("⚠️ PDF found but extraction returned empty content")
        else:
            print("ℹ️ PDF not found at startup. Expected at:", pdf_path)
    except Exception as e:
        print("⚠️ Error during PDF extraction test:", str(e))
    
    # Start background cleanup task
    cleanup_thread = threading.Thread(target=cleanup_old_temp_files, daemon=True)
    cleanup_thread.start()
    print("🧹 Started background cleanup task for temporary files")

# Store jobs in memory (in production, use a proper database)
# Enhanced to track temp directories and Databricks notebooks
jobs = {}

@app.post("/translate", response_model=TranslationResponse)
async def translate_project(request: TranslationRequest, background_tasks: BackgroundTasks):
    # Validate platform combinations
    supported_platforms = ["redshift", "snowflake", "bigquery", "postgres", "databricks", "mysql", "sqlserver"]
    
    if request.source_platform.lower() not in supported_platforms:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported source platform: {request.source_platform}. Supported platforms: {supported_platforms}"
        )
    
    if request.target_platform.lower() not in supported_platforms:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported target platform: {request.target_platform}. Supported platforms: {supported_platforms}"
        )
    
    if request.source_platform.lower() == request.target_platform.lower():
        raise HTTPException(
            status_code=400, 
            detail="Source and target platforms must be different"
        )
    
    # Generate a unique job ID with better uniqueness
    import uuid
    job_id = f"job_{uuid.uuid4().hex[:8]}"
    
    # Store job information with temp directory tracking
    jobs[job_id] = {
        "status": "queued", 
        "request": request.dict(),
        "temp_dir": None,
        "databricks_notebook": None
    }
    
    # Run the workflow in the background
    background_tasks.add_task(
        process_translation_job,
        job_id=job_id,
        request=request
    )
    
    return TranslationResponse(
        job_id=job_id,
        status="queued",
        message=f"Translation job from {request.source_platform} to {request.target_platform} has been queued and will start processing shortly."
    )

async def process_translation_job(job_id: str, request: TranslationRequest):
    import asyncio
    import concurrent.futures
    
    try:
        # Update job status
        jobs[job_id]["status"] = "processing"
        
        # Initialize workflow state tracking
        jobs[job_id]["workflow_state"] = None
        jobs[job_id]["current_agent"] = "code_crawler"  # Default starting agent
        jobs[job_id]["agent_progress"] = {}
        
        # Run the workflow in a separate thread to avoid blocking
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            result = await loop.run_in_executor(
                executor,
                _run_workflow_sync_with_tracking,
                request,
                job_id
            )
        
        # Update job with results and track temp directory
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["result"] = result
        jobs[job_id]["temp_dir"] = result.get("temp_dir")
        jobs[job_id]["databricks_notebook"] = result.get("databricks_notebook")
    except Exception as e:
        # Handle errors and cleanup temp directory if exists
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)
        # Cleanup temp directory on failure
        if jobs[job_id].get("temp_dir") and os.path.exists(jobs[job_id]["temp_dir"]):
            import shutil
            shutil.rmtree(jobs[job_id]["temp_dir"], ignore_errors=True)

def _run_workflow_sync_with_tracking(request: TranslationRequest, job_id: str):
    """Synchronous wrapper for workflow execution with agent tracking."""
    workflow = create_workflow()
    
    # Create a custom workflow runner that tracks agent progress
    def track_agent_progress(agent_name, status, task_info=None):
        """Callback to track agent progress"""
        if job_id in jobs:
            jobs[job_id]["current_agent"] = agent_name
            jobs[job_id]["agent_progress"][agent_name] = {
                "status": status,
                "timestamp": time.time(),
                "task_info": task_info
            }
            print(f"🔄 Agent tracking: {agent_name} - {status}")
    
    # Add tracking to workflow
    workflow.set_progress_callback(track_agent_progress)
    
    return run_workflow(
        workflow=workflow,
        git_repo_url=request.git_repo_url,
        branch_name=request.branch_name,
        git_username=request.git_username,
        git_token=request.git_token,
        output_dir=None,  # Always use temp directory, ignore request.output_dir
        source_platform=request.source_platform,
        target_platform=request.target_platform,
        translation_config=request.translation_config,
        target_folder=request.target_folder
    )

def _run_workflow_sync(request: TranslationRequest):
    """Synchronous wrapper for workflow execution."""
    workflow = create_workflow()
    return run_workflow(
        workflow=workflow,
        git_repo_url=request.git_repo_url,
        branch_name=request.branch_name,
        git_username=request.git_username,
        git_token=request.git_token,
        output_dir=None,  # Always use temp directory, ignore request.output_dir
        source_platform=request.source_platform,
        target_platform=request.target_platform,
        translation_config=request.translation_config,
        target_folder=request.target_folder
    )

@app.get("/job/{job_id}", response_model=dict)
async def get_job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job_data = jobs[job_id].copy()
    
    # Add additional metadata for better status tracking
    if job_data["status"] == "queued":
        job_data["message"] = "Job is queued and waiting to start processing"
    elif job_data["status"] == "processing":
        job_data["message"] = "Job is currently being processed"
    elif job_data["status"] == "completed":
        job_data["message"] = "Job completed successfully"
        # Add Databricks notebook status if available
        if job_data.get("databricks_notebook"):
            notebook_info = job_data["databricks_notebook"]
            if notebook_info.get("status") == "success":
                job_data["message"] += f" - Databricks notebook created at {notebook_info.get('notebook_path')}"
    elif job_data["status"] == "failed":
        job_data["message"] = f"Job failed with error: {job_data.get('error', 'Unknown error')}"
    
    # Add temp directory status
    job_data["using_temp_storage"] = job_data.get("temp_dir") is not None
    
    return job_data

@app.get("/platforms")
async def get_supported_platforms():
    """Get list of supported platforms and their capabilities."""
    return {
        "supported_platforms": [
            {
                "name": "redshift",
                "type": "data_warehouse",
                "vendor": "aws",
                "features": ["columnar_storage", "massively_parallel", "sql_compliance"]
            },
            {
                "name": "snowflake",
                "type": "data_warehouse",
                "vendor": "snowflake",
                "features": ["multi_cloud", "auto_scaling", "time_travel", "zero_copy_cloning"]
            },
            {
                "name": "bigquery",
                "type": "data_warehouse",
                "vendor": "google",
                "features": ["serverless", "ml_integration", "geospatial", "cost_optimization"]
            },
            {
                "name": "databricks",
                "type": "lakehouse",
                "vendor": "databricks",
                "features": ["delta_lake", "ml_runtime", "unified_analytics", "sql_warehouse"]
            },
            {
                "name": "postgres",
                "type": "database",
                "vendor": "open_source",
                "features": ["acid_compliance", "extensibility", "json_support", "full_text_search"]
            },
            {
                "name": "mysql",
                "type": "database",
                "vendor": "oracle",
                "features": ["acid_compliance", "replication", "partitioning", "stored_procedures"]
            },
            {
                "name": "sqlserver",
                "type": "database",
                "vendor": "microsoft",
                "features": ["acid_compliance", "clustering", "mirroring", "always_on"]
            }
        ]
    }

@app.get("/list-folders")
async def list_repository_folders(git_repo_url: str, branch_name: str = "main", git_username: str = None, git_token: str = None):
    """List available folders in a GitHub repository to help users choose which folder to translate."""
    try:
        import tempfile
        import git
        
        temp_dir = tempfile.mkdtemp()
        
        try:
            # Clone the repository
            if git_username and git_token:
                auth_url = git_repo_url.replace(
                    "https://", 
                    f"https://{git_username}:{git_token}@"
                )
                repo = git.Repo.clone_from(auth_url, temp_dir, branch=branch_name)
            else:
                repo = git.Repo.clone_from(git_repo_url, temp_dir, branch=branch_name)
            
            # List top-level directories
            folders = []
            for item in os.listdir(temp_dir):
                item_path = os.path.join(temp_dir, item)
                if os.path.isdir(item_path):
                    folder_info = {"name": item, "path": item, "type": "directory"}
                    
                    # Show subfolders for common DBT directories
                    if item in ["models", "macros", "tests", "seeds", "snapshots", "analyses"]:
                        try:
                            subfolders = []
                            for subitem in os.listdir(item_path):
                                subitem_path = os.path.join(item_path, subitem)
                                if os.path.isdir(subitem_path):
                                    subfolders.append({
                                        "name": subitem,
                                        "path": f"{item}/{subitem}",
                                        "type": "subdirectory"
                                    })
                            folder_info["subfolders"] = subfolders
                        except Exception as e:
                            folder_info["error"] = str(e)
                    
                    folders.append(folder_info)
            
            return {
                "repository": git_repo_url,
                "branch": branch_name,
                "folders": folders,
                "message": "Use the 'path' field from any folder or subfolder as the target_folder parameter in your translation request"
            }
            
        finally:
            # Clean up
            import shutil
            shutil.rmtree(temp_dir)
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing folders: {str(e)}")

@app.get("/jobs")
async def list_all_jobs():
    """List all jobs for debugging purposes."""
    return {
        "total_jobs": len(jobs),
        "job_ids": list(jobs.keys()),
        "jobs_summary": {
            job_id: {
                "status": job_data.get("status"),
                "has_databricks_notebook": job_data.get("databricks_notebook") is not None,
                "temp_dir_exists": job_data.get("temp_dir") and os.path.exists(job_data.get("temp_dir", ""))
            }
            for job_id, job_data in jobs.items()
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint for Docker."""
    import time
    return {"status": "healthy", "timestamp": time.time()}

@app.get("/api/agents/{job_id}")
async def get_agent_status(job_id: str):
    """Get agent list and currently working agent for a specific job."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job_data = jobs[job_id]
    
    # Define all available agents
    all_agents = [
        {
            "name": "code_crawler",
            "display_name": "Code Crawler",
            "description": "Repository cloning, project structure analysis, file discovery",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "artifact_parser", 
            "display_name": "Artifact Parser",
            "description": "DBT artifact parsing, dependency mapping, manifest analysis",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "sql_analyzer",
            "display_name": "SQL Analyzer", 
            "description": "SQL parsing, business logic analysis, structure extraction",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "macro_resolver",
            "display_name": "Macro Resolver",
            "description": "Jinja templating, macro resolution, variable substitution",
            "status": "available", 
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "dialect_translator",
            "display_name": "Dialect Translator",
            "description": "SQL translation, platform conversion, syntax adaptation",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "sql_linter",
            "display_name": "SQL Linter",
            "description": "SQL validation, syntax checking, best practice enforcement",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "model_optimizer",
            "display_name": "Model Optimizer",
            "description": "Performance optimization, platform-specific tuning, query enhancement",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "model_generator",
            "display_name": "Model Generator",
            "description": "Project assembly, file generation, structure creation",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "schema_validator",
            "display_name": "Schema Validator",
            "description": "Schema validation, constraint checking, compatibility verification",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "lineage_visualizer",
            "display_name": "Lineage Visualizer",
            "description": "Lineage mapping, dependency visualization, graph generation",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "table_lineage_agent",
            "display_name": "Table Lineage Agent",
            "description": "Table lineage analysis, source table detection, dependency mapping",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        },
        {
            "name": "translation_tracker",
            "display_name": "Translation Tracker",
            "description": "Translation tracking, SQL comparison, documentation generation",
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0
        }
    ]
    
    # Get current working agent based on job tracking data
    current_working_agent = job_data.get("current_agent", None)
    agent_progress = job_data.get("agent_progress", {})
    
    # Update agent status based on actual progress data
    for agent in all_agents:
        agent_name = agent["name"]
        if agent_name in agent_progress:
            progress_data = agent_progress[agent_name]
            agent["status"] = "busy" if progress_data["status"] in ["started"] else "available"
            agent["current_task"] = progress_data.get("task_info", {}).get("task_name")
            agent["last_update"] = progress_data.get("timestamp")
            
            # Add task-specific information
            if "task_info" in progress_data:
                task_info = progress_data["task_info"]
                agent["model_name"] = task_info.get("model_name")
                agent["execution_time"] = task_info.get("execution_time")
                agent["error"] = task_info.get("error")
    
    # If no current agent is set but job is processing, default to code_crawler
    if not current_working_agent and job_data["status"] == "processing":
        current_working_agent = "code_crawler"
    
    # Update agent status based on current working agent
    if current_working_agent:
        for agent in all_agents:
            if agent["name"] == current_working_agent:
                agent["status"] = "busy"
                agent["current_task"] = f"Processing job {job_id}"
                break
    
    # Get workflow summary if available
    workflow_summary = None
    if "result" in job_data and job_data["result"]:
        result = job_data["result"]
        if "workflow_report" in result:
            workflow_summary = result["workflow_report"]
    
    return {
        "job_id": job_id,
        "job_status": job_data["status"],
        "current_working_agent": current_working_agent,
        "agents": all_agents,
        "agent_progress": agent_progress,
        "workflow_summary": workflow_summary,
        "total_agents": len(all_agents),
        "busy_agents": len([a for a in all_agents if a["status"] == "busy"]),
        "available_agents": len([a for a in all_agents if a["status"] == "available"]),
        "last_updated": time.time()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)