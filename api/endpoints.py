from fastapi import APIRouter, HTTPException, Response, Depends
from fastapi.responses import FileResponse
import os
import shutil
import zipfile
import tempfile
import requests
from typing import Dict

router = APIRouter()

# We'll use dependency injection instead of direct import
# The jobs dictionary will be passed as a dependency

def get_jobs():
    """Dependency to get the jobs dictionary."""
    # This will be injected from the main app
    from main import jobs
    return jobs

@router.get("/download/{job_id}")
async def download_translated_project(job_id: str, jobs: Dict = Depends(get_jobs)):
    """Download the translated project as a zip file from temporary storage."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job is not completed. Current status: {job['status']}")
    
    # Get the output directory from the job result
    output_dir = job["result"]["output_dir"]
    if not os.path.exists(output_dir):
        raise HTTPException(status_code=404, detail="Translated project no longer available (temporary files may have been cleaned up)")
    
    # Create a temporary zip file
    temp_zip = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    temp_zip.close()
    
    try:
        with zipfile.ZipFile(temp_zip.name, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    zipf.write(file_path, os.path.relpath(file_path, os.path.dirname(output_dir)))
        
        # Return the zip file and schedule cleanup
        return FileResponse(
            temp_zip.name, 
            media_type="application/zip", 
            filename=f"translated_project_{job_id}.zip",
            background=lambda: os.unlink(temp_zip.name) if os.path.exists(temp_zip.name) else None
        )
    except Exception as e:
        # Cleanup on error
        if os.path.exists(temp_zip.name):
            os.unlink(temp_zip.name)
        raise HTTPException(status_code=500, detail=f"Error creating zip file: {str(e)}")

@router.get("/lineage/{job_id}")
async def view_lineage_graph(job_id: str, jobs: Dict = Depends(get_jobs)):
    """View the lineage graph of the translated project from temporary storage."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job is not completed. Current status: {job['status']}")
    
    # Get the lineage graph path from the job result
    lineage_graph_path = job["result"].get("lineage_graph")
    if not lineage_graph_path or not os.path.exists(lineage_graph_path):
        raise HTTPException(status_code=404, detail="Lineage graph no longer available (temporary files may have been cleaned up)")
    
    return FileResponse(lineage_graph_path, media_type="text/html")

