import os
import git
import tempfile
from typing import Dict, List, Any
# Remove this import
# from langgraph.graph import Node

# Remove Node inheritance
class CodeCrawlerAgent:
    """Agent responsible for fetching source code and creating a map of the DBT project structure."""
    
    def run(self, state):
        """Execute the code crawler agent logic."""
        print(f"Starting Code Crawler for repository: {state.git_repo_url}")
        
        # Create a temporary directory for the git clone
        temp_dir = tempfile.mkdtemp()
        print(f"DEBUG: Created temp directory: {temp_dir}")
        
        try:
            # Clone the repository
            print(f"DEBUG: Attempting to clone repository...")
            if state.git_username and state.git_token:
                # Format URL with authentication
                auth_url = state.git_repo_url.replace(
                    "https://", 
                    f"https://{state.git_username}:{state.git_token}@"
                )
                print(f"DEBUG: Using authenticated URL: {auth_url}")
                repo = git.Repo.clone_from(auth_url, temp_dir, branch=state.branch_name)
            else:
                print(f"DEBUG: Using public URL: {state.git_repo_url}")
                repo = git.Repo.clone_from(state.git_repo_url, temp_dir, branch=state.branch_name)
            
            print(f"DEBUG: Repository cloned successfully to: {temp_dir}")
            print(f"DEBUG: Repository active branch: {repo.active_branch.name}")
            print(f"DEBUG: Repository working tree: {repo.working_tree_dir}")
            
            # Scan the repository for DBT project files
            project_structure = self._scan_dbt_project(temp_dir, state)
            
            # Update the state with project structure
            state.project_structure = project_structure
            state.project_root = temp_dir
            
            print(f"Code Crawler completed. Found {len(project_structure.get('models', []))} models")
            print(f"DEBUG: Final project structure keys: {list(project_structure.keys())}")
            print(f"DEBUG: Models in project_structure: {project_structure.get('models', [])}")
            return state
        except Exception as e:
            print(f"Error in Code Crawler: {str(e)}")
            print(f"DEBUG: Exception details: {type(e).__name__}: {str(e)}")
            import traceback
            print(f"DEBUG: Traceback: {traceback.format_exc()}")
            raise
    
    def _scan_dbt_project(self, project_dir: str, state) -> Dict[str, Any]:
        """Scan the DBT project directory and return its structure."""
        project_structure = {
            "models": [],
            "macros": [],
            "tests": [],
            "seeds": [],
            "snapshots": [],
            "analyses": [],
            "config_files": []
        }
        
        print(f"DEBUG: Scanning directory: {project_dir}")
        print(f"DEBUG: Directory contents: {os.listdir(project_dir)}")
        
        # Check if target_folder is specified
        target_folder = getattr(state, 'target_folder', None)
        if target_folder:
            print(f"🎯 Target folder specified: {target_folder}")
            # Validate that the target folder exists
            target_path = os.path.join(project_dir, target_folder)
            if not os.path.exists(target_path):
                print(f"❌ Target folder '{target_folder}' not found in repository")
                print(f"Available folders: {[d for d in os.listdir(project_dir) if os.path.isdir(os.path.join(project_dir, d))]}")
                raise ValueError(f"Target folder '{target_folder}' not found in repository")
            else:
                print(f"✅ Target folder '{target_folder}' found at: {target_path}")
        
        # First, try to find the actual DBT project directory
        # Look for dbt_project.yml to identify the project root
        dbt_project_path = None
        for root, dirs, files in os.walk(project_dir):
            if 'dbt_project.yml' in files:
                dbt_project_path = root
                print(f"DEBUG: Found dbt_project.yml at: {dbt_project_path}")
                break
        
        # If no dbt_project.yml found, use the original project_dir
        if dbt_project_path is None:
            dbt_project_path = project_dir
            print(f"DEBUG: No dbt_project.yml found, using: {dbt_project_path}")
        
        print(f"DEBUG: Scanning DBT project at: {dbt_project_path}")
        
        # If target_folder is specified, adjust the scanning path
        scan_path = dbt_project_path
        if target_folder:
            scan_path = os.path.join(dbt_project_path, target_folder)
            print(f"🔍 Scanning only within target folder: {scan_path}")
        
        # Look for models directory specifically
        models_dir = os.path.join(scan_path, "models") if target_folder else os.path.join(dbt_project_path, "models")
        if os.path.exists(models_dir):
            print(f"DEBUG: Found models directory at: {models_dir}")
            print(f"DEBUG: Models directory contents: {os.listdir(models_dir)}")
            
            # Scan models directory recursively
            for root, dirs, files in os.walk(models_dir):
                for file in files:
                    if file.endswith('.sql'):
                        file_path = os.path.abspath(os.path.join(root, file))
                        # Calculate relative path from the project root
                        try:
                            rel_path = os.path.relpath(file_path, dbt_project_path)
                        except ValueError:
                            # Fallback: use the path relative to models directory
                            rel_path = os.path.relpath(file_path, models_dir)
                            rel_path = os.path.join("models", rel_path)
                        
                        print(f"DEBUG: Found SQL file: {file_path}")
                        print(f"DEBUG: Relative path: {rel_path}")
                        print(f"DEBUG: Project path: {dbt_project_path}")
                        
                        project_structure["models"].append({
                            "path": rel_path,
                            "full_path": file_path,
                            "name": os.path.splitext(file)[0]
                        })
        else:
            print(f"DEBUG: No models directory found at: {models_dir}")
            # Fallback: scan the specified path for SQL files
            print(f"DEBUG: Falling back to scanning {scan_path} for SQL files")
            for root, dirs, files in os.walk(scan_path):
                for file in files:
                    if file.endswith('.sql'):
                        file_path = os.path.abspath(os.path.join(root, file))
                        try:
                            rel_path = os.path.relpath(file_path, dbt_project_path)
                        except ValueError:
                            # Fallback: use absolute path
                            rel_path = file_path
                        
                        print(f"DEBUG: Found SQL file (fallback): {file_path}")
                        print(f"DEBUG: Relative path: {rel_path}")
                        
                        project_structure["models"].append({
                            "path": rel_path,
                            "full_path": file_path,
                            "name": os.path.splitext(file)[0]
                        })
        
        # Scan for other file types within the target folder
        for root, dirs, files in os.walk(scan_path):
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, dbt_project_path)
                
                # Skip hidden files and directories
                if any(part.startswith('.') for part in rel_path.split(os.sep)):
                    continue
                
                # Categorize files based on extension and path
                if file.endswith('.sql'):
                    # Skip models as they're already processed above
                    if 'models' not in rel_path:
                        if 'macros' in rel_path:
                            project_structure["macros"].append({
                                "path": rel_path,
                                "full_path": file_path,
                                "name": os.path.splitext(file)[0]
                            })
                        elif 'tests' in rel_path:
                            project_structure["tests"].append({
                                "path": rel_path,
                                "full_path": file_path,
                                "name": os.path.splitext(file)[0]
                            })
                        elif 'snapshots' in rel_path:
                            project_structure["snapshots"].append({
                                "path": rel_path,
                                "full_path": file_path,
                                "name": os.path.splitext(file)[0]
                            })
                        elif 'analyses' in rel_path:
                            project_structure["analyses"].append({
                                "path": rel_path,
                                "full_path": file_path,
                                "name": os.path.splitext(file)[0]
                            })
                elif file.endswith('.yml') or file.endswith('.yaml'):
                    project_structure["config_files"].append({
                        "path": rel_path,
                        "full_path": file_path,
                        "name": os.path.splitext(file)[0]
                    })
                elif file.endswith('.csv') and 'seeds' in rel_path:
                    project_structure["seeds"].append({
                        "path": rel_path,
                        "full_path": file_path,
                        "name": os.path.splitext(file)[0]
                    })
        
        print(f"DEBUG: Final project structure: {project_structure}")
        print(f"DEBUG: Models found: {len(project_structure['models'])}")
        for model in project_structure['models']:
            print(f"DEBUG: Model: {model['name']} at {model['path']}")
        
        return project_structure