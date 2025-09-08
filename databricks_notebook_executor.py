#!/usr/bin/env python3
"""
Databricks Notebook Executor
Connects to Databricks workspace and executes translated SQL files in a notebook.
"""

import os
import json
import time
import glob
from typing import List, Dict, Tuple
from databricks_cli.sdk.api_client import ApiClient
from databricks_cli.workspace.api import WorkspaceApi
from databricks_cli.clusters.api import ClusterApi
from databricks_cli.jobs.api import JobsApi
import requests
import base64

class DatabricksNotebookExecutor:
    def __init__(self, workspace_url: str, access_token: str):
        """Initialize Databricks connection."""
        self.workspace_url = workspace_url.rstrip('/')
        self.access_token = access_token
        self.api_client = ApiClient(host=workspace_url, token=access_token)
        self.workspace_api = WorkspaceApi(self.api_client)
        self.clusters_api = ClusterApi(self.api_client)
        self.jobs_api = JobsApi(self.api_client)
        
    def find_sql_files(self, translated_folder: str) -> List[Tuple[str, str]]:
        """Find all SQL files in the translated folder recursively."""
        sql_files = []
        
        print(f"🔍 Searching for SQL files in: {translated_folder}")
        
        # Search recursively for all SQL files in the translated folder
        if os.path.exists(translated_folder):
            for root, dirs, files in os.walk(translated_folder):
                for file in files:
                    if file.endswith('.sql'):
                        file_path = os.path.join(root, file)
                        model_name = os.path.splitext(file)[0]
                        # Get relative path for better display
                        rel_path = os.path.relpath(file_path, translated_folder)
                        sql_files.append((file_path, model_name))
                        print(f"   ✅ Found: {rel_path}")
        else:
            print(f"❌ Translated folder does not exist: {translated_folder}")
        
        print(f"📊 Found {len(sql_files)} SQL files to execute")
        return sql_files
    
    def remove_dbt_config(self, content: str) -> str:
        """Remove DBT config blocks from SQL content."""
        cleaned_lines = []
        in_config = False
        
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped.startswith('{{') and 'config(' in stripped:
                in_config = True
                continue
            elif in_config and stripped.endswith('}}'):
                in_config = False
                continue
            elif not in_config:
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines).strip()
    
    def create_notebook_content(self, sql_files: List[Tuple[str, str]], notebook_name: str = None, workflow_metadata: Dict = None) -> str:
        """Create Databricks notebook content as source code."""
        content_lines = ["-- Databricks notebook source"]
        content_lines.append("")
        content_lines.append("-- COMMAND ----------")
        content_lines.append("")
        content_lines.append("-- MAGIC %md")
        
        # Dynamic title based on notebook name
        title = f"# {notebook_name.replace('_', ' ').title()}" if notebook_name else "# Translated DBT Models Execution"
        content_lines.append(f"-- MAGIC {title}")
        content_lines.append(f"-- MAGIC Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        content_lines.append("-- MAGIC")
        content_lines.append(f"-- MAGIC Total models: {len(sql_files)}")
        
        # Add workflow metadata if provided
        if workflow_metadata:
            content_lines.append("-- MAGIC")
            content_lines.append("-- MAGIC ## Translation Summary")
            if 'workflow_summary' in workflow_metadata:
                summary = workflow_metadata['workflow_summary']
                content_lines.append(f"-- MAGIC - **Success Rate**: {summary.get('success_rate', 0):.1f}%")
                content_lines.append(f"-- MAGIC - **Total Tasks**: {summary.get('total_tasks', 0)}")
                content_lines.append(f"-- MAGIC - **Completed**: {summary.get('completed_tasks', 0)}")
            if 'timing' in workflow_metadata:
                duration = workflow_metadata['timing'].get('total_duration', 0)
                content_lines.append(f"-- MAGIC - **Translation Duration**: {duration:.2f} seconds")
        
        content_lines.append("")
        
        # Process each SQL file
        for i, (file_path, model_name) in enumerate(sql_files, 1):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    sql_content = f.read().strip()
                
                # Clean the SQL content - remove DBT config blocks
                sql_content = self.remove_dbt_config(sql_content)
                
                # Add markdown section
                content_lines.append("-- COMMAND ----------")
                content_lines.append("")
                content_lines.append("-- MAGIC %md")
                content_lines.append(f"-- MAGIC ## {i}. Model: {model_name}")
                content_lines.append(f"-- MAGIC Source: {file_path.replace('/Users/shrihari.gudapelly/Downloads/databricks_fin/', '')}")
                content_lines.append("")
                
                # Add SQL command
                content_lines.append("-- COMMAND ----------")
                content_lines.append("")
                content_lines.extend(sql_content.split('\n'))
                content_lines.append("")
                
            except Exception as e:
                print(f"❌ Error reading {file_path}: {e}")
                continue
        
        return '\n'.join(content_lines)
    
    def upload_notebook(self, notebook_content: str, notebook_path: str) -> bool:
        """Upload notebook to Databricks workspace."""
        try:
            # Use the REST API directly since CLI API has parameter issues
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            # Encode notebook content
            encoded_content = base64.b64encode(notebook_content.encode('utf-8')).decode('utf-8')
            
            data = {
                'path': notebook_path,
                'content': encoded_content,
                'language': 'SQL',
                'format': 'SOURCE',
                'overwrite': True
            }
            
            response = requests.post(
                f'{self.workspace_url}/api/2.0/workspace/import',
                headers=headers,
                json=data
            )
            
            if response.status_code == 200:
                print(f"✅ Notebook uploaded to: {notebook_path}")
                return True
            else:
                print(f"❌ Error uploading notebook: {response.status_code} - {response.text}")
                return False
            
        except Exception as e:
            print(f"❌ Error uploading notebook: {e}")
            return False
    
    def get_active_cluster(self) -> str:
        """Get an active cluster ID or start one."""
        try:
            clusters = self.clusters_api.list_clusters()
            
            # Look for running clusters
            for cluster in clusters.get('clusters', []):
                if cluster.get('state') == 'RUNNING':
                    print(f"✅ Found running cluster: {cluster.get('cluster_name')} ({cluster.get('cluster_id')})")
                    return cluster.get('cluster_id')
            
            # Look for terminated clusters that can be restarted
            for cluster in clusters.get('clusters', []):
                if cluster.get('state') == 'TERMINATED':
                    cluster_id = cluster.get('cluster_id')
                    print(f"🔄 Starting terminated cluster: {cluster.get('cluster_name')} ({cluster_id})")
                    
                    # Start the cluster
                    self.clusters_api.start_cluster(cluster_id)
                    
                    # Wait for cluster to start (with timeout)
                    max_wait = 300  # 5 minutes
                    wait_time = 0
                    while wait_time < max_wait:
                        cluster_info = self.clusters_api.get_cluster(cluster_id)
                        state = cluster_info.get('state')
                        
                        if state == 'RUNNING':
                            print(f"✅ Cluster started successfully")
                            return cluster_id
                        elif state in ['TERMINATING', 'ERROR']:
                            print(f"❌ Cluster failed to start: {state}")
                            break
                        
                        print(f"⏳ Waiting for cluster to start... ({state})")
                        time.sleep(30)
                        wait_time += 30
            
            # If no clusters exist, create a simple SQL warehouse cluster
            print("🆕 Creating new SQL warehouse cluster...")
            cluster_config = {
                "cluster_name": "sql-execution-cluster",
                "spark_version": "13.3.x-scala2.12",
                "node_type_id": "i3.xlarge",
                "num_workers": 1,
                "autotermination_minutes": 30
            }
            
            cluster_id = self.clusters_api.create_cluster(**cluster_config)
            print(f"✅ Created new cluster: {cluster_id}")
            return cluster_id
            
        except Exception as e:
            print(f"❌ Error getting cluster: {e}")
            # Return None but don't fail - we can still show the notebook was uploaded
            return None
    
    def execute_notebook(self, notebook_path: str, cluster_id: str) -> Dict[str, any]:
        """Execute the notebook and return results."""
        try:
            # Create a job to run the notebook
            job_config = {
                "name": f"Translated_Models_Execution_{int(time.time())}",
                "new_cluster": {
                    "spark_version": "13.3.x-scala2.12",
                    "node_type_id": "i3.xlarge",
                    "num_workers": 1
                },
                "notebook_task": {
                    "notebook_path": notebook_path
                },
                "timeout_seconds": 3600  # 1 hour timeout
            }
            
            # Create and run job
            job_id = self.jobs_api.create_job(**job_config)['job_id']
            print(f"📋 Created job: {job_id}")
            
            run_id = self.jobs_api.run_now(job_id)['run_id']
            print(f"🚀 Started run: {run_id}")
            
            # Monitor job execution
            max_wait = 3600  # 1 hour
            wait_time = 0
            
            while wait_time < max_wait:
                run_info = self.jobs_api.get_run(run_id)
                state = run_info['state']['life_cycle_state']
                
                if state == 'TERMINATED':
                    result_state = run_info['state']['result_state']
                    if result_state == 'SUCCESS':
                        print("✅ Notebook execution completed successfully")
                        return {"status": "success", "run_id": run_id, "job_id": job_id}
                    else:
                        print(f"❌ Notebook execution failed: {result_state}")
                        return {"status": "failed", "run_id": run_id, "job_id": job_id, "error": result_state}
                
                elif state in ['BLOCKED', 'SKIPPED']:
                    print(f"❌ Notebook execution {state.lower()}")
                    return {"status": state.lower(), "run_id": run_id, "job_id": job_id}
                
                time.sleep(30)
                wait_time += 30
                print(f"⏳ Execution in progress... ({wait_time}s) - State: {state}")
            
            print("⏰ Execution timeout reached")
            return {"status": "timeout", "run_id": run_id, "job_id": job_id}
            
        except Exception as e:
            print(f"❌ Error executing notebook: {e}")
            return {"status": "error", "error": str(e)}
    
    def run_translation_execution(self, translated_folder: str) -> Dict[str, any]:
        """Main method to execute all translated SQL files."""
        print("🚀 Starting Databricks notebook execution...")
        print(f"📁 Translated folder: {translated_folder}")
        print(f"🔗 Workspace: {self.workspace_url}")
        
        # Step 1: Find SQL files
        sql_files = self.find_sql_files(translated_folder)
        if not sql_files:
            return {"status": "error", "message": "No SQL files found"}
        
        # Step 2: Create notebook content
        print("📝 Creating notebook content...")
        notebook_content = self.create_notebook_content(sql_files)
        # Get username from workspace - use a simpler path that should exist
        notebook_path = "/Shared/translated_models_execution"
        print(f"📤 Uploading notebook to: {notebook_path}")
        
        if not self.upload_notebook(notebook_content, notebook_path):
            return {"status": "error", "message": "Failed to upload notebook"}
        
        # Step 4: Get cluster
        print("🔍 Finding suitable cluster...")
        cluster_id = self.get_active_cluster()
        if not cluster_id:
            return {
                "status": "success", 
                "message": "Notebook uploaded successfully. Please manually execute in Databricks workspace.",
                "notebook_path": notebook_path,
                "sql_files_count": len(sql_files),
                "workspace_url": self.workspace_url
            }
        
        # Step 5: Execute notebook
        print("▶️ Executing notebook...")
        result = self.execute_notebook(notebook_path, cluster_id)
        
        return {
            **result,
            "notebook_path": notebook_path,
            "sql_files_count": len(sql_files),
            "workspace_url": self.workspace_url
        }

    def run_translation_execution_enhanced(self, translated_folder: str, notebook_name: str, workflow_metadata: Dict = None) -> Dict[str, any]:
        """Enhanced method to execute all translated SQL files with dynamic naming and metadata."""
        print("🚀 Starting enhanced Databricks notebook execution...")
        print(f"📁 Translated folder: {translated_folder}")
        print(f"📝 Notebook name: {notebook_name}")
        print(f"🔗 Workspace: {self.workspace_url}")
        
        # Step 1: Find SQL files
        sql_files = self.find_sql_files(translated_folder)
        if not sql_files:
            return {"status": "error", "message": "No SQL files found"}
        
        # Step 2: Create enhanced notebook content with metadata
        print("📝 Creating enhanced notebook content...")
        notebook_content = self.create_notebook_content(sql_files, notebook_name, workflow_metadata)
        
        # Dynamic notebook path with timestamp
        notebook_path = f"/Shared/{notebook_name}"
        print(f"📤 Uploading notebook to: {notebook_path}")
        
        if not self.upload_notebook(notebook_content, notebook_path):
            return {"status": "error", "message": "Failed to upload notebook"}
        
        # Return success with enhanced information
        return {
            "status": "success",
            "message": f"Enhanced notebook '{notebook_name}' created successfully",
            "notebook_path": notebook_path,
            "notebook_name": notebook_name,
            "sql_files_count": len(sql_files),
            "workspace_url": self.workspace_url,
            "workflow_metadata": workflow_metadata is not None,
            "notebook_url": f"{self.workspace_url}/#notebook{notebook_path}"
        }
    
    def check_notebook_status(self, notebook_path: str) -> Dict[str, any]:
        """Check if a notebook exists in Databricks workspace."""
        try:
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(
                f'{self.workspace_url}/api/2.0/workspace/get-status',
                headers=headers,
                params={'path': notebook_path}
            )
            
            if response.status_code == 200:
                notebook_info = response.json()
                return {
                    "exists": True,
                    "path": notebook_path,
                    "object_type": notebook_info.get("object_type"),
                    "language": notebook_info.get("language"),
                    "created_at": notebook_info.get("created_at"),
                    "modified_at": notebook_info.get("modified_at"),
                    "notebook_url": f"{self.workspace_url}/#notebook{notebook_path}"
                }
            elif response.status_code == 404:
                return {
                    "exists": False,
                    "path": notebook_path,
                    "message": "Notebook not found in workspace"
                }
            else:
                return {
                    "exists": False,
                    "error": f"API error: {response.status_code} - {response.text}"
                }
                
        except Exception as e:
            return {
                "exists": False,
                "error": str(e)
            }


def main():
    """Main execution function."""
    # Load environment variables from .env file
    from dotenv import load_dotenv
    load_dotenv()
    
    # Configuration
    WORKSPACE_URL = "https://dbc-f72c8379-23b9.cloud.databricks.com"
    ACCESS_TOKEN = os.getenv("DATABRICKS_TOKEN")  # Set this environment variable
    # Use command line argument or default to current directory + latest_project
    if len(sys.argv) > 2:
        TRANSLATED_FOLDER = sys.argv[2]
    else:
        TRANSLATED_FOLDER = os.path.join(os.path.dirname(__file__), "latest_project")
    
    if not ACCESS_TOKEN:
        print("❌ Error: DATABRICKS_TOKEN environment variable not set")
        print("Please set your Databricks Personal Access Token:")
        print("export DATABRICKS_TOKEN='your_token_here'")
        print("Or add it to your .env file: DATABRICKS_TOKEN=your_token_here")
        return
    
    # Initialize executor
    executor = DatabricksNotebookExecutor(WORKSPACE_URL, ACCESS_TOKEN)
    
    # Run execution
    result = executor.run_translation_execution(TRANSLATED_FOLDER)
    
    # Print results
    print("\n" + "="*50)
    print("📊 EXECUTION SUMMARY")
    print("="*50)
    print(f"Status: {result['status']}")
    
    if result['status'] == 'success':
        if 'executed_queries' in result:
            print(f"✅ Successfully executed {result['executed_queries']} queries")
        else:
            print(f"✅ Notebook uploaded with {result.get('sql_files_count', 0)} SQL files")
        print(f"🔗 Notebook: {result['notebook_path']}")
        print(f"🔗 Workspace: {result.get('workspace_url', WORKSPACE_URL)}")
        if 'message' in result:
            print(f"📝 Note: {result['message']}")
    else:
        print(f"❌ Execution failed: {result.get('error', 'Unknown error')}")
    


if __name__ == "__main__":
    main()