@router.get("/notebook-status/{job_id}")
async def check_databricks_notebook_status(job_id: str, jobs: Dict = Depends(get_jobs)):
    """Check the status of the Databricks notebook creation and execution."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    # Basic job status
    response = {
        "job_id": job_id,
        "translation_status": job["status"],
        "databricks_notebook": None
    }
    
    # Check if Databricks notebook was created (even if job is still processing)
    databricks_info = job.get("databricks_notebook")
    if databricks_info:
        # Notebook exists, return its status regardless of job completion status
        pass
    elif job["status"] != "completed":
        response["message"] = f"Translation job is {job['status']}. Notebook will be created after translation completes."
        return response
    
    # At this point, databricks_info should exist (checked above)
    if not databricks_info:
        response["message"] = "No Databricks notebook was created for this job"
        return response
    
    # Get notebook details
    notebook_status = {
        "notebook_created": databricks_info.get("status") == "success",
        "notebook_path": databricks_info.get("notebook_path"),
        "notebook_name": databricks_info.get("notebook_name"),
        "workspace_url": databricks_info.get("workspace_url"),
        "sql_files_count": databricks_info.get("sql_files_count", 0),
        "creation_message": databricks_info.get("message")
    }
    
    # If we have job/run IDs, check execution status
    if databricks_info.get("job_id") and databricks_info.get("run_id"):
        try:
            # Check execution status via Databricks API
            workspace_url = databricks_info.get("workspace_url")
            access_token = os.getenv("DATABRICKS_TOKEN")
            
            if workspace_url and access_token:
                headers = {'Authorization': f'Bearer {access_token}'}
                run_id = databricks_info.get("run_id")
                
                response_api = requests.get(
                    f'{workspace_url}/api/2.1/jobs/runs/get?run_id={run_id}',
                    headers=headers
                )
                
                if response_api.status_code == 200:
                    run_data = response_api.json()
                    notebook_status["execution_status"] = run_data.get("state", {}).get("life_cycle_state")
                    notebook_status["execution_result"] = run_data.get("state", {}).get("result_state")
                    notebook_status["run_page_url"] = run_data.get("run_page_url")
                else:
                    notebook_status["execution_status"] = "unknown"
                    notebook_status["execution_error"] = "Could not fetch execution status"
            else:
                notebook_status["execution_status"] = "unknown"
                notebook_status["execution_error"] = "Missing Databricks credentials"
                
        except Exception as e:
            notebook_status["execution_status"] = "error"
            notebook_status["execution_error"] = str(e)
    else:
        # Check if notebook exists in workspace even without execution
        if databricks_info.get("notebook_path"):
            try:
                from databricks_notebook_executor import DatabricksNotebookExecutor
                workspace_url = databricks_info.get("workspace_url")
                access_token = os.getenv("DATABRICKS_TOKEN")
                
                if workspace_url and access_token:
                    executor = DatabricksNotebookExecutor(workspace_url, access_token)
                    notebook_check = executor.check_notebook_status(databricks_info["notebook_path"])
                    notebook_status["notebook_exists_in_workspace"] = notebook_check.get("exists", False)
                    if notebook_check.get("notebook_url"):
                        notebook_status["notebook_url"] = notebook_check["notebook_url"]
            except Exception as e:
                notebook_status["notebook_check_error"] = str(e)
    
    response["databricks_notebook"] = notebook_status
    response["message"] = "Databricks notebook status retrieved successfully"
    
    return response

@router.get("/list-folders")
async def list_repository_folders(git_repo_url: str, branch_name: str = "main", git_username: str = None, git_token: str = None):
    """List available folders in a GitHub repository to help users choose which folder to translate."""
    temp_dir = None
    try:
        import git
        
        temp_dir = tempfile.mkdtemp(prefix="repo_scan_")
        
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
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing folders: {str(e)}")
    finally:
        # Always cleanup temp directory
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)

@router.post("/cleanup/{job_id}")
async def cleanup_job_files(job_id: str, jobs: Dict = Depends(get_jobs)):
    """Manually cleanup temporary files for a completed job."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    temp_dir = job.get("temp_dir")
    
    if not temp_dir:
        return {"message": "No temporary files to cleanup for this job"}
    
    if os.path.exists(temp_dir):
        try:
            shutil.rmtree(temp_dir)
            job["temp_dir"] = None  # Mark as cleaned up
            return {"message": f"Successfully cleaned up temporary files for job {job_id}"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error cleaning up files: {str(e)}")
    else:
        return {"message": "Temporary files already cleaned up or do not exist"}

@router.get("/system/status")
async def get_system_status(jobs: Dict = Depends(get_jobs)):
    """Get overall system status including temp file usage."""
    total_jobs = len(jobs)
    active_temp_dirs = sum(1 for job in jobs.values() if job.get("temp_dir") and os.path.exists(job.get("temp_dir", "")))
    
    status_counts = {}
    for job in jobs.values():
        status = job.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
    
    # Calculate temp directory sizes
    temp_size_mb = 0
    for job in jobs.values():
        temp_dir = job.get("temp_dir")
        if temp_dir and os.path.exists(temp_dir):
            try:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        temp_size_mb += os.path.getsize(os.path.join(root, file))
            except:
                pass
    temp_size_mb = temp_size_mb / (1024 * 1024)  # Convert to MB
    
    return {
        "total_jobs": total_jobs,
        "job_status_counts": status_counts,
        "active_temp_directories": active_temp_dirs,
        "temp_storage_size_mb": round(temp_size_mb, 2),
        "system_mode": "dynamic_temporary_storage",
        "message": "System is running in dynamic mode - no persistent local storage"
    }