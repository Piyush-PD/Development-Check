import os
import json
import networkx as nx
from pyvis.network import Network
from typing import Dict, List, Any
# from langgraph.graph import Node

class LineageVisualizerAgent:
    """Agent responsible for visualizing the data lineage of the translated project."""
    
    def __init__(self, llm=None):
        """Initialize the Lineage Visualizer Agent with optional LLM for OpenAI integration."""
        self.llm = llm
    
    def run(self, state):
        """Execute the lineage visualizer agent logic."""
        print("Starting Lineage Visualizer")
        
        # Use the absolute output_dir from state directly
        translated_project_path = state.output_dir
        
        # Generate lineage visualization
        lineage_graph_path = self._generate_lineage_visualization(translated_project_path, state)
        
        # Update state with lineage graph path
        state.lineage_graph_path = lineage_graph_path
        
        print(f"Lineage Visualizer completed. Graph saved to: {lineage_graph_path}")
        return state
    
    def _generate_lineage_visualization(self, project_path: str, state) -> str:
        """Generate a visualization of the project's data lineage."""
        # Create a graph to represent the data lineage
        G = nx.DiGraph()
        
        # Add nodes and edges based on the dependency map
        if hasattr(state, "dependency_map") and state.dependency_map:
            for model_name, dependencies in state.dependency_map.items():
                # Add the model as a node
                G.add_node(model_name, type="model")
                
                # Add dependencies as nodes and edges
                for dep in dependencies:
                    # Extract the dependency name from the node ID
                    dep_name = dep.split(".")[-1]
                    G.add_node(dep_name, type="dependency")
                    G.add_edge(dep_name, model_name)
        else:
            # If no dependency map is available, create a simple graph from processed models
            for model_name in state.processed_models.keys():
                G.add_node(model_name, type="model")
        
        # Create a visualization using pyvis
        net = Network(notebook=False, height="800px", width="100%")
        
        # Add nodes and edges to the visualization
        for node in G.nodes():
            node_type = G.nodes[node].get("type", "unknown")
            color = "#3da4ed" if node_type == "model" else "#ed8b3d"
            net.add_node(node, label=node, color=color)
        
        for edge in G.edges():
            net.add_edge(edge[0], edge[1])
        
        # Save the visualization to an HTML file
        output_dir = os.path.join(project_path, "validation-artifacts")
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        graph_path = os.path.join(output_dir, "lineage_graph.html")
        net.save_graph(graph_path)
        
        return graph_path