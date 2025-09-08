"""
Table Lineage Agent - Orchestrator-compatible version
Integrates with the orchestrated workflow to provide table lineage analysis
"""

from agents.table_lineage_analyzer import TableLineageAnalyzer


class TableLineageAgent:
    """Agent wrapper for table lineage analysis that integrates with the orchestrator."""
    
    def __init__(self, llm=None):
        """Initialize the Table Lineage Agent."""
        self.llm = llm
        self.analyzer = None
    
    def run(self, state):
        """Execute table lineage analysis as part of the orchestrated workflow."""
        print("🔍 Starting Table Lineage Analysis...")
        
        # Initialize analyzer with the output directory from state
        output_dir = state.output_dir
        if not output_dir:
            raise ValueError("No output directory found in state")
        self.analyzer = TableLineageAnalyzer(output_dir)
        
        try:
            # Run the comprehensive lineage analysis
            results = self.analyzer.print_lineage_report()
            
            # Store results in state for other agents to use
            if hasattr(state, 'lineage_analysis'):
                state.lineage_analysis = results
            else:
                setattr(state, 'lineage_analysis', results)
            
            print("✅ Table Lineage Analysis completed successfully")
            return state
            
        except Exception as e:
            print(f"❌ Error in Table Lineage Analysis: {str(e)}")
            # Don't fail the entire workflow, just log the error
            if hasattr(state, 'lineage_analysis'):
                state.lineage_analysis = {'error': str(e)}
            else:
                setattr(state, 'lineage_analysis', {'error': str(e)})
            return state
