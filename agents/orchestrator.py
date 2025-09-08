"""
Orchestrator Agent for Universal DBT Translation

This agent coordinates and manages all other agents in the translation workflow,
providing intelligent task distribution, LLM-powered decision making, and
comprehensive workflow management.
"""

import os
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass
from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
from utils.llm_prompts import get_translation_prompt_builder
from models.state import WorkflowState
from queue import Queue

# Load environment variables
load_dotenv()

class TaskStatus(Enum):
    """Status of a task in the workflow."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"

class TaskPriority(Enum):
    """Priority levels for tasks."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class Task:
    """Represents a task to be executed by an agent."""
    id: str
    name: str
    agent_name: str
    description: str
    priority: TaskPriority
    dependencies: List[str]
    status: TaskStatus
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

class OrchestratorAgent:
    """
    Orchestrator Agent that manages all other agents in the translation workflow.
    
    Responsibilities:
    - Task planning and scheduling
    - Agent coordination and communication
    - Workflow state management
    - Error handling and recovery
    - Performance monitoring and optimization
    - LLM-powered decision making
    """
    
    def __init__(self, llm=None):
        """Initialize the Orchestrator Agent."""
        # Ensure environment variables are loaded
        load_dotenv()
        
        self.llm = llm or AzureChatOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            azure_deployment=os.getenv("AZURE_DEPLOYMENT_NAME"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION")
        )
        
        # Task management
        self.tasks: Dict[str, Task] = {}
        self.task_queue: List[str] = []
        self.completed_tasks: List[str] = []
        self.failed_tasks: List[str] = []
        
        # Agent registry
        self.agents: Dict[str, Any] = {}
        self.agent_status: Dict[str, str] = {}
        
        # Workflow state
        self.current_phase = "initialization"
        self.workflow_progress = 0.0
        self.estimated_completion = None
        
        # Performance metrics
        self.start_time = None
        self.phase_timings = {}
        
        # Progress tracking
        self.progress_callback = None
        self.current_agent = None
        
        # Concurrency controls
        self.max_workers = int(os.getenv("WORKFLOW_MAX_WORKERS", "3"))
        self.lock = threading.Lock()
        
        print(f"🎭 Orchestrator Agent initialized with LLM: {type(self.llm).__name__}")
    
    def set_progress_callback(self, callback):
        """Set a callback function to track agent progress."""
        self.progress_callback = callback
    
    def register_agent(self, agent_name: str, agent_instance: Any, capabilities: List[str]):
        """Register an agent with the orchestrator."""
        self.agents[agent_name] = {
            "instance": agent_instance,
            "capabilities": capabilities,
            "status": "available",
            "current_task": None,
            "tasks_completed": 0,
            "tasks_failed": 0,
            "avg_execution_time": 0.0
        }
        print(f"✅ Registered agent: {agent_name} with capabilities: {capabilities}")
    
    def create_workflow_plan(self, state) -> List[Task]:
        """Create an intelligent workflow plan using LLM analysis."""
        print("🧠 Creating intelligent workflow plan...")
        
        # Analyze the project structure to determine tasks
        project_analysis = self._analyze_project_complexity(state)
        
        # Generate tasks based on analysis
        tasks = []
        
        # Phase 1: Project Analysis
        tasks.append(Task(
            id="code_crawler_001",
            name="Code Repository Analysis",
            agent_name="code_crawler",
            description="Analyze and crawl the DBT project repository structure",
            priority=TaskPriority.CRITICAL,
            dependencies=[],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "analysis", "estimated_duration": 30}
        ))
        
        # Phase 2: Per-Model Processing (for each model)
        models = getattr(state, 'project_structure', {}).get('models', [])
        if not models:
            models = project_analysis.get("models", [])
        
        model_count = len(models)
        print(f"📊 Planning workflow for {model_count} models")
        
        for i, model in enumerate(models):  # Remove the [:10] limit
            model_name = model.get('name', f'model_{i+1}')
            
            # Artifact Parser for this model
            tasks.append(Task(
                id=f"artifact_parser_{i+1:03d}",
                name=f"Artifact Parsing - {model_name}",
                agent_name="artifact_parser",
                description=f"Parse and analyze artifacts for {model_name}",
                priority=TaskPriority.HIGH,
                dependencies=["code_crawler_001"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "parsing", "model_name": model_name, "estimated_duration": 30}
            ))
            
            # SQL Analysis for this model
            tasks.append(Task(
                id=f"sql_analyzer_{i+1:03d}",
                name=f"SQL Analysis - {model_name}",
                agent_name="sql_analyzer",
                description=f"Analyze SQL structure and dependencies for {model_name}",
                priority=TaskPriority.HIGH,
                dependencies=[f"artifact_parser_{i+1:03d}"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "analysis", "model_name": model_name, "estimated_duration": 45}
            ))
            
            # Macro Resolution for this model
            tasks.append(Task(
                id=f"macro_resolver_{i+1:03d}",
                name=f"Macro Resolution - {model_name}",
                agent_name="macro_resolver",
                description=f"Resolve macro dependencies for {model_name}",
                priority=TaskPriority.HIGH,
                dependencies=[f"sql_analyzer_{i+1:03d}"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "resolution", "model_name": model_name, "estimated_duration": 30}
            ))
            
            # SQL Translation for this model
            tasks.append(Task(
                id=f"dialect_translator_{i+1:03d}",
                name=f"SQL Translation - {model_name}",
                agent_name="dialect_translator",
                description=f"Translate SQL from {state.source_platform} to {state.target_platform} for {model_name}",
                priority=TaskPriority.CRITICAL,
                dependencies=[f"macro_resolver_{i+1:03d}"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "translation", "model_name": model_name, "estimated_duration": 90}
            ))
            
            # SQL Linting for this model
            tasks.append(Task(
                id=f"sql_linter_{i+1:03d}",
                name=f"SQL Linting - {model_name}",
                agent_name="sql_linter",
                description=f"Lint and validate translated SQL for {model_name}",
                priority=TaskPriority.HIGH,
                dependencies=[f"dialect_translator_{i+1:03d}"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "validation", "model_name": model_name, "estimated_duration": 30}
            ))
            
            # Model Optimization for this model
            tasks.append(Task(
                id=f"model_optimizer_{i+1:03d}",
                name=f"Model Optimization - {model_name}",
                agent_name="model_optimizer",
                description=f"Optimize translated model for {state.target_platform} performance",
                priority=TaskPriority.HIGH,
                dependencies=[f"sql_linter_{i+1:03d}"],
                status=TaskStatus.PENDING,
                created_at=time.time(),
                metadata={"phase": "optimization", "model_name": model_name, "estimated_duration": 75}
            ))
        
        # Phase 3: Final Assembly (dependencies on ALL model optimizations)
        model_optimizer_deps = [f"model_optimizer_{i+1:03d}" for i in range(model_count)]  # Remove min(model_count, 10)
        
        tasks.append(Task(
            id="dependency_optimizer_001",
            name="Dependency Optimization",
            agent_name="model_optimizer",
            description="Optimize dependencies and eliminate unused models",
            priority=TaskPriority.CRITICAL,
            dependencies=model_optimizer_deps,
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "optimization", "estimated_duration": 60}
        ))
        
        tasks.append(Task(
            id="model_generator_001",
            name="Project Generation",
            agent_name="model_generator",
            description="Generate final translated DBT project structure",
            priority=TaskPriority.CRITICAL,
            dependencies=["dependency_optimizer_001"],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "assembly", "estimated_duration": 120}
        ))
        
        tasks.append(Task(
            id="schema_validator_001",
            name="Schema Validation",
            agent_name="schema_validator",
            description="Validate all translated schemas and constraints",
            priority=TaskPriority.HIGH,
            dependencies=["model_generator_001"],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "validation", "estimated_duration": 60}
        ))
        
        tasks.append(Task(
            id="lineage_visualizer_001",
            name="Lineage Visualization",
            agent_name="lineage_visualizer",
            description="Generate data lineage visualization for translated project",
            priority=TaskPriority.MEDIUM,
            dependencies=["schema_validator_001"],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "visualization", "estimated_duration": 45}
        ))
        
        tasks.append(Task(
            id="table_lineage_agent_001",
            name="Table Lineage Analysis",
            agent_name="table_lineage_agent",
            description="Analyze source tables and generate comprehensive lineage report",
            priority=TaskPriority.HIGH,
            dependencies=["lineage_visualizer_001"],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "analysis", "estimated_duration": 30}
        ))
        
        tasks.append(Task(
            id="translation_tracker_001",
            name="Translation Tracking",
            agent_name="translation_tracker",
            description="Generate translation comparison files for all models",
            priority=TaskPriority.MEDIUM,
            dependencies=["table_lineage_agent_001"],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "documentation", "estimated_duration": 15}
        ))
        
        # Store tasks
        for task in tasks:
            self.tasks[task.id] = task
        
        # Initialize task queue
        self.task_queue = [task.id for task in tasks if not task.dependencies]
        
        print(f"📋 Created workflow plan with {len(tasks)} tasks")
        return tasks
    
    def execute_workflow(self, state) -> Dict[str, Any]:
        """Execute the complete workflow using the orchestrator with parallelism."""
        print("🚀 Starting orchestrated workflow execution...")
        
        self.start_time = time.time()
        
        # Execute the initial code crawler task first to populate project structure
        print("🔄 Executing initial code crawler to discover project structure...")
        initial_task = Task(
            id="code_crawler_001",
            name="Code Repository Analysis",
            agent_name="code_crawler",
            description="Analyze and crawl the DBT project repository structure",
            priority=TaskPriority.CRITICAL,
            dependencies=[],
            status=TaskStatus.PENDING,
            created_at=time.time(),
            metadata={"phase": "analysis", "estimated_duration": 30}
        )
        
        # Execute code crawler
        if "code_crawler" in self.agents:
            agent_info = self.agents["code_crawler"]
            agent_instance = agent_info["instance"]
            
            print("🔄 Executing Code Repository Analysis using code_crawler...")
            updated_state = agent_instance.run(state)
            
            # Update state with the result
            state = updated_state
            
            print("✅ Code crawler completed, project structure populated")
        else:
            print("❌ Code crawler agent not found")
            return {"error": "Code crawler agent not available"}
        
        # Now create the complete workflow plan with the populated project structure
        print("📋 Creating complete workflow plan with discovered models...")
        tasks = self.create_workflow_plan(state)
        
        # Track execution progress
        total_tasks = len(tasks)
        completed_count = 1  # Code crawler already completed
        failed_count = 0
        
        # Mark the initial code crawler task (already executed) as completed to satisfy dependencies
        if "code_crawler_001" in self.tasks:
            self.tasks["code_crawler_001"].status = TaskStatus.COMPLETED
            self.tasks["code_crawler_001"].started_at = self.start_time
            self.tasks["code_crawler_001"].completed_at = time.time()
            # Track as completed to align with completed_count initialization
            if "code_crawler_001" not in self.completed_tasks:
                self.completed_tasks.append("code_crawler_001")

        print(f"📊 Total tasks to execute: {total_tasks}")
        
        running: Dict[str, Any] = {}
        submitted: set = set()
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            while True:
                # Submit newly available tasks up to capacity
                available = [t for t in self._get_available_tasks() if t not in submitted]
                capacity = self.max_workers - len(running)
                to_submit = available[:max(0, capacity)]
                for task_id in to_submit:
                    future = executor.submit(self._execute_task, task_id, state)
                    running[future] = task_id
                    submitted.add(task_id)
                
                if not running and not to_submit:
                    # No tasks running or to submit; exit if all tasks decided
                    pending_left = any(task.status == TaskStatus.PENDING for task in self.tasks.values())
                    in_progress_left = any(task.status == TaskStatus.IN_PROGRESS for task in self.tasks.values())
                    if not pending_left and not in_progress_left:
                        break
                    # If deadlock, attempt resolve
                    self._detect_and_resolve_deadlocks()
                    time.sleep(0.5)
                    continue
                
                # Process any completed futures (non-blocking short timeout)
                done_any = False
                for future in list(running.keys()):
                    if future.done():
                        done_any = True
                        task_id = running.pop(future)
                        try:
                            success = future.result()
                            if success:
                                completed_count += 1
                            else:
                                failed_count += 1
                        except Exception as _e:
                            print(f"❌ Task {task_id} raised exception: {_e}")
                            failed_count += 1
                        # Update progress
                        progress = ((completed_count + failed_count) / total_tasks) * 100
                        print(f"📈 Progress: {progress:.1f}% ({completed_count} completed, {failed_count} failed)")
                
                # Update progress and avoid tight loop
                self._update_workflow_progress()
                if not done_any:
                    time.sleep(0.2)
        
        # Generate final report
        final_report = self._generate_workflow_report()
        
        print(f"✅ Workflow execution completed in {time.time() - self.start_time:.2f} seconds")
        print(f"📊 Final Results: {completed_count} completed, {failed_count} failed out of {total_tasks} total tasks")
        
        return final_report
    
    def _analyze_project_complexity(self, state) -> Dict[str, Any]:
        """Analyze project complexity to inform task planning."""
        project_structure = getattr(state, 'project_structure', {})
        
        analysis = {
            "models": project_structure.get('models', []),
            "macros": project_structure.get('macros', []),
            "complexity_score": 0,
            "estimated_duration": 0,
            "risk_factors": []
        }
        
        # Calculate complexity score
        model_count = len(analysis["models"])
        macro_count = len(analysis["macros"])
        
        analysis["complexity_score"] = (model_count * 2) + (macro_count * 1.5)
        
        # Estimate duration (in seconds)
        analysis["estimated_duration"] = (model_count * 300) + (macro_count * 120) + 600  # Base 10 minutes
        
        # Identify risk factors
        if model_count > 50:
            analysis["risk_factors"].append("Large number of models may cause timeout issues")
        if macro_count > 20:
            analysis["risk_factors"].append("Complex macro dependencies may cause resolution issues")
        
        return analysis
    
    def _get_available_tasks(self) -> List[str]:
        """Get list of tasks that are ready to execute (dependencies satisfied)."""
        available = []
        
        for task_id, task in self.tasks.items():
            if task.status != TaskStatus.PENDING:
                continue
            
            # Check if all dependencies are completed
            dependencies_satisfied = all(
                self.tasks[dep_id].status == TaskStatus.COMPLETED
                for dep_id in task.dependencies
            )
            
            if dependencies_satisfied:
                available.append(task_id)
        
        # Sort by priority
        available.sort(key=lambda x: self.tasks[x].priority.value, reverse=True)
        
        return available
    
    def _execute_task(self, task_id: str, state) -> bool:
        """Execute a specific task using the appropriate agent."""
        task = self.tasks[task_id]
        agent_name = task.agent_name
        
        if agent_name not in self.agents:
            print(f"❌ Agent {agent_name} not found for task {task_id}")
            task.status = TaskStatus.FAILED
            task.error = f"Agent {agent_name} not registered"
            return False
        
        # Update task status
        with self.lock:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = time.time()
        
        print(f"🔄 Executing {task.name} using {agent_name}...")
        
        # Update current agent and call progress callback
        self.current_agent = agent_name
        if self.progress_callback:
            self.progress_callback(agent_name, "started", {
                "task_id": task_id,
                "task_name": task.name,
                "model_name": task.metadata.get("model_name") if task.metadata else None
            })
        
        try:
            # Get agent instance
            agent_info = self.agents[agent_name]
            agent_instance = agent_info["instance"]
            
            # Update agent status
            with self.lock:
                agent_info["status"] = "busy"
                agent_info["current_task"] = task_id
            
            # Execute the agent
            start_time = time.time()
            
            # Work on an isolated copy of state per task to avoid race conditions
            # Avoid deepcopying non-picklable objects (e.g., Queue internals with thread locks)
            state_copy = self._make_task_state(state)

            # Set current model in state if this is a model-specific task
            if "model_name" in task.metadata:
                model_name = task.metadata["model_name"]
                # Prefer enriched model from processed_models (has raw_sql, parsed_sql, etc.)
                processed_models = getattr(state, 'processed_models', {}) or {}
                enriched_model = processed_models.get(model_name)
                if enriched_model:
                    state_copy.current_model = enriched_model
                    print(f"📋 Set current model from processed_models: {model_name}")
                else:
                    # Fallback to project structure model definition
                    project_models = getattr(state_copy, 'project_structure', {}).get('models', [])
                    current_model = next((m for m in project_models if m.get('name') == model_name), None)
                    if current_model:
                        state_copy.current_model = current_model
                        print(f"📋 Set current model: {model_name}")
            
            updated_state = agent_instance.run(state_copy)
            execution_time = time.time() - start_time
            
            # Update task status
            with self.lock:
                task.status = TaskStatus.COMPLETED
                task.completed_at = time.time()
                task.result = {"execution_time": execution_time, "success": True}
                
                # Merge back key parts of the updated state into the shared state
                self._merge_state(state, updated_state)
            
            # Update agent metrics
            with self.lock:
                agent_info["status"] = "available"
                agent_info["current_task"] = None
                agent_info["tasks_completed"] += 1
                agent_info["avg_execution_time"] = (
                    (agent_info["avg_execution_time"] * (agent_info["tasks_completed"] - 1) + execution_time) /
                    agent_info["tasks_completed"]
                )
            
            # Call progress callback for completion
            if self.progress_callback:
                self.progress_callback(agent_name, "completed", {
                    "task_id": task_id,
                    "task_name": task.name,
                    "execution_time": execution_time,
                    "model_name": task.metadata.get("model_name") if task.metadata else None
                })
            
            # Add completed task to queue
            with self.lock:
                self.completed_tasks.append(task_id)
            
            # Check for new available tasks
            new_available = self._get_available_tasks()
            with self.lock:
                for new_task_id in new_available:
                    if new_task_id not in self.task_queue:
                        self.task_queue.append(new_task_id)
            
            print(f"✅ Task {task.name} completed successfully in {execution_time:.2f}s")
            return True
            
        except Exception as e:
            print(f"❌ Task {task.name} failed with error: {e}")
            with self.lock:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                task.completed_at = time.time()
            
            # Update agent status
            if agent_name in self.agents:
                agent_info = self.agents[agent_name]
                with self.lock:
                    agent_info["status"] = "available"
                    agent_info["current_task"] = None
                    agent_info["tasks_failed"] += 1
            
            # Call progress callback for failure
            if self.progress_callback:
                self.progress_callback(agent_name, "failed", {
                    "task_id": task_id,
                    "task_name": task.name,
                    "error": str(e),
                    "model_name": task.metadata.get("model_name") if task.metadata else None
                })
            
            return False

    def _merge_state(self, shared_state, task_state):
        """Safely merge task-specific state back into the shared workflow state."""
        # Merge dictionaries
        for key in [
            "processed_models",
            "validation_results",
            "artifacts",
            "dependency_map",
            "project_structure",
        ]:
            try:
                shared_dict = getattr(shared_state, key, None)
                task_dict = getattr(task_state, key, None)
                if isinstance(shared_dict, dict) and isinstance(task_dict, dict):
                    shared_dict.update(task_dict)
            except Exception:
                pass
        
        # Scalars and counters
        try:
            if getattr(task_state, "models_processed", 0):
                shared_state.models_processed = max(
                    getattr(shared_state, "models_processed", 0),
                    getattr(task_state, "models_processed", 0),
                )
        except Exception:
            pass
        
        # Lineage graph path (prefer non-None)
        try:
            if getattr(task_state, "lineage_graph_path", None):
                shared_state.lineage_graph_path = task_state.lineage_graph_path
        except Exception:
            pass
    
    def _update_workflow_progress(self):
        """Update workflow progress and estimated completion."""
        total_tasks = len(self.tasks)
        completed_tasks = len(self.completed_tasks)
        failed_tasks = len(self.failed_tasks)
        
        self.workflow_progress = (completed_tasks / total_tasks) * 100
        
        # Estimate completion time
        if self.start_time and completed_tasks > 0:
            elapsed_time = time.time() - self.start_time
            avg_time_per_task = elapsed_time / completed_tasks
            remaining_tasks = total_tasks - completed_tasks - failed_tasks
            estimated_remaining = remaining_tasks * avg_time_per_task
            self.estimated_completion = time.time() + estimated_remaining
    
    def _generate_workflow_report(self) -> Dict[str, Any]:
        """Generate comprehensive workflow execution report."""
        total_tasks = len(self.tasks)
        completed_tasks = len(self.completed_tasks)
        failed_tasks = len(self.failed_tasks)
        skipped_tasks = len([t for t in self.tasks.values() if t.status == TaskStatus.SKIPPED])
        
        # Calculate timing statistics
        execution_times = []
        for task_id in self.completed_tasks:
            task = self.tasks[task_id]
            if task.started_at and task.completed_at:
                execution_times.append(task.completed_at - task.started_at)
        
        avg_execution_time = sum(execution_times) / len(execution_times) if execution_times else 0
        
        # Agent performance metrics
        agent_metrics = {}
        for agent_name, agent_info in self.agents.items():
            agent_metrics[agent_name] = {
                "tasks_completed": agent_info["tasks_completed"],
                "tasks_failed": agent_info["tasks_failed"],
                "avg_execution_time": agent_info["avg_execution_time"],
                "success_rate": agent_info["tasks_completed"] / (agent_info["tasks_completed"] + agent_info["tasks_failed"]) if (agent_info["tasks_completed"] + agent_info["tasks_failed"]) > 0 else 0
            }
        
        report = {
            "workflow_summary": {
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "failed_tasks": failed_tasks,
                "skipped_tasks": skipped_tasks,
                "success_rate": (completed_tasks / total_tasks) * 100 if total_tasks > 0 else 0
            },
            "timing": {
                "total_duration": time.time() - self.start_time if self.start_time else 0,
                "avg_task_duration": avg_execution_time,
                "start_time": self.start_time,
                "estimated_completion": self.estimated_completion
            },
            "agent_performance": agent_metrics,
            "failed_tasks_details": [
                {
                    "task_id": task_id,
                    "task_name": self.tasks[task_id].name,
                    "agent": self.tasks[task_id].agent_name,
                    "error": self.tasks[task_id].error
                }
                for task_id in self.failed_tasks
            ],
            "phase_progress": {
                "analysis": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "analysis" and t.status == TaskStatus.COMPLETED]),
                "processing": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "processing" and t.status == TaskStatus.COMPLETED]),
                "translation": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "translation" and t.status == TaskStatus.COMPLETED]),
                "validation": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "validation" and t.status == TaskStatus.COMPLETED]),
                "optimization": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "optimization" and t.status == TaskStatus.COMPLETED]),
                "assembly": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "assembly" and t.status == TaskStatus.COMPLETED]),
                "visualization": len([t for t in self.tasks.values() if t.metadata and t.metadata.get("phase") == "visualization" and t.status == TaskStatus.COMPLETED])
            }
        }
        
        return report
    
    def get_workflow_status(self) -> Dict[str, Any]:
        """Get current workflow status for monitoring."""
        return {
            "current_phase": self.current_phase,
            "progress": self.workflow_progress,
            "estimated_completion": self.estimated_completion,
            "active_tasks": len([t for t in self.tasks.values() if t.status == TaskStatus.IN_PROGRESS]),
            "queued_tasks": len(self.task_queue),
            "completed_tasks": len(self.completed_tasks),
            "failed_tasks": len(self.failed_tasks),
            "agent_status": {name: info["status"] for name, info in self.agents.items()}
        }
    
    def pause_workflow(self):
        """Pause the workflow execution."""
        print("⏸️ Pausing workflow execution...")
        # Implementation for pausing workflow
    
    def resume_workflow(self):
        """Resume the workflow execution."""
        print("▶️ Resuming workflow execution...")
        # Implementation for resuming workflow
    
    def cancel_workflow(self):
        """Cancel the workflow execution."""
        print("❌ Cancelling workflow execution...")
        # Implementation for cancelling workflow 

    def _detect_and_resolve_deadlocks(self):
        """Detect and resolve circular dependencies that cause deadlocks."""
        print("🔍 Checking for circular dependencies...")
        
        # Build dependency graph
        dependency_graph = {}
        for task_id, task in self.tasks.items():
            if task.status == TaskStatus.PENDING:
                dependency_graph[task_id] = task.dependencies.copy()
        
        # Detect cycles using DFS
        def has_cycle(node, visited, rec_stack):
            visited[node] = True
            rec_stack[node] = True
            
            for neighbor in dependency_graph.get(node, []):
                if neighbor not in dependency_graph:
                    continue
                    
                if not visited.get(neighbor, False):
                    if has_cycle(neighbor, visited, rec_stack):
                        return True
                elif rec_stack.get(neighbor, False):
                    return True
            
            rec_stack[node] = False
            return False
        
        # Check for cycles
        visited = {}
        rec_stack = {}
        cycles = []
        
        for node in dependency_graph:
            if not visited.get(node, False):
                if has_cycle(node, visited, rec_stack):
                    # Find the specific cycle
                    cycle = self._find_cycle(node, dependency_graph)
                    cycles.append(cycle)
        
        if cycles:
            print(f"⚠️ Detected {len(cycles)} circular dependency cycles:")
            for i, cycle in enumerate(cycles):
                print(f"   Cycle {i+1}: {' -> '.join(cycle)} -> {cycle[0]}")
            
            # Resolve by breaking the cycle (remove one dependency)
            for cycle in cycles:
                if len(cycle) > 1:
                    # Remove the last dependency in the cycle
                    task_id = cycle[-1]
                    dep_to_remove = cycle[0]
                    
                    if task_id in self.tasks and dep_to_remove in self.tasks[task_id].dependencies:
                        print(f"🔧 Breaking cycle by removing dependency: {task_id} -> {dep_to_remove}")
                        self.tasks[task_id].dependencies.remove(dep_to_remove)
                        # Mark the task as available for execution
                        self.tasks[task_id].status = TaskStatus.PENDING
        else:
            print("✅ No circular dependencies detected")
    
    def _find_cycle(self, start_node, dependency_graph):
        """Find a specific cycle starting from a given node."""
        def dfs(node, path, visited):
            if node in path:
                cycle_start = path.index(node)
                return path[cycle_start:]
            
            if node in visited:
                return None
            
            visited.add(node)
            path.append(node)
            
            for neighbor in dependency_graph.get(node, []):
                if neighbor not in dependency_graph:
                    continue
                    
                result = dfs(neighbor, path, visited)
                if result:
                    return result
            
            path.pop()
            return None
        
        return dfs(start_node, [], set()) 

    def _make_task_state(self, state: WorkflowState) -> WorkflowState:
        """Create a task-scoped safe copy of the workflow state, excluding non-picklable fields."""
        try:
            new_state = WorkflowState(
                # Required inputs
                git_repo_url=state.git_repo_url,
                branch_name=state.branch_name,
                git_username=getattr(state, 'git_username', None),
                git_token=getattr(state, 'git_token', None),
                output_dir=state.output_dir,
                target_folder=getattr(state, 'target_folder', None),
                # Platforms
                source_platform=state.source_platform,
                target_platform=state.target_platform,
                translation_config=dict(getattr(state, 'translation_config', {}) or {}),
            )

            # Safe fields
            new_state.models_queue = Queue()  # fresh queue per task
            new_state.processed_models = dict(getattr(state, 'processed_models', {}) or {})
            new_state.current_model = None
            new_state.models_processed = getattr(state, 'models_processed', 0)

            new_state.project_structure = dict(getattr(state, 'project_structure', {}) or {})
            new_state.project_root = getattr(state, 'project_root', None)
            new_state.artifacts = dict(getattr(state, 'artifacts', {}) or {})
            new_state.dependency_map = dict(getattr(state, 'dependency_map', {}) or {})

            new_state.validation_results = dict(getattr(state, 'validation_results', {}) or {})
            new_state.lineage_graph_path = getattr(state, 'lineage_graph_path', None)
            new_state.external_context = getattr(state, 'external_context', None)

            return new_state
        except Exception:
            # As a last resort, return the original state (not ideal, but prevents crashes)
            return state